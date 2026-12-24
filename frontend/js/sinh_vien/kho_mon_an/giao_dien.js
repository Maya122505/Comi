import { rong } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { tieu_de_muc } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
function giao_dien_kho_mon() {
  return `${tieu_de_muc('Quản lý ngân hàng món ăn')}
    <section class="card large-card">${rong('dishes', 'Góc công thức của bạn', 'Xem kho món ăn, công thức và gửi đề xuất món mới.')}</section>`;
}
export { giao_dien_kho_mon };
