# Flight Hunter — Tài liệu Thiết kế Hệ thống

## 1. Tổng quan & Mục tiêu
**Flight Hunter** là hệ thống theo dõi và săn vé máy bay tự động theo chiến dịch tìm kiếm (Campaign), chuẩn hóa dữ liệu từ nhiều nguồn thu thập (Collectors), đánh giá ngưỡng giá/mức giảm giá và gửi cảnh báo qua Gmail.

- **Thư mục gốc dự án:** `E:\flight-hunter`
- **Môi trường phát triển:** Python (`backend\.venv`), FastAPI, SQLite, APScheduler.

---

## 2. Kiến trúc tổng thể

```text
+-------------------+        +------------------------+        +-----------------------+
|   Client / API    | -----> |   FastAPI Routers      | -----> |   SQLite / SQLAlchemy |
| (REST / /scan)    |        | campaigns, prices, ... |        | Campaign, Offer, Alert|
+-------------------+        +------------------------+        +-----------------------+
                                         |
                                         v
                             +-----------------------+
                             |   Scheduler Engine    |
                             |  (APScheduler + Core) |
                             +-----------------------+
                                         |
                     +-------------------+-------------------+
                     |                                       |
                     v                                       v
       +---------------------------+           +---------------------------+
       |     MockCollector         |           |   SkyscannerCollector     |
       |  (Dữ liệu giả lập test)   |           | RapidAPI skyscanner-      |
       +---------------------------+           | flights4 (/api/v1/roundtrip)
                     \                                       /
                      +-------------------+-----------------+
                                          |
                                          v
                          +-------------------------------+
                          | Chuẩn hóa Offer & Đánh giá    |
                          | - Quy đổi / phí hành lý       |
                          | - So sánh target / drop %     |
                          | - Gửi cảnh báo Gmail SMTP     |
                          +-------------------------------+
```

---

## 3. Cấu trúc thư mục chính (`backend/`)

- `backend/app/main.py`: Khởi tạo ứng dụng FastAPI, đăng ký router và vòng đời scheduler.
- `backend/app/config.py`: Đọc cấu hình môi trường từ `.env` (`RAPIDAPI_KEY`, `RAPIDAPI_SKYSCANNER_HOST`, cấu hình Gmail, quiet hours, interval...).
- `backend/app/api/`: Các endpoint REST (`campaigns`, `health`, `prices`, `settings`), bao gồm kích hoạt quét thủ công (`/api/campaigns/{id}/scan`).
- `backend/app/core/scheduler.py`: Điều phối quét theo lịch hoặc theo yêu cầu (`execute_campaign_scan`), ánh xạ nguồn thu thập qua `_build_collector(source_name)`, kiểm tra giờ nghỉ (`is_in_quiet_hours`), tính phí hành lý và kích hoạt cảnh báo.
- `backend/app/collectors/base.py`: Định nghĩa lớp cơ sở `BaseCollector` và cấu trúc dữ liệu chuẩn hóa của offer (`FlightOffer` hoặc class offer tương ứng trong `base.py`).
- `backend/app/collectors/skyscanner.py`: Bộ thu thập dữ liệu từ RapidAPI (`skyscanner-flights4.p.rapidapi.com`).
- `backend/app/collectors/mock.py`: Bộ thu thập dữ liệu giả lập phục vụ kiểm thử luồng quét và cảnh báo.

---

## 4. Tích hợp Skyscanner Collector (`skyscanner-flights4`)

### 4.1. Cấu hình xác thực & môi trường
Lấy từ `.env` qua `settings`:
- `RAPIDAPI_KEY`
- `RAPIDAPI_SKYSCANNER_HOST` (mặc định `skyscanner-flights4.p.rapidapi.com`)

### 4.2. Endpoint & Payload
Sử dụng phương thức `POST` tới endpoint:
- **URL:** `https://{host}/api/v1/roundtrip`
- **Headers:**
  - `Content-Type: application/json`
  - `x-rapidapi-host: {host}`
  - `x-rapidapi-key: {rapidapi_key}`
- **Body JSON:**
  ```json
  {
    "adults": 1,
    "cabin": "economy",
    "currency": "JPY",
    "date": "YYYY-MM-DD",
    "destination": "HAN",
    "locale": "ja-JP",
    "market": "JP",
    "origin": "HND",
    "return_date": "YYYY-MM-DD"
  }
  ```
  *(Khi `trip_type` là `ONE_WAY` và không có `return_date`, có thể dùng ngày dự phòng phù hợp để đáp ứng schema đầu vào của endpoint).*

### 4.3. Chuẩn hóa dữ liệu đầu ra
- Ánh xạ các trường từ JSON phản hồi của `skyscanner-flights4` về model offer định nghĩa trong `backend/app/collectors/base.py`.
- Bỏ qua các bản ghi thiếu giá hợp lệ hoặc giá `<= 0`.
- Lưu trữ `source = "skyscanner"`, `origin`, `destination`, `depart_date`, `return_date`, `price`, `currency`, `stops`, `airline`, `booking_url`.

---

## 5. Luồng thực thi quét chiến dịch (`/scan`)

1. Nhận yêu cầu quét cho `campaign_id` (hoặc chạy theo lịch định kỳ).
2. Tải cấu hình chiến dịch và quy tắc phụ phí hành lý từ database (`SystemSetting`).
3. Tạo danh sách cặp ngày đi / ngày về dựa trên `outbound_date`, `outbound_flex_days`, `return_date`, `return_flex_days`.
4. Với từng `source_name` trong `campaign.sources`:
   - Khởi tạo collector qua `_build_collector(source_name)`.
   - Gọi `collector.collect(...)` cho từng cặp ngày/chặng.
   - Ghi nhận số lượng offer thu thập được, nguồn bị bỏ qua (`skipped_sources`) hoặc bị ngắt mạch (`tripped_sources`).
5. Chuẩn hóa giá (cộng phí hành lý nếu `include_baggage = true`), lưu dữ liệu giá và kiểm tra điều kiện `target_price` / `drop_percent_threshold`.
6. Nếu có alert khớp điều kiện và ngoài khung giờ im lặng (`quiet_hours`), gửi thông báo qua Gmail.

---

## 6. Lưu ý vận hành & Chất lượng file mã nguồn
- Lưu các file `.py` dưới dạng **UTF-8 không BOM** để tránh lỗi `SyntaxError: invalid non-printable character U+FEFF`.
- Đảm bảo đồng bộ tên class offer và các thuộc tính giữa `backend/app/collectors/base.py` và các collector con (`skyscanner.py`, `mock.py`).
- Khi chỉnh sửa code, khởi động lại `uvicorn` (hoặc kiểm tra reload) trước khi gọi lại `/scan`.