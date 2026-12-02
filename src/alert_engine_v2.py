"""Four-dimensional descriptive screening of NEO continuous-session snapshots."""
from pathlib import Path
from contextlib import closing
import sqlite3
import numpy as np
import pandas as pd
try:
    from .db_loader import ensure_db
    from .realtime_risk import calculate_metrics
    from .intraday_analytics_v2 import calculate
except ImportError:
    from db_loader import ensure_db
    from realtime_risk import calculate_metrics
    from intraday_analytics_v2 import calculate
ROOT = Path(__file__).resolve().parents[1]
KEY = ['collected_at','trading_date','symbol']
FLAGS = ['liquidity_flag','sell_pressure_flag','price_flag','volume_flag']

def numeric(s):
    return pd.to_numeric(s,errors='coerce').replace([np.inf,-np.inf],np.nan)

def flag(condition, available):
    return condition.astype('boolean').where(available)

def screen(d, spread_q=.9, return_q=.1, obi_threshold=-.6, price_z_threshold=-2., volume_z_threshold=2., min_names=20):
    d=d.copy()
    if d.duplicated(KEY).any(): raise ValueError('Duplicate stock snapshot keys')
    for c in ['spread_pct','obi','daily_return_pct','relative_return_pp','price_z','volume_z','interval_return_pct']:
        d[c]=numeric(d[c])
    d['spread_pct']=d.spread_pct.where(d.spread_pct.gt(0))
    d['obi']=d.obi.where(d.obi.between(-1,1))
    for c,q,out in [('spread_pct',spread_q,'spread_p90'),('daily_return_pct',return_q,'return_p10'),('relative_return_pp',return_q,'relative_p10')]:
        g=d.groupby('collected_at')[c]
        d[out]=g.transform(lambda s:s.quantile(q) if s.count()>=min_names else np.nan)
    d['liquidity_flag']=flag(d.spread_pct.ge(d.spread_p90),d.spread_pct.notna()&d.spread_p90.notna())
    d['sell_pressure_flag']=flag(d.obi.le(obi_threshold),d.obi.notna())
    d['daily_price_flag']=flag(d.daily_return_pct.lt(0)&d.daily_return_pct.le(d.return_p10),d.daily_return_pct.notna()&d.return_p10.notna())
    d['relative_price_flag']=flag(d.relative_return_pp.lt(0)&d.relative_return_pp.le(d.relative_p10),d.relative_return_pp.notna()&d.relative_p10.notna())
    d['intraday_price_flag']=flag(d.price_z.le(price_z_threshold)&d.interval_return_pct.lt(0),d.price_z.notna()&d.interval_return_pct.notna())
    # Kleene OR: true dominates unknown; false OR unknown stays unknown.
    d['price_flag']=d.daily_price_flag|d.relative_price_flag|d.intraday_price_flag
    d['volume_flag']=flag(d.volume_z.ge(volume_z_threshold),d.volume_z.notna())
    d['coverage']=d[FLAGS].notna().sum(axis=1)
    d['flag_count']=d[FLAGS].fillna(False).sum(axis=1).astype(int)
    d['risk_level']=d.flag_count.map({0:'NORMAL',1:'WATCH',2:'WARNING',3:'HIGH',4:'HIGH'}).where(d.coverage.eq(4),'INSUFFICIENT_DATA')
    d['reasons']=['; '.join(c for c,v in zip(FLAGS,row) if pd.notna(v) and bool(v)) or 'None observed' for row in d[FLAGS].itertuples(index=False,name=None)]
    d['missing_dimensions']=['; '.join(c for c,v in zip(FLAGS,row) if pd.isna(v)) for row in d[FLAGS].itertuples(index=False,name=None)]
    d['observation_type']='CONTINUOUS_SESSION_SNAPSHOT'
    return d

def match_market(stocks, markets):
    d=stocks.copy(); m=markets.copy()
    d['_stamp']=pd.to_datetime(d.collected_at,utc=True,format='mixed')
    m['_market_stamp']=pd.to_datetime(m.collected_at,utc=True,format='mixed')
    m=m.rename(columns={'collected_at':'market_collected_at','percent_change':'market_return_pct'})
    d=pd.merge_asof(d.sort_values('_stamp'),m[['_market_stamp','market_collected_at','market_return_pct']].sort_values('_market_stamp'),left_on='_stamp',right_on='_market_stamp',direction='backward',tolerance=pd.Timedelta(seconds=60))
    same=d._stamp.dt.tz_convert('Asia/Ho_Chi_Minh').dt.date.eq(d._market_stamp.dt.tz_convert('Asia/Ho_Chi_Minh').dt.date)
    d['market_return_pct']=numeric(d.market_return_pct).where(same)
    d['market_collected_at']=d.market_collected_at.where(same)
    d['market_lag_seconds']=(d._stamp-d._market_stamp).dt.total_seconds().where(same)
    d['relative_return_pp']=d.daily_return_pct-d.market_return_pct
    return d.drop(columns=['_stamp','_market_stamp'])

def build(stocks,markets):
    intra=calculate(stocks)
    if intra.empty: raise ValueError('No eligible intraday data')
    intra=intra.loc[intra.trading_phase.isin(['LO_AM','LO_PM']),KEY+['trading_phase','price_z','volume_z','interval_return_pct','intraday_return_pct','max_drawdown_pct']]
    if intra.empty: raise ValueError('No continuous-session snapshots')
    d=stocks.merge(intra,on=KEY,how='inner',validate='one_to_one')
    d=calculate_metrics(d).drop(columns=['market_return_pct','relative_return_pp'])
    return screen(match_market(d,markets)).sort_values(['collected_at','symbol'])

def run(db=ROOT/'data/riskradar.db',out=ROOT/'data/processed'):
    db=ensure_db(db)
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True,timeout=15)) as c:
        c.execute('BEGIN')
        stocks=pd.read_sql_query('SELECT s.*,q.phase,q.trading_date_matches FROM stock_snapshots s JOIN stock_snapshot_quality q USING(collected_at)',c)
        markets=pd.read_sql_query("SELECT collected_at,percent_change FROM market_snapshots WHERE index_code='VNINDEX'",c)
    d=build(stocks,markets).drop(columns=['raw_json'],errors='ignore')
    latest=d[d.collected_at.eq(d.collected_at.max())].sort_values(['flag_count','coverage'],ascending=False)
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    d.to_csv(out/'alert_series_v2.csv',index=False,encoding='utf-8-sig')
    latest.to_csv(out/'latest_alerts_v2.csv',index=False,encoding='utf-8-sig')
    print('Historical/observed snapshot only:',latest.collected_at.iloc[0])
    print('Dates:',d.trading_date.nunique(),'| snapshots:',d.collected_at.nunique(),'| rows:',len(d),'| latest stocks:',len(latest))
    print(latest[['symbol','flag_count','coverage','risk_level','reasons','missing_dimensions']].to_string(index=False))
    print('Latest levels:',latest.risk_level.value_counts().to_dict())
    print('All levels:',d.risk_level.value_counts().to_dict())
    return d,latest
if __name__=='__main__': run()
