import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
import pytest
from src.realtime_risk import calculate_metrics

@pytest.fixture
def vpb():
    return pd.DataFrame([dict(close_price=20250,ref_price=20450,bid_price1='20250.0',bid_price2=20200,bid_price3=20150,ask_price1='20300.0',ask_price2=20350,ask_price3=20450,bid_vol1=180900,bid_vol2=331000,bid_vol3=395700,ask_vol1=7500,ask_vol2=15600,ask_vol3=121100)])

def test_vpb(vpb):
    r=calculate_metrics(vpb,-.57).iloc[0]
    assert r.spread_pct == pytest.approx(50/20275*100)
    assert r.obi == pytest.approx(763400/1051800)
    assert r.depth_3 == 1051800
    assert r.daily_return_pct == pytest.approx(-200/20450*100)
    assert r.relative_return_pp == pytest.approx(-200/20450*100+.57)

def test_missing(vpb):
    vpb.loc[0,'bid_vol3']=np.nan
    assert pd.isna(calculate_metrics(vpb).iloc[0].obi)

def test_crossed(vpb):
    vpb.loc[0,'ask_price1']="20000"
    r=calculate_metrics(vpb).iloc[0]
    assert pd.isna(r.spread_pct) and pd.isna(r.obi)

def test_zero_reference(vpb):
    vpb.loc[0,'ref_price']=0
    assert pd.isna(calculate_metrics(vpb).iloc[0].daily_return_pct)

def test_no_market(vpb):
    assert pd.isna(calculate_metrics(vpb).iloc[0].relative_return_pp)

def test_negative_volume(vpb):
    vpb.loc[0,'ask_vol3']=-1
    assert pd.isna(calculate_metrics(vpb).iloc[0].obi)
