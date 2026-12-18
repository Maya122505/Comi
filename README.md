# Comi — Hệ thống Tự động Lập Thực đơn và Tối ưu Ngân sách cho Sinh viên

Comi là ứng dụng web hỗ trợ sinh viên tự nấu ăn lập thực đơn tuần theo ràng buộc ngân sách, dụng cụ nấu nướng, chế độ ăn và nguyên liệu sẵn có trong Tủ lạnh; đồng thời tổng hợp danh sách đi chợ theo đợt, theo dõi thực chi và cung cấp bộ công cụ quản trị danh mục, kiểm duyệt đề xuất món ăn và báo cáo tổng hợp cho Quản trị viên.

## Tổng quan quy mô hệ thống (cập nhật 15/12/2026)

- **Cơ sở dữ liệu:** 45 bảng nghiệp vụ / 254 cột (SQLAlchemy Core trong `backend/app/models/schema.py`), 27 bản Alembic migrations (revision mới nhất: `20261215_0027`).
- **Backend:** FastAPI với 22 routers, 124 API paths / 139 endpoints; hỗ trợ nén `GZipMiddleware`, security headers, fail-fast secret trên production (`COMI_AUTH_SECRET`, `COMI_PREVIEW_SECRET` >= 32 bytes) và `Cache-Control` cho tài nguyên tĩnh.
- **Frontend:** HTML5, CSS3 (6 file CSS) và JavaScript ES Modules thuần (53 file JS) kèm PWA (`manifest.webmanifest`, `sw.js`), thiết kế responsive tối ưu cho di động (Sinh viên) và máy tính (Quản trị viên).

## Chức năng chính

### Sinh viên
- **Tài khoản & Hồ sơ ăn uống:** Đăng ký/đăng nhập, thiết lập nhanh hoặc cấu hình ngân sách tuần, số người ăn chung, dụng cụ nấu nướng, chế độ ăn (Ăn bình thường, Ăn chay trường, Ăn chay linh hoạt theo lịch âm/dương) và nguyên liệu cần tránh (dị ứng / không muốn ăn).
- **Quản lý Tủ lạnh (Kho nguyên liệu):** Lưu nguyên liệu sẵn có, thêm nhanh gia vị & gạo cơ bản, gợi ý món phù hợp và áp dụng trực tiếp vào bữa ăn chưa nấu; hiển thị gợi ý *Trong Kho* khi đi chợ, còn *Đã có đủ* do người dùng xác nhận; sau khi đánh dấu đã nấu, có thao tác chọn nguyên liệu đã hết.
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
- **Kho mã nguồn & Auto-deploy:** `https://github.com/Maya122505/Comi` (nhánh `master`; Auto-Deploy phụ thuộc cài đặt của service trên Render, chưa kiểm tra Dashboard trong lượt dọn 03/12/2026).
- **Cấu hình container (`Dockerfile`):**
  - Base image `python:3.13-slim`, cài `msodbcsql18` (Microsoft ODBC Driver 18 for SQL Server) và `requirements.txt`.
  - Chạy `APP_ENV=production` với lệnh:
    `uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'`
- **Cấu hình biến môi trường trên Render:**
  - `DATABASE_URL`, `COMI_AUTH_SECRET`, `COMI_PREVIEW_SECRET`, `COMI_UPLOAD_DIR` được cấu hình trực tiếp trong Render Dashboard (không lưu secret trong Git).
- **Duy trì trạng thái hoạt động (Render Free):**
  - `GET /api/health` chỉ kiểm tra tiến trình còn hoạt động, không kiểm tra Database. Cấu hình cron ping và gói dịch vụ hiện tại chưa được xác minh trong lượt này; không bảo đảm thời gian tải dữ liệu nghiệp vụ.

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

