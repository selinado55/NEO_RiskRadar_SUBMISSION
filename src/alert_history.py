"""Observed alert episodes; no inference between disconnected snapshots."""
from pathlib import Path
import argparse
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RANK = {'NORMAL': 0, 'WATCH': 1, 'WARNING': 2, 'HIGH': 3}
LEVELS = [*RANK, 'INSUFFICIENT_DATA']
EP_COLS = ['symbol','trading_date','trading_phase','episode_id','start_at','end_at','observations','observed_duration_seconds','peak_level','high_observations','left_censored','right_censored','end_reason']

def analyze(data):
    d = data.copy()
    required = {'symbol','trading_date','trading_phase','collected_at','risk_level','coverage','flag_count'}
    if not required <= set(d):
        raise ValueError(f'Missing columns: {required-set(d)}')
    if d.empty: raise ValueError('No alert observations')
    d['time'] = pd.to_datetime(d.collected_at, utc=True).dt.tz_convert('Asia/Ho_Chi_Minh')
    if d.time.isna().any() or d[list(required)].isna().any().any(): raise ValueError('Missing required values')
    if not d.risk_level.isin(LEVELS).all() or not d.trading_phase.isin(['LO_AM','LO_PM']).all(): raise ValueError('Unexpected level or phase')
    if not d.time.dt.strftime('%d/%m/%Y').eq(d.trading_date).all(): raise ValueError('Trading date mismatch')
    if d.duplicated(['symbol','time']).any(): raise ValueError('Duplicate symbol/time')
    if not d.coverage.isin(range(5)).all() or not d.flag_count.isin(range(5)).all() or (d.flag_count>d.coverage).any(): raise ValueError('Invalid counts')
    expected = d.flag_count.map({0:'NORMAL',1:'WATCH',2:'WARNING',3:'HIGH',4:'HIGH'}).where(d.coverage.eq(4),'INSUFFICIENT_DATA')
    if not expected.eq(d.risk_level).all(): raise ValueError('Inconsistent risk level')
    d = d.sort_values(['symbol','time']).reset_index(drop=True)
    g = d.groupby('symbol',sort=False)
    gap = g.time.diff().dt.total_seconds()
    connected = gap.between(15,75) & d.trading_date.eq(g.trading_date.shift()) & d.trading_phase.eq(g.trading_phase.shift())
    rank = d.risk_level.map(RANK)
    previous_rank = rank.groupby(d.symbol).shift()
    comparable = connected & rank.notna() & previous_rank.notna()
    d['escalation'] = comparable & rank.gt(previous_rank)
    d['recovery'] = comparable & rank.lt(previous_rank)
    d['comparable_transition'] = comparable
    severe = rank.ge(2)
    previous_severe = severe.groupby(d.symbol).shift(fill_value=False)
    start = severe & ~(connected & previous_severe)
    d['episode_id'] = start.cumsum().where(severe).astype('Int64')
    episodes=[]
    for eid, block in d[severe].groupby('episode_id',sort=True):
        i,j = block.index[0],block.index[-1]
        left = not bool(comparable.iloc[i])
        next_same = j+1<len(d) and d.symbol.iloc[j+1]==d.symbol.iloc[j]
        right = not (next_same and bool(comparable.iloc[j+1]))
        reason = 'observed_recovery' if not right else ('insufficient_data' if next_same and connected.iloc[j+1] else 'boundary_or_gap')
        episodes.append(dict(symbol=block.symbol.iloc[0],trading_date=block.trading_date.iloc[0],trading_phase=block.trading_phase.iloc[0],episode_id=int(eid),start_at=block.time.iloc[0].isoformat(),end_at=block.time.iloc[-1].isoformat(),observations=len(block),observed_duration_seconds=(block.time.iloc[-1]-block.time.iloc[0]).total_seconds(),peak_level='HIGH' if block.risk_level.eq('HIGH').any() else 'WARNING',high_observations=int(block.risk_level.eq('HIGH').sum()),left_censored=left,right_censored=right,end_reason=reason))
    e=pd.DataFrame(episodes,columns=EP_COLS)
    def summarize(keys):
        rows=[]
        for key,b in d.groupby(keys,sort=True):
            if not isinstance(key,tuple): key=(key,)
            row=dict(zip(keys,key)); n=len(b); counts=b.risk_level.value_counts(); valid=n-int(counts.get('INSUFFICIENT_DATA',0)); sev=int(counts.get('WARNING',0)+counts.get('HIGH',0))
            ep=e
            for k,v in row.items(): ep=ep[ep[k].eq(v)]
            row.update(observations=n,valid_observations=valid,coverage_rate=valid/n,**{level.lower()+'_count':int(counts.get(level,0)) for level in LEVELS},severe_count=sev,severe_rate_all=sev/n,severe_rate_valid=sev/valid if valid else float('nan'),partial_severe_count=int((b.coverage.lt(4)&b.flag_count.ge(2)).sum()),episodes=len(ep),high_episodes=int(ep.peak_level.eq('HIGH').sum()),longest_streak=int(ep.observations.max()) if len(ep) else 0,longest_observed_seconds=float(ep.observed_duration_seconds.max()) if len(ep) else 0.,observed_episode_seconds=float(ep.observed_duration_seconds.sum()),escalations=int(b.escalation.sum()),recoveries=int(b.recovery.sum()),comparable_transitions=int(b.comparable_transition.sum()))
            rows.append(row)
        return pd.DataFrame(rows)
    return e,summarize(['symbol']),summarize(['trading_date','symbol'])

def run(input_path,output_dir):
    e,s,d=analyze(pd.read_csv(input_path,low_memory=False)); output_dir.mkdir(parents=True,exist_ok=True)
    for name,frame in [('alert_episodes',e),('alert_history_summary',s),('alert_history_daily',d)]: frame.to_csv(output_dir/(name+'.csv'),index=False)
    print(f'SUCCESS: {len(s)} stocks | {len(d)} stock-days | {len(e)} severe episodes | {s.severe_count.sum()} severe observations')
    print(s.sort_values(['severe_count','symbol'],ascending=[False,True])[['symbol','severe_count','episodes','high_count','longest_observed_seconds','coverage_rate']].head(10).to_string(index=False))
    return e,s,d

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--input',type=Path,default=ROOT/'data/processed/alert_series_v2.csv'); p.add_argument('--output-dir',type=Path,default=ROOT/'data/processed'); a=p.parse_args(); run(a.input,a.output_dir)
