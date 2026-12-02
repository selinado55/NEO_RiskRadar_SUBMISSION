"""Transparent cross-sectional screening; not a forecast or trading signal."""
import numpy as np
import pandas as pd
from pathlib import Path
try:
    from .realtime_risk import latest_metrics
except ImportError:
    from realtime_risk import latest_metrics

ROOT = Path(__file__).resolve().parents[1]

def screen(df):
    d = df.copy()
    for c in ['spread_pct','obi','daily_return_pct','relative_return_pp']:
        d[c] = pd.to_numeric(d[c], errors='coerce').replace([np.inf,-np.inf],np.nan)
    # Use only preceding market observations, stricter in-session tolerance.
    stamp = pd.to_datetime(d['collected_at'],utc=True,errors='coerce')
    market = pd.to_datetime(d['market_collected_at'],utc=True,errors='coerce')
    lag = (stamp-market).dt.total_seconds()
    local = stamp.dt.tz_convert('Asia/Ho_Chi_Minh')
    post = local.dt.hour >= 16
    same_day = local.dt.strftime('%Y-%m-%d').eq(market.dt.tz_convert('Asia/Ho_Chi_Minh').dt.strftime('%Y-%m-%d'))
    d['relative_return_pp'] = d.relative_return_pp.where(same_day & lag.ge(0) & (lag.le(60) | (post & lag.le(7200))))
    dates = pd.to_datetime(d.trading_date,format='%d/%m/%Y',errors='coerce').dt.strftime('%Y-%m-%d')
    valid_date = dates.eq(local.dt.strftime('%Y-%m-%d'))
    d['spread_pct'] = d.spread_pct.where(d.spread_pct.gt(0) & valid_date)
    d['obi'] = d.obi.where(d.obi.between(-1,1) & valid_date)
    d['daily_return_pct'] = d.daily_return_pct.where(valid_date)
    d['relative_return_pp'] = d.relative_return_pp.where(valid_date)
    # At least 20 valid names to estimate a cross-sectional threshold.
    def quantile(c,q):
        x=d[c].dropna()
        return float(x.quantile(q)) if len(x)>=20 else np.nan
    sp, ret, rel = quantile('spread_pct',.9),quantile('daily_return_pct',.1),quantile('relative_return_pp',.1)
    d['spread_p90']=sp; d['return_p10']=ret; d['relative_p10']=rel
    d['liquidity_flag']=(d.spread_pct.ge(sp) & d.spread_pct.gt(0)).where(d.spread_pct.notna() & pd.notna(sp))
    d['sell_pressure_flag']=d.obi.le(-.6).where(d.obi.notna())
    # Absolute and relative price decline are a single dimension, not two votes.
    a=(d.daily_return_pct.le(ret)&d.daily_return_pct.lt(0)).where(d.daily_return_pct.notna() & pd.notna(ret))
    b=(d.relative_return_pp.le(rel)&d.relative_return_pp.lt(0)).where(d.relative_return_pp.notna() & pd.notna(rel))
    d['price_flag']=(a.fillna(False)|b.fillna(False)).where(a.notna() & b.notna() | a.eq(True) | b.eq(True))
    flags=['liquidity_flag','sell_pressure_flag','price_flag']
    d['coverage']=d[flags].notna().sum(axis=1)
    d['flag_count']=d[flags].eq(True).sum(axis=1)
    labels={0:'NORMAL',1:'WATCH',2:'WARNING',3:'HIGH'}
    d['risk_level']=d.flag_count.map(labels).where(d.coverage.eq(3),'INSUFFICIENT_DATA')
    d['reasons']=d.apply(lambda r: '; '.join(label for col,label in zip(flags,['High relative spread','Sell-side imbalance','Price underperformance']) if pd.notna(r[col]) and bool(r[col])) or 'None observed',axis=1)
    d['market_lag_seconds']=lag
    d['observation_type']=np.where(post,'POST_CLOSE_SAMPLE',np.where(d.phase.isin(['morning','afternoon']) if 'phase' in d else False,'SESSION_SAMPLE','OTHER_SAMPLE'))
    return d.sort_values(['coverage','flag_count','spread_pct'],ascending=False)

def main():
    d=screen(latest_metrics()); out=ROOT/'data/processed/latest_alerts.csv'; out.parent.mkdir(parents=True,exist_ok=True)
    d.drop(columns=['raw_json'],errors='ignore').to_csv(out,index=False,encoding='utf-8-sig')
    print(d[['symbol','flag_count','coverage','risk_level','reasons']].to_string(index=False)); print(d.risk_level.value_counts()); print('Saved:',out)
if __name__=='__main__': main()
