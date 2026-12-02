# NEO RiskRadar — Hệ thống Giám sát & Sàng lọc Rủi ro Đa chiều Rổ VN30

**NEO RiskRadar** là nền tảng phân tích định lượng và giám sát rủi ro nội phiên cho 30 cổ phiếu trong rổ **VN30** trên sở giao dịch HOSE. Hệ thống kết hợp dữ liệu sổ lệnh & khớp lệnh tần suất 30 giây từ **VPBankS NEO OpenAPI** với hồ sơ rủi ro lịch sử dài hạn từ **SSI FastConnect**, giúp nhà phân tích và nhà đầu tư cá nhân nhanh chóng nhận diện các cổ phiếu xuất hiện tín hiệu bất thường để ưu tiên theo dõi.

> **Tuyên bố miễn trừ trách nhiệm:** Dự án phục vụ mục đích nghiên cứu định lượng, trực quan hóa vi cấu trúc thị trường và sàng lọc cảnh báo mô tả (*descriptive risk screening*). Hệ thống **không** tự động đặt lệnh giao dịch, **không** dự báo chắc chắn chiều hướng giá tương lai và **không** cấu thành khuyến nghị đầu tư tài chính.

---

## Điểm nổi bật

- **Chạy thử ngay không cần tài khoản API:** Tích hợp sẵn bộ dữ liệu thực tế hoàn chỉnh (nén gọn trong `data/riskradar.db.gz` ~17.3 MB, tự động giải nén thành cơ sở dữ liệu SQLite ~130.8 MB ở lần khởi chạy đầu tiên) cùng các bảng phân tích đã xử lý sẵn. Không yêu cầu cài đặt Git LFS.
- **Sàng lọc rủi ro 4 chiều trong phiên khớp lệnh liên tục (LO):**
  1. **Thanh khoản (`liquidity_flag`):** Chênh lệch giá mua–bán tương đối (`spread_pct`) vượt phân vị chéo `P90` toàn rổ.
  2. **Áp lực bán sổ lệnh (`sell_pressure_flag`):** Mất cân bằng khối lượng đặt lệnh 3 bước giá (`OBI <= -0.6`).
  3. **Biến động giá bất lợi (`price_flag`):** Suy giảm lợi suất trong ngày/tương đối so với VNINDEX (`<= P10`) hoặc cú sốc giá ngắn hạn (`price_z <= -2` kèm lợi suất khoảng âm).
  4. **Đột biến khối lượng (`volume_flag`):** Tốc độ khớp lệnh mỗi phút vượt ngưỡng thống kê (`volume_z >= 2`).
- **Xử lý dữ liệu khuyết minh bạch (Kleene Logic):** Phân tách rõ ràng trạng thái thiếu dữ liệu (`INSUFFICIENT_DATA`) với trạng thái an toàn (`NORMAL`), không đánh đồng dữ liệu khuyết với rủi ro thấp.
- **Theo dõi chuỗi cảnh báo & Kiểm chứng định lượng:** Tự động gom nhóm các đợt cảnh báo liên tiếp (*alert episodes*), đánh giá độ bền tín hiệu (*persistence*), kiểm tra độ nhạy ngưỡng (*sensitivity analysis*) và thống kê lợi suất quan sát sau cảnh báo (*forward return validation* 1–10 phút).
- **Hồ sơ rủi ro lịch sử bổ trợ (SSI):** Tính toán Beta, Sharpe Ratio, Annualized Volatility, Max Drawdown và VaR/CVaR thực nghiệm 95% trên hai khung thời gian (`252 phiên` và `toàn bộ lịch sử`).

---

## 1. Hướng dẫn cài đặt nhanh (Dành cho người mới bắt đầu)

### Yêu cầu hệ thống
- **Python:** Phiên bản `3.11` trở lên (phát triển và kiểm thử trên `Python 3.14.7`).
- **Hệ điều hành:** Windows, macOS hoặc Linux (hướng dẫn bên dưới minh họa trên cả Windows PowerShell và macOS/Linux).
- **Không cần tài khoản API** nếu bạn chỉ muốn chạy thử Dashboard, kiểm chứng lại pipeline phân tích và khám phá bộ dữ liệu đi kèm.

