import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
function giao_dien_trang_chu() {
  return `<section id="home-guide-banner" class="home-guide-banner card" hidden aria-live="polite"></section>
  <section class="home-hero-banner" aria-label="Gợi ý hôm nay">
    <div class="home-hero-content">
      <span class="home-hero-kicker">Cơm nhà mỗi ngày</span>
      <h1 id="welcome-title">Hôm nay mình ăn gì?</h1>
      <div class="home-hero-actions">
        <a href="#/menu?open=plan" class="home-hero-cta">Lập thực đơn</a>
        <a href="#/dishes" class="home-hero-sub-cta">Kho món ăn</a>
      </div>
    </div>
    <div class="home-hero-visual">
      <img src="/assets/dishes/thit-kho-tieu.jpg" alt="Món ăn gợi ý Comi" loading="lazy">
    </div>
  </section>
  <section class="home-budget-panel card">
    <div class="home-budget-item home-budget-primary" id="home-today-estimate-box">
      <span class="budget-label">Dự toán hôm nay</span>
      <div class="home-budget-value-row">
        <strong id="home-today-cost">—</strong>
        <span id="home-today-badge" class="home-budget-badge is-safe" hidden>Trong hạn mức</span>
      </div>
    </div>
    <div class="home-budget-item">
      <span class="budget-label">Mức tối đa mỗi ngày</span>
      <strong id="home-daily-budget">—</strong>
    </div>
    <div class="home-budget-item">
      <span class="budget-label">Ngân sách tuần</span>
      <strong id="home-budget">—</strong>
    </div>
    <p id="home-budget-status" role="status" class="home-budget-note"></p>
  </section>
  <div class="home-grid">
    <section class="home-menu-section">
      <div class="card-heading home-today-heading">
        <h2>Thực đơn hôm nay</h2>
        <a id="home-menu-action" class="home-stats-btn" href="#/menu" aria-label="Xem thực đơn tuần">
          <span>Xem thực đơn tuần</span>
          ${bieu_tuong('arrow')}
        </a>
      </div>
      <div id="home-today" role="status">Đang tải thực đơn hôm nay…</div>
    </section>
  </div>

  <!-- Đột phá 8: Liên thông sang Tủ lạnh -->
  <section class="home-feature-row home-feature-single">
    <a class="home-feature-card pantry-card" id="pantry-open" href="#/pantry">
      <span class="home-feature-icon-box">${bieu_tuong('fridge')}</span>
      <div class="home-feature-body">
        <strong>Tủ lạnh của bạn</strong>
        <span>Lưu đồ sẵn có để tìm món nấu ngay</span>
      </div>
      <span class="home-feature-arrow">${bieu_tuong('arrow')}</span>
    </a>
  </section>`;
}
export { giao_dien_trang_chu };
