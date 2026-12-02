"""Read-only SSI FastConnect V3 historical downloader. Run from project root."""
import csv
import json
import time
from datetime import datetime, timedelta
from getpass import getpass
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent
if ROOT.name == 'src':
    ROOT = ROOT.parent
OUT = ROOT / 'data' / 'historical' / 'ssi'
BASE = 'https://api.ssi.com.vn'
SYMBOLS = 'ACB BID BSR CTG FPT GAS GVR HDB HPG LPB MBB MCH MSN MWG SAB SHB SSB SSI STB TCB TCX VCB VHM VIB VIC VJC VNM VPB VPL VRE VNINDEX'.split()
START, END = '2024-01-01', '2026-11-25'
PAGE_SIZE = 100


def fetch(session, symbol, start, end, raw_dir):
    index = symbol == 'VNINDEX'
    endpoint = 'securitiesSummary' if index else 'ohlc'
    params = {'index' if index else 'symbol': symbol,
              'from': start.replace('-', '/'), 'to': end.replace('-', '/'),
              'pageSize': PAGE_SIZE}
    if not index:
        params['from'] += ' 00:00:00'
        params['to'] += ' 23:59:59'
        params['timeFrame'] = '1d'
    rows = {}
    seen = set()
    for page in range(1, 501):
        params['pageIndex'] = page
        for attempt in range(4):
            time.sleep(0.5)
            r = session.get(f'{BASE}/api/v3/data/{endpoint}', params=params, timeout=45)
            if r.status_code not in (429, 500, 502, 503, 504):
                break
            time.sleep(5 * (attempt + 1))
        if r.status_code != 200:
            raise RuntimeError(f'HTTP {r.status_code} ({symbol}, {start}, page {page})')
        body = r.json()
        if not isinstance(body, dict) or str(body.get("code")) != "200":
            raise ValueError("SSI response did not report success")
        data = body.get('data')
        if not isinstance(data, list):
            raise ValueError('Unexpected data structure')
        (raw_dir / f'{symbol}_{start}_{end}_{page}.json').write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding='utf-8')
        if not data:
            break
        dates = tuple(str(x['tradingDate']) for x in data)
        if dates in seen:
            raise ValueError('Repeated page; pagination did not advance')
        seen.add(dates)
        for item in data:
            if item.get('symbol') != symbol:
                raise ValueError('Unexpected symbol')
            date = datetime.strptime(item['tradingDate'], '%Y/%m/%d').date().isoformat()
            if not start <= date <= end:
                raise ValueError('Date outside requested range')
            row = {'symbol': symbol, 'date': date, 'source': 'SSI', 'price_adjustment': 'unverified'}
            for name in ('open', 'high', 'low', 'close'):
                row[name] = float(item[name])
            row['volume'] = item.get('totalMatch' if index else 'volume')
            row['value'] = item.get('totalMatchValue' if index else 'value')
            if not (0 < row['low'] <= min(row['open'], row['close']) <= max(row['open'], row['close']) <= row['high']):
                raise ValueError(f'Invalid OHLC {symbol} {date}')
            if date in rows and rows[date] != row:
                raise ValueError(f'Conflicting duplicate {symbol} {date}')
            rows[date] = row
        count = body.get('pagesCount', body.get('pageCount'))
        if count is not None and int(count) > 0 and page >= int(count):
            break
        if count is None and len(data) < int(body.get("pageSize", PAGE_SIZE)):
            break
        # Full pages without metadata require another request.
    else:
        raise RuntimeError('Page safety limit reached')
    return [rows[d] for d in sorted(rows)]


def monthly_windows(start, end):
    cursor = datetime.fromisoformat(start).date()
    last = datetime.fromisoformat(end).date()
    while cursor <= last:
        nxt = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        stop = min(last, nxt - timedelta(days=1))
        yield cursor.isoformat(), stop.isoformat()
        cursor = stop + timedelta(days=1)

def main():
    mode = input('1 = pilot FPT + VNINDEX; 2 = all 31 series: ').strip()
    if mode not in ('1', '2'):
        return
    key, secret = getpass('SSI API Key: '), getpass('SSI API Secret: ')
    folder = OUT / ('pilot_v2' if mode == '1' else 'full_v2')
    raw = folder / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    symbols = ['FPT', 'VNINDEX'] if mode == '1' else SYMBOLS
    fields = ['symbol','date','open','high','low','close','volume','value','source','price_adjustment']
    manifest = []
    with requests.Session() as session:
        r = session.post(BASE + '/api/v3/auth/token', json={'apiKey':key.strip(),'apiSecret':secret.strip()}, timeout=30)
        r.raise_for_status()
        token = r.json()['accessToken']
        session.headers.update({'Authorization':f'Bearer {token}','Content-Type':'application/json'})
        for symbol in symbols:
            try:
                rows = []
                if mode == '1':
                    windows = [('2026-10-01', END)]
                else:
                    windows = monthly_windows(START, END)
                for start,end in windows:
                    rows.extend(fetch(session,symbol,start,end,raw))
                if not rows:
                    raise ValueError('No records in requested period')
                rows.sort(key=lambda x:x['date'])
                temp = folder / f'{symbol}.tmp'
                with temp.open('w', newline='', encoding='utf-8-sig') as f:
                    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
                temp.replace(folder / f'{symbol}.csv')
                entry = {'symbol':symbol,'status':'OK','rows':len(rows),'first':rows[0]['date'],'last':rows[-1]['date']}
                if mode == '1':
                    print('Sample dates:', [x['date'] for x in rows if x['date'] >= '2026-11-20'])
            except (requests.RequestException, ValueError, KeyError, TypeError, RuntimeError) as e:
                entry = {'symbol':symbol,'status':'FAIL','error':str(e)}
            manifest.append(entry)
            print(entry, flush=True)
            (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Saved:', folder)
    print('Successful:', sum(x['status']=='OK' for x in manifest), '/', len(symbols))

if __name__ == '__main__':
    main()
