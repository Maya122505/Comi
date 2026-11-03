import { authRequest, profileRequest } from './api.js';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const money = value => `${new Intl.NumberFormat('vi-VN').format(BigInt(String(value).split('.')[0]))} VNĐ`;
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(text, action, primary = false) { const el = node('button', text, primary ? 'auth-primary' : 'auth-secondary'); el.type = 'button'; el.onclick = action; return el; }
function input(label, type, name) {
  const wrap = node('label', label); const el = document.createElement('input'); el.type = type; el.name = name; el.required = true;
  el.addEventListener('input', () => el.setCustomValidity(''));
  el.addEventListener('invalid', () => {
    el.setCustomValidity('');
    if (name === 'tenDot' && !el.value.trim()) el.setCustomValidity('Vui lòng nhập tên đợt mua.');
    else if (name === 'tongThucChi') el.setCustomValidity(el.validity.badInput || el.validity.rangeUnderflow || el.validity.stepMismatch ? 'Tổng tiền phải là số nguyên lớn hơn hoặc bằng 0.' : 'Vui lòng nhập tổng tiền thực tế của đợt mua.');
    else if (name === 'ngayMuaThucTe') el.setCustomValidity(el.validity.valueMissing ? 'Vui lòng chọn ngày mua thực tế.' : 'Ngày mua thực tế không hợp lệ.');
    else if (el.validity.valueMissing) el.setCustomValidity(`Vui lòng nhập ${label.toLocaleLowerCase('vi')}.`);
  });
  wrap.append(el); return [wrap, el];
}
const vietnamToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());

