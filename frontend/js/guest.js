import { icon } from './icons.js?v=20261130-recipe-icons-v1';

export function guestIntroduction() {
  return `<div class="guest-intro"><p class="guest-eyebrow">Trợ lý ăn uống &amp; đi chợ cho sinh viên</p><h1>Ăn uống gọn gàng.<br> <span>Nhẹ đầu mỗi tuần.</span></h1><p class="guest-description">Từ ngân sách tuần, dụng cụ phòng trọ và đồ sẵn trong tủ lạnh — Comi gợi ý thực đơn và tính sẵn danh sách đi chợ tiết kiệm cho bạn.</p><div class="guest-cta"><a class="auth-primary" href="#/register">Bắt đầu cùng Comi ${icon('arrow')}</a><a class="guest-text-link" href="#/profile">Tôi đã có tài khoản</a></div><div class="guest-points"><span>${icon('profile')} Linh hoạt theo số người ăn</span><span>${icon('menu')} Chủ động từng bữa ăn</span></div></div>`;
}
export function guestHome() {
  return `<section class="guest-hero">${guestIntroduction()}<section class="guest-journey" aria-labelledby="guest-journey-title"><div class="guest-journey-top">${icon('dishes')}<span>Một tuần cùng bạn</span></div><h2 id="guest-journey-title">Bắt đầu từ điều đơn giản.</h2><ol><li><span class="guest-step-icon">${icon('profile')}</span><div><h3>Thiết lập hồ sơ ăn uống</h3><p>Ngân sách, dụng cụ và chế độ ăn của bạn.</p></div></li><li><span class="guest-step-icon">${icon('menu')}</span><div><h3>Chọn những bữa muốn nấu</h3><p>Xem trước, đổi món phù hợp rồi xác nhận thực đơn.</p></div></li><li><span class="guest-step-icon">${icon('shopping')}</span><div><h3>Đi chợ có danh sách</h3><p>Theo dõi nguyên liệu cần mua và khoản tiền đã chi.</p></div></li></ol></section></section><footer class="guest-footer">Comi - Chăm chút bữa ăn theo cách của bạn.</footer>`;
}
export function guestAuthentication() {
  return '<div class="guest-auth-layout guest-auth-centered"><div class="guest-auth-column"><div id="authentication"></div></div></div>';
}
