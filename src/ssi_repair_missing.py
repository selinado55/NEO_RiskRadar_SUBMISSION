"""Download only TCX and VPL, using the tested V2 downloader."""
import csv
import json
from getpass import getpass
import requests
from ssi_historical_v2 import OUT, BASE, END, SYMBOLS, fetch, monthly_windows

STARTS = {'TCX': '2025-10-21', 'VPL': '2025-05-13'}
FIELDS = ['symbol','date','open','high','low','close','volume','value','source','price_adjustment']

def main():
    folder = OUT / 'full_v2'
    manifest_path = folder / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest, list) or {x['symbol'] for x in manifest} != set(SYMBOLS):
        raise ValueError('Expected full_v2 manifest for all 31 symbols')
    entries = {x['symbol']:x for x in manifest}
    backup = folder / 'manifest_before_repair.json'
    if not backup.exists():
        backup.write_bytes(manifest_path.read_bytes())
    raw = folder / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    with requests.Session() as session:
        key = getpass('SSI API Key: ').strip()
        secret = getpass('SSI API Secret: ').strip()
        response = session.post(BASE + '/api/v3/auth/token', json={'apiKey':key,'apiSecret':secret},timeout=30)
        response.raise_for_status()
        session.headers.update({'Authorization': 'Bearer '+response.json()['accessToken'], 'Content-Type':'application/json'})
        def diagnostic(r, *args, **kwargs):
            try:
                b = r.json()
                if isinstance(b, dict) and str(b.get('code')) != '200':
                    print('SSI HTTP:', r.status_code, '| API code:', b.get('code'), '| msg:', str(b.get('msg',''))[:300])
            except ValueError:
                print('SSI non-JSON response:', r.status_code)
            return r
        session.hooks['response'].append(diagnostic)
        for symbol, first in STARTS.items():
            if entries[symbol].get('status') == 'OK' and (folder / f'{symbol}.csv').exists():
                print(symbol, 'already OK; skipped')
                continue
            try:
                rows = []
                for start, end in monthly_windows(first, END):
                    print(symbol, start, end, flush=True)
                    rows.extend(fetch(session, symbol, start, end, raw))
                if not rows:
                    raise ValueError('No records after listing')
                rows.sort(key=lambda x:x['date'])
                if len({r['date'] for r in rows}) != len(rows):
                    raise ValueError('Duplicate dates')
                temp = folder / f'{symbol}.repair.tmp'
                with temp.open('w', newline='', encoding='utf-8-sig') as f:
                    w = csv.DictWriter(f, fieldnames=FIELDS)
                    w.writeheader(); w.writerows(rows)
                temp.replace(folder / f'{symbol}.csv')
                entries[symbol] = {'symbol':symbol,'status':'OK','rows':len(rows),'first':rows[0]['date'],'last':rows[-1]['date'],'requested_start':first}
            except (requests.RequestException, ValueError, KeyError, TypeError, RuntimeError) as e:
                entries[symbol] = {'symbol':symbol,'status':'FAIL','error':str(e),'requested_start':first}
            print(entries[symbol], flush=True)
            temp = folder / 'manifest.repair.tmp'
            temp.write_text(json.dumps([entries[s] for s in SYMBOLS], indent=2),encoding='utf-8')
            temp.replace(manifest_path)
    print('Successful:', sum(e['status']=='OK' for e in entries.values()), '/', len(SYMBOLS))

if __name__ == '__main__':
    main()
