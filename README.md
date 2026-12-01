# Comi (MămPlan)

Comi là ứng dụng web giúp sinh viên lập thực đơn tuần, quản lý nguyên liệu trong Kho, tổ chức các đợt đi chợ và theo dõi chi tiêu. Quản trị viên quản lý danh mục, duyệt đề xuất món và xem báo cáo hệ thống.

## Chức năng chính

- Hồ sơ ăn uống, ngân sách, khẩu phần, chế độ ăn, dụng cụ và nguyên liệu cần tránh.
- Lập thực đơn tuần, xem công thức, quản lý món riêng do sinh viên đề xuất.
- Quản lý Kho, danh sách đi chợ, trạng thái mua và thống kê chi tiêu tuần/tháng.
- Công cụ quản trị danh mục món/nguyên liệu, duyệt đề xuất và xuất báo cáo.

## Công nghệ

- Frontend: HTML, CSS và JavaScript ES modules thuần.
- Backend: FastAPI, SQLAlchemy Core và Alembic.
- Database: Microsoft SQL Server.

## Yêu cầu môi trường

- Windows và PowerShell.
- Python 3.13.
- Microsoft SQL Server và ODBC Driver 18 for SQL Server.
- Với cấu hình phát triển mặc định: Windows Authentication và database cục bộ `Comi_Development`.
- Microsoft Edge dùng cho một số kiểm thử trình duyệt.

## Cài đặt và khởi động

Tạo môi trường ảo và cài dependencies đã pin phiên bản:

```powershell
powershell -NoProfile -File .\scripts\setup.ps1
```

Khởi động ứng dụng tại `http://127.0.0.1:8000`:

```powershell
powershell -NoProfile -File .\scripts\start.ps1
```

Có thể chọn cổng khác:

```powershell
powershell -NoProfile -File .\scripts\start.ps1 -Port 8001
```

Tài liệu API có tại `http://127.0.0.1:8000/api/docs` khi được bật trong cấu hình ứng dụng.

## Cấu hình và an toàn database

Ứng dụng đọc cấu hình từ biến môi trường của process và không tự nạp file `.env`. Các biến được hỗ trợ gồm `APP_ENV`, `DATABASE_URL`, `COMI_AUTH_SECRET`, `COMI_PREVIEW_SECRET` và `COMI_UPLOAD_DIR`.

Trong development, nếu `DATABASE_URL` để trống, ứng dụng dùng database `Comi_Development` cục bộ với Windows Authentication. Không lưu credentials hoặc secret trong repository.

Khi khởi động, ứng dụng không tự chạy migration. Hãy xem xét migration và sao lưu database hiện có trước khi thay đổi schema. README này không xác nhận revision đang được áp dụng trên bất kỳ môi trường nào.

## Kiểm tra

Chạy lint:

```powershell
.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests
```

Chạy backend tests:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
```

Một số kiểm thử tích hợp database và trình duyệt cần SQL Server cục bộ và Microsoft Edge.

## Cấu trúc

- `backend/` — ứng dụng FastAPI, services, SQLAlchemy schema, Alembic migrations và tests.
- `frontend/` — giao diện tĩnh, JavaScript modules, CSS và tài nguyên cần khi chạy.
- `scripts/` — công cụ cài đặt, khởi động, phát triển và kiểm thử.
