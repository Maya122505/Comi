<div align="center">

# Comi — Tự động Lập Thực đơn & Tối ưu Ngân sách cho Sinh viên

**Ứng dụng web hỗ trợ sinh viên tự nấu ăn lập thực đơn tuần theo ngân sách, dụng cụ bếp, chế độ ăn và nguyên liệu có sẵn trong tủ lạnh — kết nối liền mạch từ lên thực đơn, đi chợ theo đợt đến thống kê chi tiêu.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-comi--1.onrender.com-e01b24?style=for-the-badge)](https://comi-1.onrender.com/)
[![BA Specification](https://img.shields.io/badge/Tài%20liệu%20đặc%20tả-BA%20Specification-1f6feb?style=for-the-badge)](./ba-specification/)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Firestore](https://img.shields.io/badge/Cloud%20Firestore-Database-FFCA28?style=for-the-badge&logo=firebase&logoColor=black)](https://firebase.google.com/)
[![PWA](https://img.shields.io/badge/Frontend-HTML5%20%7C%20CSS3%20%7C%20ES%20Modules%20(PWA)-E34F26?style=for-the-badge)](#công-nghệ-sử-dụng)

[Trải nghiệm trực tiếp](https://comi-1.onrender.com/) · [Tài liệu đặc tả (BA)](./ba-specification/) · [Hướng dẫn sử dụng](#hướng-dẫn-sử-dụng-cho-người-mới) · [Tính năng chính](#tính-năng-chính) · [Cài đặt cục bộ](#cài-đặt--chạy-cục-bộ) · [Triển khai Production](#triển-khai-production-render--docker)

</div>

---

## Tổng quan

Đối với sinh viên ở trọ hoặc ký túc xá, tiền ăn là khoản chi thường xuyên lớn nhất nhưng lại khó kiểm soát do lịch học linh hoạt, bếp trọ hạn chế dụng cụ và chưa có kế hoạch mua sắm rõ ràng.

**Comi** kết nối toàn bộ quy trình tự nấu ăn hằng tuần trong một ứng dụng web gọn nhẹ (hỗ trợ cả điện thoại và máy tính):
- **Tự động đề xuất thực đơn tuần** thỏa mãn đồng thời ngân sách tuần, giới hạn chi mỗi ngày, dụng cụ nấu hiện có, chế độ ăn (mặn / chay trường / chay linh hoạt âm–dương lịch) và danh sách nguyên liệu cần tránh.
- **Tận dụng đồ có sẵn trong Tủ lạnh** để gợi ý món nấu ngay và tự động đối chiếu khi đi chợ.
- **Gom nguyên liệu đi chợ theo từng đợt mua**, theo dõi trạng thái (*Cần mua / Đã có đủ / Đã mua*), ước tính chia tiền cho nhóm ăn chung và thống kê thực chi theo tuần/tháng.
- **Trợ lý Comi nội bộ** hỗ trợ hỏi cách nấu, tìm món từ nguyên liệu sẵn có và tra cứu nhanh ngân sách/thực đơn ngay trong ứng dụng.

---

## Hướng dẫn sử dụng cho người mới

Bạn có thể truy cập trực tiếp bản đang chạy tại: **[https://comi-1.onrender.com/](https://comi-1.onrender.com/)** *(không cần cài đặt, tương thích tốt trên cả điện thoại và máy tính)*.

> **Lưu ý khi dùng bản Demo miễn phí trên Render:** Nếu hệ thống tạm nghỉ do không có truy cập trước đó, lần mở đầu tiên có thể mất khoảng 20–40 giây để khởi động lại.

### Quy trình 5 bước dành cho Sinh viên

| Bước | Màn hình | Thao tác thực hiện |
| :---: | --- | --- |
| **1** | **Đăng ký & Hồ sơ ăn uống** | Tạo tài khoản sinh viên, sau đó thiết lập nhanh **Ngân sách tuần**, **Số người ăn chung**, **Dụng cụ nấu hiện có** (nồi cơm điện, chảo, bếp từ...), **Chế độ ăn** và **Nguyên liệu cần tránh** (dị ứng / không muốn ăn). |
| **2** | **Tủ lạnh (Kho nguyên liệu)** | Thêm nhanh các nguyên liệu hoặc gia vị đang có sẵn ở phòng trọ. Comi sẽ gợi ý ngay các món *"Nấu được luôn"* hoặc *"Mua thêm 1–2 món"* để tránh lãng phí thực phẩm. |
| **3** | **Lập thực đơn tuần** | Chọn tuần cần lập theo 2 chế độ: **Lập nhanh** (3 bữa hoặc Trưa–Tối) hoặc **Lập theo từng bữa** (tùy chỉnh số món, loại món, cơm kèm, nấu gộp, ăn ngoài, thời gian nấu tối đa). Nhấn **Xem gợi ý**, đổi món tùy ý rồi nhấn **Lưu thực đơn**. |
| **4** | **Đi chợ theo đợt** | Từ thực đơn đã lưu, nhấn **Tạo chuyến đi chợ** và chọn các bữa muốn mua gộp. Khi đi chợ, đánh dấu nguyên liệu (*Cần mua / Đã có đủ / Đã mua*), sao chép nhanh danh sách kèm ước tính chia tiền (nếu nấu nhóm), sau đó **Ghi thực chi** sau khi thanh toán. |
| **5** | **Thống kê & Tiện ích** | Theo dõi tổng chi tiêu (**Đi chợ + Ăn ngoài**) theo biểu đồ tuần/tháng, mở **Trợ lý Comi** (nút chat góc dưới phải) để hỏi công thức hoặc tìm món, quản lý **Phòng trọ dùng chung**, xem **Cẩm nang đi chợ** hoặc **Đề xuất món ăn mới**. |

### Quy trình dành cho Quản trị viên

1. **Báo cáo tổng hợp (`#/admin`):** Theo dõi tổng ngân sách thực đơn, số sinh viên, kho món ăn, tiến độ duyệt đề xuất và xuất báo cáo Excel.
2. **Duyệt đề xuất món ăn (`#/admin/proposals`):** Xem xét công thức sinh viên gửi lên, chuẩn hóa nguyên liệu/dụng cụ và phê duyệt công khai hoặc từ chối kèm lý do (hỗ trợ xử lý trực tiếp hoặc hàng loạt qua Excel `.xlsx`).
3. **Quản lý Món ăn & Nguyên liệu (`#/admin/dishes`, `#/admin/ingredients`):** Thêm/sửa công thức theo phiên bản (không làm sai lệch thực đơn cũ đã chốt), cập nhật giá tham chiếu, hệ số quy đổi đơn vị và xuất/nhập hàng loạt qua tệp Excel/CSV.
4. **Góp ý & Đánh giá (`#/admin/feedback`):** Theo dõi phản hồi và xếp hạng (1–5 sao) từ sinh viên để cải thiện hệ thống.

---

## Tính năng chính

### Phân hệ Sinh viên
- **Hồ sơ ăn uống & Dinh dưỡng:** Cấu hình ngân sách tuần, số người ăn, dụng cụ, chế độ ăn (mặn, chay trường, chay linh hoạt theo ngày âm/dương), nguyên liệu dị ứng/không muốn ăn, công cụ tính BMI/TDEE, giá khu vực và theo dõi nước uống/cân nặng.
- **Tủ lạnh thông minh:** Lưu trữ nguyên liệu sẵn có, thêm nhanh bộ gia vị cơ bản, cảnh báo nguyên liệu sắp hết hạn, gợi ý món nấu ngay và trừ tủ lạnh sau khi nấu xong.
- **Lập & Điều chỉnh thực đơn tuần:** Tự động tìm tổ hợp món không trùng loại trong cùng bữa, đảm bảo trong hạn mức ngày & tuần; hỗ trợ đổi món, bỏ bữa, nấu gộp, ghi nhận ăn ngoài, dùng lại thực đơn tuần trước, chia sẻ mẫu cộng đồng và tự động đồng bộ danh sách đi chợ.
- **Đi chợ & Thống kê chi tiêu:** Chia nhiều đợt mua trong tuần, lọc trạng thái nguyên liệu, tự động tính khoản *Cần mua thêm*, gợi ý tra giá nhanh (BHX / WinMart), ghi nhận thực chi và biểu đồ cột chồng theo ngày/tuần/tháng.
- **Kho món ăn & Đề xuất món mới:** Tìm kiếm/lọc món theo loại món, mục tiêu dinh dưỡng, món yêu thích, món riêng; gửi đề xuất món mới (tự động quy đổi định lượng về 1 người, dùng riêng ngay khi đủ điều kiện) và nhận thông báo khi Quản trị viên duyệt.
- **Tiện ích mở rộng:** Trợ lý Comi nội bộ (không cần khóa API AI ngoài), Phòng trọ dùng chung (tạo/tham gia bằng mã mời), Cẩm nang đi chợ & Mẹo bếp, Nhắc nhở tự động & xuất tệp lịch `.ics`.

### Phân hệ Quản trị viên
- Quản lý kho món ăn theo **phiên bản công thức** (bảo toàn dữ liệu lịch sử).
- Quản lý nguyên liệu, nhóm nguyên liệu, giá tham chiếu, hệ số quy đổi đơn vị và điều chỉnh giá hàng loạt theo `%`.
- Kiểm duyệt đề xuất món ăn từ sinh viên (duyệt công khai / từ chối kèm lý do).
- Báo cáo tổng hợp theo kỳ (*Toàn thời gian / Tháng / Năm*) kèm xuất tệp Excel và quản lý đánh giá người dùng.

---

## Công nghệ sử dụng

| Thành phần | Công nghệ | Vai trò |
| --- | --- | --- |
| **Frontend** | HTML5, CSS3, JavaScript ES Modules, PWA (`manifest.webmanifest`, `sw.js`) | Giao diện responsive tối ưu cho cả Mobile và Desktop, không phụ thuộc framework nặng. |
| **Backend** | Python 3.13, FastAPI, Uvicorn | REST API hiệu năng cao, xử lý thuật toán lập thực đơn, định lượng (`Decimal`/`Fraction`), xác thực phiên và phân quyền. |
| **Cơ sở dữ liệu** | Cloud Firestore (`firebase-admin`) | Lưu trữ dữ liệu vận hành trên Production; vẫn giữ schema SQLAlchemy Core & Alembic cho môi trường SQL local lịch sử. |
| **OCR & Tài liệu** | RapidOCR, ONNX Runtime CPU, OpenPyXL | Hỗ trợ quét hóa đơn đi chợ và xuất/nhập dữ liệu Excel (`.xlsx`). |
| **Triển khai** | Docker, Render Web Service | Đóng gói gọn nhẹ từ `python:3.13-slim`, triển khai liên tục từ nhánh `master`. |

---

## Kiến trúc mã nguồn

Backend và Frontend được tổ chức đối xứng theo mô hình **Vai trò → Chức năng → Trách nhiệm**:

```text
Comi/
├── ba-specification/          # Tài liệu đặc tả phân tích & thiết kế hệ thống (BA Specification)
├── backend/
│   ├── app/
│   │   ├── khach/             # Đăng ký, đăng nhập, xác thực
│   │   ├── sinh_vien/         # Hồ sơ, tủ lạnh, lập thực đơn, đi chợ, thống kê, đề xuất món, phòng trọ...
│   │   ├── quan_tri_vien/     # Báo cáo, duyệt đề xuất, quản lý món ăn, nguyên liệu, đánh giá
│   │   ├── dung_chung/        # Dịch vụ xác thực, lưu trữ Firestore, tiện ích dùng chung
│   │   ├── models/            # Định nghĩa schema dữ liệu
│   │   └── main.py            # Điểm khởi chạy FastAPI & đăng ký routers
│   └── tests/                 # Bộ kiểm thử unit/API (pytest)
├── frontend/
│   ├── index.html             # Trang gốc SPA + PWA
│   ├── sw.js                  # Service Worker quản lý cache offline/static
│   ├── css/                   # Giao diện tách theo dung_chung/, khach/, sinh_vien/, quan_tri_vien/
│   └── js/                    # ES Modules chia đối xứng theo vai trò & chức năng (ung_dung.js điều hướng)
├── scripts/                   # Tiện ích khởi động và kiểm thử giao diện
├── Dockerfile                 # Cấu hình đóng gói container cho Production
├── requirements.firebase.txt  # Thư viện Python cho chế độ Firestore / Production
└── .env.example               # Mẫu cấu hình biến môi trường
```

---

## Cài đặt & Chạy cục bộ

### Yêu cầu môi trường
- **Python 3.13+**
- Tài khoản Firebase có **Cloud Firestore** và tệp khóa **Service Account JSON** *(chỉ lưu cục bộ, tuyệt đối không commit lên GitHub)*.

### Các bước thực hiện (Windows PowerShell)

**1. Clone dự án và tạo môi trường ảo**
```powershell
git clone https://github.com/Maya122505/Comi.git
cd Comi
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.firebase.txt
```

**2. Cấu hình biến môi trường và khởi động server**
```powershell
$env:COMI_STORAGE_BACKEND = 'firestore'
$env:GOOGLE_APPLICATION_CREDENTIALS = 'C:\duong-dan-toi\firebase-service-account.json'

# (Tùy chọn) Kiểm tra kết nối và index Firestore trước khi chạy
.\.venv\Scripts\python.exe -m backend.app.firestore_readiness

# Khởi động ứng dụng tại http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**3. Truy cập ứng dụng**
- **Giao diện web:** `http://127.0.0.1:8000`
- **Tài liệu API (Swagger UI):** `http://127.0.0.1:8000/api/docs` *(chỉ bật khi `APP_ENV` khác `production`)*

---

## Triển khai Production (Render + Docker)

Dự án đã có sẵn `Dockerfile` sử dụng `python:3.13-slim` và chạy mặc định ở chế độ `COMI_STORAGE_BACKEND=firestore` với `APP_ENV=production`.

Khi triển khai trên **Render Web Service**, cần cấu hình các biến môi trường sau trong **Environment** (xem mẫu tại `.env.example`):

| Biến môi trường | Bắt buộc | Mô tả |
| --- | :---: | --- |
| `COMI_STORAGE_BACKEND` | Có | Đặt giá trị `firestore` |
| `FIREBASE_PROJECT_ID` | Có | Mã dự án Firebase (ví dụ: `comi-production`) |
| `FIREBASE_CLIENT_EMAIL` | Có | Giá trị `client_email` từ Service Account JSON |
| `FIREBASE_PRIVATE_KEY` | Có | Giá trị `private_key` từ Service Account JSON (gồm cả `BEGIN/END PRIVATE KEY`) |
| `COMI_AUTH_SECRET` | Có | Chuỗi bí mật ký phiên đăng nhập (**tối thiểu 32 bytes**) |
| `COMI_PREVIEW_SECRET` | Có | Chuỗi bí mật ký dữ liệu xem trước thực đơn (**tối thiểu 32 bytes**) |

> **An toàn bảo mật:** Không lưu file Service Account JSON hay các khóa bí mật trong mã nguồn Git. Trên Render có thể dùng trực tiếp biến môi trường hoặc tải file JSON vào **Secret Files** (`/etc/secrets/firebase.json`) và trỏ qua `GOOGLE_APPLICATION_CREDENTIALS`.

---

## Kiểm thử & Chất lượng mã nguồn

```powershell
# Kiểm tra quy chuẩn mã nguồn Backend (Ruff)
ruff check backend/app backend/tests

# Chạy toàn bộ unit tests Backend (Pytest)
python -m pytest backend/tests -q
```

---

<div align="center">
  <sub>Phát triển cho đồ án tốt nghiệp: <em>“Phân tích và thiết kế hệ thống tự động lập thực đơn và tối ưu ngân sách cho sinh viên”</em>.</sub>
</div>
