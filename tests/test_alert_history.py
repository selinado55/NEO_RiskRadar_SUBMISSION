import pandas as pd
import pytest
from src.alert_history import analyze

def sample(levels, seconds=None, phases=None, dates=None):
    n=len(levels); seconds=seconds or [32*i for i in range(n)]; dates=dates or ['26/11/2026']*n
    return pd.DataFrame(dict(symbol=['AAA']*n,trading_date=dates,trading_phase=phases or ['LO_AM']*n,collected_at=[(pd.to_datetime(day,format='%d/%m/%Y').tz_localize('Asia/Ho_Chi_Minh')+pd.Timedelta(hours=9,minutes=15,seconds=t)).isoformat() for day,t in zip(dates,seconds)],risk_level=levels,coverage=[3 if x=='INSUFFICIENT_DATA' else 4 for x in levels],flag_count=[{'NORMAL':0,'WATCH':1,'WARNING':2,'HIGH':3,'INSUFFICIENT_DATA':2}[x] for x in levels]))

def test_episode():
    e,s,_=analyze(sample(['NORMAL','WARNING','HIGH','WATCH'])); assert len(e)==1 and e.iloc[0].observed_duration_seconds==32 and e.iloc[0].peak_level=='HIGH'; assert not e.iloc[0].right_censored

def test_single():
    e,_,_=analyze(sample(['HIGH'])); assert e.iloc[0].observed_duration_seconds==0 and e.iloc[0].right_censored and e.iloc[0].left_censored

def test_gap():
    e,_,_=analyze(sample(['HIGH','HIGH'],[0,76])); assert len(e)==2

def test_lunch():
    e,_,_=analyze(sample(['HIGH','HIGH'],phases=['LO_AM','LO_PM'])); assert len(e)==2

def test_day():
    e,_,_=analyze(sample(['HIGH','HIGH'],dates=['26/11/2026','27/11/2026'])); assert len(e)==2

def test_unknown():
    e,s,_=analyze(sample(['HIGH','INSUFFICIENT_DATA','WARNING'])); assert len(e)==2 and s.iloc[0].recoveries==0 and s.iloc[0].partial_severe_count==1

def test_rates():
    _,s,_=analyze(sample(['HIGH','NORMAL','INSUFFICIENT_DATA'])); assert s.iloc[0].severe_rate_valid==.5 and s.iloc[0].severe_rate_all==pytest.approx(1/3)

def test_transitions():
    _,s,_=analyze(sample(['NORMAL','WATCH','HIGH','WARNING','NORMAL'])); assert s.iloc[0].escalations==2 and s.iloc[0].recoveries==2

def test_duplicate():
    with pytest.raises(ValueError): analyze(sample(['NORMAL','HIGH'],[0,0]))

def test_no_episode():
    e,s,_=analyze(sample(['NORMAL','WATCH'])); assert e.empty and s.iloc[0].episodes==0
