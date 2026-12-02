import numpy as np
import pandas as pd
from src.intraday_analytics import calculate

def sample(n=30):
    return pd.DataFrame(dict(collected_at=pd.date_range('2026-11-26 09:00',periods=n,freq='30s',tz='Asia/Ho_Chi_Minh').astype(str),trading_date='26/11/2026',symbol='ABC',close_price=100+np.arange(n)%3,trading_volume=np.arange(n)**2,phase='morning',trading_date_matches=1))

def test_drawdown():
    d=sample(3); d['close_price']=[100,110,99]; r=calculate(d)
    assert np.isclose(r.max_drawdown_pct.iloc[-1],-10)
    assert np.isclose(r.intraday_return_pct.iloc[-1],-1)

def test_volume():
    r=calculate(sample()); assert r.volume_rate_per_min.iloc[2]==6
    assert pd.isna(r.incremental_volume.iloc[0])

def test_gap():
    d=sample().drop(index=range(5,9)); r=calculate(d)
    assert pd.isna(r.incremental_volume.iloc[5]); assert pd.isna(r.price_z.iloc[5])

def test_reset():
    d=sample(); d.loc[5,'trading_volume']=0; assert pd.isna(calculate(d).incremental_volume.iloc[5])

def test_z_past_only():
    r=calculate(sample()); x=r.interval_return_pct; baseline=x.iloc[1:21]
    assert pd.isna(r.price_z.iloc[20]); assert np.isclose(r.price_z.iloc[21],(x.iloc[21]-baseline.mean())/baseline.std())

def test_constant():
    d=sample(); d['close_price']=100; assert calculate(d).price_z.isna().all()

def test_outside():
    d=sample(); d.loc[0,'phase']='test'; d.loc[1,'trading_date_matches']=0; assert len(calculate(d))==28
