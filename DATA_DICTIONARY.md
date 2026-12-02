# Từ điển dữ liệu – NEO RiskRadar

## A. Dữ liệu nguồn và SQLite

| Bảng | Khóa / mức quan sát | Trường chính và đơn vị |
|---|---|---|
| stock_snapshots | collected_at + symbol | trading_date DD/MM/YYYY; close_price, ref_price, bid_price1–3, ask_price1–3: đơn vị giá do NEO cung cấp; trading_volume, bid_vol1–3, ask_vol1–3: khối lượng cổ phiếu; trading_value: giá trị theo đơn vị API; raw_json: dữ liệu nguồn |
| market_snapshots | collected_at + index_code | index_time: giờ nguồn; index_value, prev_index_value: điểm; percent_change: %; total_volume, total_value: đơn vị API; advances, declines, no_change: số mã; market_status: mã trạng thái; raw_json |
| market_intraday | trading_date + index_code + index_time | trading_date YYYY-MM-DD; index_value: điểm; total_volume, volume: khối lượng theo API; collected_at; date_basis: căn cứ suy ra ngày; raw_json |
| market_status_snapshots | collected_at + market_code | market_status; raw_json |
| stock_snapshot_quality | collected_at | phase: khung thu; unchanged: cờ snapshot không đổi; trading_date_matches: cờ ngày khớp |
| collection_log | id | collected_at, status, stock_count (số dòng chuẩn bị lưu), message |
| collector_v2_log | mỗi sự kiện | collected_at, component, status, message |

collected_at là timestamp ISO có UTC+7, thời điểm máy thu nhận, không phải thời gian từng lệnh. Dữ liệu Market Intraday được gán ngày từ căn cứ kiểm tra cổ phiếu cùng ngày/trạng thái đóng cửa hoặc mẫu cùng ngày. Giá và giá trị giao dịch giữ đơn vị nhà cung cấp; không suy đoán hệ số quy đổi khi chưa xác minh. Tỷ lệ không đổi khi tử và mẫu cùng đơn vị.

### Ánh xạ trường NEO

`symbol → symbol`, `tradingDate → trading_date`, `closePrice → close_price`, `refPrice → ref_price`, `totalTradingVolume → trading_volume`, `totalTradingValue → trading_value`, `bidPrice1..3 → bid_price1..3`, `askPrice1..3 → ask_price1..3`, `bidVol1..3 → bid_vol1..3`, `askVol1..3 → ask_vol1..3`. Các trường raw khác không mặc định là đầu vào mô hình.

### CSV SSI (mỗi mã một tệp)

`symbol` mã, `date` YYYY-MM-DD, `open/high/low/close` giá hoặc điểm chỉ số, `volume` khối lượng, `value` giá trị theo SSI, `source` SSI, `price_adjustment` trạng thái điều chỉnh (chưa xác minh). VNINDEX là lịch chuẩn; không điền giá thiếu; không tính lợi suất qua phiên thiếu trên lịch chuẩn. Không khẳng định đã phát hiện ngày thiếu chung của mọi chuỗi.

## B. Chỉ báo nội phiên

