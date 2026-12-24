import { rong } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { tieu_de_muc } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
function giao_dien_di_cho() {
  return `${tieu_de_muc('Tổng hợp danh sách đi chợ')}
    <section class="card large-card">${rong('shopping', 'Đi chợ theo kế hoạch', 'Các đợt mua, danh sách nguyên liệu và thực chi sẽ hiển thị tại đây khi chức năng được mở.')}</section>`;
}
export { giao_dien_di_cho };
