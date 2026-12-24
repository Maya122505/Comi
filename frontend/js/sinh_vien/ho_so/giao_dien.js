import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
function giao_dien_ho_so() {
  const cac_muc = [
    ['menu', 'Ngân sách mỗi tuần', 'Mức chi dự kiến cho các bữa tự nấu.'],
    ['dishes', 'Dụng cụ nấu nướng', 'Những dụng cụ bạn có thể sử dụng.'],
    ['profile', 'Chế độ ăn', 'Chế độ ăn và những ngày ăn chay của bạn.'],
    ['shopping', 'Nguyên liệu cần tránh', 'Khai báo riêng nguyên liệu dị ứng và không muốn ăn.'],
  ];
  return `${backHeading('Quản lý hồ sơ ăn uống', 'profile-back')}
    <div class="profile-grid">${cac_muc.map(([ky_hieu, tieu_de, copy]) => `<section class="card profile-card"><span class="profile-icon">${bieu_tuong(ky_hieu)}</span><h2>${tieu_de}</h2><p>${copy}</p><span class="pending-label">Chức năng chưa mở</span></section>`).join('')}</div>`;
}
export { giao_dien_ho_so };
