"""NEO RiskRadar: REST collector, compatible with collector.py V1.
Run from project root. No credentials are persisted by this module.
"""
import json
import time
import sqlite3
from datetime import datetime
from pathlib import Path
import requests
from test_neo_api import authenticate, BASE_URL, HEADERS, DATA_DIR, VN_TIMEZONE
from collector import init_database, save_snapshot, write_log
from src.db_loader import ensure_db

DB = DATA_DIR / 'riskradar.db'
INTERVAL = 30  # seconds between cycles; respect provider limits
CODES = ('VNINDEX', 'VN30')


def now():
    return datetime.now(VN_TIMEZONE)


def init_market(conn):
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS market_snapshots (
        collected_at TEXT NOT NULL, index_code TEXT NOT NULL,
        index_time TEXT, index_value REAL, prev_index_value REAL,
        percent_change REAL, total_volume INTEGER, total_value REAL,
        advances INTEGER, declines INTEGER, no_change INTEGER,
        market_status TEXT, raw_json TEXT NOT NULL,
        PRIMARY KEY(collected_at,index_code)
    );
    CREATE TABLE IF NOT EXISTS market_intraday (
        trading_date TEXT NOT NULL, index_code TEXT NOT NULL,
        index_time TEXT NOT NULL, index_value REAL,
        total_volume INTEGER, volume INTEGER, collected_at TEXT NOT NULL,
        date_basis TEXT NOT NULL, raw_json TEXT NOT NULL,
        PRIMARY KEY(trading_date,index_code,index_time)
    );
    CREATE TABLE IF NOT EXISTS market_status_snapshots (
        collected_at TEXT NOT NULL, market_code TEXT NOT NULL,
        market_status TEXT, raw_json TEXT NOT NULL,
        PRIMARY KEY(collected_at,market_code)
    );
    CREATE TABLE IF NOT EXISTS collector_v2_log (
        collected_at TEXT, component TEXT, status TEXT, message TEXT
    );
    CREATE TABLE IF NOT EXISTS stock_snapshot_quality (
        collected_at TEXT PRIMARY KEY, phase TEXT, unchanged INTEGER,
        trading_date_matches INTEGER
    );
    ''')


def log(conn, component, status, message):
    conn.execute('INSERT INTO collector_v2_log VALUES (?,?,?,?)',
                 (now().isoformat(), component, status, message))
    conn.commit()
    print(f'[{status}] {component}: {message}', flush=True)


def save_market(conn, data, code, stamp):
    r = next(x for x in data if x.get('indexCode') == code)
    if r.get('indexValue') is None:
        raise ValueError('Missing indexValue')
    conn.execute('INSERT OR IGNORE INTO market_snapshots VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', (
        stamp, code, r.get('indexTime'), r['indexValue'], r.get('prevIndexValue'),
        r.get('indexPercentChange'), r.get('totalVolume'), r.get('totalValue'),
        r.get('advances'), r.get('declines'), r.get('noChange'), r.get('marketStatus'),
        json.dumps(r,ensure_ascii=False)))
    conn.commit()


def save_intraday(conn, data, code, stamp, day, basis):
    if data.get('indexCode') != code or not isinstance(data.get('index'),list) or not data['index']:
        raise ValueError('Invalid intraday response')
    rows = [(day,code,r['indexTime'],r['indexValue'],r.get('totalVolume'),r.get('volume'),
             stamp,basis,json.dumps(r,ensure_ascii=False)) for r in data['index']]
    conn.executemany('INSERT OR REPLACE INTO market_intraday VALUES (?,?,?,?,?,?,?,?,?)', rows)
    conn.commit()
    return len(rows)


def save_status(conn,data,stamp):
    r=next(x for x in data if x.get('marketCode')=='HOSE')
    conn.execute('INSERT OR IGNORE INTO market_status_snapshots VALUES (?,?,?,?)',
                 (stamp,'HOSE',r.get('marketStatus'),json.dumps(r,ensure_ascii=False)))
    conn.commit()


def import_samples(conn):
    for code in CODES:
        for kind in ('market','intraday'):
            p=DATA_DIR/f'neo_{kind}_{code.lower()}.json'
            a=json.loads(p.read_text(encoding='utf-8'))
            if a['collected_at'][:10] != '2026-11-25':
                raise ValueError('Sample date differs from expected 2026-11-25')
            if kind=='market':
                save_market(conn,a['data'],code,a['collected_at'])
            else:
                n=save_intraday(conn,a['data'],code,a['collected_at'],'2026-11-25',
                                'inferred_from_same_day_sample_and_stock_date')
                print(f'[PASS] {code}: {n} intraday records')
    a=json.loads((DATA_DIR/'neo_market_status.json').read_text(encoding='utf-8'))
    save_status(conn,a['data'],a['collected_at'])
    print('[PASS] Sample import complete (repeat safe).')


class Client:
    def __init__(self,session,token):
        self.session=session
        self.token=token
    def get(self,path,params):
        for attempt in range(2):
            r=self.session.get(f'{BASE_URL}{path}',params=params,
                headers={**HEADERS,'Authorization':f'Bearer {self.token}'},
                timeout=15,allow_redirects=False)
            if r.status_code==401 and attempt==0:
                print('[WARN] JWT expired/rejected. Please authenticate again.')
                self.token=authenticate()
                if not self.token: raise PermissionError('Reauthentication failed')
                continue
            if r.status_code==429:
                raise RuntimeError('Rate limited; pause and check provider limits')
            if r.status_code!=200: raise RuntimeError(f'HTTP {r.status_code}')
            a=r.json()
            if a.get('code')!='NEOINP000000' or not a.get('data'):
                raise ValueError('API did not return successful nonempty data')
            return a['data']
        raise PermissionError('JWT rejected')


def phase(t):
    h=t.strftime('%H:%M')
    if '09:00'<=h<'11:30': return 'morning'
    if '13:00'<=h<'14:45': return 'afternoon'
    if '14:45'<=h<'15:10': return 'post_close_window'
    return 'outside'


def collect_stock(conn,client,tag,day):
    data=client.get('/stock/stockDetailByIndex',{'indexCode':'VN30','pageNo':1,'pageSize':100})
    stocks=data['content']
    if len(stocks)!=30 or len({r.get('symbol') for r in stocks})!=30 or any(not r.get('symbol') or not r.get('tradingDate') for r in stocks):
        raise ValueError('Expected 30 unique symbols with dates')
    matches=all(r['tradingDate']==day for r in stocks)
    prev=conn.execute('SELECT raw_json FROM stock_snapshots WHERE collected_at=(SELECT MAX(collected_at) FROM stock_snapshots) ORDER BY symbol').fetchall()
    old=[json.loads(r[0]) for r in prev]
    keys=['symbol','closePrice','totalTradingVolume','totalTradingValue']+[f'{side}{field}{i}' for side in ('bid','ask') for field in ('Price','Vol') for i in (1,2,3)]
    fingerprint=lambda rows: sorted([tuple(str(r.get(k)) for k in keys) for r in rows])
    unchanged=bool(old and fingerprint(old)==fingerprint(stocks))
    n=save_snapshot(conn,stocks)
    stamp=conn.execute('SELECT MAX(collected_at) FROM stock_snapshots').fetchone()[0]
    conn.execute('INSERT OR REPLACE INTO stock_snapshot_quality VALUES (?,?,?,?)',(stamp,tag,int(unchanged),int(matches)))
    conn.commit()
    status='SUCCESS' if matches and n==30 else 'WARNING'
    write_log(conn,status,n,'V2 '+tag)
    log(conn,'stock',status,f'{n} rows | same date={matches} | unchanged={unchanged} | {tag}')
    return matches


def attempt(conn,name,fn):
    try:
        return fn(), True
    except PermissionError:
        raise
    except (requests.RequestException,ValueError,TypeError,KeyError,RuntimeError,StopIteration) as e:
        log(conn,name,'ERROR',str(e) if isinstance(e,RuntimeError) else type(e).__name__)
        return None,False


def cycle(conn,client,tag,final=False):
    t=now(); day=t.strftime('%d/%m/%Y')
    matches,stock_ok=attempt(conn,'stock',lambda:collect_stock(conn,client,tag,day))
    ok=stock_ok and matches
    for code in CODES:
        def market():
            d=client.get('/market/marketIndexDetail',{'indexCode':code})
            save_market(conn,d,code,now().isoformat())
            log(conn,code,'SUCCESS','index snapshot saved')
        _,success=attempt(conn,code,market); ok=ok and success
        time.sleep(1)
    if final:
        def status():
            d=client.get('/market/marketStatus',{'marketCode':'HOSE'})
            save_status(conn,d,now().isoformat())
            return next(r.get('marketStatus') for r in d if r.get('marketCode')=='HOSE')
        market_status,success=attempt(conn,'status',status); ok=ok and success
        # Market responses have no explicit date; only assign after same-day stock check.
        if matches and market_status=='C':
            for code in CODES:
                def intraday():
                    d=client.get('/market/intradayMarketIndex',{'indexCode':code})
                    n=save_intraday(conn,d,code,now().isoformat(),t.date().isoformat(),
                        'inferred_from_same_day_stock_and_closed_market')
                    log(conn,code+' intraday','SUCCESS',f'{n} records saved')
                _,success=attempt(conn,code+' intraday',intraday); ok=ok and success
                time.sleep(1)
        else:
            log(conn,'intraday','WARNING','Not saved: date or closed status unconfirmed')
            ok=False
    return ok


def main():
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    print('1. Import JSON samples 25/11 (offline)\n2. Test one live REST cycle\n3. Collect today through final snapshot after 15:10')
    mode=input('Mode (1/2/3): ').strip()
    if mode not in ('1','2','3'): return
    ensure_db(DB)
    conn=sqlite3.connect(DB,timeout=20)
    try:
        init_database(conn); init_market(conn)
        if mode=='1': import_samples(conn); return
        token=authenticate()
        if not token: return
        with requests.Session() as session:
            client=Client(session,token)
            if mode=='2':
                cycle(conn,client,'test',final=True); return
            day=now().date()
            if day.weekday()>=5:
                print('Weekend; no scheduled collection.'); return
            while now().date()==day:
                t=now()
                if t.strftime('%H:%M')>='15:10':
                    for i in range(3):
                        if cycle(conn,client,'end_of_day',final=True): break
                        if i<2: time.sleep(60)
                    print('End of daily collection. Check logs for any failures.'); break
                tag=phase(t)
                if tag=='outside':
                    print('Outside collection window; waiting 30s.',flush=True)
                else:
                    cycle(conn,client,tag)
                time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print('\nStopped by user. Committed data retained.')
    finally:
        conn.close()

if __name__=='__main__': main()
