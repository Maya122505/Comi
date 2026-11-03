import { authRequest, profileRequest } from './api.js';
const labels = { CHO_DUYET: 'Chờ duyệt', CONG_KHAI: 'Công khai', TU_CHOI: 'Từ chối', NGUNG_PHUC_VU: 'Ngừng phục vụ' };
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
export async function mountSystemReports(root) {
  root.innerHTML = '<section class="card shopping-card"><h1>Báo cáo hệ thống</h1><form class="proposal-form" id="report-filter"><label>Từ ngày<input name="first" type="date" required></label><label>Đến ngày<input name="last" type="date" required></label><button class="auth-primary">Xem báo cáo</button></form><button type="button" id="report-export" class="auth-secondary" disabled>Xuất Excel</button><p id="report-feedback" role="status"></p><div id="report-result"></div></section>';
  const form = root.querySelector('#report-filter'), output = root.querySelector('#report-result'), feedback = root.querySelector('#report-feedback'), exportButton = root.querySelector('#report-export');
  let session, displayed = null, ticket = 0;
  const clearDateErrors = () => { form.elements.first.setCustomValidity(''); form.elements.last.setCustomValidity(''); };
  form.addEventListener('input', clearDateErrors); form.addEventListener('change', clearDateErrors);
  form.addEventListener('invalid', event => { if (event.target.validity.valueMissing) { event.target.setCustomValidity('Vui lòng chọn đầy đủ khoảng thời gian'); feedback.textContent = 'Vui lòng chọn đầy đủ khoảng thời gian'; } }, true);
  function render(data) {
    output.replaceChildren();
    const applied = node('p', `Khoảng đang áp dụng: ${data.first} – ${data.last}`); applied.id = 'report-applied';
    output.append(applied, node('p', `Thời điểm tổng hợp: ${new Date(data.generatedAt).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })} (Việt Nam)`));
    const cards = node('div', undefined, 'admin-dashboard-grid');
    for (const [title, value] of [['Tài khoản sinh viên đăng ký mới', data.students], ['Thực đơn tuần đã xác nhận', data.plans], ['Đề xuất đã gửi', data.proposalTotal]]) { const card = node('section', undefined, 'shopping-card'); card.append(node('h2', title), node('p', String(value), 'report-number')); cards.append(card); }
    output.append(cards);
    const states = node('section'); states.append(node('h2', 'Đề xuất theo trạng thái hiện tại'));
    for (const [state, count] of Object.entries(data.proposals)) {
      const row = node('div', undefined, 'report-bar'), text = node('span', `${labels[state]}: ${count}`), meter = document.createElement('meter'); meter.min = 0; meter.max = Math.max(1, data.proposalTotal); meter.value = count; meter.setAttribute('aria-label', text.textContent); row.append(text, meter); states.append(row);
    }
    output.append(states, node('h2', 'Món ăn yêu thích'), node('p', 'Số sinh viên hiện còn lưu, theo ngày lưu thuộc khoảng đã chọn. Bỏ rồi lưu lại tính theo lần lưu gần nhất.'));
    if (data.favorites.length) {
      const table = node('table', undefined, 'report-table'), head = node('thead'), hr = node('tr'); hr.append(node('th', 'Món ăn'), node('th', 'Số sinh viên')); head.append(hr); table.append(head);
      const body = node('tbody'); for (const item of data.favorites) { const row = node('tr'); row.append(node('td', item.name), node('td', String(item.count))); body.append(row); } table.append(body); output.append(table);
    } else output.append(node('p', 'Không có món được lưu yêu thích trong khoảng đã chọn.'));
    if (!data.students && !data.plans && !data.proposalTotal && !data.favorites.length) output.append(node('p', 'Chưa có dữ liệu trong khoảng thời gian đã chọn'));
  }
  async function load(initial = false) {
    const request = ++ticket; const submit = form.querySelector('button'); submit.disabled = true; exportButton.disabled = true; feedback.textContent = 'Đang tải báo cáo…';
    try {
      const params = initial ? '' : '?' + new URLSearchParams(new FormData(form));
      const result = await profileRequest('/admin/reports' + params);
      if (!root.isConnected || request !== ticket) return;
      displayed = result; render(result); feedback.textContent = '';
      if (initial) { form.elements.first.value = result.first; form.elements.last.value = result.last; }
    } catch (error) { if (root.isConnected && request === ticket) feedback.textContent = `Chưa thể tải báo cáo. ${error.message} Bạn có thể thử lại bằng nút Xem báo cáo.`; }
    finally { if (request === ticket) { submit.disabled = false; exportButton.disabled = !displayed; } }
  }
  form.onsubmit = event => {
    event.preventDefault(); clearDateErrors();
    const first = form.elements.first, last = form.elements.last;
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    if (first.value > last.value) { feedback.textContent = 'Ngày bắt đầu không được sau ngày kết thúc.'; first.setCustomValidity(feedback.textContent); first.reportValidity(); return; }
    if (last.value > today) { feedback.textContent = 'Ngày kết thúc không được sau ngày hiện tại.'; last.setCustomValidity(feedback.textContent); last.reportValidity(); return; }
    load();
  };
  exportButton.onclick = async () => {
    if (!displayed) return; const snapshot = displayed; const filterControls = [...form.querySelectorAll('input,button')]; filterControls.forEach(x => { x.disabled = true; }); exportButton.disabled = true; const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 15000); feedback.textContent = 'Đang xuất Excel…';
    try {
      const response = await fetch('/api/admin/reports/export', { method: 'POST', credentials: 'same-origin', cache: 'no-store', signal: controller.signal, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': session.csrfToken }, body: JSON.stringify({ token: snapshot.exportToken }) });
      if (!response.ok) { if (response.status === 401) window.dispatchEvent(new Event('hashchange')); const error = await response.json(); throw new Error(error?.error?.message || 'Vui lòng thử lại.'); }
      const blob = await response.blob(); if (!root.isConnected) return; const url = URL.createObjectURL(blob), link = document.createElement('a'); link.href = url; link.download = `MamPlan-${snapshot.first}-${snapshot.last}.xlsx`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); feedback.textContent = 'Đã xuất báo cáo đang hiển thị.';
    } catch (error) { if (root.isConnected) feedback.textContent = `Chưa thể xuất báo cáo. ${error.message}`; }
    finally { clearTimeout(timer); filterControls.forEach(x => { x.disabled = false; }); exportButton.disabled = !displayed; }
  };
  try { session = await authRequest('me'); await load(true); } catch (error) { feedback.textContent = error.message; }
}
