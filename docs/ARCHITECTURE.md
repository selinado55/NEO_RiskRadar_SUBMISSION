# Kiến trúc NEO RiskRadar

```mermaid
flowchart TD
 A[NEO Stock REST] --> C[Collector V2: JWT, snapshot, log]
 B[NEO Market REST] --> C
 C --> D[(SQLite: riskradar.db)]
 D --> E[Chuẩn hóa thời gian và chất lượng]
 E --> F[Spread, OBI, lợi suất, Z-score]
 F --> G[Cảnh báo bốn chiều]
 G --> H[Lịch sử episode và hậu kiểm]
 I[SSI FastConnect: OHLC ngày và VNINDEX] --> J[CSV lịch sử]
 J --> K[Historical Risk Engine]
 G --> L[CSV kết quả]
 H --> L
 K --> L
 D --> M[Streamlit Dashboard]
 L --> M
 M --> N[Nhà đầu tư và người phân tích]
```

NEO tạo giá trị chính: snapshot sổ lệnh, giá, khối lượng và chỉ số -> cảnh báo. SSI là nhánh bổ trợ độc lập, không quyết định mức cảnh báo nội phiên. Collector và giao diện là hai tiến trình riêng; giao diện đọc SQLite và CSV, có thể chạy offline. Khi cập nhật, alert engine đọc SQLite trong giao dịch đọc, tạo kết quả, history và validation dùng cùng bảng cảnh báo; ứng dụng chuyển từng CSV từ staging vào thư mục processed. Không có đường đặt lệnh. Xác thực nhập tương tác; không lưu mật khẩu/token có chủ đích. Hậu kiểm dùng giá tương lai chỉ sau khi cảnh báo đã được tạo, không đưa ngược vào cảnh báo. Các khối trên là kiến trúc logic, không hàm ý hệ thống đã triển khai nhiều máy chủ.