| Trường | Định nghĩa | Đơn vị |
|---|---|---|
| spread_pct | 100 × (ask1−bid1)/[(ask1+bid1)/2], chỉ khi hai mức giá/khối lượng tốt nhất hợp lệ và ask1 > bid1 | % |
| bid_depth, ask_depth | Tổng khối lượng ba mức mỗi bên, đủ 3 giá trị không âm | cổ phiếu |
| depth_3 | bid_depth + ask_depth | cổ phiếu |
| obi | (bid_depth−ask_depth)/depth_3, sổ lệnh hợp lệ, tổng >0 | tỷ số [−1,1] |
| book_valid | Hai mức tốt nhất thỏa điều kiện giá và khối lượng | Boolean |
| daily_return_pct | 100 × (close_price/ref_price−1) | % |
| market_return_pct | % thay đổi VNINDEX ghép lùi cùng ngày, tối đa 60s trong V2 | % |
| relative_return_pp | daily_return_pct − market_return_pct | điểm % |
| market_collected_at, market_lag_seconds | timestamp chỉ số được ghép và chênh lệch thời gian thu nhận | ISO, giây |
| interval_seconds | chênh lệch thời điểm quan sát liên tiếp | giây |
| interval_return_pct | 100 × (P_t/P_t−1−1) với P_t−1 là giá tại snapshot trước; chỉ khoảng 15–75s cùng LO | % |
| incremental_volume | chênh lệch khối lượng lũy kế, không âm, cùng đoạn hợp lệ | cổ phiếu |
| volume_rate_per_min | incremental_volume ×60 / interval_seconds | cổ phiếu/phút |
| price_z, volume_z | (x−mean20)/sd20; 20 giá trị trước, sd mẫu, reset khi đứt đoạn; sd ≤1e−12 không tính | không đơn vị |
| intraday_return_pct | lợi suất so với giá quan sát hợp lệ đầu tiên ngoài ATO trong ngày | % |
| drawdown_pct, max_drawdown_pct | giá/đỉnh quan sát−1; giá trị thấp nhất lũy kế, nhân 100; dấu âm | % |
| observed_volatility_pct | độ lệch chuẩn mẫu mở rộng của interval_return_pct, tối thiểu 20 quan sát | % mỗi khoảng quan sát, không thường niên hóa |
| trading_phase | ATO 09:00–09:15; LO_AM 09:15–11:30; LO_PM 13:00–14:30; ATC 14:30–14:45 (cận cuối loại trừ) | nhãn |

Cảnh báo chỉ ở LO. Giá dùng là giá quan sát, không tái dựng giao dịch từng tick. OBI đo lệnh chờ, không phải dòng tiền đã khớp.

## C. Cảnh báo V2

| Trường | Quy tắc baseline |
|---|---|
| spread_p90, return_p10, relative_p10 | Phân vị chéo theo snapshot, tối thiểu 20 mã có giá trị hợp lệ cho từng biến |
| liquidity_flag | spread_pct ≥ P90 |
| sell_pressure_flag | OBI ≤ −0,6 |
| daily_price_flag | daily_return_pct âm và ≤ P10 |
| relative_price_flag | relative_return_pp âm và ≤ P10 |
| intraday_price_flag | price_z ≤ −2 và interval_return_pct âm |
| price_flag | OR ba cờ giá: đúng nếu ít nhất một đúng; sai khi tất cả sai; còn lại thiếu dữ liệu |
| volume_flag | volume_z ≥ 2 |
| coverage | số chiều có kết quả (0–4) |
| flag_count | số chiều đúng (0–4), không phải xác suất |
| risk_level | coverage đủ 4: 0 NORMAL, 1 WATCH, 2 WARNING, 3–4 HIGH; còn lại INSUFFICIENT_DATA |
| reasons, missing_dimensions | tên chiều kích hoạt, tên chiều thiếu |
| observation_type | CONTINUOUS_SESSION_SNAPSHOT |

## D. Lịch sử và hậu kiểm

Episode: chuỗi WARNING/HIGH liên tiếp cùng mã, ngày và pha LO với khoảng cách 15–75s. `episode_id` mã chuỗi; `start_at/end_at` mốc đầu/cuối; `observations` số snapshot; `observed_duration_seconds` chênh thời gian đầu–cuối (một snapshot = 0); `peak_level`, `high_observations` mức đỉnh và số HIGH; `left_censored/right_censored` không xác định đầy đủ biên; `end_reason` observed_recovery, insufficient_data hoặc boundary_or_gap. Không khẳng định cảnh báo liên tục giữa hai lần quan sát.

