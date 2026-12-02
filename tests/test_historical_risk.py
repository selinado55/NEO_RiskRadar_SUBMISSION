import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from src.historical_risk import metrics

def sample(r):
    return pd.Series(np.r_[100,100*np.cumprod(1+np.array(r))],index=pd.date_range('2024-01-01',periods=len(r)+1))

def test_beta_and_correlation():
    r=np.tile([-.02,.01,.03,-.01],20)
    d=metrics(sample(2*r),sample(r))
    assert np.isclose(d['beta'],2) and np.isclose(d['r_squared'],1)

def test_gap():
    p=sample([.01]*70); b=p.copy(); p.iloc[20]=np.nan
    d=metrics(p,b)
    assert d['return_observations']==68 and d['paired_observations']==68

def test_drawdown():
    p=sample([.2,-.25,.1]+[0]*60)
    assert np.isclose(metrics(p,p)['max_drawdown'],.25)

def test_tail():
    p=sample([-.1,-.08,-.06,-.04,-.02]+[.01]*95)
    d=metrics(p,p)
    assert np.isclose(d['var_95'],.02) and np.isclose(d['cvar_95'],.06)

def test_insufficient():
    p=sample([.01]*10)
    assert np.isnan(metrics(p,p)['beta'])

def test_rf():
    p=sample([.01,-.005]*40)
    assert metrics(p,p,.04)['sharpe'] < metrics(p,p,0)['sharpe']

def test_constant():
    p=sample([0]*70)
    d=metrics(p,p)
    assert np.isnan(d['beta']) and np.isnan(d['sharpe'])
