import { rong } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { tieu_de_muc } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
function giao_dien_thuc_don() {
  return `${tieu_de_muc('Quản lý thực đơn')}
    <section class="card large-card">${rong('menu', 'Một tuần ăn uống có kế hoạch', 'Thực đơn theo ngày và tổng quan tuần sẽ hiển thị tại đây khi chức năng được mở.')}</section>`;
}
export { giao_dien_thuc_don };
