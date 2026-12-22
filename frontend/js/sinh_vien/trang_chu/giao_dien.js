import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261222-hero-recipe-ui';
function giao_dien_trang_chu() {
  return `<header class="home-intro">
    <div class="home-intro-left">
      <h1 id="welcome-title">Hôm nay mình ăn gì?</h1>
    </div>
  </header>
  <section id="home-guide-banner" class="home-guide-banner card" hidden aria-live="polite"></section>
  <section class="home-hero-banner" aria-label="Gợi ý hôm nay">
    <div class="home-hero-content">
      <span class="home-hero-kicker">Cơm nhà mỗi ngày</span>
      <h2>Nấu ngon, đủ chất, vừa túi tiền</h2>
      <div class="home-hero-actions">
        <a href="#/menu?open=plan" class="home-hero-cta">Lập thực đơn</a>
        <a href="#/dishes" class="home-hero-sub-cta">Kho món</a>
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

  <!-- Đột phá 8: Dùng đồ sẵn trong tủ lạnh (liên thông thực đơn & đi chợ) -->
  <section class="home-feature-row home-feature-single">
    <button type="button" class="home-feature-card pantry-card" id="pantry-open">
      <span class="home-feature-icon-box">${bieu_tuong('fridge')}</span>
      <div class="home-feature-body">
        <strong>Dùng đồ sẵn trong tủ lạnh</strong>
        <span>Tìm món từ nguyên liệu sẵn có</span>
      </div>
      <span class="home-feature-arrow">${bieu_tuong('arrow')}</span>
    </button>
  </section>

  <!-- Đột phá 8: Popup Dùng đồ sẵn trong tủ lạnh -->
  <dialog class="profile-dialog pantry-dialog" id="pantry-dialog">
    <div class="student-dialog-frame pantry-dialog-inner">
      <div class="student-dialog-header pantry-dialog-header">
        <div class="pantry-dialog-title-group">
          <span class="pantry-dialog-icon">${bieu_tuong('fridge')}</span>
          <h2>Dùng đồ sẵn trong tủ lạnh</h2>
        </div>
        <button type="button" class="student-dialog-close pantry-close" id="pantry-close" aria-label="Đóng cửa sổ">${bieu_tuong('close', 'feature-icon')}</button>
      </div>
      <div class="student-dialog-body">
        <p class="pantry-hint">Lưu nguyên liệu còn sẵn (đồ quê gửi, đồ dư trong tủ lạnh) để Comi ưu tiên gợi ý món khi lập thực đơn:</p>
        <div class="pantry-actions">
          <button type="button" class="auth-primary" id="pantry-search">Tìm món phù hợp</button>
        </div>
        <div class="pantry-results" id="pantry-results" hidden>
          <div class="pantry-results-head">
            <p class="pantry-results-title">Món phù hợp từ kho Comi:</p>
            <button type="button" class="pantry-results-close" id="pantry-results-close">Thu gọn</button>
          </div>
          <div id="pantry-results-list"></div>
        </div>
      </div>
    </div>
  </dialog>`;
}
export { giao_dien_trang_chu };
