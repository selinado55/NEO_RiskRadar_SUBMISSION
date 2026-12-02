import numpy as np
import pandas as pd
from src.intraday_analytics_v2 import calculate, trading_phase

def sample(start='2026-11-26 09:15', n=30):
    return pd.DataFrame(dict(collected_at=pd.date_range(start,periods=n,freq='30s',tz='Asia/Ho_Chi_Minh').astype(str),trading_date='26/11/2026',symbol='ABC',close_price=100+np.arange(n)%3,trading_volume=np.arange(n)**2,phase='morning' if '09:' in start or '11:' in start else 'afternoon',trading_date_matches=1))

def test_boundaries():
    t=pd.Series(pd.to_datetime(['2026-11-26 '+x for x in ['09:00','09:15','11:30','13:00','14:30','14:45','15:00']]))
    assert trading_phase(t).tolist()==['ATO','LO_AM','LUNCH','LO_PM','ATC','PUT_THROUGH_WINDOW','POST_CLOSE']

def test_ato():
    d=sample('2026-11-26 09:14', 5); d['close_price']=[90,90,100,101,102]; r=calculate(d)
    assert r.interval_return_pct.iloc[:3].isna().all()
    assert r.intraday_return_pct.iloc[:2].isna().all()
    assert r.intraday_return_pct.iloc[2]==0
    assert np.isclose(r.interval_return_pct.iloc[3],1)

def test_atc():
    r=calculate(sample('2026-11-26 14:29',6)); assert r[r.trading_phase.eq('ATC')].price_z.isna().all(); assert r[r.trading_phase.eq('ATC')].incremental_volume.isna().all()

def test_lunch():
    r=calculate(pd.concat([sample('2026-11-26 11:29',2),sample('2026-11-26 13:00',3)])); assert pd.isna(r.interval_return_pct.iloc[2]); assert pd.isna(r.incremental_volume.iloc[2])

def test_z_past_only():
    r=calculate(sample()); x=r.interval_return_pct; b=x.iloc[1:21]; assert pd.isna(r.price_z.iloc[20]); assert np.isclose(r.price_z.iloc[21],(x.iloc[21]-b.mean())/b.std())

def test_gap():
    r=calculate(sample(n=50).drop(index=range(25,29))); assert pd.isna(r.price_z.iloc[25]); assert pd.isna(r.interval_return_pct.iloc[25]); assert pd.isna(r.price_z.iloc[45])

def test_volume_reset():
    d=sample(); d.loc[5,'trading_volume']=0; assert pd.isna(calculate(d).incremental_volume.iloc[5])

def test_constant():
    d=sample(); d['close_price']=100; assert calculate(d).price_z.isna().all()

def test_day_mismatch():
    d=sample(); d.loc[0,'trading_date_matches']=0; assert len(calculate(d))==29