export async function mountShopping(root) {
  let session, data, sequence = 0;
  root.textContent = 'Đang tải danh sách đi chợ…';
  try { session = await authRequest('me'); }
  catch (error) { if (!root.isConnected) return; root.replaceChildren(node('p', error.message, 'auth-copy')); const link = node('a', 'Đăng nhập tại Hồ sơ', 'soft-link'); link.href = '#/profile'; root.append(link); return; }
  if (!root.isConnected) return;
  root.innerHTML = '<section class="card menu-toolbar"><label>Chọn ngày trong tuần<input type="date" id="shopping-week"></label><button type="button" class="auth-primary" id="shopping-create">Tạo đợt mua</button><p id="shopping-message" role="status" aria-live="polite"></p></section><div id="shopping-body"></div>';
  const picker = root.querySelector('#shopping-week'), body = root.querySelector('#shopping-body'), message = root.querySelector('#shopping-message'), create = root.querySelector('#shopping-create');
  const api = (path, method = 'GET', payload) => profileRequest(`/shopping${path}`, { method, body: payload, csrf: session.csrfToken });
  picker.onchange = () => load(picker.value); create.onclick = createDialog;
  async function load(start = '') {
    const request = ++sequence; create.disabled = true; body.textContent = 'Đang tải…'; message.textContent = '';
    try {
      const next = await api(`/week${start ? `?start=${encodeURIComponent(start)}` : ''}`);
      if (!root.isConnected || request !== sequence) return;
      data = next; picker.value = data.start; renderList();
    } catch (error) {
      if (!root.isConnected || request !== sequence) return;
      body.replaceChildren(node('p', error.message)); body.append(button('Thử lại', () => load(start)));
    }
  }
  function renderList() {
    body.replaceChildren(); create.disabled = !data.plan || !data.unallocatedMeals.length;
    if (!data.plan) { const card = node('section', undefined, 'card'); card.append(node('p', 'Bạn chưa có thực đơn đã xác nhận cho tuần này.')); const link = node('a', 'Đến Thực đơn', 'soft-link'); link.href = '#/menu'; card.append(link); body.append(card); return; }
    if (!data.unallocatedMeals.length) body.append(node('p', 'Tất cả các bữa tự nấu trong kế hoạch đã được phân bổ vào các đợt mua.', 'auth-copy'));
    if (!data.batches.length) body.append(node('p', 'Bạn chưa tạo đợt mua cho tuần này.', 'auth-copy'));
    for (const batch of data.batches) {
      const card = node('section', undefined, 'card shopping-card'); card.append(node('h2', batch.tenDot), node('p', `Dự kiến mua: ${batch.ngayDuKienMua}`), node('p', `Dự toán: ${money(batch.tongDuToan)} · Thực chi: ${batch.tongThucChi === null ? 'Chưa ghi nhận' : money(batch.tongThucChi)}`), button('Xem danh sách', () => detail(batch.maDotMua))); body.append(card);
    }
  }
  function dialog(title) {
    const el = node('dialog', undefined, 'profile-dialog'); const form = document.createElement('form'); const feedback = node('p'); feedback.setAttribute('role', 'alert'); form.append(node('h2', title)); el.append(form); root.append(el); el.addEventListener('close', () => el.remove());
    const actions = node('div', undefined, 'editor-actions'); const cancel = button('Hủy', () => el.close()); const save = node('button', 'Lưu', 'auth-primary'); save.type = 'submit'; actions.append(cancel, save); el.addEventListener('cancel', event => { if (save.disabled) event.preventDefault(); });
    return { el, form, feedback, actions, save, cancel };
  }
  function createDialog() {
    if (!data?.plan || !data.unallocatedMeals.length) return;
    const d = dialog('Tạo đợt mua'); const [nameWrap, name] = input('Tên đợt mua', 'text', 'tenDot'); name.maxLength = 200;
    const [dateWrap, date] = input('Ngày dự kiến mua', 'date', 'ngayDuKienMua');
    const list = node('fieldset'); list.append(node('legend', 'Chọn các bữa cần mua nguyên liệu')); d.form.append(nameWrap, dateWrap, list, d.feedback, d.actions); d.save.textContent = 'Tạo danh sách';
    const draw = selected => { list.querySelectorAll('label').forEach(el => el.remove()); for (const meal of data.unallocatedMeals) { const label = node('label', undefined, 'shopping-meal'); const box = document.createElement('input'); box.type = 'checkbox'; box.value = meal.maBuaAn; box.checked = selected?.has(String(meal.maBuaAn)) || false; label.append(box, node('span', `${meal.date} · ${meals[meal.loaiBua]} · ${meal.dishes.join(', ')}`)); list.append(label); } };
    draw();
    d.form.onsubmit = async event => {
      event.preventDefault(); const selected = [...list.querySelectorAll('input:checked')].map(el => Number(el.value));
      if (!name.value.trim()) { name.setCustomValidity('Vui lòng nhập tên đợt mua.'); name.reportValidity(); return; }
      if (!selected.length) { d.feedback.textContent = 'Vui lòng chọn ít nhất một bữa để tạo đợt mua.'; return; }
      d.save.disabled = true; d.cancel.disabled = true; d.save.textContent = 'Đang tạo…'; d.feedback.textContent = '';
      try { const result = await api('/batches', 'POST', { maThucDon: data.plan.maThucDon, tenDot: name.value, ngayDuKienMua: date.value, meals: selected }); d.el.close(); message.textContent = result.message; create.disabled = true; await detail(result.maDotMua); }
      catch (error) { d.feedback.textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể tạo đợt mua. Vui lòng thử lại.' : error.message; if (error.status === 409) { try { data = await api(`/week?start=${data.start}`); draw(new Set(selected.map(String))); } catch { /* Keep entered name/date and existing meal selection for retry. */ } } }
      finally { d.save.disabled = false; d.cancel.disabled = false; d.save.textContent = 'Tạo danh sách'; }
    };
    d.el.showModal();
  }
  async function detail(id) {
    const request = ++sequence; body.textContent = 'Đang tải đợt mua…'; create.disabled = true;
    try {
      const batch = await api(`/batches/${id}`); if (!root.isConnected || request !== sequence) return;
      body.replaceChildren(); body.append(button('Về danh sách đợt mua', () => load(picker.value)));
      const summary = node('section', undefined, 'card shopping-card'); const progress = node('p', `Đã mua ${batch.done}/${batch.total} nguyên liệu`); progress.id = 'shopping-progress';
      summary.append(node('h2', batch.tenDot), node('p', `Ngày dự kiến mua: ${batch.ngayDuKienMua}`), node('p', `Dự toán: ${money(batch.tongDuToan)}`), node('p', batch.tongThucChi === null ? 'Thực chi: Chưa ghi nhận' : `Thực chi: ${money(batch.tongThucChi)} · Ngày mua: ${batch.ngayMuaThucTe}`), progress, button(batch.tongThucChi === null ? 'Ghi nhận tổng tiền' : 'Cập nhật tổng tiền', () => actualDialog(batch), true)); body.append(summary);
      const allocation = node('ul'); allocation.id = 'shopping-allocated-meals';
      for (const meal of [...batch.meals].sort((a, b) => a.date.localeCompare(b.date) || Object.keys(meals).indexOf(a.loaiBua) - Object.keys(meals).indexOf(b.loaiBua))) allocation.append(node('li', `${meal.date} · ${meals[meal.loaiBua]}`));
      summary.append(node('h3', 'Các bữa đã phân bổ'), allocation);
      for (const ingredient of batch.ingredients) {
        const card = node('article', undefined, 'card shopping-card'); const label = node('label', undefined, 'shopping-check'); const box = document.createElement('input'); box.type = 'checkbox'; box.checked = ingredient.daMua; box.dataset.ingredient = ingredient.maNguyenLieu; label.append(box, node('strong', ingredient.displayLabel)); card.append(label);
        card.append(node('p', ingredient.quantitySummary ? `${ingredient.quantitySummary.soLuong} ${ingredient.quantitySummary.donVi}` : 'Xem các lượng theo món/bữa'), node('p', `Dự toán: ${money(ingredient.thanhTienDuKien)}`));
        if (ingredient.isAggregateLabel) card.append(node('p', 'Đây là nhãn tổng hợp. Kiểm tra từng tên nguyên liệu trong chi tiết trước khi mua.', 'auth-copy'));
        const sources = node('details'); sources.append(node('summary', 'Chi tiết theo món/bữa')); for (const source of ingredient.sources) { sources.append(node('p', `${source.ngayAn} · ${meals[source.loaiBua]} · ${source.tenMon}: ${source.tenNguyenLieuChot} — ${source.soLuongChot} ${source.kyHieuDonViChot} · ${money(source.thanhTienChot)}`, 'shopping-source')); } card.append(sources);
        const feedback = node('p'); feedback.setAttribute('role', 'alert'); card.append(feedback); body.append(card);
        box.onchange = async () => { const old = ingredient.daMua; box.disabled = true; feedback.textContent = ''; try { await api(`/batches/${id}/ingredients/${ingredient.maNguyenLieu}`, 'PUT', { daMua: box.checked }); ingredient.daMua = box.checked; batch.done += box.checked ? 1 : -1; progress.textContent = `Đã mua ${batch.done}/${batch.total} nguyên liệu`; } catch (error) { box.checked = old; feedback.textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể cập nhật trạng thái nguyên liệu. Vui lòng thử lại.' : error.message; } finally { box.disabled = false; } };
      }
    } catch (error) { if (!root.isConnected || request !== sequence) return; body.replaceChildren(node('p', error.message), button('Thử lại', () => detail(id)), button('Về danh sách', () => load(picker.value))); }
  }
  function actualDialog(batch) {
    const d = dialog(batch.tongThucChi === null ? 'Ghi nhận tổng tiền' : 'Cập nhật tổng tiền'); const [amountWrap, amount] = input('Tổng tiền thực tế (VNĐ)', 'number', 'tongThucChi'); amount.min = '0'; amount.step = '1'; amount.value = batch.tongThucChi === null ? '' : String(batch.tongThucChi).split('.')[0];
    const [dateWrap, date] = input('Ngày mua thực tế', 'date', 'ngayMuaThucTe'); date.max = vietnamToday(); date.value = batch.ngayMuaThucTe || ''; d.form.append(node('p', batch.tenDot), amountWrap, dateWrap, d.feedback, d.actions);
    d.form.onsubmit = async event => { event.preventDefault(); d.save.disabled = true; d.cancel.disabled = true; d.save.textContent = 'Đang lưu…'; d.feedback.textContent = ''; try { await api(`/batches/${batch.maDotMua}/actual`, 'PUT', { tongThucChi: amount.value, ngayMuaThucTe: date.value }); d.el.close(); message.textContent = batch.tongThucChi === null ? 'Ghi nhận tổng tiền thành công!' : 'Cập nhật thành công!'; await detail(batch.maDotMua); } catch (error) { d.feedback.textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể lưu tổng tiền. Vui lòng thử lại.' : error.message; } finally { d.save.disabled = false; d.cancel.disabled = false; d.save.textContent = 'Lưu'; } };
    d.el.showModal();
  }
  await load();
}