### Bước 1: Tải mã nguồn về máy
Bạn có thể clone bằng Git thông thường hoặc tải trực tiếp qua nút **Code -> Download ZIP** trên GitHub rồi giải nén:

```bash
git clone https://github.com/selinado55/NEO_RiskRadar_SUBMISSION.git
cd NEO_RiskRadar_SUBMISSION
```

### Bước 2: Tạo môi trường ảo và cài đặt thư viện

**Trên Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
*(Nếu PowerShell báo chặn quyền thực thi script khi chạy `Activate.ps1`, bạn có thể gọi trực tiếp `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` mà không cần kích hoạt môi trường ảo).*

**Trên macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Bước 3: Kiểm tra cài đặt (Tùy chọn)
Chạy bộ kiểm thử tự động để xác nhận môi trường hoạt động chính xác:

```bash
python -m pytest tests -q
```
*(Lưu ý: Chỉ định thư mục `tests` khi chạy `pytest` vì `test_neo_api.py` ở thư mục gốc là công cụ kiểm tra kết nối API tương tác qua dòng lệnh).*

### Bước 4: Khởi chạy giao diện Dashboard

```bash
python -m streamlit run app_final.py
```
*(Trên Windows không kích hoạt `.venv`: dùng `.\.venv\Scripts\python.exe -m streamlit run app_final.py`).*

Sau khi chạy lệnh, trình duyệt sẽ tự động mở tại địa chỉ Local URL (mặc định là `http://localhost:8501`). Ở lần truy cập đầu tiên, hệ thống sẽ tự động giải nén `data/riskradar.db.gz` thành `data/riskradar.db` trong khoảng 1–2 giây.

---

## 2. Hướng dẫn trải nghiệm Dashboard cho người lần đầu sử dụng

Thanh điều khiển bên trái (**Sidebar**) cho phép bạn chuyển đổi giữa **3 màn hình phân tích chính** và chọn bất kỳ ngày giao dịch / thời điểm snapshot nào trong phiên khớp lệnh liên tục (`LO`):

1. **◈ Market Overview · Toàn cảnh thị trường**
   - Quan sát điểm số, phần trăm thay đổi và độ rộng thị trường (*advances / declines / unchanged*) của `VNINDEX` và `VN30`.
   - Xem phân bổ số lượng cổ phiếu theo từng cấp độ rủi ro (`NORMAL`, `WATCH`, `WARNING`, `HIGH`, `INSUFFICIENT_DATA`) tại thời điểm đang chọn và diễn biến mật độ cảnh báo xuyên suốt phiên giao dịch.

2. **⌖ Risk Screener · Bộ lọc rủi ro đa chiều**
   - Bảng sàng lọc chi tiết toàn bộ 30 mã VN30 tại mốc snapshot đang chọn, sắp xếp ưu tiên theo số lượng cờ cảnh báo kích hoạt (`flag_count`), trạng thái xác nhận liên tiếp (`confirmed`) và lý do kích hoạt cụ thể (`reasons`).
   - Cho phép lọc nhanh theo cấp độ rủi ro, tìm kiếm mã cổ phiếu và **xuất kết quả ra tệp CSV** để phục vụ phân tích tiếp theo.

3. **∿ Stock Deep Dive · Phân tích chuyên sâu từng mã**
   - Biểu đồ diễn biến giá nội phiên, khối lượng khớp lệnh, chênh lệch mua–bán (`spread_pct`), mất cân bằng sổ lệnh (`OBI`) và điểm chuẩn hóa `Z-score`.
   - Nhật ký các đợt cảnh báo nghiêm trọng (*episodes*), bảng kiểm chứng hậu kiểm lợi suất ngắn hạn và hồ sơ rủi ro lịch sử dài hạn từ dữ liệu ngày SSI.

**Mẹo thao tác nhanh trên Sidebar:**
- Chọn **Ngày giao dịch** và **Snapshot LO** để tua lại từng thời điểm cách nhau ~30 giây trong phiên.
- Nhấn **⏭ Về snapshot mới nhất** để quay nhanh về mốc quan sát cuối cùng.
- Nhấn **⚡ Cập nhật phân tích từ SQLite** nếu bạn muốn hệ thống tính toán lại toàn bộ các bảng cảnh báo, lịch sử episode và kiểm chứng trực tiếp từ tệp SQLite ngay trên giao diện.

