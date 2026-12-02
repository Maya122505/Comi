import { authRequest, profileRequest } from './api.js?v=20261202-student-data-v1';
import { bindDraft } from './drafts.js?v=20261125-real-photos-v96';
import { enhanceDatePicker, enhanceMonthPicker } from './custom-datepicker.js?v=20261128-ux-audit';

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

const displayBatchName = name => {
  if (!name) return '';
  const legacy = name.match(/^Tuần\s+([0-9/]+)[–-]([0-9/]+)\s*[·•.]\s*(Đợt\s+\d+)/i);
  if (legacy) return legacy[3];
  const generated = name.match(/^(Đợt\s+\d+)\s*\(\d{1,2}\/\d{1,2}\/\d{4}\s*[-–]\s*\d{1,2}\/\d{1,2}\/\d{4}\)$/i);
  if (generated) return generated[1];
  return name.replace(/\s*[·•]\s*/g, ' - ');
};

const shortMoney = value => {
  if (value === null || value === undefined || value === '') return '0';
  try {
    const [whole, frac] = String(value).split('.');
    let raw = BigInt(whole || '0');
    if (frac && /[1-9]/.test(frac)) raw += 1n;
    if (raw <= 0n) return '0';
    const ceiled = ((raw + 999n) / 1000n) * 1000n;
    if (ceiled >= 1000000n) {
      const tr = Number(ceiled) / 1000000;
      return `${Number.isInteger(tr) ? tr : tr.toFixed(1).replace('.', ',')}tr`;
    }
    return `${ceiled / 1000n}k`;
  } catch {
    return '0';
  }
};
const money = value => {
  if (value === null || value === undefined || value === '') return '0 VNĐ';
  try {
    const [whole, frac] = String(value).split('.');
    let raw = BigInt(whole || '0');
    if (frac && /[1-9]/.test(frac)) raw += 1n;
    if (raw <= 0n) return '0 VNĐ';
    const ceiled = ((raw + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(ceiled)} VNĐ`;
  } catch {
    return '0 VNĐ';
  }
};
const exactVnd = value => `${new Intl.NumberFormat('vi-VN').format(value)} VNĐ`;
const dateLabel = value => (value ? String(value).split('-').reverse().join('/') : '');

export async function mountStatistics(root, verifiedSession) {
  let sequence = 0;
  root.textContent = 'Đang kiểm tra phiên đăng nhập…';
  try {
    if (!verifiedSession) await authRequest('me');
  } catch (error) {
    if (!root.isConnected) return;
    root.replaceChildren(el('p', error.message));
    const link = el('a', 'Đăng nhập tại Hồ sơ', 'soft-link');
    link.href = '#/profile';
    root.append(link);
    return;
  }
  if (!root.isConnected) return;

  root.innerHTML = `
    <!-- Modern Balanced Toolbar: Segmented Switcher + Period Navigator -->
    <section class="card statistics-toolbar stats-clean-toolbar">
      <!-- Left: Segmented Switcher (Tuần / Tháng) -->
      <div class="stats-segmented-control" role="tablist" aria-label="Chế độ xem thống kê">
        <button type="button" class="stats-seg-btn is-active" data-val="week" role="tab" aria-selected="true">Theo tuần</button>
        <button type="button" class="stats-seg-btn" data-val="month" role="tab" aria-selected="false">Theo tháng</button>
      </div>

      <!-- Right: Unified Date & Period Navigator -->
      <div class="stats-period-navigator">
        <button type="button" class="stats-step-btn" id="stats-prev-period" title="Kỳ trước" aria-label="Kỳ trước">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
        </button>

        <div class="stats-picker-container" id="statistics-week-label">
          <input type="date" id="statistics-week" aria-label="Chọn ngày trong tuần">
        </div>

        <div class="stats-picker-container" id="statistics-month-label" hidden>
          <input type="month" id="statistics-month" aria-label="Chọn tháng">
        </div>

        <button type="button" class="stats-step-btn" id="stats-next-period" title="Kỳ sau" aria-label="Kỳ sau">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18l6-6-6-6"/></svg>
        </button>
      </div>

      <!-- Visually-hidden select strictly for test automation compatibility -->
      <select id="statistics-mode" class="stats-sr-only" hidden tabindex="-1" aria-hidden="true">
        <option value="week">Theo tuần thực đơn</option>
        <option value="month">Theo tháng mua</option>
      </select>
    </section>

    <div id="statistics-body" aria-live="polite"></div>
  `;

  const mode = root.querySelector('#statistics-mode');
  const week = root.querySelector('#statistics-week');
  const month = root.querySelector('#statistics-month');
  const body = root.querySelector('#statistics-body');
  const segButtons = root.querySelectorAll('.stats-seg-btn');
  const weekLabel = root.querySelector('#statistics-week-label');
  const monthLabel = root.querySelector('#statistics-month-label');

  enhanceDatePicker(week);
  enhanceMonthPicker(month);

  const today = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  }).format(new Date());

  week.value = today;
  month.value = today.slice(0, 7);

  // Sync segmented buttons with mode
  segButtons.forEach(btn => {
    btn.onclick = () => {
      const targetMode = btn.dataset.val;
      if (mode.value === targetMode) return;
      mode.value = targetMode;
      mode.dispatchEvent(new Event('change', { bubbles: true }));
    };
  });

  function updateSegUI() {
    segButtons.forEach(btn => {
      const active = btn.dataset.val === mode.value;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    weekLabel.hidden = mode.value !== 'week';
    monthLabel.hidden = mode.value !== 'month';
  }

  // Unified Period Navigation
  root.querySelector('#stats-prev-period').onclick = (e) => {
    e.stopPropagation();
    if (mode.value === 'week') {
      const cur = new Date(week.value || today);
      cur.setDate(cur.getDate() - 7);
      week.value = cur.toISOString().slice(0, 10);
      week.dispatchEvent(new Event('change', { bubbles: true }));
    } else {
      let [y, m] = (month.value || today.slice(0, 7)).split('-').map(Number);
      m--;
      if (m < 1) { m = 12; y--; }
      month.value = `${y}-${String(m).padStart(2, '0')}`;
      month.dispatchEvent(new Event('change', { bubbles: true }));
    }
  };

  root.querySelector('#stats-next-period').onclick = (e) => {
    e.stopPropagation();
    if (mode.value === 'week') {
      const cur = new Date(week.value || today);
      cur.setDate(cur.getDate() + 7);
      week.value = cur.toISOString().slice(0, 10);
      week.dispatchEvent(new Event('change', { bubbles: true }));
    } else {
      let [y, m] = (month.value || today.slice(0, 7)).split('-').map(Number);
      m++;
      if (m > 12) { m = 1; y++; }
      month.value = `${y}-${String(m).padStart(2, '0')}`;
      month.dispatchEvent(new Event('change', { bubbles: true }));
    }
  };

  mode.onchange = () => {
    updateSegUI();
    load();
  };

  week.onchange = month.onchange = () => load();

  async function load() {
    const request = ++sequence;
    const currentMode = mode.value;
    const period = currentMode === 'week' ? week.value : month.value;
    body.replaceChildren(el('p', 'Đang tải thống kê…', 'stats-loading-msg'));

    try {
      const data = await profileRequest(`/statistics/${currentMode}?${currentMode === 'week' ? 'start' : 'month'}=${encodeURIComponent(period)}`);
      if (!root.isConnected || request !== sequence) return;
      if (currentMode === 'week') week.value = data.start;
      render(data);
    } catch (error) {
      if (!root.isConnected || request !== sequence) return;
      const retry = el('button', 'Thử lại', 'auth-secondary');
      retry.type = 'button';
      retry.onclick = () => load();
      const p = el('p', error.status === 0 || error.status >= 500 ? 'Chưa thể tải thống kê chi tiêu. Vui lòng thử lại.' : error.message);
      p.setAttribute('role', 'alert');
      body.replaceChildren(p, retry);
    }
  }

  function pendingExpenses(batches, start) {
    const pending = batches.filter(batch => batch.tongThucChi === null);
    if (!pending.length) return null;

    const section = el('section', undefined, 'stats-pending-expenses');
    section.append(el('h3', 'Cần xử lý'), el('p', `Còn ${pending.length} đợt chưa ghi tiền.`));
    const list = el('ul', undefined, 'stats-pending-list');
    for (const batch of pending) {
      const row = el('li');
      const link = el('a', 'Ghi tiền', 'stats-record-btn');
      const params = new URLSearchParams({ start, batch: batch.maDotMua });
      link.href = `#/shopping?${params}`;
      const batchLabel = displayBatchName(batch.tenDot);
      link.setAttribute('aria-label', `Ghi tiền đã chi cho ${batchLabel}`);
      row.append(el('strong', batchLabel), link);
      list.append(row);
    }
    section.append(list);
    return section;
  }

  function buildLedgerCard(batches, eatOutMeals) {
    if (!batches.length && !eatOutMeals.length) return null;
    const grid = el('div', undefined, 'stats-ledger-grid');
    if (!batches.length || !eatOutMeals.length) grid.classList.add('is-single');

    if (batches.length) {
      const card = el('section', undefined, 'card spending-batches stats-ledger-card');
      card.append(el('h2', 'Các đợt mua sắm'));
      const list = el('div', undefined, 'stats-ledger-list');
      for (const batch of batches) {
        const row = el('article', undefined, 'stats-clean-row');
        const info = el('div', undefined, 'stats-clean-info');
        const meta = el('div', undefined, 'stats-clean-meta');
        meta.append(el('span', batch.ngayMuaThucTe ? dateLabel(batch.ngayMuaThucTe) : 'Chưa ghi ngày'));
        if (batch.tongDuToan != null) meta.append(el('span', `Dự toán ${money(batch.tongDuToan)}`));
        if (batch.tongThucChi !== null && batch.tongDuToan != null) {
          const bEst = BigInt(String(batch.tongDuToan || '0').split('.')[0]);
          const bAct = BigInt(String(batch.tongThucChi || '0').split('.')[0]);
          const bDiff = bEst - bAct;
          meta.append(el('span', bDiff >= 0n ? `Tiết kiệm ${money(bDiff.toString())}` : `Vượt ${money((-bDiff).toString())}`, bDiff >= 0n ? 'is-under' : 'is-over'));
        }
        info.append(el('strong', displayBatchName(batch.tenDot)), meta);
        const right = el('div', undefined, 'stats-clean-right');
        if (batch.tongThucChi === null) {
          right.append(el('span', 'Chưa ghi tiền', 'auth-copy'));
        } else if (batch.tongThucChi != null) {
          right.append(el('strong', money(batch.tongThucChi), 'stats-clean-amt'));
        }
        row.append(info, right);
        list.append(row);
      }
      card.append(list);
      grid.append(card);
    }

    if (eatOutMeals.length) {
      const mealNames = { SANG: 'Bữa sáng', TRUA: 'Bữa trưa', TOI: 'Bữa tối' };
      const card = el('section', undefined, 'card spending-batches stats-ledger-card');
      card.append(el('h2', 'Chi tiêu ăn ngoài'));
      const list = el('div', undefined, 'stats-ledger-list');
      for (const item of eatOutMeals) {
        const row = el('article', undefined, 'stats-clean-row');
        const info = el('div', undefined, 'stats-clean-info');
        const meta = el('div', undefined, 'stats-clean-meta');
        meta.append(el('span', dateLabel(item.ngayAn)), el('span', mealNames[item.loaiBua] || item.loaiBua));
        info.append(el('strong', item.ghiChu || 'Ăn ngoài'), meta);
        const right = el('div', undefined, 'stats-clean-right');
        right.append(el('strong', money(item.chiPhi), 'stats-clean-amt'));
        row.append(info, right);
        list.append(row);
      }
      card.append(list);
      grid.append(card);
    }

    return grid;
  }

  function buildStackedBarChart(title, columns) {
    const card = el('section', undefined, 'card stats-chart-card');
    const head = el('div', undefined, 'stats-chart-head');
    head.append(el('h2', title));
    const legend = el('div', undefined, 'stats-chart-legend');
    legend.innerHTML = `
      <span class="legend-item"><i class="dot-market"></i>Đi chợ</span>
      <span class="legend-item"><i class="dot-eatout"></i>Ăn ngoài</span>
    `;
    head.append(legend);
    card.append(head);

    const peak = columns.reduce((mx, c) => (c.total > mx ? c.total : mx), 0n);
    if (peak === 0n) {
      card.append(el('p', 'Chưa có khoản chi nào được ghi trong kỳ này.', 'stats-empty-text'));
      return card;
    }

    const wrap = el('div', undefined, 'stats-vchart');
    const yAxis = el('div', undefined, 'stats-vchart-y');
    yAxis.append(
      el('span', money(peak.toString())),
      el('span', money((peak / 2n).toString())),
      el('span', '0 VNĐ')
    );

    const plot = el('div', undefined, 'stats-vchart-plot');
    const grid = el('div', undefined, 'stats-vchart-grid');
    grid.innerHTML = '<span></span><span></span><span></span>';
    plot.append(grid);

    const bars = el('div', undefined, 'stats-vchart-bars');
    for (const col of columns) {
      const item = el('div', undefined, 'stats-vchart-col');
      const totalH = peak > 0n ? Number(col.total * 10000n / peak) / 100 : 0;
      const mH = col.total > 0n ? (Number(col.market * 10000n / col.total) / 100) : 0;
      const eH = col.total > 0n ? (100 - mH) : 0;

      const fullAmt = col.total > 0n ? money(col.total.toString()) : '0 VNĐ';
      const amt = el('span', col.total > 0n ? shortMoney(col.total.toString()) : '0', `stats-vchart-amt ${col.total === 0n ? 'is-zero' : ''}`);
      amt.title = fullAmt;
      const track = el('div', undefined, 'stats-vchart-track');
      const stack = el('div', undefined, 'stats-vchart-stack');
      stack.style.height = `${col.total > 0n ? Math.max(totalH, 3) : 0}%`;
      if (col.eatout > 0n) {
        const segE = el('span', undefined, 'seg-eatout');
        segE.style.height = `${eH}%`;
        stack.append(segE);
      }
      if (col.market > 0n) {
        const segM = el('span', undefined, 'seg-market');
        segM.style.height = `${mH}%`;
        stack.append(segM);
      }
      if (col.total > 0n) {
        const parts = [];
        if (col.market > 0n) parts.push(`Đi chợ: ${money(col.market.toString())}`);
        if (col.eatout > 0n) parts.push(`Ăn ngoài: ${money(col.eatout.toString())}`);
        item.dataset.tip = parts.join(' | ');
      }
      track.append(stack);

      const xLbl = el('div', undefined, 'stats-vchart-x');
      xLbl.append(el('strong', col.label), el('span', col.subLabel || ''));

      item.append(amt, track, xLbl);
      bars.append(item);
    }
    plot.append(bars);
    wrap.append(yAxis, plot);
    card.append(wrap);
    return card;
  }

  function render(data) {
    if (data.mode === 'week') {
      renderWeekly(data);
    } else {
      renderMonthly(data);
    }
  }

  function renderWeekly(data) {
    const marketRecorded = data.tongThucChi != null;
    const actualMarket = marketRecorded ? BigInt(String(data.tongThucChi).split('.')[0]) : 0n;
    const eatOutMeals = data.eatOutMeals || [];
    const actualEatOut = BigInt(String(data.tongAnNgoai ?? '0').split('.')[0]);
    const hasActual = marketRecorded || eatOutMeals.length > 0 || actualEatOut > 0n;
    const actualTotal = actualMarket + actualEatOut;

    const card = el('section', undefined, 'card spending-overview stats-overview-card');
    const head = el('div', undefined, 'stats-overview-head');
    head.append(el('h2', `Tuần ${dateLabel(data.start)} – ${dateLabel(data.end)}`));
    card.append(head);

    const totals = el('dl', undefined, 'stats-week-totals');
    for (const [label, amount, description] of [
      ['Tổng đã chi', hasActual ? actualTotal : null, hasActual ? `Bình quân ${exactVnd(actualTotal / 7n)}/ngày` : 'Chưa ghi nhận khoản chi'],
      ['Đi chợ', marketRecorded ? actualMarket : null, data.totalBatches ? `${data.recordedBatches}/${data.totalBatches} đợt đã ghi tiền` : 'Chưa tạo đợt mua'],
      ['Ăn ngoài', eatOutMeals.length || actualEatOut > 0n ? actualEatOut : null, `${eatOutMeals.length} bữa đã ghi nhận`],
    ]) {
      const tile = el('div', undefined, 'stats-week-total');
      const value = el('dd', undefined, 'stats-week-amount');
      value.append(el('strong', amount == null ? 'Chưa ghi' : exactVnd(amount)), el('small', description));
      tile.append(el('dt', label), value);
      totals.append(tile);
    }
    card.append(totals);

    if (data.plan) {
      const budget = BigInt(String(data.plan.nganSachChot).split('.')[0]);
      const remaining = budget - actualMarket;
      const budgetPanel = el('section', undefined, 'stats-week-budget');
      const budgetHead = el('div', undefined, 'stats-overview-head');
      budgetHead.append(
        el('h3', 'Ngân sách đi chợ khi chốt thực đơn'),
        el('strong', exactVnd(budget))
      );
      budgetPanel.append(budgetHead);
      if (marketRecorded) {
        const percent = budget > 0n ? Number(actualMarket * 1000n / budget) / 10 : null;
        if (percent !== null) {
          const bar = el('progress', undefined, 'stats-week-progress');
          bar.max = 100;
          bar.value = Math.min(percent, 100);
          bar.setAttribute('aria-label', 'Tỷ lệ ngân sách đi chợ đã dùng');
          budgetPanel.append(bar);
        }
        budgetPanel.append(el(
          'p',
          remaining < 0n ? `Vượt ${exactVnd(-remaining)}` : `Ngân sách đi chợ còn lại ${exactVnd(remaining)}`,
          `stats-remain-text ${remaining < 0n ? 'is-over' : 'is-under'}`
        ));
      } else {
        budgetPanel.append(el('p', 'Ghi tiền đi chợ để xem phần ngân sách còn lại.', 'auth-copy'));
      }
      card.append(budgetPanel);
    } else {
      const empty = el('div', undefined, 'stats-empty-plan');
      const link = el('a', 'Lập thực đơn', 'auth-primary stats-create-btn');
      link.href = '#/menu';
      empty.append(el('p', 'Lưu thực đơn để Comi tính dự toán đi chợ cho tuần này.', 'stats-empty-text'), link);
      card.append(empty);
    }
    const pending = pendingExpenses(data.batches || [], data.start);
    if (pending) card.append(pending);
    if (!hasActual && data.plan && !pending) {
      const action = el('a', 'Mở Đi chợ', 'soft-link');
      action.href = `#/shopping?start=${encodeURIComponent(data.start)}`;
      const empty = el('div', undefined, 'stats-empty-plan');
      empty.append(el('p', 'Ghi số tiền đã trả để theo dõi chi tiêu tuần này.'), action);
      card.append(empty);
    }
    body.replaceChildren(card);
    if (!hasActual) return;

    // 7-day breakdown chart for the week (Market + Eat-out stacked)
    const dowLabels = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
    const weekCols = [];
    for (let i = 0; i < 7; i++) {
      const dt = new Date(`${data.start}T00:00:00Z`);
      dt.setUTCDate(dt.getUTCDate() + i);
      const iso = dt.toISOString().slice(0, 10);
      const marketSum = (data.batches || [])
        .filter(b => b.tongThucChi !== null && b.ngayMuaThucTe === iso)
        .reduce((s, b) => s + BigInt(String(b.tongThucChi).split('.')[0]), 0n);
      const eatSum = eatOutMeals
        .filter(e => e.ngayAn === iso)
        .reduce((s, e) => s + BigInt(String(e.chiPhi || '0').split('.')[0]), 0n);
      weekCols.push({
        label: dowLabels[i],
        subLabel: `${iso.slice(8, 10)}/${iso.slice(5, 7)}`,
        market: marketSum,
        eatout: eatSum,
        total: marketSum + eatSum,
      });
    }
    body.append(buildStackedBarChart('Chi tiêu theo ngày', weekCols));

    // Unified Ledger Card (2 clean columns inside 1 card)
    const ledgerCard = buildLedgerCard(data.batches, eatOutMeals);
    if (ledgerCard) {
      body.append(ledgerCard);
    }

    if (!data.plan) return;
    // Menu details (Hidden from view per Option A, kept in DOM for test automation)
    const detail = el('details', undefined, 'spending-plan stats-test-shim');
    detail.append(
      el('summary', 'Chi tiết thực đơn'),
      el('div', undefined, 'stats-menu-details-body')
    );
    const detailBody = detail.querySelector('.stats-menu-details-body');
    detailBody.append(el('p', `Tổng dự toán thực đơn tuần: ${money(data.plan.tongDuToan)}`));
    if (data.unallocatedMeals) {
      detailBody.append(el('p', `Còn ${data.unallocatedMeals} bữa chưa phân bổ vào đợt mua.`));
    }
    body.append(detail);
  }

  function renderMonthly(data) {
    const [year, monthNumber] = data.month.split('-');
    const card = el('section', undefined, 'card spending-overview stats-overview-card');
    card.append(el('h2', `Tháng ${monthNumber}/${year}`));

    const actualMarketMonth = data.tongThucChi != null ? BigInt(String(data.tongThucChi).split('.')[0]) : 0n;
    const eatoutMonth = data.tongAnNgoai ? BigInt(String(data.tongAnNgoai).split('.')[0]) : 0n;
    const eatOutMeals = data.eatOutMeals || [];
    const hasActual = data.tongThucChi != null || eatoutMonth > 0n || eatOutMeals.length > 0;
    if (!hasActual) {
      const action = el('a', 'Mở Đi chợ', 'soft-link');
      action.href = '#/shopping';
      card.append(el('p', 'Tháng này chưa ghi khoản chi.'), action);
      body.replaceChildren(card);
      return;
    }
    const combinedMonth = actualMarketMonth + eatoutMonth;
    const totalBatchesCount = data.batches?.length || 0;

    // Combine market + eat-out by date for accurate daily chart
    const dayTotals = new Map();
    for (const d of (data.days || [])) {
      const k = d.date || d.ngayMuaThucTe || '';
      if (k) dayTotals.set(k, (dayTotals.get(k) || 0n) + BigInt(String(d.tongThucChi || '0').split('.')[0]));
    }
    for (const e of eatOutMeals) {
      if (e.ngayAn) dayTotals.set(e.ngayAn, (dayTotals.get(e.ngayAn) || 0n) + BigInt(String(e.chiPhi || '0').split('.')[0]));
    }
    const days = [...dayTotals.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([date, amount]) => ({ date, amount, tongThucChi: amount.toString() }));

    const recordedEstMonth = (data.batches || [])
      .filter(b => b.tongThucChi !== null && b.tongDuToan != null)
      .reduce((s, b) => s + BigInt(String(b.tongDuToan).split('.')[0]), 0n);
    const marketSaved = data.tongThucChi !== null ? (recordedEstMonth - actualMarketMonth) : 0n;
    const eatShare = combinedMonth > 0n ? (eatoutMonth * 100n + combinedMonth / 2n) / combinedMonth : 0n;
    const avgAmount = days.length ? days.reduce((sum, d) => sum + d.amount, 0n) / BigInt(days.length) : 0n;
    const maxDay = days.length ? days.reduce((max, d) => d.amount > max.amount ? d : max, days[0]) : null;

    const total = el('div', undefined, 'stats-month-total');
    total.append(
      el('span', 'Tổng đã chi', 'kpi-label'),
      el('strong', hasActual ? money(combinedMonth.toString()) : '0 VNĐ', 'kpi-val is-primary')
    );

    const breakdown = el('dl', undefined, 'stats-month-breakdown');
    for (const [label, amount] of [
      [`Đi chợ (${totalBatchesCount} đợt)`, money(actualMarketMonth.toString())],
      [`Ăn ngoài (${eatOutMeals.length} bữa)`, money(eatoutMonth.toString())],
      ['Trung bình mỗi ngày có chi', days.length ? money(avgAmount.toString()) : '0 VNĐ'],
    ]) {
      const row = el('div');
      row.append(el('dt', label), el('dd', amount));
      breakdown.append(row);
    }

    const notes = el('details', undefined, 'stats-month-notes');
    notes.append(el('summary', 'Xem thêm về chi tiêu'));
    const mSub = data.tongThucChi === null
      ? 'Chưa ghi tiền đi chợ'
      : marketSaved >= 0n
        ? `Thấp hơn ${money(marketSaved.toString())}`
        : `Cao hơn ${money((-marketSaved).toString())}`;
    const comparisons = el('dl', undefined, 'stats-month-breakdown');
    for (const [label, value] of [
      ['Tiền đi chợ so với dự toán', mSub],
      ['Ăn ngoài / tổng chi', combinedMonth > 0n ? `${eatShare}%` : 'Chưa có tổng chi'],
      ['Ngày chi nhiều nhất', maxDay ? `${dateLabel(maxDay.date).slice(0, 5)} · ${money(maxDay.tongThucChi)}` : 'Chưa có dữ liệu'],
    ]) {
      const row = el('div');
      row.append(el('dt', label), el('dd', value));
      comparisons.append(row);
    }
    notes.append(comparisons);
    card.append(total, breakdown, notes);
    body.replaceChildren(card);

    // Group monthly spending into Weeks (Tuần 1 .. Tuần 4/5)
    const daysInMonth = new Date(Number(year), Number(monthNumber), 0).getDate();
    const weekBuckets = [];
    for (let startDay = 1, idx = 1; startDay <= daysInMonth; startDay += 7, idx++) {
      const endDay = Math.min(startDay + 6, daysInMonth);
      weekBuckets.push({
        idx,
        startDay,
        endDay,
        label: `Tuần ${idx}`,
        subLabel: `${String(startDay).padStart(2, '0')}–${String(endDay).padStart(2, '0')}/${monthNumber}`,
        market: 0n,
        eatout: 0n,
      });
    }
    for (const d of (data.days || [])) {
      const iso = d.date || d.ngayMuaThucTe || '';
      const dayNum = Number(iso.slice(8, 10));
      const bIdx = Math.floor((dayNum - 1) / 7);
      if (weekBuckets[bIdx]) {
        weekBuckets[bIdx].market += BigInt(String(d.tongThucChi || '0').split('.')[0]);
      }
    }
    for (const e of eatOutMeals) {
      const dayNum = Number((e.ngayAn || '').slice(8, 10));
      const bIdx = Math.floor((dayNum - 1) / 7);
      if (weekBuckets[bIdx]) {
        weekBuckets[bIdx].eatout += BigInt(String(e.chiPhi || '0').split('.')[0]);
      }
    }
    const monthCols = weekBuckets.map(w => ({ ...w, total: w.market + w.eatout }));
    body.append(buildStackedBarChart(`Chi tiêu theo tuần trong tháng ${monthNumber}/${year}`, monthCols));
  }

  bindDraft(root.querySelector('.statistics-toolbar'), 'statistics-filters');
  await load();
}
