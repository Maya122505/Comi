import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261204-oop-v1';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261204-oop-v1';
function giao_dien_cai_dat() {
  return `${backHeading('Cài đặt', 'settings-back')}
    <section class="card app-settings-card" aria-label="Các mục cài đặt">
      <a class="app-settings-row" href="#/profile">
        <span class="app-settings-icon">${bieu_tuong('profile')}</span>
        <span><strong>Hồ sơ ăn uống</strong><small>Ngân sách, khẩu phần và chế độ ăn</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <a class="app-settings-row" href="#/feedback">
        <span class="app-settings-icon">${bieu_tuong('sparkle')}</span>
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
