import { adminPageHeader, adminToast } from './admin-ui.js?v=20261201-recipe-media-v2';
import { sessionFetch, authRequest, profileRequest } from './api.js?v=20261202-student-data-v1';

const stateMeta = {
  CHO_DUYET: {
    label: 'Chờ duyệt',
    class: 'state-pending',
    actionText: 'Duyệt ngay'
  },
  CONG_KHAI: {
    label: 'Công khai',
    class: 'state-active',
    actionText: 'Xem kho món'
  },
  TU_CHOI: {
    label: 'Từ chối',
    class: 'state-rejected',
    actionText: 'Xem lý do'
  },
  NGUNG_PHUC_VU: {
    label: 'Ngừng phục vụ',
    class: 'state-stopped',
    actionText: 'Kích hoạt lại'
  }
};

function formatVND(val) {
  return Math.round(Number(val || 0)).toLocaleString('vi-VN') + ' VNĐ';
}

function formatShortVND(val) {
  const n = Math.round(Number(val || 0));
  if (n >= 1000000) return `${(n / 1000000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} tr`;
  if (n >= 1000) return `${Math.round(n / 1000).toLocaleString('vi-VN')}k`;
  return String(n);
}

function formatIngName(name) {
  const s = String(name || '').trim();
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
}

function formatIngQty(qty, unit) {
  const n = Number(qty || 0);
  const u = String(unit || '').trim();
  if (u === 'g' && n >= 1000) {
    return `${(n / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} kg`;
  }
  if (u === 'ml' && n >= 1000) {
    return `${(n / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 })} l`;
  }
  return `${n.toLocaleString('vi-VN', { maximumFractionDigits: 1 })} ${u}`.trim();
}

function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

