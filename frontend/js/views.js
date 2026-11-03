import { icon } from './icons.js';

const empty = (symbol, title, copy) => `<div class="empty-state">${icon(symbol)}<h3>${title}</h3><p>${copy}</p></div>`;
const heading = (eyebrow, title, copy) => `<div class="page-heading"><p class="eyebrow">${eyebrow}</p><h1>${title}</h1><p>${copy}</p></div>`;

export const navigation = [
  { id: 'home', label: 'Trang chủ', symbol: 'home' },
  { id: 'menu', label: 'Thực đơn', symbol: 'menu' },
  { id: 'dishes', label: 'Món ăn', symbol: 'dishes' },
  { id: 'shopping', label: 'Đi chợ', symbol: 'shopping' },
  { id: 'profile', label: 'Hồ sơ', symbol: 'profile' },
];

export function homeView() {
  return `<section class="hero" aria-labelledby="welcome-title">
    <div class="hero-decoration" aria-hidden="true">${icon('dishes')}</div>
    <p class="hero-kicker">ĂN NGON · CHI TIÊU CHỦ ĐỘNG</p>
    <h1 id="welcome-title">Chào bạn, hôm nay ăn gì?</h1>
    <p>Một kế hoạch nhỏ cho những bữa ăn ngon và vừa túi tiền.</p>
    <div class="budget-panel"><span class="budget-label">NGÂN SÁCH HỒ SƠ / TUẦN</span>
      <strong id="home-budget">Ngân sách của bạn</strong>
      <p id="home-budget-status" role="status">Xem và cập nhật ngân sách trong Hồ sơ ăn uống.</p>
      <a class="hero-link" href="#/profile">Khám phá hồ sơ ăn uống ${icon('arrow')}</a>
    </div>
  </section>
  <div class="home-grid">
    <section class="card"><div class="card-heading"><h2>${icon('dishes')} Thực đơn hôm nay</h2><a class="soft-link" href="#/menu">Xem thực đơn ${icon('arrow')}</a></div>
      <div id="home-today" role="status">Đang tải thực đơn hôm nay…</div>
    </section>
    <section class="card"><div class="card-heading"><h2>${icon('bell')} Thông báo mới</h2></div>
      <div id="home-notifications"></div>
    </section>
  </div>
  <section class="card shopping-card"><h2>Thống kê chi tiêu</h2><p>Đối chiếu dự toán, ngân sách và các khoản đã ghi nhận theo tuần hoặc tháng.</p><a class="soft-link" href="#/statistics">Xem thống kê chi tiêu</a></section>
  <section class="explore-strip"><span class="explore-icon">${icon('dishes')}</span><div><h2>Cảm hứng cho bữa ăn mỗi ngày</h2><p>Công thức, nguyên liệu và cách chế biến trong cùng một nơi.</p></div><a href="#/dishes">Khám phá món ăn ${icon('arrow')}</a></section>`;
}

export function menuView() {
  return `${heading('KẾ HOẠCH BỮA ĂN', 'Thực đơn của bạn', 'Sắp xếp những bữa tự nấu phù hợp với lịch sinh hoạt.')}
    <section class="card large-card">${empty('menu', 'Một tuần ăn uống có kế hoạch', 'Thực đơn theo ngày và tổng quan tuần sẽ hiển thị tại đây khi chức năng được mở.')}</section>`;
}

export function dishesView() {
  return `${heading('CẢM HỨNG MỖI NGÀY', 'Món ăn', 'Tìm cảm hứng nấu nướng từ những công thức dành cho một người.')}
    <section class="card large-card">${empty('dishes', 'Góc công thức của bạn', 'Danh sách món ăn, công thức và món yêu thích sẽ có tại đây khi chức năng được mở.')}</section>`;
}

export function shoppingView() {
  return `${heading('CHUẨN BỊ CHO BỮA ĂN', 'Đi chợ', 'Nguyên liệu cần mua được tổng hợp từ thực đơn đã xác nhận.')}
    <section class="card large-card">${empty('shopping', 'Đi chợ theo kế hoạch', 'Các đợt mua, danh sách nguyên liệu và thực chi sẽ hiển thị tại đây khi chức năng được mở.')}</section>`;
}

export function profileView() {
  const items = [
    ['menu', 'Ngân sách mỗi tuần', 'Mức chi dự kiến cho các bữa tự nấu.'],
    ['dishes', 'Dụng cụ nấu nướng', 'Những dụng cụ bạn có thể sử dụng.'],
    ['profile', 'Chế độ ăn', 'Chế độ ăn và những ngày ăn chay của bạn.'],
    ['shopping', 'Nguyên liệu cần tránh', 'Khai báo riêng nguyên liệu dị ứng và không muốn ăn.'],
  ];
  return `${heading('DÀNH RIÊNG CHO BẠN', 'Hồ sơ ăn uống', 'Những lựa chọn cá nhân làm cơ sở cho kế hoạch bữa ăn.')}
    <div class="profile-grid">${items.map(([symbol, title, copy]) => `<section class="card profile-card"><span class="profile-icon">${icon(symbol)}</span><h2>${title}</h2><p>${copy}</p><span class="pending-label">Chức năng chưa mở</span></section>`).join('')}</div>`;
}

export const views = { home: homeView, menu: menuView, dishes: dishesView, shopping: shoppingView, profile: profileView };
