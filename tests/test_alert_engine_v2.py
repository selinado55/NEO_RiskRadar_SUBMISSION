import numpy as np
import pandas as pd
from src.alert_engine_v2 import screen, match_market

def sample():
    return pd.DataFrame(dict(collected_at=['2026-11-27T13:01:00+07:00']*30,trading_date=['27/11/2026']*30,symbol=[str(i) for i in range(30)],spread_pct=np.arange(1,31)/100,obi=[0.]*30,daily_return_pct=[0.]*30,relative_return_pp=[0.]*30,price_z=[0.]*30,volume_z=[0.]*30,interval_return_pct=[0.]*30))

def test_four_dimensions():
    d=sample();d.loc[29,['obi','daily_return_pct','relative_return_pp','price_z','volume_z','interval_return_pct']]=[-.7,-3,-2,-4,3,-.2]
    r=screen(d).iloc[29];assert r.flag_count==4 and r.risk_level=='HIGH'

def test_no_double_count():
    d=sample();d.loc[0,['daily_return_pct','relative_return_pp','price_z','interval_return_pct']]=[-3,-2,-4,-.2]
    assert screen(d).iloc[0].flag_count==1

def test_missing():
    d=sample();d.loc[0,'volume_z']=np.nan
    r=screen(d).iloc[0];assert r.coverage==3 and r.risk_level=='INSUFFICIENT_DATA'

def test_unknown_price():
    d=sample();d.loc[0,'price_z']=np.nan
    assert pd.isna(screen(d).iloc[0].price_flag)
    d.loc[0,'daily_return_pct']=-3
    assert bool(screen(d).iloc[0].price_flag)

def test_price_direction():
    d=sample();d.loc[0,['price_z','interval_return_pct']]=[-3,.1]
    assert not screen(d).iloc[0].price_flag

def test_volume_alone():
    d=sample();d.loc[0,'volume_z']=150
    r=screen(d).iloc[0];assert r.flag_count==1 and r.risk_level=='WATCH'

def test_small_universe():
    assert screen(sample().iloc[:19]).liquidity_flag.isna().all()

def test_market_no_future():
    d=sample();m=pd.DataFrame({'collected_at':['2026-11-27T13:00:30+07:00','2026-11-27T13:01:01+07:00'],'percent_change':[1.,9.]})
    assert match_market(d,m).market_return_pct.eq(1).all()

def test_market_stale():
    d=sample();m=pd.DataFrame({'collected_at':['2026-11-27T12:59:59+07:00'],'percent_change':[1.]})
    assert match_market(d,m).relative_return_pp.isna().all()

def test_cross_section_separate():
    a=sample();b=sample();b.collected_at='2026-11-27T13:02:00+07:00';b.spread_pct*=10
    r=screen(pd.concat([a,b],ignore_index=True));assert r.liquidity_flag.sum()==6