export async function mountSystemReports(root, verifiedSession) {
  const vnNow = new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Ho_Chi_Minh' }));
  const curYear = vnNow.getFullYear();
  const curMonth = vnNow.getMonth() + 1;
  const years = [curYear - 1, curYear, curYear + 1];

  root.innerHTML = `
    <section class="card shopping-card admin-report-card">
      <div class="admin-page-title-wrap">
        <h1>Báo cáo</h1>
      </div>
      <div class="editor-actions admin-report-actions">
        <label class="report-filter-field">
          <span class="sr-only">Kỳ báo cáo</span>
          <select id="report-period" aria-label="Kỳ báo cáo">
            <option value="all" selected>Toàn thời gian</option>
            <option value="month">Theo tháng</option>
            <option value="year">Theo năm</option>
          </select>
        </label>
        <label class="report-filter-field" id="report-month-wrap" hidden>
          <span class="sr-only">Tháng</span>
          <select id="report-month" aria-label="Tháng">
            ${Array.from({ length: 12 }, (_, i) => i + 1)
              .map(m => `<option value="${m}"${m === curMonth ? ' selected' : ''}>Tháng ${m}</option>`)
              .join('')}
          </select>
        </label>
        <label class="report-filter-field" id="report-year-wrap" hidden>
          <span class="sr-only">Năm</span>
          <select id="report-year" aria-label="Năm">
            ${years.map(y => `<option value="${y}"${y === curYear ? ' selected' : ''}>Năm ${y}</option>`).join('')}
          </select>
        </label>
        <button id="report-reload" class="auth-secondary report-btn-reload" type="button" title="Tải lại số liệu">
          <svg class="btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
          <span>Tải lại</span>
        </button>
        <button id="report-export" class="auth-primary report-btn-export" type="button" disabled title="Tải file Excel tổng hợp">
          <svg class="btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          <span>Xuất Excel</span>
        </button>
      </div>
      <p id="report-feedback" role="status"></p>
      <div id="report-result"></div>
    </section>
  `;

  const headerWrap = node('header', undefined, 'admin-page-header admin-toolbar-row admin-report-header');
  const titleWrap = root.querySelector('.admin-page-title-wrap');
  const actionsWrap = root.querySelector('.editor-actions');
  titleWrap.before(headerWrap);
  headerWrap.append(titleWrap, actionsWrap);

  const output = root.querySelector('#report-result');
  const feedback = root.querySelector('#report-feedback');
  const reload = root.querySelector('#report-reload');
  const exportButton = root.querySelector('#report-export');
  const periodSelect = root.querySelector('#report-period');
  const monthSelect = root.querySelector('#report-month');
  const yearSelect = root.querySelector('#report-year');
  const monthWrap = root.querySelector('#report-month-wrap');
  const yearWrap = root.querySelector('#report-year-wrap');

  function syncPeriodControls() {
    const p = periodSelect.value;
    monthWrap.hidden = p !== 'month';
    yearWrap.hidden = p === 'all';
  }

  let session, displayed = null, ticket = 0;

  async function load() {
    syncPeriodControls();
    const request = ++ticket;
    reload.disabled = exportButton.disabled = true;
    feedback.textContent = 'Đang tải báo cáo…';

    const p = periodSelect.value;
    const params = new URLSearchParams();
    if (p !== 'all') {
      params.set('period', p);
      params.set('year', yearSelect.value);
      if (p === 'month') params.set('month', monthSelect.value);
    }
    const endpoint = params.toString() ? `/admin/reports?${params.toString()}` : '/admin/reports';

    try {
      const data = await profileRequest(endpoint);
      if (!root.isConnected || request !== ticket) return;
      displayed = data;

      output.replaceChildren();

      // 1. Meta context bar (Clean, natural, no dot separators or fake live indicator)
      const metaBar = node('div', undefined, 'report-meta-strip');
      const formattedDate = new Date(data.generatedAt).toLocaleString('vi-VN', {
        timeZone: 'Asia/Ho_Chi_Minh',
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
      });

      metaBar.innerHTML = `
        <div class="report-meta-item">
          <span class="report-meta-label">Phạm vi:</span>
          <strong class="report-meta-val">${data.scopeLabel || 'Toàn thời gian'}</strong>
        </div>
        <div class="report-meta-item">
          <span class="report-meta-label">Cập nhật:</span>
          <time class="report-meta-val">${formattedDate}</time>
        </div>
      `;
      output.append(metaBar);

      // Extract metrics from backend
      const comm = data.commercial || {};
      const totalGMV = comm.totalBudgetGMV || 0;
      const avgBudget = comm.avgWeeklyBudget || 0;
      const totalMeals = comm.totalMeals || 0;
      const pendingCount = data.proposals?.CHO_DUYET ?? 0;

      // 2. Operational KPIs
      const studentUnit = data.period && data.period !== 'all' ? 'tài khoản mới' : 'sinh viên';
      const commercialCards = [
        {
          label: 'Tổng ngân sách thực đơn',
          value: formatVND(totalGMV)
        },
        {
          label: 'Quy mô sinh viên',
          value: `${Number(data.students || 0).toLocaleString('vi-VN')} ${studentUnit}`
        },
        {
          label: 'Kho món đang phục vụ',
          value: `${Number(comm.activeDishes || 0).toLocaleString('vi-VN')} món`
        },
        {
          label: 'Bữa ăn đã lên',
          value: `${Number(totalMeals).toLocaleString('vi-VN')} bữa ăn`
        }
      ];

      const cards = node('div', undefined, 'admin-dashboard-grid stats-reports-grid commercial-kpi-grid');
      for (const t of commercialCards) {
        const card = node('section', undefined, 'shopping-card admin-metric-tile');
        const label = node('span', t.label, 'metric-tile-title');
        const num = node('strong', t.value, 'report-number');
        card.append(label, num);
        cards.append(card);
      }
      output.append(cards);

      // 2b. Saved budgets and planned ingredient costs.
      const chartsRow = node('div', undefined, 'report-charts-grid');

      const chartSeries = comm.chart || [];
      const maxGMV = Math.max(1, ...chartSeries.map(b => b.gmv || 0));
      const hasChartData = chartSeries.some(b => (b.gmv || 0) > 0 || (b.plans || 0) > 0);
      const chartCard = node('section', undefined, 'commercial-demand-card report-chart-card');
      const chartHead = `
        <div class="demand-header">
          <h2 class="demand-title">Ngân sách thực đơn theo thời gian</h2>
          <span class="report-chart-note">Tổng ngân sách thực đơn theo thời gian</span>
        </div>
      `;
      if (!hasChartData) {
        chartCard.innerHTML = chartHead + '<p class="demand-sub">Chưa có thực đơn phát sinh trong kỳ này.</p>';
      } else {
        const yTicks = [maxGMV, Math.round(maxGMV / 2), 0];
        chartCard.innerHTML = chartHead;
        const vchart = node('div', undefined, 'report-vchart');
        const yAxis = node('div', undefined, 'report-vchart-y');
        for (const v of yTicks) yAxis.append(node('span', formatShortVND(v)));
        const plot = node('div', undefined, `report-vchart-plot${chartSeries.length > 6 ? ' is-wide' : ''}`);
        const grid = node('div', undefined, 'report-vchart-grid');
        grid.append(node('span'), node('span'), node('span'));
        const bars = node('div', undefined, 'report-vchart-bars');
        const years = new Set(chartSeries.map(item => String(item.label || '').split('/')[1]).filter(Boolean));
        for (const [idx, b] of chartSeries.entries()) {
          const gmv = b.gmv || 0;
          const plans = b.plans || 0;
          const barH = gmv > 0 ? Math.max(6, Math.round((gmv / maxGMV) * 136)) : 0;
          const col = node('div', undefined, 'report-vchart-col');
          col.dataset.tip = `${b.label}: ${formatVND(gmv)} (${plans} thực đơn)`;
          const track = node('div', undefined, 'report-vchart-track');
          const lbl = node('span', gmv > 0 ? formatShortVND(gmv) : '0', `vbar-count${gmv === 0 ? ' is-zero' : ''}`);
          track.append(lbl);
          if (gmv > 0) {
            const bar = node('span', undefined, 'vbar-gmv');
            bar.style.height = `${barH}px`;
            track.append(bar);
          }
          const [mPart, yPart] = String(b.label || '').split('/');
          const prevY = idx > 0 ? String(chartSeries[idx - 1].label || '').split('/')[1] : null;
          const shortX = chartSeries.length > 6
            ? (years.size > 1 && yPart && (idx === 0 || yPart !== prevY) ? `${mPart}/${yPart.slice(-2)}` : mPart)
            : b.label;
          const xLbl = node('span', shortX, 'report-vchart-x');
          xLbl.title = b.label;
          col.append(track, xLbl);
          bars.append(col);
        }
        plot.append(grid, bars);
        vchart.append(yAxis, plot);
        chartCard.append(vchart);
      }

      const groupSpending = comm.groupSpending || [];
      const totalGroupAmt = groupSpending.reduce((s, g) => s + (g.amount || 0), 0) || 1;
      const maxGroupAmt = Math.max(1, ...groupSpending.map(g => g.amount || 0));
      const groupCard = node('section', undefined, 'commercial-demand-card report-chart-card');
      const groupHead = `
        <div class="demand-header">
          <h2 class="demand-title">Dự toán theo nhóm nguyên liệu</h2>
        </div>
      `;
      if (groupSpending.length === 0) {
        groupCard.innerHTML = groupHead + '<p class="demand-sub">Chưa có dữ liệu nguyên liệu trong kỳ này.</p>';
      } else {
        groupCard.innerHTML = groupHead;
        const list = node('div', undefined, 'report-hbar-list');
        for (const g of groupSpending) {
          const pct = Math.round(((g.amount || 0) / totalGroupAmt) * 100);
          const w = Math.round(((g.amount || 0) / maxGroupAmt) * 100);
          const row = node('div', undefined, 'report-hbar-row');
          const meta = node('div', undefined, 'report-hbar-meta');
          meta.append(
            node('span', g.name, 'report-hbar-name'),
            node('span', `${formatVND(g.amount)} (${pct}%)`, 'report-hbar-val')
          );
          const track = node('div', undefined, 'report-hbar-track');
          const fill = node('span');
          fill.style.width = `${Math.max(3, w)}%`;
          track.append(fill);
          row.append(meta, track);
          list.append(row);
        }
        groupCard.append(list);
      }

      chartsRow.append(chartCard, groupCard);
      output.append(chartsRow);

      // 3. Top grocery demand
      const topIngs = comm.topIngredients || [];
      if (topIngs.length > 0) {
        const ingCard = node('section', undefined, 'commercial-demand-card');
        ingCard.innerHTML = `
          <div class="demand-header">
            <h2 class="demand-title">Nguyên liệu có dự toán cao nhất</h2>
            <a class="auth-secondary demand-action-btn" href="#/admin/ingredients">Quản lý nguyên liệu</a>
          </div>
          <div class="demand-table-wrap">
            <table class="commercial-demand-table">
              <thead>
                <tr>
                  <th>Nguyên liệu</th>
                  <th class="col-num">Tổng lượng cần mua</th>
                  <th class="col-num">Dự toán</th>
                </tr>
              </thead>
              <tbody>
                ${topIngs.map(ing => `
                  <tr>
                    <td>${formatIngName(ing.name)}</td>
                    <td class="col-num">${formatIngQty(ing.quantity, ing.unit)}</td>
                    <td class="col-num"><strong>${formatVND(ing.amount)}</strong></td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        `;
        output.append(ingCard);
      }

      // 3b. Phase 3: Student-Segment & Recommendation Optimization Insights
      const ins = data.recommendationInsights;
      if (ins) {
        const insCard = node('section', undefined, 'commercial-demand-card admin-insights-card');
        const renderBarList = (items, emptyMsg) => {
          if (!items || !items.length) return `<p class="auth-copy">${emptyMsg}</p>`;
          const maxVal = Math.max(...items.map(x => Number(x.count || 0)), 1);
          return items.map(x => {
            const pct = Math.round((Number(x.count || 0) / maxVal) * 100);
            return `<div class="insight-bar-item">
              <div class="insight-kv-row"><span>${x.label || x.name}</span><strong>${x.count}</strong></div>
              <progress class="insight-progress" value="${pct}" max="100"></progress>
            </div>`;
          }).join('');
        };
        insCard.innerHTML = `
          <div class="demand-header">
            <div>
              <h2 class="demand-title">Phân tích tệp sinh viên &amp; Tối ưu hệ thống gợi ý</h2>
              <p class="auth-copy">Số liệu hành vi giúp tinh chỉnh kho món ăn và thuật toán gợi ý sát nhu cầu thực tế.</p>
            </div>
            <div class="insight-pills-wrap">
              <span class="insight-pantry-pill">Tủ lạnh: <strong>${ins.pantryUsers || 0}</strong> SV (${ins.pantryItemsTotal || 0} nguyên liệu)</span>
              <span class="insight-pantry-pill">Tiết kiệm đồ sẵn: <strong>${new Intl.NumberFormat('vi-VN').format(ins.pantrySavingsTotal || 0)} đ</strong> (${ins.pantrySavedItems || 0} món)</span>
            </div>
          </div>
          <div class="admin-insights-grid">
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Phân khúc ngân sách / tuần</h3>
              ${renderBarList(ins.budgetSegments, 'Chưa có dữ liệu')}
            </div>
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Chế độ ăn &amp; Khẩu phần</h3>
              ${renderBarList([...(ins.dietDistribution || []), ...(ins.householdSegments || [])], 'Chưa có dữ liệu')}
            </div>
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Dụng cụ nấu &amp; Nguyên liệu trong tủ lạnh phổ biến</h3>
              ${renderBarList([...(ins.topTools || []).slice(0, 3), ...(ins.topPantryIngredients || []).slice(0, 3)], 'Chưa có dữ liệu')}
            </div>
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Top món được lên thực đơn &amp; yêu thích</h3>
              ${renderBarList([...(ins.topFavorites || []).slice(0, 3), ...(ins.topPlannedDishes || []).slice(0, 3)], 'Chưa có dữ liệu món ăn')}
            </div>
          </div>
        `;
        output.append(insCard);
      }

      // 4. Operation & Proposal Pipeline
      const counts = Object.entries(stateMeta).map(([state, meta]) => ({
        state,
        label: meta.label,
        count: data.proposals[state] ?? 0,
        meta
      }));
      const totalProposals = data.proposalTotal || counts.reduce((acc, c) => acc + c.count, 0) || 1;

      const statusSection = node('section', undefined, 'admin-report-section commercial-pipeline-section');
      
      // Section Header
      const sectionHeader = node('div', undefined, 'report-section-header');
      const headerTitle = node('div', undefined, 'report-section-title-wrap');
      headerTitle.append(
        node('h2', 'Đề xuất theo trạng thái', 'report-section-title')
      );
      const totalBadge = node('div', undefined, 'report-total-badge');
      totalBadge.innerHTML = `<span id="admin-pending-count">${pendingCount > 0 ? `${pendingCount} đề xuất chờ duyệt` : 'Không có đề xuất chờ duyệt'}</span>`;
      sectionHeader.append(headerTitle, totalBadge);
      statusSection.append(sectionHeader);

      // Clean 5-column Operational Data Table
      const table = node('table', undefined, 'admin-report-table');
      table.setAttribute('aria-label', 'Đề xuất theo trạng thái hiện tại');

      const thead = table.createTHead();
      const headRow = thead.insertRow();
      for (const col of [
        { name: 'Trạng thái', cls: 'col-state' },
        { name: 'Số lượng', cls: 'col-count' },
        { name: 'Tỷ lệ', cls: 'col-pct' },
        { name: 'Phân bổ', cls: 'col-bar' },
        { name: 'Thao tác', cls: 'col-action' }
      ]) {
        const th = node('th', col.name, col.cls);
        th.scope = 'col';
        headRow.append(th);
      }

      const tbody = table.createTBody();
      for (const item of counts) {
        const pct = Math.round((item.count / totalProposals) * 100);
        const row = tbody.insertRow();

        // 1. Badge State
        const tdState = node('th', undefined, 'cell-state');
        tdState.scope = 'row';
        const badge = node('span', item.label, `report-badge ${item.meta.class}`);
        tdState.append(badge);

        // 2. Count
        const tdCount = node('td', `${item.count} món`, 'cell-count report-td-count');

        // 3. Percentage
        const tdPct = node('td', `${pct}%`, 'cell-pct report-td-pct');

        // 4. Visual Track Bar
        const tdBar = node('td', undefined, 'cell-bar');
        const track = node('div', undefined, 'report-status-track');
        const fill = node('span', undefined, `report-status-fill ${item.meta.class}`);
        fill.style.width = `${pct}%`;
        track.append(fill);
        tdBar.append(track);

        // 5. Direct Action Button
        const tdAction = node('td', undefined, 'cell-action');
        if (item.state === 'CHO_DUYET' && item.count > 0) {
          const btn = node('a', `${item.meta.actionText} (${item.count})`, 'auth-primary table-action-btn');
          btn.href = '#/admin/proposals';
          tdAction.append(btn);
        } else if (item.state === 'CONG_KHAI') {
          const btn = node('a', item.meta.actionText, 'auth-secondary table-action-btn');
          btn.href = '#/admin/dishes';
          tdAction.append(btn);
        } else {
          const btn = node('a', item.meta.actionText, 'auth-secondary table-action-btn');
          btn.href = '#/admin/proposals';
          tdAction.append(btn);
        }

        row.append(tdState, tdCount, tdPct, tdBar, tdAction);
      }
      statusSection.append(table);

      output.append(statusSection);

      feedback.textContent = '';
    } catch (error) {
      if (root.isConnected && request === ticket) {
        feedback.textContent = 'Chưa thể tải báo cáo. ' + error.message;
      }
    } finally {
      if (request === ticket) {
        reload.disabled = false;
        exportButton.disabled = !displayed;
      }
    }
  }

  periodSelect.onchange = load;
  monthSelect.onchange = load;
  yearSelect.onchange = load;
  reload.onclick = load;
  exportButton.onclick = async () => {
    if (!displayed) return;
    reload.disabled = exportButton.disabled = true;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await sessionFetch('/api/admin/reports/export', {
        method: 'POST',
        credentials: 'same-origin',
        cache: 'no-store',
        signal: controller.signal,
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': session?.csrfToken },
        body: JSON.stringify({ token: displayed.exportToken })
      });
      if (!response.ok) {
        const data = await response.json();
        throw new Error(data?.error?.message || 'Chưa thể xuất báo cáo.');
      }
      const url = URL.createObjectURL(await response.blob());
      const link = node('a');
      link.href = url;
      link.download = 'Comi-tong-hop.xlsx';
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      feedback.textContent = '';
      adminToast('Đã xuất báo cáo đang hiển thị.');
    } catch (error) {
      feedback.textContent = error.message;
    } finally {
      clearTimeout(timer);
      reload.disabled = false;
      exportButton.disabled = !displayed;
    }
  };

  try {
    session = verifiedSession ?? await authRequest('me');
  } catch {}
  load();
}