---

## 3. Kiến trúc & Cấu trúc thư mục

```text
NEO_RiskRadar_SUBMISSION/
├── app_final.py                 # Ứng dụng giao diện chính (Streamlit Dashboard)
├── dashboard_utils.py           # Hàm tiện ích truy vấn SQLite Read-Only & chuẩn hóa múi giờ UTC+7
├── refresh_policy.py            # Chính sách kiểm soát làm mới tự động trong phiên LO
├── collector.py                 # Module nền tảng khởi tạo bảng SQLite & thu thập snapshot V1
├── collector_v2.py              # Bộ thu thập dữ liệu REST đa luồng nghiệp vụ (Stock, Market, Quality)
├── test_neo_api.py              # Công cụ dòng lệnh kiểm tra xác thực JWT & kết nối NEO OpenAPI
├── requirements.txt             # Danh sách thư viện Python và phiên bản tương thích
├── .env.example                 # Tài liệu mẫu mô tả biến cấu hình (không lưu khóa bí mật)
├── DATA_DICTIONARY.md           # Từ điển dữ liệu và công thức toán học chi tiết của từng trường
├── docs/
│   └── ARCHITECTURE.md          # Sơ đồ luồng dữ liệu và kiến trúc logic của hệ thống
├── src/
│   ├── db_loader.py             # Tự động giải nén an toàn data/riskradar.db.gz -> data/riskradar.db
│   ├── realtime_risk.py         # Tính toán Spread, Order Book Imbalance (OBI), Depth, Lợi suất
│   ├── intraday_analytics_v2.py # Phân tách pha giao dịch (ATO/LO/ATC), Volatility & Rolling Z-score
│   ├── alert_engine_v2.py       # Sàng lọc cảnh báo 4 chiều và ghép lùi chỉ số VNINDEX
│   ├── alert_history.py         # Nhận diện chuỗi cảnh báo (Episodes) & thống kê chuyển trạng thái
│   ├── validation.py            # Phân tích độ nhạy ngưỡng, xác nhận liên tiếp & hậu kiểm lợi suất
│   ├── historical_risk.py       # Tính Beta, Sharpe, Volatility, Max Drawdown, VaR/CVaR từ SSI
│   ├── ssi_historical_v2.py     # Thu thập dữ liệu OHLC lịch sử từ SSI FastConnect
│   └── ...                      # Các module phụ trợ và phiên bản đối chiếu V1
├── data/
│   ├── riskradar.db.gz          # Cơ sở dữ liệu SQLite nén (tự giải nén thành riskradar.db khi chạy)
│   ├── processed/               # 10+ tệp CSV kết quả đầu ra phục vụ hiển thị nhanh & đối chiếu
│   └── historical/ssi/full_v2/  # Bộ 31 tệp CSV lịch sử giá ngày (30 mã VN30 + VNINDEX)
└── tests/                       # Bộ 80 bài kiểm thử đơn vị (Unit Tests) cho toàn bộ pipeline
```

Xem thêm tài liệu chi tiết tại:
- [Kiến trúc hệ thống (`docs/ARCHITECTURE.md`)](docs/ARCHITECTURE.md)
- [Từ điển dữ liệu & Công thức tính (`DATA_DICTIONARY.md`)](DATA_DICTIONARY.md)

---

## 4. Tái lập toàn bộ kết quả phân tích từ dữ liệu gốc

Nếu muốn tự chạy lại toàn bộ quy trình tính toán định lượng từ dữ liệu thô (`SQLite` + `SSI CSV`) để kiểm chứng tính tái lập (*reproducibility*), hãy chạy lần lượt các lệnh sau tại thư mục gốc (nên dừng tiến trình Collector nếu đang thu thập mới để cố định dữ liệu):

