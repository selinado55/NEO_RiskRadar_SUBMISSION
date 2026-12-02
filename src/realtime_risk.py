"""NEO RiskRadar: descriptive snapshot metrics, not price forecasts."""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
try:
    from .db_loader import ensure_db
except ImportError:
    from db_loader import ensure_db

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data' / 'riskradar.db'


def calculate_metrics(stocks, market_return_pct=np.nan):
    df = stocks.copy()
    cols = ['close_price', 'ref_price'] + [f'{s}_{k}{i}' for s in ('bid','ask') for k in ('price','vol') for i in (1,2,3)]
    for col in cols:
        df[col] = pd.to_numeric(df[col], errors='coerce').replace([np.inf,-np.inf], np.nan)
    bid, ask = df.bid_price1, df.ask_price1
    valid = (bid > 0) & (ask > bid) & (df.bid_vol1 > 0) & (df.ask_vol1 > 0)
    df['spread_pct'] = ((ask-bid)/((ask+bid)/2)*100).where(valid)
    for side in ('bid','ask'):
        v = df[[f'{side}_vol{i}' for i in (1,2,3)]]
        df[f'{side}_depth'] = v.sum(axis=1,min_count=3).where(v.ge(0).all(axis=1))
    depth = df.bid_depth + df.ask_depth
    df['depth_3'] = depth
    df['obi'] = ((df.bid_depth-df.ask_depth)/depth.where(depth>0)).where(valid)
    df['daily_return_pct'] = ((df.close_price/df.ref_price.where(df.ref_price>0)-1)*100).where(df.close_price>0)
    df['market_return_pct'] = market_return_pct
    df['relative_return_pp'] = df.daily_return_pct - market_return_pct
    df['book_valid'] = valid
    return df


def latest_metrics(db=DB):
    # Read-only: never create or modify the collector database.
    db = ensure_db(db)
    with sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro', uri=True, timeout=15) as conn:
        stocks = pd.read_sql_query('''SELECT s.*, q.phase, q.unchanged, q.trading_date_matches
            FROM stock_snapshots s LEFT JOIN stock_snapshot_quality q USING(collected_at)
            WHERE s.collected_at=(SELECT MAX(collected_at) FROM stock_snapshots)
            ORDER BY s.symbol''', conn)
        markets = pd.read_sql_query("SELECT * FROM market_snapshots WHERE index_code='VNINDEX'", conn)
    if stocks.empty:
        raise ValueError('No stock snapshots available')
    stamp = pd.to_datetime(stocks.collected_at.iloc[0], utc=True)
    day = pd.to_datetime(stocks.trading_date, format='%d/%m/%Y', errors='coerce')
    if day.isna().any() or day.nunique()!=1:
        raise ValueError('Mixed or invalid trading dates')
    market_return = np.nan
    market_stamp = None
    if not markets.empty:
        times = pd.to_datetime(markets.collected_at, utc=True, errors='coerce', format='mixed')
        local_days = times.dt.tz_convert('Asia/Ho_Chi_Minh').dt.date
        # For a live snapshot use only a preceding index observation within 2 minutes.
        # For post-close tests allow a same-day preceding observation up to 2 hours.
        post_close = stamp.tz_convert('Asia/Ho_Chi_Minh').hour >= 16
        limit = pd.Timedelta(hours=2) if post_close else pd.Timedelta(minutes=2)
        eligible = markets.loc[(local_days==day.iloc[0].date()) & (times<=stamp) & (stamp-times<=limit)].copy()
        if not eligible.empty:
            eligible['_time'] = pd.to_datetime(eligible.collected_at, utc=True, format='mixed')
            r = eligible.sort_values('_time').iloc[-1]
            market_return = pd.to_numeric(r.percent_change, errors='coerce')
            market_stamp = r.collected_at
    df = calculate_metrics(stocks, market_return)
    df['market_collected_at'] = market_stamp
    return df


def main():
    df = latest_metrics()
    out = ROOT / 'data' / 'processed' / 'latest_risk_metrics.csv'
    out.parent.mkdir(parents=True, exist_ok=True)
    df.drop(columns=['raw_json'], errors='ignore').to_csv(out,index=False,encoding='utf-8-sig')
    print('Snapshot:', df.collected_at.iloc[0], '| Stocks:', len(df))
    print(df[['symbol','spread_pct','obi','depth_3','daily_return_pct','relative_return_pp']].round(4).to_string(index=False))
    print('Valid books:', int(df.book_valid.sum()), '/', len(df))
    print('Matched market:', df.market_collected_at.iloc[0])
    print('Saved:', out)

if __name__ == '__main__':
    main()
