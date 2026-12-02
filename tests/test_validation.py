import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
import pytest
from src.validation import prepare,persistence,forward,summarize_forward,sensitivity

def sample(levels=('WARNING','HIGH','NORMAL','WARNING'),times=None):
    times=times or ['09:30:00','09:30:32','09:31:04','09:31:36']
    return pd.DataFrame(dict(symbol='FPT',trading_date='27/11/2026',trading_phase='LO_AM',collected_at=['2026-11-27T'+t+'+07:00' for t in times],risk_level=levels,close_price=[100,99,98,101][:len(times)]))

def test_persistence():
    p=persistence(prepare(sample())); assert p.confirmed_episodes.tolist()==[2,1,0]; assert p.confirmed_observations.tolist()==[3,1,0]
def test_unknown_break():
    p=persistence(prepare(sample(('WARNING','INSUFFICIENT_DATA','HIGH','HIGH')))); assert p.confirmed_episodes.tolist()==[2,1,0]
def test_gap_break():
    p=persistence(prepare(sample(('HIGH',)*4,['09:30:00','09:30:32','09:32:00','09:32:32']))); assert p.confirmed_episodes.tolist()==[2,2,0]
def test_forward_target():
    f=forward(prepare(sample()),(1,)); assert f.iloc[0].actual_seconds==64; assert f.iloc[0].forward_return_pct==pytest.approx(-2)
def test_no_future_at_end():
    f=forward(prepare(sample()),(1,)); assert pd.isna(f.iloc[-1].forward_return_pct)
def test_no_cross_gap():
    f=forward(prepare(sample(times=['09:30:00','09:30:32','09:32:00','09:32:32'])),(1,)); assert f.forward_return_pct.isna().all()
def test_no_cross_phase():
    d=sample(times=['11:29:00','11:29:32','13:00:00','13:00:32']);d.loc[2:,'trading_phase']='LO_PM'; assert forward(prepare(d),(1,)).forward_return_pct.isna().all()
def test_duplicate():
    d=sample();pytest.raises(ValueError,prepare,pd.concat([d,d]))
def test_missing_price():
    d=sample();d.loc[2,'close_price']=np.nan;assert pd.isna(forward(prepare(d),(1,)).iloc[0].forward_return_pct)
def test_summary_denominator():
    f=forward(prepare(sample()),(1,));a=summarize_forward(f);r=a[(a.trading_date=='ALL')&(a.risk_level=='WARNING')].iloc[0];assert r.total==2 and r.valid==1 and r.negative_rate==1

def test_baseline_reproduction():
    d=pd.DataFrame(dict(symbol=[str(i) for i in range(20)],collected_at='2026-11-27T09:30:00+07:00',trading_date='27/11/2026',trading_phase='LO_AM',spread_pct=np.arange(1,21),obi=0.,daily_return_pct=1.,relative_return_pp=1.,price_z=0.,volume_z=0.,interval_return_pct=0.,risk_level=['NORMAL']*18+['WATCH']*2));s=sensitivity(prepare(d));assert s[(s.scenario=='baseline')&(s.trading_date=='ALL')].iloc[0].watch==2
