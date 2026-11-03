import { authRequest, profileRequest } from './api.js';
function el(tag, text, cls) { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; }
const amount = value => BigInt(String(value).split('.')[0]);
const money = value => value === null ? 'Chưa có dữ liệu thực chi' : `${new Intl.NumberFormat('vi-VN').format(amount(value))} VNĐ`;
export async function mountStatistics(root) {
  let sequence = 0;
  root.textContent = 'Đang kiểm tra phiên đăng nhập…';
  try { await authRequest('me'); } catch (error) { if (!root.isConnected) return; root.replaceChildren(el('p', error.message)); const link = el('a', 'Đăng nhập tại Hồ sơ', 'soft-link'); link.href = '#/profile'; root.append(link); return; }
  if (!root.isConnected) return;
  root.innerHTML = '<section class="card menu-toolbar"><label>Chế độ<select id="statistics-mode"><option value="week">Theo tuần</option><option value="month">Theo tháng</option></select></label><label id="statistics-week-label">Chọn ngày trong tuần<input type="date" id="statistics-week"></label><label id="statistics-month-label" hidden>Chọn tháng<input type="month" id="statistics-month"></label></section><div id="statistics-body" aria-live="polite"></div>';
  const mode = root.querySelector('#statistics-mode'), week = root.querySelector('#statistics-week'), month = root.querySelector('#statistics-month'), body = root.querySelector('#statistics-body');
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()); week.value = today; month.value = today.slice(0, 7);
  mode.onchange = () => { root.querySelector('#statistics-week-label').hidden = mode.value !== 'week'; root.querySelector('#statistics-month-label').hidden = mode.value !== 'month'; load(); }; week.onchange = month.onchange = () => load();
  async function load() {
    const request = ++sequence, currentMode = mode.value, period = currentMode === 'week' ? week.value : month.value;
    body.replaceChildren(el('p', 'Đang tải thống kê…')); // Remove stale period/data together.
    try {
      const data = await profileRequest(`/statistics/${currentMode}?${currentMode === 'week' ? 'start' : 'month'}=${encodeURIComponent(period)}`);
      if (!root.isConnected || request !== sequence) return;
      if (currentMode === 'week') week.value = data.start;
      render(data);
    } catch (error) { if (!root.isConnected || request !== sequence) return; const retry = el('button', 'Thử lại', 'auth-secondary'); retry.type = 'button'; retry.onclick = () => load(); const p = el('p', error.status === 0 || error.status >= 500 ? 'Chưa thể tải thống kê chi tiêu. Vui lòng thử lại.' : error.message); p.setAttribute('role', 'alert'); body.replaceChildren(p, retry); }
  }
  function render(data) {
    body.replaceChildren(); const card = el('section', undefined, 'card shopping-card'); body.append(card);
    card.append(el('h2', data.mode === 'week' ? `Tuần ${data.start} – ${data.end}` : `Tháng ${data.month}`));
    if (data.mode === 'week') {
      if (!data.plan) { card.append(el('p', 'Bạn chưa có kế hoạch đã xác nhận cho tuần này.')); return; }
      const dl = el('dl', undefined, 'statistics-summary');
      for (const [label, value] of [['Ngân sách kế hoạch', data.plan.nganSachChot], ['Tổng chi phí dự kiến', data.plan.tongDuToan], ['Tổng thực chi đã ghi nhận', data.tongThucChi], ['Chênh lệch ngân sách', data.chenhLech]]) { dl.append(el('dt', label), el('dd', money(value))); }
      card.append(dl);
      if (data.chenhLech !== null && amount(data.chenhLech) < 0n) card.append(el('p', `Vượt ngân sách: ${money(String(-amount(data.chenhLech)))}`, 'statistics-over-budget'));
      card.append(el('p', `Đã ghi tiền ${data.recordedBatches}/${data.totalBatches} đợt · Còn ${data.unallocatedMeals} bữa chưa phân bổ`));
      if (!data.totalBatches) card.append(el('p', 'Bạn chưa tạo đợt mua cho kế hoạch này.'));
      else if (!data.recordedBatches) card.append(el('p', 'Chưa có dữ liệu thực chi.'));
      else if (data.recordedBatches < data.totalBatches) card.append(el('p', 'Số liệu chỉ bao gồm các đợt mua đã ghi nhận tổng tiền.'));
    } else {
      card.append(el('p', `Tổng thực chi: ${money(data.tongThucChi)}`));
      if (data.tongThucChi === null) card.append(el('p', 'Chưa có dữ liệu thực chi được ghi nhận trong tháng này.'));
    }
    if (!data.batches.length) return;
    const chart = el('section', undefined, 'card shopping-card'); chart.append(el('h2', data.mode === 'week' ? 'Dự toán và thực chi theo đợt' : 'Thực chi theo ngày')); body.append(chart);
    const points = data.mode === 'week' ? data.batches.flatMap(b => [{ label: `${b.tenDot} · Dự toán`, value: b.tongDuToan, kind: 'estimate' }, { label: `${b.tenDot} · Thực chi`, value: b.tongThucChi, kind: 'actual' }]) : data.days.map(d => ({ label: d.date, value: d.tongThucChi, kind: 'actual' }));
    const maximum = points.reduce((max, p) => p.value !== null && amount(p.value) > max ? amount(p.value) : max, 0n);
    for (const point of points) { const row = el('div', undefined, 'statistics-bar'); row.append(el('span', point.label), el('strong', point.value === null ? 'Chưa ghi nhận' : money(point.value))); if (point.value !== null) { const meter = document.createElement('meter'); meter.min = 0; meter.max = 10000; meter.value = maximum ? Number(amount(point.value) * 10000n / maximum) : 0; meter.setAttribute('aria-label', `${point.label}: ${money(point.value)}`); meter.className = point.kind; row.append(meter); } chart.append(row); }
    const list = el('section', undefined, 'card shopping-card'); list.append(el('h2', 'Danh sách đối chiếu')); body.append(list);
    for (const batch of data.batches) { const item = el('article', undefined, 'statistics-batch'); item.append(el('h3', batch.tenDot), el('p', `Ngày mua: ${batch.ngayMuaThucTe || 'Chưa ghi nhận'}`), el('p', `Dự toán: ${money(batch.tongDuToan)}`), el('p', batch.tongThucChi === null ? 'Thực chi: Chưa ghi nhận' : `Thực chi: ${money(batch.tongThucChi)}`)); list.append(item); }
  }
  await load();
}