```bash
# 1. Tính hồ sơ rủi ro lịch sử từ dữ liệu ngày SSI (30 mã × 2 cửa sổ = 60 dòng)
python src/historical_risk.py

# 2. Tính các chỉ báo biến động và Z-score nội phiên từ SQLite
python src/intraday_analytics_v2.py

# 3. Chạy bộ sàng lọc cảnh báo 4 chiều cho các phiên khớp lệnh liên tục (LO)
python src/alert_engine_v2.py

# 4. Tổng hợp lịch sử chuỗi cảnh báo (Episodes) theo mã và theo ngày
python src/alert_history.py

# 5. Chạy kiểm chứng độ nhạy cấu hình, độ bền tín hiệu và lợi suất hậu kiểm
python src/validation.py

# 6. Chạy kiểm thử tự động & mở Dashboard
python -m pytest tests -q
python -m streamlit run app_final.py
```

*(Nếu trong `data/historical/ssi/full_v2/` có nhiều thư mục con, có thể chỉ định tường minh đường dẫn bằng tham số `--input`, ví dụ: `python src/historical_risk.py --input "data/historical/ssi/full_v2/nén"`).*

---

## 5. Thu thập dữ liệu thời gian thực mới (Tùy chọn)

Chức năng này chỉ cần thiết khi bạn muốn tự thu thập thêm các phiên giao dịch mới từ API nhà cung cấp.

### 5.1. Dữ liệu nội phiên từ VPBankS NEO OpenAPI
- **Yêu cầu:** Tài khoản chứng khoán VPBankS đã được cấp quyền truy cập NEO OpenAPI và đăng ký IP whitelist.
- **Bảo mật:** Thông tin đăng nhập được nhập trực tiếp trên Terminal qua `input` / `getpass`, hoàn toàn không lưu mật khẩu hay JWT token xuống đĩa cứng.

```bash
# Bước 1: Kiểm tra kết nối và xác thực JWT
python test_neo_api.py

# Bước 2: Chạy bộ thu thập dữ liệu V2
python collector_v2.py
```

Các chế độ trong `collector_v2.py`:
- `Mode 1`: Nhập dữ liệu JSON mẫu ngoại tuyến (yêu cầu tệp mẫu tại `data/`, không cần thiết khi đã có sẵn SQLite đi kèm).
- `Mode 2`: Chạy thử nghiệm một chu kỳ thu thập REST trực tiếp.
- `Mode 3`: Thu thập tự động xuyên suốt ngày giao dịch (chu kỳ nghỉ 30 giây giữa các lần quét, tạm giãn trong giờ nghỉ trưa và chốt snapshot tổng kết sau `15:10`). Không chạy đồng thời nhiều tiến trình Collector cùng lúc; nhấn `Ctrl+C` để dừng an toàn (dữ liệu đã commit luôn được bảo toàn).

Các endpoint NEO sử dụng: `/stock/stockDetailByIndex` (`VN30`), `/market/marketIndexDetail` (`VNINDEX`, `VN30`), `/market/marketStatus` (`HOSE`), `/market/intradayMarketIndex` (sau đóng cửa).

### 5.2. Dữ liệu lịch sử ngày từ SSI FastConnect
- Chạy `python src/ssi_historical_v2.py` và nhập `API Key` / `API Secret` qua `getpass` (chỉ sử dụng khóa có quyền tra cứu dữ liệu thị trường, không bật quyền giao dịch). Dự án đã đính kèm sẵn trọn bộ 31 tệp CSV lịch sử nên bạn không cần tải lại khi chạy thử.

---

## 6. Thông tin bộ dữ liệu đi kèm & Phạm vi phương pháp luận

### Quy mô bộ dữ liệu mẫu tích hợp sẵn
- **Dữ liệu nội phiên NEO (25/11/2026 – 01/12/2026):** Gồm 2 snapshot kiểm thử ngoài phiên (25/11) và **4 phiên giao dịch nội phiên đầy đủ** (26/11, 27/11, 30/11 và 01/12/2026).
  - Tổng cộng **2.075** snapshot, **62.250** bản ghi cổ phiếu, **4.150** bản ghi chỉ số thị trường, **3.478** bản ghi diễn biến chỉ số và **6** bản ghi trạng thái sàn.
  - **56.550** quan sát thuộc các pha `ATO / LO / ATC`; riêng pha khớp lệnh liên tục (`LO`) gồm **49.950** quan sát được phân loại thành: `NORMAL` (30.138), `WATCH` (11.801), `WARNING` (1.934), `HIGH` (179) và `INSUFFICIENT_DATA` (5.898), hình thành **1.422** đợt cảnh báo `WARNING/HIGH`.