- `backend/` — ứng dụng FastAPI (`app/khach/`, `app/sinh_vien/`, `app/quan_tri_vien/`, `app/dung_chung/`, `app/models/schema.py`), Alembic migrations và `tests/`.
- `frontend/` — giao diện tĩnh (`index.html`, `css/`, `js/`, `assets/`).
- `scripts/` — script cài đặt, khởi động và kiểm thử tích hợp.
- `docs/system-handover/` — **bộ tài liệu kỹ thuật & bàn giao hệ thống đầy đủ** (`01`–`14`: tổng quan, cấu trúc, Frontend, Backend, API, CSDL, luồng nghiệp vụ, cấu hình, danh mục tính năng, kiểm thử và hướng dẫn tiếp nhận).
- `docs/dac-ta-man-hinh/` & `docs/ui-ux/` — tài liệu đặc tả màn hình và giao diện người dùng.

## Trạng thái sau rà soát 03/12/2026

[Code] Quy mô trên lấy từ source và OpenAPI, không phải truy vấn DB live. Frontend giữ phiên còn hạn và dữ liệu GET sinh viên trong RAM của tab; mutation liên quan hoặc F5 làm mới dữ liệu. API backend vẫn xác thực request.

Chi tiết dọn code, tài liệu, kiểm thử và giới hạn ở `docs/system-handover/CLEANUP_REPORT.md`. `docs/` và các tài liệu Markdown ngoài README gốc đang bị .gitignore, nên bản tài liệu cục bộ không tự lên GitHub khi push code.

## Hướng dẫn đọc source cho sinh viên

[Code — 04/12/2026] Backend và frontend chia theo **vai trò → chức năng → trách nhiệm**. Ví dụ tìm quản lý nguyên liệu của quản trị viên ở cùng nhóm tên trên cả hai phía:

```text
backend/app/quan_tri_vien/quan_ly_nguyen_lieu/
  dinh_tuyen.py     Nhận request, kiểm tra quyền, mở transaction
  dich_vu.py        DichVuNguyenLieu: xử lý nghiệp vụ và truy vấn

frontend/js/quan_tri_vien/quan_ly_nguyen_lieu/
  giao_dien.js      Tạo cấu trúc màn hình
  trang.js          TrangQuanLyNguyenLieu: dữ liệu, sự kiện, hiển thị
```

| Muốn tìm | Thư mục dưới `backend/app/` và `frontend/js/` |
|---|---|
| Đăng ký, đăng nhập | `khach/xac_thuc/` (dịch vụ xác thực dùng chung ở backend `dung_chung/xac_thuc/`) |
| Hồ sơ, lập thực đơn, thực đơn | `sinh_vien/ho_so/`, `sinh_vien/lap_thuc_don/`, `sinh_vien/thuc_don/` |
| Đi chợ, thống kê | `sinh_vien/di_cho/`, `sinh_vien/thong_ke/` |
| Kho nguyên liệu, kho món, đề xuất | `sinh_vien/kho_nguyen_lieu/`, `sinh_vien/kho_mon_an/`, `sinh_vien/de_xuat_mon/` |
| Quản lý món và nguyên liệu | `quan_tri_vien/quan_ly_mon_an/`, `quan_tri_vien/quan_ly_nguyen_lieu/` |
| Duyệt đề xuất, báo cáo | `quan_tri_vien/duyet_de_xuat/`, `quan_tri_vien/bao_cao/` |
| Đánh giá | `sinh_vien/danh_gia/` và `quan_tri_vien/danh_gia/`; backend dùng chung `DichVuDanhGia` |
| Phần nhiều chức năng cùng dùng | `dung_chung/` |

Frontend còn có `trang_chu`, `cai_dat`, `gioi_thieu` trong `sinh_vien/`. CSS chia thành `khach/`, `sinh_vien/`, `quan_tri_vien/` và `dung_chung/`.

### Nên đọc theo thứ tự nào?

