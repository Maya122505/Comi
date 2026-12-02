# Comi — Hệ thống Tự động Lập Thực đơn và Tối ưu Ngân sách cho Sinh viên

Comi là ứng dụng web hỗ trợ sinh viên tự nấu ăn lập thực đơn tuần theo ràng buộc ngân sách, dụng cụ nấu nướng, chế độ ăn và nguyên liệu sẵn có trong Tủ lạnh; đồng thời tổng hợp danh sách đi chợ theo đợt, theo dõi thực chi và cung cấp bộ công cụ quản trị danh mục, kiểm duyệt đề xuất món ăn và báo cáo tổng hợp cho Quản trị viên.

## Tổng quan quy mô hệ thống (cập nhật 02/12/2026)

- **Cơ sở dữ liệu:** 32 bảng nghiệp vụ (SQLAlchemy Core trong `backend/app/models/schema.py`), 21 bản Alembic migrations (revision mới nhất: `20261202_0021_private_proposal_catalog`).
- **Backend:** FastAPI với 17 routers, 22 services, 80 API paths / 89 endpoints; hỗ trợ nén `GZipMiddleware` và `Cache-Control` cho tài nguyên tĩnh.
- **Frontend:** HTML5, CSS3 (6 file CSS) và JavaScript ES Modules thuần (34 file JS), thiết kế responsive tối ưu cho di động (Sinh viên) và máy tính (Quản trị viên).

## Chức năng chính

### Sinh viên
- **Tài khoản & Hồ sơ ăn uống:** Đăng ký/đăng nhập, thiết lập nhanh hoặc cấu hình ngân sách tuần, số người ăn chung, dụng cụ nấu nướng, chế độ ăn (Ăn bình thường, Ăn chay trường, Ăn chay linh hoạt theo lịch âm/dương) và nguyên liệu cần tránh (dị ứng / không muốn ăn).
- **Quản lý Tủ lạnh (Kho nguyên liệu):** Lưu nguyên liệu sẵn có, thêm nhanh gia vị & gạo cơ bản, gợi ý món phù hợp và áp dụng trực tiếp vào bữa ăn chưa nấu; tự động đánh dấu *Đã có* khi tạo đợt đi chợ và hỗ trợ *Trừ tủ lạnh* sau khi nấu xong.
- **Lập & Quản lý thực đơn tuần:** Hỗ trợ 2 chế độ (*Lập nhanh* và *Lập theo từng bữa*), cấu hình số món, loại món (không trùng loại trong cùng bữa), cơm kèm, thời gian nấu tối đa, thứ tự ưu tiên (món đề xuất, món yêu thích, nguyên liệu có sẵn), nấu gộp nhiều bữa, ghi nhận ăn ngoài, xem trước/đổi món và điều chỉnh linh hoạt sau khi xác nhận kèm tự động đồng bộ danh sách đi chợ.
- **Đi chợ & Thống kê chi tiêu:** Tạo nhiều đợt mua từ thực đơn đã xác nhận, lọc trạng thái nguyên liệu (*Cần mua*, *Đã có đủ*, *Đã mua*, *Tất cả*), tính khoản *Dự kiến cần mua thêm*, sao chép nhanh danh sách kèm chia tiền bình quân, ghi nhận thực chi và xem biểu đồ thống kê tuần/tháng.
- **Kho món ăn, Đề xuất món & Đánh giá:** Tra cứu công thức, đánh dấu món yêu thích, gửi đề xuất món mới (tự động quy đổi về 1 khẩu phần và hỗ trợ dùng riêng ngay khi đủ điều kiện), nhận thông báo kết quả duyệt và gửi đánh giá ứng dụng (1–5 sao).

### Quản trị viên
- **Quản lý danh mục món ăn & nguyên liệu:** Thêm, chỉnh sửa công thức theo phiên bản (bảo toàn dữ liệu thực đơn đã chốt), ngừng phục vụ/kích hoạt lại, quản lý giá tham chiếu & hệ số quy đổi đơn vị, hỗ trợ xuất/nhập hàng loạt qua tệp CSV.
- **Duyệt đề xuất món ăn:** Chuẩn hóa công thức, liên kết/tạo nhanh nguyên liệu & dụng cụ mới, phê duyệt công khai hoặc từ chối kèm lý do (trực tiếp hoặc hàng loạt qua tệp Excel `.xlsx`).
- **Báo cáo hệ thống & Đánh giá:** Xem chỉ số tổng hợp, biểu đồ phân tích theo kỳ (*Toàn thời gian*, *Theo tháng*, *Theo năm*), xuất báo cáo Excel và xem danh sách đánh giá ẩn danh của sinh viên.

