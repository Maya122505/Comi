import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
function giao_dien_cai_dat() {
  return `${backHeading('Cài đặt', 'settings-back')}
    <section class="card app-settings-card" aria-label="Các mục cài đặt">
      <a class="app-settings-row" href="#/profile">
        <span class="app-settings-icon">${bieu_tuong('profile')}</span>
        <span><strong>Hồ sơ ăn uống</strong><small>Ngân sách, khẩu phần và chế độ ăn</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <a class="app-settings-row" href="#/room">
        <span class="app-settings-icon">${bieu_tuong('home')}</span>
        <span><strong>Phòng trọ dùng chung</strong><small>Xem thực đơn chung và chia tiền ở ghép</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <a class="app-settings-row" href="#/living-expenses">
        <span class="app-settings-icon">${bieu_tuong('book')}</span>
        <span><strong>Sổ chi tiêu sinh hoạt</strong><small>Ghi chép tiền điện nước, phòng trọ và chi tiêu tháng</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <a class="app-settings-row" href="#/guide">
        <span class="app-settings-icon">${bieu_tuong('dishes')}</span>
        <span><strong>Cẩm nang đi chợ &amp; Mẹo bếp</strong><small>Chọn đồ tươi, bảo quản tủ lạnh mini, mẹo nấu phòng trọ</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <button type="button" class="app-settings-row" id="settings-reminders">
        <span class="app-settings-icon">${bieu_tuong('bell')}</span>
        <span><strong>Nhắc nhở &amp; Lịch (.ics)</strong><small>Nhắc giờ đi chợ, nấu ăn và cảnh báo ngân sách</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </button>
      <button type="button" class="app-settings-row" id="settings-change-password">
        <span class="app-settings-icon">${bieu_tuong('settings')}</span>
        <span><strong>Đổi mật khẩu</strong><small>Cập nhật mật khẩu đăng nhập tài khoản</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </button>
      <a class="app-settings-row" href="#/feedback">
        <span class="app-settings-icon">${bieu_tuong('star')}</span>
        <span><strong>Góp ý &amp; Đánh giá</strong><small>Chấm sao và gửi nhận xét về Comi</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <a class="app-settings-row" href="#/about">
        <span class="app-settings-icon"><img src="/assets/brand.svg" width="22" height="22" alt=""></span>
        <span><strong>Về Comi</strong><small>Giới thiệu hệ thống và hướng dẫn sử dụng</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
    </section>`;
}
export { giao_dien_cai_dat };