1. Đọc `frontend/js/ung_dung.js` để biết đường dẫn màn hình gọi module nào; đọc `backend/app/main.py` để biết router được đăng ký ở đâu.
2. Bắt đầu với `sinh_vien/thong_ke/trang.js` và `backend/app/sinh_vien/thong_ke/dinh_tuyen.py`. Đây là luồng đọc dữ liệu: sự kiện trên trang → yêu cầu API → xác thực → dịch vụ thống kê → trả kết quả → hiển thị.
3. Đọc `backend/app/sinh_vien/thong_ke/dich_vu.py`: `DichVuThongKe(ket_noi)` giữ connection trong `self.ket_noi`; method `theo_tuan(...)` và `theo_thang(...)` xử lý hai trường hợp.
4. Sau đó đọc Hồ sơ hoặc Đi chợ để hiểu thao tác lưu. Router dùng `lay_phien(..., write=True)` trước khi gọi dịch vụ ghi; không bỏ kiểm tra này khi thêm tính năng.
5. Đọc Lập thực đơn sau cùng: phần này có nhiều ràng buộc ngân sách, định lượng, loại món và snapshot nên vốn phức tạp hơn màn hình đọc dữ liệu.

### Class và tên tệp có ý nghĩa gì?

`DichVu...` là class backend của một nhóm nghiệp vụ. Dịch vụ cần DB nhận connection từ router, dùng chung transaction cho các bước liên quan. Helper tính toán có thể dùng staticmethod; không cần tạo nhiều tầng kế thừa.

`Trang...` là class frontend giữ dữ liệu và các thao tác của một màn hình. `constructor` nhận vùng chứa/tham số, `khoi_tao()` gắn sự kiện và nạp dữ liệu. Hàm `khoi_tao_*` tạo instance để bộ điều hướng gọi thuận tiện. `giao_dien.js` tách phần dựng bố cục khi cần; những phần như đổi món/công thức/ăn ngoài có tệp riêng trong chức năng Thực đơn.

Tên thư mục, class và nhiều tên nội bộ đã dùng tiếng Việt không dấu. Tên API, trường JSON, DTO, CSS/DOM và từ khóa của Python/JavaScript giữ tương thích; một số biến cục bộ tiếng Anh vẫn còn. Không đổi tên cột DB hoặc dùng số thực float thay Decimal/Fraction để làm code trông ngắn hơn.

`backend/app/services/recipe_content.py` còn lại để migration 0020 import được hàm cũ. Các giá trị `__module__` trỏ về router cũ trong DTO dùng để giữ tên schema OpenAPI, không phải file runtime bị quên chuyển.

### Dữ liệu và kiểm thử

API thật vẫn do FastAPI xử lý và truy vấn SQL Server. Chỉ bài kiểm thử giao diện mới dùng API fixture để không ghi dữ liệu thật. Bộ nhớ GET nằm trong tab, chuyển màn dùng lại, thao tác ghi liên quan hoặc F5 làm mới; backend vẫn kiểm tra phiên/quyền.

Chạy kiểm thử backend bằng các lệnh ở trên. Kiểm thử màn hình bằng `.venv/Scripts/python.exe scripts/test_refactor_giao_dien.py` (cần Playwright và Microsoft Edge); bài này không nối SQL. Bản đồ đường dẫn cho công cụ nằm ở `scripts/ban_do_ma_nguon.json`.

Chi tiết refactor ở `docs/system-handover/REFACTOR_REPORT.md`. README này được Git theo dõi; thư mục docs hiện vẫn bị ignore theo cấu hình sẵn có.

## Cỡ chữ giao diện

Cỡ chữ dùng chung khai báo trong `frontend/css/dung_chung/khung_ung_dung.css`, áp dụng theo cấp nội dung trong `chu_va_bieu_mau.css`: nội dung/ô nhập 17 px, chú thích 15 px, tiêu đề 18–24 px. Không thu nhỏ chữ theo chiều rộng điện thoại. Kiểm tra ảnh và chữ bằng `scripts/test_co_chu_giao_dien.py --moc sau --rong 320 390 768 1440` (Edge, API fixture; không SQL).