- **Dữ liệu lịch sử ngày SSI (đến 25/11/2026):** **21.526** bản ghi OHLC của 30 mã VN30 và chỉ số VNINDEX.
- **Thống kê hậu kiểm mô tả (chân trời ~5 phút):** Tỷ lệ quan sát hợp lệ ghi nhận mức giảm giá từ `0,5%` trở lên tăng dần theo bậc cảnh báo: `NORMAL` **3,01%**, `WATCH` **4,15%**, `WARNING` **4,89%** và `HIGH` **13,33%** (lợi suất trung bình của nhóm `HIGH` vẫn dương nhẹ ở `0,0743%`, phản ánh bản chất biến động hai chiều mạnh tại vùng căng thẳng thanh khoản/sổ lệnh).

### Giới hạn kỹ thuật & Lưu ý diễn giải
- Dấu thời gian `collected_at` là thời điểm máy khách ghi nhận phản hồi REST (chuẩn hóa về `UTC+7`), không phải dấu thời gian khớp lệnh từng tick tại sở giao dịch.
- Chế độ tự động làm mới (*Auto-refresh* 120 giây trên Dashboard) mặc định tắt và chỉ kích hoạt khi đang xem mốc mới nhất trong khung giờ `LO` ngày thường có dữ liệu mới trong vòng 120 giây.
- Hồ sơ rủi ro lịch sử SSI giả định lãi suất phi rủi ro `0%`, cố định danh sách mã theo rổ VN30 tại thời điểm thu thập (chưa tái dựng lịch sử thay đổi thành phần rổ) và chưa xác minh trạng thái điều chỉnh cổ tức/tách gộp của chuỗi giá nguồn.
- Các thống kê hậu kiểm có thể chứa các cửa sổ thời gian chồng lấn và chưa tính phí giao dịch hay độ trượt giá (*slippage*); kết quả mang tính mô tả thực nghiệm, không đồng nghĩa với xác suất thua lỗ hay hiệu quả chiến lược giao dịch.

---

## 7. Xử lý sự cố thường gặp (Troubleshooting)

- **Thiếu tệp `data/riskradar.db` hoặc lỗi đọc cơ sở dữ liệu:** Đảm bảo tệp nén gốc `data/riskradar.db.gz` vẫn còn nguyên vẹn trong thư mục `data/`. Xóa tệp `data/riskradar.db` bị lỗi (nếu có) và chạy lại ứng dụng — module `src/db_loader.py` sẽ tự động giải nén lại bản sạch. Bạn cũng có thể kiểm tra tính toàn vẹn của SQLite bằng lệnh:
  ```bash
  python -c "from src.db_loader import ensure_db; import sqlite3; p=ensure_db('data/riskradar.db'); c=sqlite3.connect(f'file:{p}?mode=ro',uri=True); print(c.execute('PRAGMA integrity_check').fetchone()); c.close()"
  ```
- **Thiếu các tệp CSV trong `data/processed/`:** Chạy lại chuỗi lệnh ở **Mục 4** hoặc nhấn nút **⚡ Cập nhật phân tích từ SQLite** trên thanh Sidebar của Dashboard.
- **Lỗi kết nối API khi thu thập mới:**
  - `HTTP 401`: Kiểm tra lại thông tin đăng nhập hoặc làm mới phiên xác thực JWT.
  - `HTTP 403`: Kiểm tra quyền truy cập OpenAPI của tài khoản và địa chỉ IP whitelist đã đăng ký với nhà cung cấp.
  - `HTTP 429` / `Timeout`: Dừng tiến trình hoặc giãn tần suất gọi API để tuân thủ giới hạn tốc độ của nhà cung cấp (tối đa 5 yêu cầu/giây/máy khách).

---

## 8. Tài liệu tham khảo nguồn dữ liệu

- **VPBankS NEO OpenAPI Documentation:** https://neoinvest.vpbanks.com.vn/neo-openapi/docs/overview
- **SSI FastConnect Data API:** https://developers.ssi.com.vn/
