
import requests
import json
from getpass import getpass
from pathlib import Path
from datetime import datetime, timezone, timedelta

# ==================================================
# NEO RISKRADAR
# VERSION 2 - KIEM TRA KET NOI NEO API
# ==================================================

AUTH_URL = "https://external.vpbanks.com.vn/auth/token"
BASE_URL = "https://neoapi.vpbanks.com.vn/neo-api"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "x-device": "NEO-RiskRadar",
    "x-devicetype": "chrome"
}

VN_TIMEZONE = timezone(timedelta(hours=7))

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"

DATA_DIR.mkdir(parents=True, exist_ok=True)


# ==================================================
# 1. HIEN THI THONG TIN LOI
# ==================================================

def show_error(response):

    print("HTTP Status:", response.status_code)

    try:
        error_data = response.json()

        if isinstance(error_data, dict):
            for key in ["code", "error", "status"]:
                if key in error_data:
                    print(f"{key}: {error_data[key]}")

            print("Cac truong phan hoi:", list(error_data.keys()))
        else:
            print("Phan hoi JSON khong dung cau truc du kien.")

    except ValueError:
        print("May chu khong tra ve JSON.")

    if response.status_code == 400:
        print("Kiem tra tham so va dinh dang yeu cau.")

    elif response.status_code == 401:
        print("Xac thuc khong thanh cong.")
        print("Can kiem tra:")
        print("- Ten dang nhap")
        print("- Mat khau")
        print("- Quyen truy cap NEO API")
        print("- IP da dang ky")

    elif response.status_code == 403:
        print("Truy cap bi tu choi.")
        print("Kiem tra quyen API va IP Whitelist.")

    elif response.status_code == 404:
        print("Khong tim thay endpoint.")

    elif response.status_code == 429:
        print("Vuot gioi han tan suat goi API.")

    elif response.status_code >= 500:
        print("May chu API dang gap loi.")


# ==================================================
# 2. DANG NHAP VA LAY JWT TOKEN
# ==================================================

def authenticate():

    print("\n" + "=" * 55)
    print("BUOC 1: KIEM TRA XAC THUC NEO API")
    print("=" * 55)

    username = input(
        "Nhap so tai khoan luu ky VPBankS: "
    ).strip().upper()

    password = getpass(
        "Nhap mat khau dang nhap VPBankS: "
    )

    if not username or not password:
        print("Ten dang nhap hoac mat khau dang trong.")
        return None

    payload = {
        "username": username,
        "password": password
    }

    print("\nDang gui yeu cau xac thuc...")

    response = requests.post(
        AUTH_URL,
        headers=HEADERS,
        json=payload,
        timeout=30,
        allow_redirects=False
    )

    if response.status_code != 200:
        print("\nTHAT BAI: Khong the xac thuc.")
        show_error(response)
        return None

    print("HTTP Status:", response.status_code)

    auth_data = response.json()

    if not isinstance(auth_data, dict):
        print("Phan hoi xac thuc khong hop le.")
        return None

    token = auth_data.get("access_token")

    # Kiem tra truong hop token nam trong data
    if not token:
        nested_data = auth_data.get("data")

        if isinstance(nested_data, dict):
            token = nested_data.get("access_token")

    if not isinstance(token, str) or not token:
        print("Khong tim thay access_token.")
        print("Cac truong phan hoi:", list(auth_data.keys()))
        return None

    print("\nTHANH CONG: Da nhan JWT Token!")

    print(
        "Thoi han token (giay):",
        auth_data.get("expires_in", "Khong xac dinh")
    )

    # Khong in token ra man hinh
    # Khong luu mat khau va token vao file

    return token


# ==================================================
# 3. KIEM TRA DU LIEU CO PHIEU
# ==================================================

def test_stock_data(token):

    print("\n" + "=" * 55)
    print("BUOC 2: KIEM TRA DU LIEU CO PHIEU")
    print("=" * 55)

    headers = {
        **HEADERS,
        "Authorization": f"Bearer {token}"
    }

    endpoint = f"{BASE_URL}/stock/stockDetail"

    params = {
        "marketCode": "HOSE",
        "symbols": "VPB",
        "stockType": "ST",
        "pageNo": 1,
        "pageSize": 10
    }

    print("Dang truy van du lieu co phieu VPB...")

    response = requests.get(
        endpoint,
        headers=headers,
        params=params,
        timeout=30,
        allow_redirects=False
    )

    if response.status_code != 200:
        print("\nTHAT BAI: Khong lay duoc du lieu.")
        show_error(response)
        return False

    print("HTTP Status:", response.status_code)

    result = response.json()

    if not isinstance(result, dict):
        print("Cau truc phan hoi khong hop le.")
        return False

    print("API Status:", result.get("status"))
    print("API Code:", result.get("code"))
    print("API Message:", result.get("message"))

    stock_data = result.get("data")

    if not stock_data:
        print("API phan hoi nhung khong co du lieu.")
        return False

    print("\n===== DU LIEU THI TRUONG =====")

    print(json.dumps(
        stock_data,
        indent=2,
        ensure_ascii=False
    ))

    # Luu du lieu mau
    output_file = DATA_DIR / "neo_stock_sample.json"

    sample = {
        "source": "NEO API - VPBankS",
        "endpoint": endpoint,
        "collected_at": datetime.now(
            VN_TIMEZONE
        ).isoformat(),
        "data": stock_data
    }

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(
            sample,
            f,
            indent=2,
            ensure_ascii=False
        )

    print("\nTHANH CONG: Da nhan du lieu thi truong.")
    print("File da luu:", output_file)

    return True


# ==================================================
# 4. CHUONG TRINH CHINH
# ==================================================

def main():

    print("=" * 55)
    print("NEO RISKRADAR - API CONNECTION TEST V2")
    print("=" * 55)

    print("Thoi gian:", datetime.now(
        VN_TIMEZONE
    ).strftime("%d/%m/%Y %H:%M:%S"))

    try:

        token = authenticate()

        if not token:
            print("\nKET LUAN:")
            print("Chua xac thuc duoc NEO API.")
            print("Dung chuong trinh.")
            return

        stock_success = test_stock_data(token)

        print("\n" + "=" * 55)
        print("KET QUA KIEM TRA CUOI CUNG")
        print("=" * 55)

        print("[PASS] Xac thuc JWT Token")

        if stock_success:
            print("[PASS] Truy xuat du lieu co phieu")
            print("\nNEO API REST DA PHAN HOI DU LIEU!")
            print("Can doi chieu du lieu mau truoc khi su dung.")

        else:
            print("[FAIL] Truy xuat du lieu co phieu")
            print("Can kiem tra quyen truy cap Market API.")

    except requests.exceptions.Timeout:
        print("\nLOI: Ket noi qua thoi gian cho.")

    except requests.exceptions.SSLError:
        print("\nLOI: Chung chi bao mat SSL.")

    except requests.exceptions.ConnectionError:
        print("\nLOI: Khong ket noi duoc may chu.")

    except requests.exceptions.RequestException:
        print("\nLOI: Yeu cau API khong thanh cong.")

    except ValueError:
        print("\nLOI: Phan hoi khong dung dinh dang JSON.")

    except KeyboardInterrupt:
        print("\nDa dung chuong trinh.")


if __name__ == "__main__":
    main()
