
import json
import time
import sqlite3
import requests
from datetime import datetime

from test_neo_api import (
    authenticate,
    BASE_URL,
    HEADERS,
    DATA_DIR,
    VN_TIMEZONE
)
from src.db_loader import ensure_db

# ==================================================
# NEO RISKRADAR - REST DATA COLLECTOR V1
# ==================================================

INTERVAL = 30

DB_PATH = DATA_DIR / "riskradar.db"

ENDPOINT = f"{BASE_URL}/stock/stockDetailByIndex"

PARAMS = {
    "indexCode": "VN30",
    "pageNo": 1,
    "pageSize": 100
}


# ==================================================
# 1. KHOI TAO DATABASE
# ==================================================

def init_database(conn):

    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock_snapshots (
            collected_at TEXT NOT NULL,
            trading_date TEXT NOT NULL,
            symbol TEXT NOT NULL,
            close_price REAL,
            ref_price REAL,
            trading_volume INTEGER,
            trading_value REAL,
            bid_price1 REAL,
            bid_price2 REAL,
            bid_price3 REAL,
            bid_vol1 INTEGER,
            bid_vol2 INTEGER,
            bid_vol3 INTEGER,
            ask_price1 REAL,
            ask_price2 REAL,
            ask_price3 REAL,
            ask_vol1 INTEGER,
            ask_vol2 INTEGER,
            ask_vol3 INTEGER,
            raw_json TEXT NOT NULL,
            PRIMARY KEY (collected_at, symbol)
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_symbol_date
        ON stock_snapshots(symbol, trading_date)
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS collection_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            collected_at TEXT,
            status TEXT,
            stock_count INTEGER,
            message TEXT
        )
    """)

    conn.commit()


# ==================================================
# 2. CHUAN HOA KIEU DU LIEU
# ==================================================

def to_number(value):

    if value is None or value == "":
        return None

    try:
        return float(value)

    except (ValueError, TypeError):
        return None


# ==================================================
# 3. NHAT KY THU THAP
# ==================================================

def write_log(conn, status, count, message):

    conn.execute("""
        INSERT INTO collection_log (
            collected_at,
            status,
            stock_count,
            message
        )
        VALUES (?, ?, ?, ?)
    """, (
        datetime.now(VN_TIMEZONE).isoformat(),
        status,
        count,
        message
    ))

    conn.commit()


# ==================================================
# 4. GOI NEO API
# ==================================================

def fetch_vn30(session, token):

    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    response = session.get(
        ENDPOINT,
        headers=headers,
        params=PARAMS,
        timeout=30,
        allow_redirects=False
    )

    if response.status_code == 401:
        raise PermissionError(
            "JWT het han hoac khong hop le."
        )

    response.raise_for_status()

    result = response.json()

    data = result.get("data")

    if not isinstance(data, dict):
        raise ValueError("Khong co data hop le.")

    stocks = data.get("content")

    if not isinstance(stocks, list) or not stocks:
        raise ValueError("Danh sach co phieu rong.")

    return stocks


# ==================================================
# 5. LUU SNAPSHOT VAO SQLITE
# ==================================================

def save_snapshot(conn, stocks):

    collected_at = datetime.now(
        VN_TIMEZONE
    ).isoformat()

    rows = []

    for stock in stocks:

        symbol = stock.get("symbol")
        trading_date = stock.get("tradingDate")

        if not symbol or not trading_date:
            continue

        rows.append((
            collected_at,
            trading_date,
            symbol,

            to_number(stock.get("closePrice")),
            to_number(stock.get("refPrice")),

            to_number(stock.get("totalTradingVolume")),
            to_number(stock.get("totalTradingValue")),

            to_number(stock.get("bidPrice1")),
            to_number(stock.get("bidPrice2")),
            to_number(stock.get("bidPrice3")),

            to_number(stock.get("bidVol1")),
            to_number(stock.get("bidVol2")),
            to_number(stock.get("bidVol3")),

            to_number(stock.get("askPrice1")),
            to_number(stock.get("askPrice2")),
            to_number(stock.get("askPrice3")),

            to_number(stock.get("askVol1")),
            to_number(stock.get("askVol2")),
            to_number(stock.get("askVol3")),

            json.dumps(stock, ensure_ascii=False)
        ))

    conn.executemany("""
        INSERT OR IGNORE INTO stock_snapshots
        VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
    """, rows)

    conn.commit()

    return len(rows)


# ==================================================
# 6. KIEM TRA KHUNG GIO THU THAP
# ==================================================

def is_collection_time():

    now = datetime.now(VN_TIMEZONE)

    if now.weekday() >= 5:
        return False

    current_time = now.strftime("%H:%M")

    morning = "09:00" <= current_time < "11:30"

    afternoon = "13:00" <= current_time < "15:00"

    return morning or afternoon


# ==================================================
# 7. CHUONG TRINH CHINH
# ==================================================

def main():

    print("=" * 60)
    print("NEO RISKRADAR - REST DATA COLLECTOR V1")
    print("=" * 60)

    print("1. Thu thap thu nghiem mot lan")
    print("2. Thu thap tu dong trong phien")

    mode = input("Chon che do (1/2): ").strip()

    if mode not in ["1", "2"]:
        print("Che do khong hop le.")
        return

    token = authenticate()

    if not token:
        print("[FAIL] Khong xac thuc duoc JWT.")
        return

    ensure_db(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    session = requests.Session()

    total_rows = 0
    total_snapshots = 0

    try:

        init_database(conn)

        print("\n[PASS] Database san sang.")
        print("Database:", DB_PATH)

        print("\nNhan Ctrl+C de dung chuong trinh.")

        while True:

            if mode == "2" and not is_collection_time():

                print("Ngoai khung gio thu thap.")
                print("Dang cho 60 giay...")

                time.sleep(60)
                continue

            try:

                stocks = fetch_vn30(session, token)

                count = save_snapshot(conn, stocks)

                unique_symbols = {
                    stock.get("symbol")
                    for stock in stocks
                    if stock.get("symbol")
                }

                total_rows += count
                total_snapshots += 1

                now = datetime.now(
                    VN_TIMEZONE
                ).strftime("%d/%m/%Y %H:%M:%S")

                status = (
                    "SUCCESS"
                    if count == 30 and len(unique_symbols) == 30
                    else "WARNING"
                )

                write_log(
                    conn,
                    status,
                    count,
                    "VN30 REST snapshot"
                )

                print(
                    f"[{now}] [{status}] "
                    f"So ma: {len(unique_symbols)} | "
                    f"So dong: {count} | "
                    f"Tong dong: {total_rows}"
                )

            except PermissionError:

                print("\n[WARN] Can xac thuc lai JWT.")

                token = authenticate()

                if not token:
                    print("[FAIL] Khong the xac thuc lai.")
                    break

                continue

            except requests.exceptions.RequestException as e:

                write_log(
                    conn,
                    "ERROR",
                    0,
                    type(e).__name__
                )

                print("[ERROR] Loi goi API.")

            except (ValueError, TypeError, KeyError) as e:

                write_log(
                    conn,
                    "ERROR",
                    0,
                    type(e).__name__
                )

                print("[ERROR] Cau truc du lieu khong hop le.")

            if mode == "1":
                break

            time.sleep(INTERVAL)

    except KeyboardInterrupt:

        print("\nDa dung thu thap.")

    finally:

        session.close()
        conn.close()

        print("\n" + "=" * 60)
        print("TONG KET THU THAP")
        print("=" * 60)

        print("So snapshot:", total_snapshots)
        print("Tong so dong:", total_rows)
        print("Database:", DB_PATH)


if __name__ == "__main__":
    main()
