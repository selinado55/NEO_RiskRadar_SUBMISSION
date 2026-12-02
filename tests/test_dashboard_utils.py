import pandas as pd
from dashboard_utils import read_alerts,mode,TZ

def test_streak(tmp_path):
    rows=[]
    for t,l in [('09:20:00','WARNING'),('09:20:32','HIGH'),('09:21:04','INSUFFICIENT_DATA'),('09:21:36','WARNING'),('09:23:00','HIGH'),('13:00:00','HIGH'),('13:00:32','HIGH')]:
        rows.append(dict(symbol='A',collected_at='2026-11-27T'+t+'+07:00',trading_date='27/11/2026',trading_phase='LO_AM' if t<'12' else 'LO_PM',risk_level=l,coverage=3 if l=='INSUFFICIENT_DATA' else 4,flag_count=2))
    p=tmp_path/'a.csv';pd.DataFrame(rows).to_csv(p,index=False);d=read_alerts(p)
    assert d.streak.tolist()==[1,2,0,1,1,1,2]
    assert d.partial_severe.sum()==1

def test_mode():
    n=pd.Timestamp('2026-11-27 10:00:00',tz=TZ)
    assert mode(n,n,True)=='RECENT LO SNAPSHOT'
    assert mode(n,n,False)=='HISTORICAL'
    assert mode(n,n+pd.Timedelta(minutes=3),True)=='HISTORICAL / STALE'
    assert mode(n,n+pd.Timedelta(days=1),True)=='HISTORICAL / STALE'

def test_duplicates(tmp_path):
    import pytest
    p=tmp_path/'a.csv';pd.DataFrame([dict(symbol='A',collected_at='2026-11-27T09:20:00+07:00')]*2).to_csv(p,index=False)
    with pytest.raises(ValueError):read_alerts(p)
