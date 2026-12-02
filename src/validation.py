"""Descriptive sensitivity and forward-return evaluation, not a predictive backtest."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
try:
    from .alert_engine_v2 import screen
except ImportError:
    from alert_engine_v2 import screen
ROOT=Path(__file__).resolve().parents[1]
LEVELS=['NORMAL','WATCH','WARNING','HIGH','INSUFFICIENT_DATA']
SCENARIOS={'sensitive':(.85,.15,-.5,-1.5,1.5),'baseline':(.9,.1,-.6,-2.,2.),'strict':(.95,.05,-.7,-2.5,2.5)}

def prepare(d):
    d=d.copy(); d['time']=pd.to_datetime(d.collected_at,utc=True,format='mixed')
    if d.empty or d.time.isna().any() or d.duplicated(['symbol','time']).any(): raise ValueError('Empty, invalid or duplicate snapshots')
    if not d.trading_phase.isin(['LO_AM','LO_PM']).all() or not d.time.dt.tz_convert('Asia/Ho_Chi_Minh').dt.strftime('%d/%m/%Y').eq(d.trading_date).all(): raise ValueError('Invalid date or phase')
    if not d.risk_level.isin(LEVELS).all(): raise ValueError('Invalid level')
    d=d.sort_values(['symbol','time']).reset_index(drop=True); g=d.groupby('symbol',sort=False)
    connected=g.time.diff().dt.total_seconds().between(15,75)&d.trading_date.eq(g.trading_date.shift())&d.trading_phase.eq(g.trading_phase.shift())
    d['segment']=(~connected).cumsum(); return d

def sensitivity(d):
    rows=[]
    for name,(sq,rq,o,p,v) in SCENARIOS.items():
        a=screen(d,spread_q=sq,return_q=rq,obi_threshold=o,price_z_threshold=p,volume_z_threshold=v)
        if name=='baseline' and not a.risk_level.eq(d.risk_level).all(): raise ValueError('Baseline differs from saved alerts; regenerate alert_series_v2.csv')
        for day,b in [('ALL',a),*a.groupby('trading_date')]:
            c=b.risk_level.value_counts(); n=len(b); valid=n-c.get('INSUFFICIENT_DATA',0); severe=c.get('WARNING',0)+c.get('HIGH',0)
            rows.append(dict(scenario=name,trading_date=day,spread_quantile=sq,return_quantile=rq,obi_threshold=o,price_z_threshold=p,volume_z_threshold=v,observations=n,valid=valid,**{x.lower():int(c.get(x,0)) for x in LEVELS},severe=int(severe),severe_rate_all=severe/n,severe_rate_valid=severe/valid if valid else np.nan))
    return pd.DataFrame(rows)

def persistence(d):
    severe=d.risk_level.isin(['WARNING','HIGH']); reset=(~severe)|d.segment.ne(d.segment.shift()); streak=severe.astype(int).groupby(reset.cumsum()).cumsum(); rows=[]
    for k in [1,2,3]:
        confirmed=severe&streak.ge(k); trigger=severe&streak.eq(k)
        rows.append(dict(required_snapshots=k,confirmed_observations=int(confirmed.sum()),confirmed_episodes=int(trigger.sum()),confirmation_rate_all=confirmed.mean(),episodes_retained=int(trigger.sum())/int((severe&streak.eq(1)).sum()) if severe.any() else np.nan))
    return pd.DataFrame(rows)

def forward(d,horizons=(1,3,5,10),tolerance=45):
    rows=[]
    for _,b in d.groupby('segment',sort=False):
        t=b.time.to_numpy(dtype='datetime64[ns]').astype('int64')/1e9
        p=pd.to_numeric(b.close_price,errors='coerce').to_numpy(dtype=float)
        for h in horizons:
            j=np.searchsorted(t,t+h*60,side='left'); safe=np.minimum(j,len(t)-1)
            valid=(j<len(t))&(t[safe]-t-h*60<=tolerance)&np.isfinite(p)&(p>0)&np.isfinite(p[safe])&(p[safe]>0)
            r=np.full(len(b),np.nan); r[valid]=(p[safe[valid]]/p[valid]-1)*100
            x=b[['symbol','trading_date','trading_phase','collected_at','risk_level']].copy(); x['horizon_minutes']=h;x['forward_return_pct']=r;x['actual_seconds']=np.where(valid,t[safe]-t,np.nan); rows.append(x)
    return pd.concat(rows,ignore_index=True)

def summarize_forward(f):
    rows=[]
    for day,b in [('ALL',f),*f.groupby('trading_date')]:
        for (h,l),g in b.groupby(['horizon_minutes','risk_level']):
            r=g.forward_return_pct.dropna(); n=len(r)
            rows.append(dict(trading_date=day,horizon_minutes=h,risk_level=l,total=len(g),valid=n,coverage=n/len(g),mean_return_pct=r.mean(),median_return_pct=r.median(),negative_rate=(r<0).mean() if n else np.nan,loss_ge_05pct_rate=(r<=-.5).mean() if n else np.nan))
    return pd.DataFrame(rows)

def run(input_path,output_dir):
    d=prepare(pd.read_csv(input_path,low_memory=False)); s=sensitivity(d); p=persistence(d); f=forward(d); a=summarize_forward(f)
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    for name,x in [('validation_sensitivity',s),('validation_persistence',p),('validation_forward_detail',f),('validation_forward_summary',a)]: x.to_csv(output_dir/(name+'.csv'),index=False,encoding='utf-8-sig')
    print('SUCCESS:',len(d),'observations |',d.trading_date.nunique(),'dates')
    print(s[s.trading_date.eq('ALL')][['scenario','valid','warning','high','severe']].to_string(index=False));print(p.to_string(index=False));print(a[(a.trading_date=='ALL')&(a.horizon_minutes==5)].to_string(index=False)); return s,p,f,a
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,default=ROOT/'data/processed/alert_series_v2.csv');p.add_argument('--output-dir',type=Path,default=ROOT/'data/processed');a=p.parse_args();run(a.input,a.output_dir)
