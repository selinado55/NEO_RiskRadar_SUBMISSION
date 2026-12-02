"""Observed intraday risk, from NEO snapshots only; no forecasts."""
from pathlib import Path
import sqlite3
from contextlib import closing
import numpy as np
import pandas as pd
try:
    from .db_loader import ensure_db
except ImportError:
    from db_loader import ensure_db
ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/riskradar.db'
WINDOW = 20


def calculate(data):
    d = data.copy()
    d['time'] = pd.to_datetime(d.collected_at, utc=True, errors='coerce', format='mixed').dt.tz_convert('Asia/Ho_Chi_Minh')
    day = pd.to_datetime(d.trading_date, format='%d/%m/%Y', errors='coerce').dt.strftime('%Y-%m-%d')
    d = d.loc[d.phase.isin(['morning','afternoon']) & day.eq(d.time.dt.strftime('%Y-%m-%d')) & d.trading_date_matches.eq(1)].copy()
    for col in ['close_price','trading_volume']:
        d[col] = pd.to_numeric(d[col], errors='coerce').replace([np.inf,-np.inf],np.nan)
    d['close_price'] = d.close_price.where(d.close_price.gt(0))
    d['trading_volume'] = d.trading_volume.where(d.trading_volume.ge(0))
    d = d.sort_values(['symbol','time']).drop_duplicates(['symbol','time'])
    results=[]
    for _, g in d.groupby(['symbol','trading_date'],sort=False):
        g=g.copy()
        p=g.close_price
        first=p.dropna()
        g['intraday_return_pct']=(p/first.iloc[0]-1)*100 if len(first) else np.nan
        g['drawdown_pct']=(p/p.cummax()-1)*100
        g['max_drawdown_pct']=g.drawdown_pct.cummin()
        sec=g.time.diff().dt.total_seconds()
        valid=sec.between(15,75) & g.phase.eq(g.phase.shift())
        g['interval_seconds']=sec
        # Never bridge missing prices, restarts or lunch for interval metrics.
        g['interval_return_pct']=(p/p.shift()-1).mul(100).where(valid)
        delta=g.trading_volume.diff()
        g['incremental_volume']=delta.where(valid & delta.ge(0))
        g['volume_rate_per_min']=g.incremental_volume.div(sec).mul(60)
        g['observed_volatility_pct']=g.interval_return_pct.expanding(min_periods=20).std(ddof=1)
        # Reset rolling baselines at gaps and session changes.
        segment=(~valid).cumsum()
        for col,z in [('interval_return_pct','price_z'),('volume_rate_per_min','volume_z')]:
            x=g[col]; groups=x.groupby(segment)
            mu=groups.transform(lambda s:s.shift(1).rolling(WINDOW,min_periods=WINDOW).mean())
            sd=groups.transform(lambda s:s.shift(1).rolling(WINDOW,min_periods=WINDOW).std(ddof=1))
            g[z]=(x-mu)/sd.where(sd>1e-12)
        g['price_down_anomaly']=g.price_z.le(-2).where(g.price_z.notna())
        g['volume_anomaly']=g.volume_z.ge(2).where(g.volume_z.notna())
        results.append(g)
    return pd.concat(results,ignore_index=True) if results else d.iloc[:0].copy()


def load(db=DB):
    db=ensure_db(db)
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True,timeout=15)) as c:
        return pd.read_sql_query('''SELECT s.collected_at,s.trading_date,s.symbol,s.close_price,s.trading_volume,q.phase,q.trading_date_matches FROM stock_snapshots s JOIN stock_snapshot_quality q USING(collected_at)''',c)


def main():
    d=calculate(load())
    if d.empty:
        print('No eligible session snapshots'); return
    day=d.time.max().strftime('%d/%m/%Y')
    d=d[d.trading_date.eq(day)]
    stamp=d.time.max(); latest=d[d.time.eq(stamp)].copy()
    out=ROOT/'data/processed'; out.mkdir(parents=True,exist_ok=True)
    d.to_csv(out/'intraday_series.csv',index=False,encoding='utf-8-sig')
    latest.to_csv(out/'latest_intraday_metrics.csv',index=False,encoding='utf-8-sig')
    print('Date:',day,'| snapshots:',d.time.nunique(),'| rows:',len(d),'| latest stocks:',len(latest))
    print(latest[['symbol','intraday_return_pct','observed_volatility_pct','max_drawdown_pct','price_z','volume_z']].round(4).to_string(index=False))
    print('Valid price Z:',latest.price_z.notna().sum(),'| Valid volume Z:',latest.volume_z.notna().sum())

if __name__=='__main__': main()
