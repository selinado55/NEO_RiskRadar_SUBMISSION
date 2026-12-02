import pandas as pd
import numpy as np
from src.alert_engine import screen
from src.market_analysis import summarize_market

def sample():
    return pd.DataFrame({'symbol':[str(i) for i in range(30)],'spread_pct':np.arange(1,31)/100,'obi':[-.8]+[0]*29,'daily_return_pct':-np.arange(30)/10,'relative_return_pp':-np.arange(30)/10,'collected_at':'2026-11-25T23:31:11+07:00','market_collected_at':'2026-11-25T23:14:18+07:00','trading_date':'25/11/2026','phase':'test'})

def test_flags():
    d=screen(sample()).set_index('symbol'); assert d.loc['29','flag_count']==2; assert d.loc['0','flag_count']==1; assert d.loc['15','risk_level']=='NORMAL'

def test_missing():
    s=sample(); s.loc[0,'obi']=np.nan; assert screen(s).set_index('symbol').loc['0','risk_level']=='INSUFFICIENT_DATA'

def test_future_market():
    s=sample(); s['market_collected_at']='2026-11-25T23:35:00+07:00'; assert screen(s).relative_return_pp.isna().all()

def test_stale_intraday():
    s=sample(); s['collected_at']='2026-11-25T10:03:00+07:00'; s['market_collected_at']='2026-11-25T10:01:00+07:00'; assert screen(s).relative_return_pp.isna().all()

def test_small_universe():
    assert screen(sample().head(5)).liquidity_flag.isna().all()

def test_breadth():
    d=summarize_market(pd.DataFrame({'advances':[6,0],'declines':[22,0],'no_change':[2,0]})); assert d.advance_pct.iloc[0]==20; assert np.isclose(d.net_breadth_pct.iloc[0],-53.3333333333); assert pd.isna(d.advance_pct.iloc[1])
