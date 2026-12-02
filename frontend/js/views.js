import { icon } from './icons.js?v=20261130-recipe-icons-v1';
import { profileRequest, showNextStepPrompt } from './api.js?v=20261202-student-data-v1';
import { getDishPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { arrangeDialog, renderRecipeContent } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { enhanceSelect } from './custom-select.js?v=20261130-dropdown-label-fix-v1';

const empty = (symbol, title, copy) => `<div class="empty-state">${icon(symbol)}<h3>${title}</h3><p>${copy}</p></div>`;
const heading = title => `<div class="page-heading"><h1>${title}</h1></div>`;
const backHeading = (title, id) => `<div class="page-heading">
  <div class="heading-title-group">
    <a id="${id}" class="stats-back-btn" href="#/home" aria-label="Quay lại" title="Quay lại">
      <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5m7 7-7-7 7-7"/></svg>
    </a>
    <h1>${title}</h1>
  </div>
</div>`;

export const navigation = [
  { id: 'home', label: 'Hôm nay', symbol: 'home' },
  { id: 'menu', label: 'Thực đơn', symbol: 'menu' },
  { id: 'pantry', label: 'Tủ lạnh', symbol: 'fridge' },
  { id: 'shopping', label: 'Đi chợ', symbol: 'shopping' },
  { id: 'dishes', label: 'Món ăn', symbol: 'dishes' },
  { id: 'statistics', label: 'Thống kê', symbol: 'chart' },
  { id: 'profile', label: 'Hồ sơ', symbol: 'profile' },
];

export function homeView() {
  return `<header class="home-intro">
    <div class="home-intro-left">
      <h1 id="welcome-title">Hôm nay mình ăn gì?</h1>
    </div>
  </header>
  <section id="home-guide-banner" class="home-guide-banner card" hidden aria-live="polite"></section>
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
          ${icon('arrow')}
        </a>
      </div>
      <div id="home-today" role="status">Đang tải thực đơn hôm nay…</div>
    </section>
  </div>

  <!-- Đột phá 8: Dùng đồ sẵn trong tủ lạnh (liên thông thực đơn & đi chợ) -->
  <section class="home-feature-row home-feature-single">
    <button type="button" class="home-feature-card pantry-card" id="pantry-open">
      <span class="home-feature-icon-box">${icon('fridge')}</span>
      <div class="home-feature-body">
        <strong>Dùng đồ sẵn trong tủ lạnh</strong>
        <span>Chọn nguyên liệu sẵn có để tìm món và thay thế bữa hôm nay</span>
      </div>
      <span class="home-feature-arrow">${icon('arrow')}</span>
    </button>
  </section>

  <!-- Đột phá 8: Popup Dùng đồ sẵn trong tủ lạnh -->
  <dialog class="pantry-dialog" id="pantry-dialog">
    <div class="pantry-dialog-inner">
      <div class="pantry-dialog-header">
        <div class="pantry-dialog-title-group">
          <span class="pantry-dialog-icon">${icon('fridge')}</span>
          <h2>Dùng đồ sẵn trong tủ lạnh</h2>
        </div>
        <button type="button" class="pantry-close" id="pantry-close" aria-label="Đóng">✕</button>
      </div>
      <p class="pantry-hint">Lưu nguyên liệu còn sẵn (đồ quê gửi, đồ dư trong tủ lạnh) để Comi ưu tiên gợi ý món khi lập thực đơn:</p>
      <div class="pantry-actions">
        <button type="button" class="auth-primary" id="pantry-search">Tìm món phù hợp</button>
      </div>
      <div class="pantry-results" id="pantry-results" hidden>
        <p class="pantry-results-title">Món phù hợp từ kho Comi:</p>
        <div id="pantry-results-list"></div>
      </div>
    </div>
  </dialog>`;
}

export function menuView() {
  return `${heading('Quản lý thực đơn')}
    <section class="card large-card">${empty('menu', 'Một tuần ăn uống có kế hoạch', 'Thực đơn theo ngày và tổng quan tuần sẽ hiển thị tại đây khi chức năng được mở.')}</section>`;
}

export function dishesView() {
  return `${heading('Quản lý ngân hàng món ăn')}
    <section class="card large-card">${empty('dishes', 'Góc công thức của bạn', 'Xem kho món ăn, công thức và gửi đề xuất món mới.')}</section>`;
}

export function shoppingView() {
  return `${heading('Tổng hợp danh sách đi chợ')}
    <section class="card large-card">${empty('shopping', 'Đi chợ theo kế hoạch', 'Các đợt mua, danh sách nguyên liệu và thực chi sẽ hiển thị tại đây khi chức năng được mở.')}</section>`;
}

export function profileView() {
  const items = [
    ['menu', 'Ngân sách mỗi tuần', 'Mức chi dự kiến cho các bữa tự nấu.'],
    ['dishes', 'Dụng cụ nấu nướng', 'Những dụng cụ bạn có thể sử dụng.'],
    ['profile', 'Chế độ ăn', 'Chế độ ăn và những ngày ăn chay của bạn.'],
    ['shopping', 'Nguyên liệu cần tránh', 'Khai báo riêng nguyên liệu dị ứng và không muốn ăn.'],
  ];
  return `${backHeading('Quản lý hồ sơ ăn uống', 'profile-back')}
    <div class="profile-grid">${items.map(([symbol, title, copy]) => `<section class="card profile-card"><span class="profile-icon">${icon(symbol)}</span><h2>${title}</h2><p>${copy}</p><span class="pending-label">Chức năng chưa mở</span></section>`).join('')}</div>`;
}

export function pantryView() {
  return `<div class="page-heading"><h1>Kho nguyên liệu</h1></div>
  <div class="pantry-page-card">
    <section class="card pantry-section pantry-catalog-add" aria-labelledby="pantry-add-title">
      <h2 id="pantry-add-title"><label for="pantry-catalog-input">Thêm nguyên liệu</label></h2>
      <p class="auth-copy" id="pantry-add-help">Tìm tên rồi chọn nguyên liệu bạn đang có.</p>
      <input type="search" class="pantry-input" id="pantry-catalog-input" placeholder="Ví dụ: trứng, thịt, cải…" aria-describedby="pantry-add-help" autocomplete="off">
      <div id="pantry-catalog-results" class="pantry-catalog-results" aria-live="polite"></div>
      <button type="button" class="auth-secondary" id="pantry-seed-basics">+ Thêm gia vị &amp; gạo</button>
    </section>
    <section class="card pantry-section pantry-saved-section" aria-labelledby="pantry-saved-title">
      <div class="pantry-saved-head">
        <h2 id="pantry-saved-title">Nguyên liệu đang có <span class="pantry-total-count"><span id="pantry-saved-count">0</span></span></h2>
      </div>
      <div id="pantry-saved-chips" class="pantry-saved-chips">Đang tải nguyên liệu…</div>
    </section>
    <section class="card pantry-section pantry-suggestions-card" aria-labelledby="pantry-suggestions-title">
      <div class="pantry-match-head">
        <div>
          <h2 id="pantry-suggestions-title">Hôm nay nấu gì?</h2>
          <p class="auth-copy">Tìm món phù hợp với nguyên liệu trong Kho.</p>
        </div>
        <button type="button" class="auth-primary" id="pantry-search">Gợi ý món</button>
      </div>
      <div id="pantry-results" class="pantry-results" hidden>
        <div class="pantry-results-head">
          <h3>Món phù hợp</h3>
          <button type="button" class="pantry-results-close" id="pantry-results-close">Thu gọn</button>
        </div>
        <div id="pantry-results-list" class="pantry-results-list"></div>
      </div>
    </section>
  </div>`;
}

function feedbackView() {
  return `${backHeading('Góp ý & Đánh giá', 'feedback-back')}
    <section class="card app-feedback-card" aria-label="Góp ý và đánh giá ứng dụng">
      <form id="app-feedback-form" class="app-feedback-form">
        <fieldset disabled>
          <legend>Trải nghiệm của bạn với Comi</legend>
          <div class="feedback-stars">
            ${[1, 2, 3, 4, 5].map(value => `<label><input type="radio" name="soSao" value="${value}" required aria-label="${value} sao"><span aria-hidden="true">★</span></label>`).join('')}
          </div>
          <label>Góp ý (không bắt buộc)
            <textarea name="noiDung" rows="3" maxlength="500" placeholder="Comi có thể cải thiện điều gì?"></textarea>
          </label>
          <button type="submit" class="auth-primary">Lưu đánh giá</button>
        </fieldset>
        <p role="status"></p>
      </form>
    </section>`;
}

function aboutView() {
  return `${backHeading('Về Comi', 'about-back')}
    <section class="card app-about-card" aria-label="Giới thiệu hệ thống Comi">
      <div class="app-about-hero">
        <span class="app-about-logo"><img src="/assets/brand.svg" width="32" height="32" alt=""></span>
        <div>
          <h2>Comi — Trợ lý bữa ăn cho sinh viên</h2>
          <p>Comi giúp bạn tự động lập thực đơn theo tuần phù hợp với ngân sách, khẩu phần, dụng cụ bếp và chế độ ăn cá nhân, đồng thời tổng hợp danh sách đi chợ và theo dõi chi tiêu ăn uống hằng ngày.</p>
        </div>
      </div>
    </section>
    <section class="card app-about-card" aria-label="Hướng dẫn sử dụng nhanh">
      <h2>Cách sử dụng Comi</h2>
      <ol class="app-about-steps">
        <li>
          <span class="app-about-step-num" aria-hidden="true">1</span>
          <div><strong>Thiết lập Hồ sơ</strong><p>Chọn ngân sách tuần, số người ăn, chế độ ăn, dụng cụ bếp, nguyên liệu cần tránh và đồ đang có sẵn (nếu có) để Comi gợi ý đúng nhu cầu.</p></div>
        </li>
        <li>
          <span class="app-about-step-num" aria-hidden="true">2</span>
          <div><strong>Cập nhật Tủ lạnh</strong><p>Lưu các nguyên liệu đang có trong <em>Tủ lạnh</em> để xem món nấu được ngay, đổi nhanh cho bữa hôm nay và tự động trừ khi đi chợ.</p></div>
        </li>
        <li>
          <span class="app-about-step-num" aria-hidden="true">3</span>
          <div><strong>Lập Thực đơn tuần</strong><p>Vào <em>Thực đơn</em>, chọn ngày và các bữa muốn nấu (tích <em>Món dùng nguyên liệu có sẵn</em> nếu muốn ưu tiên đồ trong tủ), đổi món tùy ý rồi lưu.</p></div>
        </li>
        <li>
          <span class="app-about-step-num" aria-hidden="true">4</span>
          <div><strong>Đi chợ &amp; Xem Thống kê</strong><p>Theo dõi danh sách cần mua ở mục <em>Đi chợ</em>, tích <em>Đã có</em> hoặc <em>Đã mua</em> để cập nhật số tiền, ghi nhận thực chi và xem báo cáo tại <em>Thống kê</em>.</p></div>
        </li>
      </ol>
    </section>`;
}

function settingsView() {
  return `${backHeading('Cài đặt', 'settings-back')}
    <section class="card app-settings-card" aria-label="Các mục cài đặt">
      <a class="app-settings-row" href="#/profile">
        <span class="app-settings-icon">${icon('profile')}</span>
        <span><strong>Hồ sơ ăn uống</strong><small>Ngân sách, khẩu phần và chế độ ăn</small></span>
        <span class="app-settings-chevron" aria-hidden="true">›</span>
      </a>
      <a class="app-settings-row" href="#/feedback">
        <span class="app-settings-icon">${icon('sparkle')}</span>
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

export const views = { home: homeView, menu: menuView, pantry: pantryView, dishes: dishesView, shopping: shoppingView, profile: profileView, settings: settingsView, feedback: feedbackView, about: aboutView };

// ─── Dữ liệu Dùng đồ sẵn trong Kho (Đột phá 8) ───
const PANTRY_KEYWORDS = [
  'Trứng', 'Đậu phụ', 'Thịt', 'Cá', 'Gà', 'Tôm', 'Cà chua',
  'Rau muống', 'Bắp cải', 'Cải', 'Cà rốt', 'Khoai tây', 'Bí đỏ', 'Khổ qua', 'Nấm',
];

export function initHomeFeatures(root, session = null, params = new URLSearchParams()) {
  // ─── Đột phá 8: Dùng đồ sẵn trong Kho — kết nối trực tiếp kho món thật của Comi ───
  const pantryDialog = root.querySelector('#pantry-dialog');
  const pantryOpen = root.querySelector('#pantry-open');
  const pantryCloseBtn = root.querySelector('#pantry-close');
  const pantryInput = root.querySelector('#pantry-input');
  const pantryChips = root.querySelector('#pantry-chips');
  const pantryAddCustom = root.querySelector('#pantry-add-custom');
  const pantrySearch = root.querySelector('#pantry-search');
  const pantryResultsEl = root.querySelector('#pantry-results');
  const pantryResultsList = root.querySelector('#pantry-results-list');
  const pantryResultsClose = root.querySelector('#pantry-results-close');
  if (pantryResultsClose && pantryResultsEl) {
    pantryResultsClose.onclick = () => {
      pantryResultsEl.hidden = true;
    };
  }
  const pantrySavedChips = root.querySelector('#pantry-saved-chips');
  const pantrySavedCount = root.querySelector('#pantry-saved-count');
  const pantryCatalogInput = root.querySelector('#pantry-catalog-input');
  const pantryCatalogResults = root.querySelector('#pantry-catalog-results');
  const pantryCardBody = root.querySelector('#pantry-open .home-feature-body span');
  let selected = new Set();
  let savedPantry = [];
  const openPantryGroups = new Set();
  const setupMode = params.get('setup') === '1' && Boolean(root.querySelector('.pantry-page-card'));
  let setupPending = 0;
  let setupLoaded = false;
  let setupStatus, setupContinue;
  if (setupMode) {
    const card = root.querySelector('.pantry-page-card');
    card.classList.add('is-setup');
    card.querySelector('.pantry-suggestions-card').hidden = true;
    const heading = root.querySelector('.page-heading h1');
    if (heading) heading.textContent = 'Thêm nguyên liệu sẵn có';
    const intro = document.createElement('p');
    intro.className = 'card pantry-setup-intro';
    intro.textContent = 'Tìm và lưu những nguyên liệu bạn đang có. Không cần nhập số lượng; Comi sẽ coi là đủ khi tính tiền cần mua thêm.';
    card.prepend(intro);
    const footer = document.createElement('div');
    footer.className = 'card pantry-setup-footer';
    footer.innerHTML = '<p role="status" aria-live="polite"></p><button type="button" class="auth-primary" disabled>Xong, lập thực đơn</button>';
    setupStatus = footer.querySelector('p');
    setupContinue = footer.querySelector('button');
    setupStatus.textContent = 'Đang tải Kho…';
    setupContinue.onclick = () => {
      if (setupLoaded && !setupPending) window.location.hash = '#/menu?open=plan';
    };
    card.append(footer);
  }
  function updateSetupStatus(message) {
    if (!setupMode || !root.isConnected) return;
    setupContinue.disabled = !setupLoaded || setupPending > 0;
    setupStatus.textContent = message || (setupPending ? 'Đang lưu nguyên liệu…'
      : savedPantry.length ? `Đã lưu ${savedPantry.length} nguyên liệu. Bạn có thể thêm tiếp hoặc lập thực đơn.`
      : 'Chưa lưu nguyên liệu. Bạn có thể thêm hoặc tiếp tục lập thực đơn.');
  }

  async function getPantryNextAction() {
    try {
      const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
      const week = await profileRequest('/menus/week?start=' + today);
      const hasMenu = (week?.days || []).some(d => (d.meals || []).some(m => (m.dishes || []).length > 0));
      if (hasMenu) return { label: 'Xem đi chợ', href: '#/shopping', primary: true };
    } catch { /* ignore */ }
    return { label: 'Lập thực đơn từ tủ lạnh', href: '#/menu?open=plan', primary: true };
  }

  function fallbackPantryGroup(name) {
    const s = String(name || '').toLowerCase().trim();
    if (/^(muối|đường|tiêu|ớt bột|ngũ vị)/.test(s) || /(hạt nêm|nước mắm|nước tương|xì dầu|dầu ăn|dầu hào|giấm|tương ớt|tương cà|sa tế|bột ngọt|mì chính|bột hành|bột tỏi|tiêu xanh)/.test(s)) {
      return 'Gia vị';
    }
    if (/(thịt|heo|bò|gà|vịt|cá|tôm|mực|cua|trứng|đậu hũ|đậu phụ|chả|giò|xúc xích|sườn|lòng đỏ)/.test(s)) {
      return 'Thịt, cá, trứng, đậu';
    }
    if (/(gạo|cơm|bún|miến|mì|nui|phở|bánh mì|bánh tráng|bột )/.test(s)) {
      return 'Ngũ cốc và bột';
    }
    if (/(rau|cải|cà|bí|mướp|dưa|hành|tỏi|gừng|sả|ớt|khoai|nấm|giá|bắp|ngô|su|xà lách|ngò)/.test(s)) {
      return 'Rau, củ, nấm';
    }
    return 'Khác';
  }

  function renderSavedPantry() {
    updateSetupStatus();
    const pantryPageCount = root.querySelector('#pantry-page-count');
    if (pantryPageCount) pantryPageCount.textContent = String(savedPantry.length);
    if (pantrySavedCount) pantrySavedCount.textContent = String(savedPantry.length);
    if (pantryCardBody) {
      pantryCardBody.textContent = savedPantry.length
        ? `Đang lưu ${savedPantry.length} nguyên liệu sẵn có · Tự ưu tiên khi lập thực đơn & trừ khi đi chợ`
        : 'Lưu nguyên liệu sẵn có để gợi ý món, lập thực đơn và trừ tiền khi đi chợ';
    }
    if (!pantrySavedChips) return;
    pantrySavedChips.replaceChildren();
    if (!savedPantry.length) {
      pantrySavedChips.textContent = 'Chưa có nguyên liệu nào trong tủ lạnh.';
      return;
    }
    const grouped = new Map();
    for (const item of savedPantry) {
      selected.add(item.tenNguyenLieu);
      const groupName = item.tenNhom || fallbackPantryGroup(item.tenNguyenLieu);
      if (!grouped.has(groupName)) grouped.set(groupName, []);
      grouped.get(groupName).push(item);
    }
    const groups = [...grouped.entries()].sort((a, b) => a[0].localeCompare(b[0], 'vi'));
    for (const [groupName, items] of groups) {
      const details = document.createElement('details');
      details.className = 'pantry-group';
      if (openPantryGroups.has(groupName) || (groups.length === 1 && items.length <= 6)) {
        details.open = true;
      }
      details.ontoggle = () => {
        if (details.open) openPantryGroups.add(groupName);
        else openPantryGroups.delete(groupName);
      };
      const summary = document.createElement('summary');
      summary.className = 'pantry-group-summary';
      const label = document.createElement('h3');
      label.textContent = groupName;
      const count = document.createElement('span');
      count.className = 'pantry-group-count';
      count.textContent = String(items.length);
      count.setAttribute('aria-label', `${items.length} nguyên liệu`);
      summary.append(label, count);

      const row = document.createElement('div');
      row.className = 'pantry-group-chips';
      for (const item of items) {
        const pill = document.createElement('span');
        pill.className = 'pantry-saved-chip';
        const txt = document.createElement('span');
        txt.textContent = item.tenNguyenLieu;
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'pantry-chip-del';
        del.setAttribute('aria-label', `Xóa ${item.tenNguyenLieu}`);
        del.textContent = '×';
        del.onclick = async () => {
          if (!session?.csrfToken) return;
          del.disabled = true;
          setupPending++; updateSetupStatus();
          let removed = false;
          try {
            const res = await profileRequest(`/pantry/${encodeURIComponent(item.maNguyenLieu)}`, { method: 'DELETE', csrf: session.csrfToken });
            savedPantry = res.items || [];
            removed = true;
            selected.delete(item.tenNguyenLieu);
            renderSavedPantry();
            renderPantryChips();
          } catch (error) {
            del.disabled = false;
            updateSetupStatus(error.message || 'Chưa xóa được nguyên liệu. Vui lòng thử lại.');
          } finally {
            setupPending--;
            if (setupMode && removed) updateSetupStatus();
            else if (setupMode) setupContinue.disabled = !setupLoaded || setupPending > 0;
          }
        };
        pill.append(txt, del);
        row.append(pill);
      }
      details.append(summary, row);
      pantrySavedChips.append(details);
    }
    renderPantryChips();
  }

  async function loadSavedPantry() {
    if (!session?.csrfToken) return;
    try {
      const res = await profileRequest('/pantry');
      savedPantry = res.items || [];
      setupLoaded = true;
      renderSavedPantry();
    } catch (error) {
      if (setupMode && root.isConnected) {
        updateSetupStatus(error.message || 'Chưa tải được Kho. Vui lòng thử lại.');
        const retry = document.createElement('button');
        retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử tải lại Kho';
        retry.onclick = () => { retry.remove(); loadSavedPantry(); };
        setupStatus.after(retry);
      } else if (pantrySavedChips && root.isConnected) {
        const message = document.createElement('p');
        message.setAttribute('role', 'alert');
        message.textContent = error.message || 'Chưa tải được Kho. Vui lòng thử lại.';
        const retry = document.createElement('button');
        retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử tải lại Kho';
        retry.onclick = () => { pantrySavedChips.textContent = 'Đang tải nguyên liệu…'; loadSavedPantry(); };
        pantrySavedChips.replaceChildren(message, retry);
        if (pantrySavedCount) pantrySavedCount.textContent = '—';
      }
    }
  }
  loadSavedPantry();
  const seedBasicsBtn = root.querySelector('#pantry-seed-basics');
  if (seedBasicsBtn) {
    seedBasicsBtn.onclick = async () => {
      if (!session?.csrfToken) return;
      seedBasicsBtn.disabled = true;
      seedBasicsBtn.textContent = 'Đang thêm…';
      setupPending++; updateSetupStatus();
      try {
        const res = await profileRequest('/pantry/seed-basics', { method: 'POST', csrf: session.csrfToken });
        savedPantry = res.items || [];
        renderSavedPantry();
        seedBasicsBtn.textContent = res.addedCount > 0 ? `Đã thêm ${res.addedCount} gia vị` : 'Đã có đủ gia vị';
        if (setupMode) return;
        const nextAction = await getPantryNextAction();
        showNextStepPrompt({
          title: 'Đã lưu gia vị & gạo cơ bản!',
          body: res.message || 'Các gia vị cơ bản sẽ tự động được đánh dấu Đã có khi bạn đi chợ.',
          actions: [nextAction],
        });
      } catch (error) {
        seedBasicsBtn.disabled = false;
        seedBasicsBtn.textContent = '+ Thêm gia vị & gạo';
        updateSetupStatus(error.message || 'Chưa lưu được nguyên liệu. Vui lòng thử lại.');
      } finally {
        setupPending--;
        if (setupMode && setupPending === 0 && seedBasicsBtn.disabled) updateSetupStatus();
        else if (setupMode) setupContinue.disabled = !setupLoaded || setupPending > 0;
      }
    };
  }

  let catTimer;
  if (pantryCatalogInput && pantryCatalogResults) {
    pantryCatalogInput.oninput = () => {
      clearTimeout(catTimer);
      const q = pantryCatalogInput.value.trim();
      pantryCatalogResults.replaceChildren();
      if (!q) return;
      catTimer = setTimeout(async () => {
        try {
          const items = await profileRequest(`/catalog/ingredients?q=${encodeURIComponent(q)}`);
          pantryCatalogResults.replaceChildren();
          if (!items.length) {
            pantryCatalogResults.textContent = 'Không tìm thấy nguyên liệu phù hợp.';
            return;
          }
          for (const ing of items.slice(0, 6)) {
            const exists = savedPantry.some(x => x.maNguyenLieu === ing.maNguyenLieu);
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'quick-chip';
            btn.disabled = exists;
            btn.textContent = exists ? `${ing.tenNguyenLieu} · Đã lưu` : `+ Lưu ${ing.tenNguyenLieu}`;
            btn.onclick = async () => {
              if (!session?.csrfToken) return;
              btn.disabled = true;
              setupPending++; updateSetupStatus();
              let saved = false;
              try {
                const res = await profileRequest('/pantry', {
                  method: 'PUT',
                  body: { maNguyenLieu: ing.maNguyenLieu },
                  csrf: session.csrfToken,
                });
                savedPantry = res.items || [];
                saved = true;
                pantryCatalogInput.value = '';
                pantryCatalogResults.replaceChildren();
                renderSavedPantry();
                if (setupMode) return;
                const nextAction = await getPantryNextAction();
                showNextStepPrompt({
                  title: 'Đã lưu vào tủ lạnh!',
                  body: `Bạn đang có ${savedPantry.length} nguyên liệu sẵn. Hệ thống sẽ ưu tiên gợi ý món nấu và trừ tiền khi Đi chợ.`,
                  actions: [nextAction],
                });
              } catch (error) {
                btn.disabled = false;
                updateSetupStatus(error.message || 'Chưa lưu được nguyên liệu. Vui lòng thử lại.');
              } finally {
                setupPending--;
                if (setupMode && saved) updateSetupStatus();
                else if (setupMode) setupContinue.disabled = !setupLoaded || setupPending > 0;
              }
            };
            pantryCatalogResults.append(btn);
          }
        } catch { /* ignore */ }
      }, 220);
    };
  }

  function renderPantryChips() {
    if (!pantryChips) return;
    pantryChips.replaceChildren();
    const allChips = new Set([...PANTRY_KEYWORDS, ...selected]);
    for (const name of allChips) {
      const chip = document.createElement('button'); chip.type = 'button';
      chip.className = 'pantry-chip' + (selected.has(name) ? ' is-selected' : '');
      chip.textContent = name;
      chip.onclick = () => {
        selected.has(name) ? selected.delete(name) : selected.add(name);
        chip.classList.toggle('is-selected', selected.has(name));
        if (selected.has(name) && pantryCatalogInput && typeof pantryCatalogInput.oninput === 'function') {
          pantryCatalogInput.value = name;
          pantryCatalogInput.oninput();
        }
      };
      pantryChips.append(chip);
    }
  }

  function showPantryReplaceError(message) {
    const dialog = document.createElement('dialog');
    dialog.className = 'profile-dialog';
    const title = document.createElement('h2');
    title.textContent = 'Chưa thể đổi món';
    const copy = document.createElement('p');
    copy.className = 'pantry-replace-error';
    copy.setAttribute('role', 'alert');
    copy.textContent = message || 'Không đổi được món. Vui lòng thử lại.';
    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'auth-primary';
    closeBtn.textContent = 'Đóng';
    closeBtn.onclick = () => dialog.close();
    const actions = document.createElement('div');
    actions.className = 'editor-actions';
    actions.append(closeBtn);
    dialog.append(title, copy, actions);
    arrangeDialog(dialog);
    document.body.append(dialog);
    dialog.onclose = () => dialog.remove();
    dialog.showModal();
  }

  async function openDishRecipe(dishId) {
    const dialog = document.createElement('dialog');
    dialog.className = 'profile-dialog recipe-dialog';
    dialog.setAttribute('aria-label', 'Công thức món ăn');
    const panel = document.createElement('div');
    panel.textContent = 'Đang tải công thức…';
    panel.setAttribute('role', 'status');
    const close = document.createElement('button');
    close.type = 'button'; close.className = 'auth-secondary'; close.textContent = 'Đóng';
    close.onclick = () => dialog.close();
    const h2 = document.createElement('h2'); h2.textContent = 'Công thức món ăn';
    dialog.append(h2, panel, close);
    root.append(dialog);
    dialog.onclose = () => dialog.remove();
    arrangeDialog(dialog, { size: 'wide' });
    dialog.showModal();
    try {
      const data = await profileRequest('/catalog/dishes/' + dishId);
      if (dialog.isConnected) renderRecipeContent(panel, data);
    } catch (error) {
      if (dialog.isConnected) panel.textContent = error.message;
    }
  }

  async function findRecipes() {
    if (!pantryResultsEl || !pantryResultsList) return;
    if (!selected.size) {
      pantryResultsList.innerHTML = '<p class="auth-copy">Chọn ít nhất 1 nguyên liệu ở trên.</p>';
      pantryResultsEl.hidden = false; return;
    }
    pantryResultsEl.hidden = false;
    pantryResultsList.innerHTML = '<p class="auth-copy" role="status">Đang tìm trong kho món ăn của Comi…</p>';
    pantrySearch.disabled = true;
    try {
      const isSeasoning = name => {
        const s = String(name || '').toLowerCase().trim();
        return /^(muối|đường|tiêu|ớt bột|ngũ vị|giấm|dầu ăn|dầu hào|nước mắm|nước tương|xì dầu|hạt nêm|bột ngọt|mì chính|bột hành|bột tỏi|tiêu xanh|tương |sa tế)/.test(s);
      };
      const extractQueryKeyword = name => {
        const s = String(name || '').toLowerCase().trim();
        if (/trứng/.test(s)) return 'trứng';
        if (/nui/.test(s)) return 'nui';
        if (/bún/.test(s)) return 'bún';
        if (/miến/.test(s)) return 'miến';
        if (/phở/.test(s)) return 'phở';
        if (/mì/.test(s)) return 'mì';
        if (/thịt heo|ba rọi|sườn/.test(s)) return 'thịt';
        if (/thịt bò/.test(s)) return 'bò';
        if (/gà/.test(s)) return 'gà';
        if (/cá/.test(s)) return 'cá';
        if (/tôm/.test(s)) return 'tôm';
        if (/đậu hũ|đậu phụ/.test(s)) return 'đậu';
        if (/cải/.test(s)) return 'cải';
        if (/cơm/.test(s)) return 'cơm';
        if (/dưa leo/.test(s)) return 'dưa';
        return s.split(/\s+/).slice(0, 2).join(' ');
      };
      const nonSeasoning = [...selected].filter(n => !isSeasoning(n));
      const queries = [...new Set((nonSeasoning.length ? nonSeasoning : [...selected]).map(extractQueryKeyword))].slice(0, 8);
      const responses = await Promise.all(
        queries.map(async q => {
          try {
            const first = await profileRequest(`/catalog/dishes?q=${encodeURIComponent(q)}&page=1`);
            const maxPages = first.totalPages || 1;
            const rest = maxPages > 1
              ? await Promise.all(Array.from({ length: maxPages - 1 }, (_, i) => profileRequest(`/catalog/dishes?q=${encodeURIComponent(q)}&page=${i + 2}`).catch(() => ({ items: [] }))))
              : [];
            const uniqueForQuery = new Map();
            for (const item of [...(first.items || []), ...rest.flatMap(r => r.items || [])]) {
              uniqueForQuery.set(item.maMon, item);
            }
            return { items: [...uniqueForQuery.values()] };
          } catch {
            return { items: [] };
          }
        })
      );
      if (!pantryResultsEl.isConnected) return;
      pantryResultsEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      const seen = new Map();
      const score = new Map();
      for (const res of responses) {
        for (const item of res.items || []) {
          seen.set(item.maMon, item);
          score.set(item.maMon, (score.get(item.maMon) || 0) + 1);
        }
      }
      const matched = [...seen.values()].sort((a, b) => (score.get(b.maMon) || 0) - (score.get(a.maMon) || 0)).slice(0, 8);
      pantryResultsList.replaceChildren();
      if (!matched.length) {
        pantryResultsList.innerHTML = nonSeasoning.length
          ? '<p class="auth-copy">Chưa tìm thấy món khớp trực tiếp trong kho — bạn thử thêm nguyên liệu chính (vd: trứng, thịt, cá, rau, đậu hũ…) nhé.</p>'
          : '<p class="auth-copy">Tủ lạnh hiện mới có gia vị & đồ khô — hãy thêm 1–2 nguyên liệu chính (vd: trứng, thịt, cá, rau, đậu hũ…) để gợi ý món nấu nhé.</p>';
        return;
      }

      let mealOptions = [];
      let mealTargetError = null;
      if (session?.csrfToken) {
        try {
          const now = new Date();
          const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
          const vnHour = Number(new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Ho_Chi_Minh', hour: '2-digit', hour12: false }).format(now));
          const week = await profileRequest('/menus/week?start=' + today);
          const order = { SANG: 0, TRUA: 1, TOI: 2 };
          const mealLabels = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
          const minOrderToday = vnHour < 10 ? 0 : vnHour < 15 ? 1 : 2;
          for (const d of (week?.days || [])) {
            if (d.date < today) continue;
            const dateShort = d.date === today ? 'hôm nay' : `${d.date.slice(8, 10)}/${d.date.slice(5, 7)}`;
            for (const m of [...(d.meals || [])].sort((a, b) => (order[a.loaiBua] ?? 9) - (order[b.loaiBua] ?? 9))) {
              if (m.daNau) continue;
              if (d.date === today && (order[m.loaiBua] ?? 9) < minOrderToday) continue;
              mealOptions.push({
                maBuaAn: m.maBuaAn,
                loaiBua: m.loaiBua,
                date: d.date,
                label: `Bữa ${mealLabels[m.loaiBua] || m.loaiBua} (${dateShort})`,
              });
            }
          }
          if (!mealOptions.length) {
            const todayObj = week?.days?.find(d => d.date === today);
            for (const m of [...(todayObj?.meals || [])].sort((a, b) => (order[a.loaiBua] ?? 9) - (order[b.loaiBua] ?? 9))) {
              if (!m.daNau) {
                mealOptions.push({
                  maBuaAn: m.maBuaAn,
                  loaiBua: m.loaiBua,
                  date: today,
                  label: `Bữa ${mealLabels[m.loaiBua] || m.loaiBua} (hôm nay)`,
                });
              }
            }
          }
        } catch (error) {
          mealTargetError = error;
        }
      }

      let selectedMealId = mealOptions[0]?.maBuaAn ?? null;
      if (mealOptions.length) {
        const pickerWrap = document.createElement('div');
        pickerWrap.className = 'pantry-meal-target';
        const pickerLabel = document.createElement('span');
        pickerLabel.textContent = 'Áp dụng cho: ';
        const mealSel = document.createElement('select');
        mealSel.className = 'pantry-meal-select';
        for (const opt of mealOptions) {
          mealSel.add(new Option(opt.label, String(opt.maBuaAn)));
        }
        mealSel.value = String(selectedMealId);
        mealSel.onchange = () => {
          selectedMealId = Number(mealSel.value);
        };
        pickerWrap.append(pickerLabel, mealSel);
        pantryResultsList.append(pickerWrap);
        enhanceSelect(mealSel);
      } else {
        const targetNotice = document.createElement('div');
        targetNotice.className = 'pantry-meal-target-empty';
        targetNotice.setAttribute('role', 'status');
        const noticeText = document.createElement('p');
        noticeText.textContent = mealTargetError
          ? 'Không tải được lịch bữa ăn. Hãy thử lại.'
          : session?.csrfToken
            ? 'Chưa có bữa nào chưa nấu để chọn món.'
            : 'Đăng nhập để chọn món cho bữa ăn.';
        targetNotice.append(noticeText);
        if (mealTargetError) {
          const retryButton = document.createElement('button');
          retryButton.type = 'button';
          retryButton.className = 'auth-secondary pantry-meal-target-action';
          retryButton.textContent = 'Thử lại';
          retryButton.onclick = () => { void findRecipes(); };
          targetNotice.append(retryButton);
        } else if (session?.csrfToken) {
          const menuLink = document.createElement('a');
          menuLink.className = 'auth-secondary pantry-meal-target-action';
          menuLink.href = '#/menu';
          menuLink.textContent = 'Mở thực đơn';
          targetNotice.append(menuLink);
        }
        pantryResultsList.append(targetNotice);
      }

      for (const dish of matched) {
        const card = document.createElement('div');
        card.className = 'pantry-recipe-item pantry-recipe-match pantry-dish-row';
        const img = document.createElement('img');
        img.className = 'pantry-dish-thumb';
        img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
        img.alt = dish.tenMon;
        const info = document.createElement('div');
        info.className = 'pantry-dish-info';
        const title = document.createElement('strong');
        title.textContent = dish.tenMon;
        const meta = document.createElement('span');
        meta.className = 'pantry-recipe-note';
        const hits = score.get(dish.maMon) || 1;
        meta.textContent = `${dish.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'}, khớp ${hits} nguyên liệu`;
        info.append(title, meta);

        const actionsWrap = document.createElement('div');
        actionsWrap.className = 'pantry-dish-actions';
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'auth-secondary pantry-recipe-btn';
        btn.innerHTML = icon('book');
        btn.setAttribute('aria-label', 'Công thức');
        btn.title = 'Công thức';
        btn.onclick = () => { pantryDialog?.close(); openDishRecipe(dish.maMon); };
        actionsWrap.append(btn);

        if (session?.csrfToken) {
          const useBtn = document.createElement('button');
          useBtn.type = 'button';
          useBtn.className = 'auth-primary pantry-recipe-btn';
          useBtn.innerHTML = icon('check');
          useBtn.setAttribute('aria-label', 'Chọn món');
          useBtn.title = 'Chọn món';
          useBtn.disabled = !selectedMealId;
          if (!selectedMealId) {
            useBtn.title = mealTargetError
              ? 'Không tải được lịch bữa ăn. Hãy thử lại.'
              : 'Cần có bữa chưa nấu trong thực đơn để chọn món.';
          } else useBtn.onclick = async () => {
            useBtn.disabled = true;
            useBtn.classList.add('is-loading');
            useBtn.textContent = 'Đang đổi…';
            useBtn.setAttribute('aria-label', 'Đang chọn món');
            useBtn.title = 'Đang đổi…';
            try {
              await profileRequest(`/meals/${selectedMealId}/replace-pantry`, {
                method: 'POST',
                body: { maMon: dish.maMon, availableIngredients: [...selected] },
                csrf: session.csrfToken,
              });
              pantryDialog?.close();
              window.dispatchEvent(new HashChangeEvent('hashchange'));
            } catch (err) {
              useBtn.disabled = false;
              useBtn.classList.remove('is-loading');
              useBtn.innerHTML = icon('check');
              useBtn.setAttribute('aria-label', 'Chọn món');
              useBtn.title = 'Chọn món';
              showPantryReplaceError(err.message);
            }
          };
          actionsWrap.append(useBtn);
        }

        card.append(img, info, actionsWrap);
        pantryResultsList.append(card);
      }

    } finally {
      pantrySearch.disabled = false;
    }
  }

  if (pantryOpen && pantryDialog) {
    pantryOpen.onclick = () => {
      selected.clear();
      for (const item of savedPantry) selected.add(item.tenNguyenLieu);
      renderPantryChips();
      if (pantryResultsEl) pantryResultsEl.hidden = true;
      pantryDialog.showModal();
      if (selected.size) findRecipes();
    };
  }
  if (pantryCloseBtn && pantryDialog) pantryCloseBtn.onclick = () => pantryDialog.close();
  if (pantrySearch) pantrySearch.onclick = findRecipes;
  if (pantryAddCustom && pantryInput) {
    pantryAddCustom.onclick = () => { const val = pantryInput.value.trim(); if (val) { selected.add(val); pantryInput.value = ''; renderPantryChips(); } };
    pantryInput.onkeydown = e => { if (e.key === 'Enter') { pantryAddCustom.click(); e.preventDefault(); } };
  }
}