Bảng summary/daily: observations tổng quan sát; valid_observations đủ 4 chiều; coverage_rate = valid/tổng; các *_count số quan sát theo mức; severe_count = WARNING+HIGH; severe_rate_all/valid = severe/tổng hoặc severe/valid; partial_severe_count số thiếu chiều nhưng ≥2 cờ; episodes/high_episodes số chuỗi (có HIGH); longest_streak số snapshot lớn nhất; longest_observed_seconds/observed_episode_seconds thời lượng tối đa/tổng quan sát; escalations/recoveries số chuyển mức tăng/giảm; comparable_transitions số cặp đủ điều kiện so sánh. Các tỷ lệ lưu dạng thập phân.

Sensitivity: sensitive (P85, P15, OBI −0,5, price Z −1,5, volume Z 1,5); baseline (P90, P10, −0,6, −2, 2); strict (P95, P5, −0,7, −2,5, 2,5). `observations`, `valid`, các mức và `severe` là số lượng; `severe_rate_all/valid` là tỷ lệ. Persistence: `required_snapshots` 1–3; `confirmed_observations` tính từ lần xác nhận thứ k trở đi; `confirmed_episodes` số chuỗi đạt k; `confirmation_rate_all` chia tổng quan sát; `episodes_retained` chia số chuỗi ban đầu.

Forward detail: `horizon_minutes` 1,3,5,10; `forward_return_pct` =100×(giá tương lai/giá hiện tại−1), chọn snapshot đầu tiên ≥ mốc mục tiêu và không quá 45s sau mốc, cùng đoạn liên tục; `actual_seconds` khoảng thực tế. Summary: `total` tổng quan sát, `valid` có lợi suất tương lai, `coverage` valid/total; `mean_return_pct`, `median_return_pct` là %; `negative_rate`, `loss_ge_05pct_rate` là tỷ lệ trên valid (lợi suất <0 hoặc ≤−0,5%). ALL là gộp ngày. Không dùng hậu kiểm làm đầu vào cảnh báo.

## E. Rủi ro lịch sử SSI

| Trường | Định nghĩa |
|---|---|
| window, window_start/end, calendar_sessions | full từ ngày đầu có giá hoặc 252 phiên lịch VNINDEX gần nhất; số phiên lịch |
| price_observations, return_observations, paired_observations, missing_sessions | số giá, lợi suất liền phiên hợp lệ, cặp với VNINDEX, phiên thiếu |
| first_price_date, last_price_date | ngày giá thực tế đầu/cuối |
| annual_return | exp(252×mean(log(1+r)))−1 |
| annual_volatility | sd mẫu(r)×sqrt(252) |
| beta | cov(r_i,r_m)/var(r_m) |
| correlation, r_squared | tương quan Pearson lợi suất ghép cặp; bình phương tương quan |
| annual_rf | lãi suất phi rủi ro hiệu dụng giả định, mặc định 0 |
| sharpe | [mean(r)−((1+rf)^(1/252)−1)]/sd(r)×sqrt(252) |
| max_drawdown | −min(P/đỉnh lũy kế−1), sử dụng giá quan sát |
| var_95, cvar_95 | tổn thất ngày −r: VaR là tổn thất thứ k lớn nhất; CVaR là trung bình k tổn thất lớn nhất, k=ceil(0,05n) |
| result_status | provisional nếu ≥60 lợi suất, còn lại insufficient_data |
| source, benchmark, price_adjustment, benchmark_adjustment | SSI, VNINDEX, trạng thái điều chỉnh hai chuỗi |

Lợi suất, volatility, MDD, VaR/CVaR và rf lưu dạng thập phân; beta, Sharpe, correlation, R² không đơn vị. MDD dùng quy ước tổn thất dương, khác max_drawdown_pct nội phiên. VaR/CVaR theo ngày, volatility/Sharpe thường niên, MDD theo toàn cửa sổ; không so sánh như cùng chân trời. Cần ít nhất 60 lợi suất hoặc cặp phù hợp; thiếu không thay 0. VaR là phân vị thực nghiệm theo quy tắc thứ tự, không khẳng định xác suất tương lai. Giá điều chỉnh chưa xác minh, do đó kết quả tạm thời.
