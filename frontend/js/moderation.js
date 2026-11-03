import { authRequest, profileRequest } from './api.js';
import { installFieldValidation, validateTrimmedFields, requiredGroup } from './form-validation.js';
const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function n(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(text, action, primary = false) { const el = n('button', text, primary ? 'auth-primary' : 'auth-secondary'); el.type = 'button'; el.onclick = action; return el; }
function field(text, tag, name, value = '') { const label = n('label', text); const el = document.createElement(tag); el.name = name; el.required = true; if (tag === 'input') el.type = 'text'; el.value = value; label.append(el); return [label, el]; }
export async function mountModeration(root) {
  let session, catalog, sequence = 0;
  root.textContent = 'Đang kiểm tra quyền quản trị…';
  try { session = await authRequest('me'); if (session.account.vaiTro !== 'QUAN_TRI_VIEN') throw new Error('Chức năng này dành cho Quản trị viên.'); catalog = await profileRequest('/admin/options'); }
  catch (error) { if (root.isConnected) { root.replaceChildren(n('p', error.message)); const link = n('a', 'Đến Hồ sơ để đăng nhập', 'soft-link'); link.href = '#/profile'; root.append(link); } return; }
  if (!root.isConnected) return;
  const api = (path, method = 'GET', body) => profileRequest(`/admin${path}`, { method, body, csrf: session.csrfToken });
  async function list(message = '') {
    const request = ++sequence; root.textContent = 'Đang tải đề xuất chờ duyệt…';
    try { const rows = await api('/proposals'); if (!root.isConnected || request !== sequence) return; root.replaceChildren(n('p', message)); if (!rows.length) root.append(n('p', 'Không có đề xuất đang chờ duyệt.', 'card shopping-card')); for (const row of rows) { const card = n('section', undefined, 'card shopping-card'); card.append(n('h2', row.tenMon), n('p', `Người gửi: ${row.nguoiGui} · ${new Date(row.ngayGui).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })}`), button('Xem xét đề xuất', () => edit(row.maDeXuat), true)); root.append(card); } }
    catch (error) { if (root.isConnected && request === sequence) root.replaceChildren(n('p', error.message), button('Thử lại', () => list())); }
  }
  async function edit(identity) {
    const request = ++sequence; root.textContent = 'Đang tải chi tiết…';
    let data; try { data = await api(`/proposals/${identity}`); } catch (error) { if (root.isConnected) root.replaceChildren(n('p', error.message), button('Về danh sách', () => list())); return; }
    if (!root.isConnected || request !== sequence) return;
    let dirty = false, quoteSequence = 0, timer; const mappings = [], normalized = new Map(); root.replaceChildren();
    const form = n('form', undefined, 'card shopping-card proposal-form'); root.append(form); installFieldValidation(form);
    form.append(n('h2', `Xét duyệt: ${data.tenMon}`), n('p', `Người gửi: ${data.nguoiGui}`));
    const submitted = n('p', `Thời điểm gửi: ${new Date(data.ngayGui).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })} (Việt Nam)`); submitted.id = 'moderation-submitted'; form.append(submitted);
    const [nameWrap, name] = field('Tên món chuẩn hóa', 'input', 'tenMon', data.tenMon); name.maxLength = 200;
    const [dietWrap, diet] = field('Chay/mặn', 'select', 'loaiChayMan'); for (const [value, text] of [['MAN', 'Mặn'], ['CHAY', 'Chay']]) { const o = n('option', text); o.value = value; diet.append(o); } diet.value = data.loaiChayMan;
    const meals = n('fieldset'); meals.append(n('legend', 'Bữa ăn phù hợp')); for (const [value, text] of Object.entries(mealNames)) { const label = n('label', text, 'shopping-check'), box = document.createElement('input'); box.type = 'checkbox'; box.value = value; box.checked = data.buaAn.includes(value); label.prepend(box); meals.append(label); }
    const sourceArea = n('fieldset'); sourceArea.append(n('legend', 'Dữ liệu gốc và liên kết nguyên liệu')); const normalizedArea = n('fieldset'); normalizedArea.append(n('legend', 'Công thức cuối cho một người'));
    for (const source of data.ingredients) {
      const row = n('section', undefined, 'proposal-row'); row.append(n('p', `${source.tenNguyenLieuMoi ? 'Nguyên liệu đề xuất mới' : 'Nguyên liệu danh mục'}: ${source.tenNguyenLieuMoi || source.tenNguyenLieuDaChon} · ${source.soLuong} ${source.tenDonViDeXuat || source.kyHieuDonViDaChon}`));
      const [wrap, select] = field('Chọn nguyên liệu danh mục tương ứng', 'select', 'mapping'); const empty = n('option', 'Chọn nguyên liệu đang sử dụng'); empty.value = ''; select.append(empty); for (const ingredient of catalog.ingredients) { const o = n('option', ingredient.tenNguyenLieu); o.value = ingredient.maNguyenLieu; select.append(o); } select.value = String(source.maNguyenLieuDaChon || ''); mappings.push({ source, select }); select.onchange = () => { dirty = true; renderNormalized(); schedule(); }; row.append(wrap); sourceArea.append(row);
    }
    function renderNormalized() {
      const groups = new Map(); for (const entry of mappings) { if (entry.select.value) { const id = Number(entry.select.value); if (!groups.has(id)) groups.set(id, []); groups.get(id).push(entry.source); } }
      normalizedArea.querySelectorAll('section').forEach(el => el.remove());
      for (const [id, sources] of groups) {
        const ingredient = catalog.ingredients.find(x => x.maNguyenLieu === id); let state = normalized.get(id);
        if (!state) { state = { quantity: sources.length === 1 ? String(sources[0].soLuong) : '', unit: sources.length === 1 && ingredient.units.some(x => x.maDonVi === sources[0].maDonViDaChon) ? String(sources[0].maDonViDaChon) : '', count: sources.length }; normalized.set(id, state); }
        if (sources.length > 1 && state.count !== sources.length) state.quantity = ''; state.count = sources.length;
        const row = n('section', undefined, 'proposal-row'); row.append(n('strong', ingredient.tenNguyenLieu)); if (sources.length > 1) row.append(n('p', 'Có nhiều nguồn liên kết. Nhập tổng lượng chuẩn hóa phù hợp; không tự cộng các đơn vị khác nhau.'));
        const [qtyWrap, qty] = field('Định lượng cuối', 'input', 'finalQuantity', state.quantity); qty.type = 'number'; qty.min = '.001'; qty.step = '.001';
        const [unitWrap, unit] = field('Đơn vị cuối', 'select', 'finalUnit'); const blank = n('option', 'Chọn đơn vị'); blank.value = ''; unit.append(blank); for (const choice of ingredient.units) { const o = n('option', choice.kyHieu); o.value = choice.maDonVi; unit.append(o); } unit.value = state.unit;
        qty.oninput = () => { state.quantity = qty.value; schedule(); }; unit.onchange = () => { state.unit = unit.value; schedule(); }; row.append(qtyWrap, unitWrap); normalizedArea.append(row);
      }
    }
    const tools = n('fieldset'); tools.append(n('legend', 'Dụng cụ')); for (const tool of catalog.tools) { const label = n('label', tool.tenDungCu, 'shopping-check'), box = document.createElement('input'); box.type = 'checkbox'; box.value = tool.maDungCu; box.checked = data.dungCu.includes(tool.maDungCu); label.prepend(box); tools.append(label); }
    const validateMeals = requiredGroup(meals, 'bữa ăn phù hợp'), validateTools = requiredGroup(tools, 'dụng cụ');
    const [instructionsWrap, instructions] = field('Hướng dẫn chế biến', 'textarea', 'huongDanCheBien', data.huongDanCheBien); instructions.rows = 5;
    const quote = n('p', 'Hoàn thiện nguyên liệu chuẩn hóa để xem dự toán.'); quote.id = 'admin-quote'; const feedback = n('p'); feedback.id = 'admin-error'; feedback.setAttribute('role', 'alert');
    const cancel = button('Hủy', () => { if (!dirty || window.confirm('Bỏ các thay đổi chưa lưu?')) { clearTimeout(timer); ++quoteSequence; list(); } }); const reject = button('Từ chối', rejectionDialog), approve = n('button', 'Duyệt và công khai', 'auth-primary'); approve.type = 'submit'; const actions = n('div', undefined, 'editor-actions'); actions.append(cancel, reject, approve);
    form.append(nameWrap, dietWrap, meals, sourceArea, normalizedArea, n('p', 'Nếu nguyên liệu chưa có trong danh mục, cần bổ sung và chuẩn hóa danh mục trước khi duyệt. Không nhập giá ước tính thay cho giá tham chiếu.'), tools, quote, instructionsWrap, feedback, actions);
    const catalogLink = n('a', 'Bổ sung nguyên liệu (mở thẻ mới)', 'soft-link'); catalogLink.href = '#/admin/ingredients'; catalogLink.target = '_blank'; catalogLink.rel = 'noopener';
    const refreshCatalog = button('Tải lại danh mục nguyên liệu', async () => {
      refreshCatalog.disabled = true;
      try {
        catalog = await profileRequest('/admin/options');
        if (!form.isConnected) return;
        for (const { select } of mappings) {
          const selected = select.value; select.replaceChildren(new Option('Chọn nguyên liệu đang sử dụng', ''));
          for (const ingredient of catalog.ingredients) select.add(new Option(ingredient.tenNguyenLieu, ingredient.maNguyenLieu));
          select.value = selected;
        }
        renderNormalized(); schedule(); feedback.textContent = 'Đã tải lại danh mục. Chọn nguyên liệu vừa bổ sung ở dòng nguồn tương ứng.';
      } catch (error) { feedback.textContent = error.message; }
      finally { refreshCatalog.disabled = false; }
    });
    sourceArea.append(catalogLink, refreshCatalog);
    function payload() { const mapping = mappings.map(entry => { if (!entry.select.value) throw new Error('Vui lòng liên kết tất cả nguyên liệu nguồn.'); return { maThanhPhanDX: entry.source.maThanhPhanDX, maNguyenLieu: Number(entry.select.value) }; }); const ids = [...new Set(mapping.map(x => x.maNguyenLieu))]; const ingredients = ids.map(id => { const state = normalized.get(id); if (!state?.quantity || !state.unit) throw new Error('Vui lòng nhập lượng và đơn vị cuối.'); return { maNguyenLieu: id, maDonVi: Number(state.unit), soLuong: state.quantity }; }); return { tenMon: name.value, loaiChayMan: diet.value, huongDanCheBien: instructions.value, buaAn: [...meals.querySelectorAll('input:checked')].map(x => x.value), dungCu: [...tools.querySelectorAll('input:checked')].map(x => Number(x.value)), ingredients, mapping }; }
    function schedule() { dirty = true; clearTimeout(timer); ++quoteSequence; quote.textContent = 'Đang cập nhật dự toán…'; timer = setTimeout(async () => { const seq = ++quoteSequence; try { const result = await api('/quote', 'POST', payload()); if (!form.isConnected || seq !== quoteSequence) return; quote.textContent = result.complete ? `Dự toán chuẩn hóa: ${new Intl.NumberFormat('vi-VN').format(BigInt(result.tongDuKien))} VNĐ` : result.message; } catch (error) { if (form.isConnected && seq === quoteSequence) quote.textContent = `Chưa tính được dự toán: ${error.message}`; } }, 300); }
    async function process(action, body, dialog) { clearTimeout(timer); ++quoteSequence; const controls = [...form.querySelectorAll('input,textarea,select,button')]; controls.forEach(el => { el.disabled = true; }); feedback.textContent = ''; if (dialog) dialog.querySelectorAll('button,input,textarea').forEach(el => { el.disabled = true; }); try { const result = await api(`/proposals/${identity}/${action}`, 'POST', body); if (dialog) dialog.close(); list(result.message + (result.notificationSaved ? '' : ' — Chưa lưu được thông báo; kết quả xử lý đã được giữ.')); } catch (error) { const message = error.status === 0 || error.status >= 500 ? 'Chưa thể lưu kết quả xử lý. Vui lòng thử lại' : error.message; feedback.textContent = message; if (dialog) dialog.querySelector('[role=alert]').textContent = message; } finally { controls.forEach(el => { el.disabled = false; }); if (dialog) dialog.querySelectorAll('button,input,textarea').forEach(el => { el.disabled = false; }); } }
    function rejectionDialog() { const dialog = n('dialog', undefined, 'profile-dialog'), child = document.createElement('form'), [wrap, reason] = field('Lý do từ chối', 'textarea', 'lyDo'); reason.addEventListener('invalid', () => reason.setCustomValidity('Vui lòng nhập lý do từ chối')); reason.addEventListener('input', () => reason.setCustomValidity('')); child.append(n('h2', 'Từ chối đề xuất'), wrap); const error = n('p'); error.setAttribute('role', 'alert'); const confirm = n('button', 'Xác nhận từ chối', 'auth-primary'); confirm.type = 'submit'; child.append(error, button('Hủy', () => dialog.close()), confirm); dialog.append(child); root.append(dialog); dialog.onclose = () => dialog.remove(); dialog.oncancel = e => { if (confirm.disabled) e.preventDefault(); }; child.onsubmit = e => { e.preventDefault(); if (!reason.value.trim()) { error.textContent = 'Vui lòng nhập lý do từ chối.'; return; } process('reject', { lyDo: reason.value }, dialog); }; dialog.showModal(); }
    form.onsubmit = e => { e.preventDefault(); const groupsValid = [validateMeals(meals.querySelectorAll('input:checked').length), validateTools(tools.querySelectorAll('input:checked').length)].every(Boolean); if (!validateTrimmedFields(form) || !groupsValid) return; try { process('approve', payload()); } catch (error) { feedback.textContent = error.message; } }; form.addEventListener('input', () => { dirty = true; schedule(); }); form.addEventListener('change', () => { dirty = true; schedule(); }); renderNormalized(); schedule(); dirty = false;
  }
  await list();
}