## Công nghệ sử dụng

- **Frontend:** HTML5, CSS3, JavaScript ES Modules.
- **Backend:** Python 3.13, FastAPI, SQLAlchemy Core, Alembic.
- **Cơ sở dữ liệu:** Microsoft SQL Server (cục bộ `Comi_Development` qua Windows Authentication; trên môi trường deploy dùng SQL Server từ xa qua `DATABASE_URL` với driver `pyodbc==5.3.0` + `msodbcsql18`).
- **Triển khai thực tế (Production):** Đang chạy live trên **Render** (Web Service dùng `Dockerfile`).

## Triển khai thực tế (Production / Render)

- **URL ứng dụng live:** `https://comi-1.onrender.com/`
- **Kho mã nguồn & Auto-deploy:** `https://github.com/Maya122505/Comi` (nhánh `master` — mọi thay đổi được `push` lên `master` sẽ kích hoạt Render tự động build và deploy lại).
- **Cấu hình container (`Dockerfile`):**
  - Base image `python:3.13-slim`, cài `msodbcsql18` (Microsoft ODBC Driver 18 for SQL Server) và `requirements.txt`.
  - Chạy `APP_ENV=production` với lệnh:
    `uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'`
- **Cấu hình biến môi trường trên Render:**
  - `DATABASE_URL`, `COMI_AUTH_SECRET`, `COMI_PREVIEW_SECRET`, `COMI_UPLOAD_DIR` được cấu hình trực tiếp trong Render Dashboard (không lưu secret trong Git).
- **Duy trì trạng thái hoạt động (Render Free):**
  - Gói Render Free tự ngủ sau 15 phút không có truy cập; dùng `cron-job.org` ping định kỳ `GET https://comi-1.onrender.com/api/health` để giữ dịch vụ luôn sẵn sàng.

## Cài đặt và khởi động cục bộ (Windows / PowerShell)

1. Tạo môi trường ảo và cài dependencies:
   ```powershell
   powershell -NoProfile -File .\scripts\setup.ps1
   ```
2. Khởi động server tại `http://127.0.0.1:8000`:
   ```powershell
   powershell -NoProfile -File .\scripts\start.ps1
   ```
   *(Có thể đổi cổng với `-Port 8001`.)*
3. Mở giao diện tại `http://127.0.0.1:8000` hoặc xem tài liệu OpenAPI tại `http://127.0.0.1:8000/api/docs` (khi `APP_ENV` khác `production`).

## Biến môi trường & An toàn dữ liệu

Ứng dụng đọc cấu hình từ biến môi trường của tiến trình (`APP_ENV`, `DATABASE_URL`, `COMI_AUTH_SECRET`, `COMI_PREVIEW_SECRET`, `COMI_UPLOAD_DIR`; xem mẫu trong `.env.example`). Trong môi trường development mặc định, nếu `DATABASE_URL` trống, hệ thống kết nối `Comi_Development` cục bộ qua Windows Authentication.

Ứng dụng **không tự động chạy migration khi khởi động** — luôn kiểm tra bản migration và sao lưu dữ liệu trước khi thay đổi schema.

## Kiểm tra chất lượng mã nguồn

```powershell
# Lint backend
ruff check backend/app backend/tests

# Chạy unit tests backend
python -m pytest backend/tests -q
```

## Cấu trúc thư mục & Tài liệu hệ thống

- `backend/` — ứng dụng FastAPI (`app/routers/`, `app/services/`, `app/models/schema.py`), Alembic migrations và `tests/`.
- `frontend/` — giao diện tĩnh (`index.html`, `css/`, `js/`, `assets/`).
- `scripts/` — script cài đặt, khởi động và kiểm thử tích hợp.
- `docs/system-handover/` — **bộ tài liệu kỹ thuật & bàn giao hệ thống đầy đủ** (`01`–`14`: tổng quan, cấu trúc, Frontend, Backend, API, CSDL, luồng nghiệp vụ, cấu hình, danh mục tính năng, kiểm thử và hướng dẫn tiếp nhận).
- `docs/dac-ta-man-hinh/` & `docs/ui-ux/` — tài liệu đặc tả màn hình và giao diện người dùng.
