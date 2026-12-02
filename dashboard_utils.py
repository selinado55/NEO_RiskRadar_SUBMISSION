"""Read-only dashboard helpers; all timestamps are normalized to Vietnam time."""
from pathlib import Path
import sqlite3
from contextlib import closing
import pandas as pd
from src.db_loader import ensure_db

TZ='Asia/Ho_Chi_Minh'
LEVELS=['NORMAL','WATCH','WARNING','HIGH','INSUFFICIENT_DATA']
COLORS=dict(zip(LEVELS,['#209879','#c9a340','#e58a42','#e35b68','#718096']))

def times(values):
    return pd.to_datetime(values,utc=True,format='mixed').dt.tz_convert(TZ)

def read_alerts(path):
    d=pd.read_csv(path,low_memory=False)
    d['time']=times(d.collected_at)
    if d.duplicated(['symbol','time']).any(): raise ValueError('Duplicate alert snapshots')
    d=d.sort_values(['symbol','time']).reset_index(drop=True)
    g=d.groupby('symbol',sort=False)
    gap=g.time.diff().dt.total_seconds()
    connected=gap.between(15,75)&d.trading_date.eq(g.trading_date.shift())&d.trading_phase.eq(g.trading_phase.shift())
    severe=d.risk_level.isin(['WARNING','HIGH'])
    segment=(~connected|~severe).cumsum()
    d['streak']=severe.astype(int).groupby(segment).cumsum()
    d['confirmed']=d.streak.ge(2)
    d['partial_severe']=d.coverage.lt(4)&d.flag_count.ge(2)
    return d

def mode(stamp, now, latest):
    if not latest: return 'HISTORICAL'
    age=(now-stamp).total_seconds()
    minute=now.hour*60+now.minute
    continuous=now.weekday()<5 and (555<=minute<690 or 780<=minute<870)
    return 'RECENT LO SNAPSHOT' if continuous and 0<=age<=120 else 'HISTORICAL / STALE'

def query(db,sql,params=()):
    db=ensure_db(db)
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro',uri=True,timeout=15)) as c:
        return pd.read_sql_query(sql,c,params=params)
