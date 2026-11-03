import { authRequest, profileRequest } from './api.js';
window.addEventListener('mamplan-auth-changed', event => { if (event.detail?.action === 'logout') { try { for (const key of Object.keys(sessionStorage)) if (key.startsWith('mamplan:proposal-attempt:')) sessionStorage.removeItem(key); } catch {} } });
const mealLabels = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function node(tag, text, cls) { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; }
function field(label, tag, name, type = 'text') { const wrap = node('label', label); const input = document.createElement(tag); input.name = name; if (tag === 'input') input.type = type; input.required = true; wrap.append(input); return [wrap, input]; }
function button(label, action) { const b = node('button', label, 'auth-secondary'); b.type = 'button'; b.onclick = action; return b; }
const money = value => `${new Intl.NumberFormat('vi-VN').format(BigInt(String(value).split('.')[0]))} VNĐ`;
export async function mountProposals(root) {
  let session, catalog, rows = [], sequence = 0, timer;
  root.textContent = 'Đang tải danh mục nguyên liệu và dụng cụ…';
  try { session = await authRequest('me'); catalog = await profileRequest('/proposals/options'); }
  catch (error) { if (!root.isConnected) return; root.replaceChildren(node('p', error.message)); const link = node('a', 'Đến Hồ sơ để đăng nhập', 'soft-link'); link.href = '#/profile'; root.append(link, button('Thử lại', () => mountProposals(root))); return; }
  if (!root.isConnected) return;
  root.innerHTML = '<section class="card shopping-card"><h2>Đề xuất món mới</h2><p>Chia sẻ công thức cho một người để quản trị viên xét duyệt. Món chưa duyệt chưa được đưa vào kho công khai hoặc thực đơn của bạn.</p><button type="button" id="proposal-open" class="auth-primary">Đề xuất món mới</button><p id="proposal-success" role="status"></p></section><div id="proposal-editor"></div>';
  const editor = root.querySelector('#proposal-editor'), success = root.querySelector('#proposal-success'), open = root.querySelector('#proposal-open');
  const storageKey = 'mamplan:proposal-attempt:' + session.account.maTaiKhoan;
  let pending = null;
  const attemptPanel = node('section', undefined, 'card shopping-card'); attemptPanel.id = 'proposal-attempt'; attemptPanel.hidden = true; editor.before(attemptPanel);
  function clearAttempt(expectedKey) { if (expectedKey) { const saved = sessionStorage.getItem(storageKey); if (saved && JSON.parse(saved).key !== expectedKey) return; } sessionStorage.removeItem(storageKey); pending = null; attemptPanel.hidden = true; attemptPanel.replaceChildren(); }
  function newRequest() { if (!window.confirm('Lần gửi trước có thể đã được nhận. Bạn muốn tạo một đề xuất mới riêng biệt?')) return; try { clearAttempt(); start(); } catch { success.textContent = 'Chưa thể cập nhật bản nháp trên trình duyệt. Vui lòng thử lại.'; } }
  function showAttempt() {
    open.disabled = true; attemptPanel.hidden = false; attemptPanel.replaceChildren(node('h3', 'Yêu cầu đang chờ xác nhận kết quả'), node('p', pending ? `Món: ${pending.body.tenMon}` : 'Chưa đọc được bản nháp đã lưu.'), node('p', 'Thử lại sẽ dùng đúng nội dung vừa gửi và không tạo bản thứ hai cho cùng yêu cầu.'));
    if (pending) { const detail = node('details'); detail.append(node('summary', 'Xem hướng dẫn đã gửi'), node('p', pending.body.huongDanCheBien, 'recipe-steps')); attemptPanel.append(detail, button('Thử lại yêu cầu vừa gửi', () => sendAttempt())); }
    attemptPanel.append(button('Tạo đề xuất mới', newRequest));
  }
  async function sendAttempt() {
    if (!pending) return;
    const sending = pending; attemptPanel.querySelectorAll('button').forEach(b => { b.disabled = true; });
    success.textContent = 'Đang gửi yêu cầu…';
    try {
      const result = await profileRequest('/proposals', { method: 'POST', csrf: session.csrfToken, body: { ...sending.body, clientRequestId: sending.key } });
      // Clear even after navigation, so a successful response leaves no stale receipt draft.
      clearAttempt(sending.key); if (!root.isConnected) return; editor.replaceChildren(); rows = []; open.disabled = false; success.textContent = result.message;
    } catch (error) {
      if (!root.isConnected) return; success.textContent = error.message;
      if (error.status === 422) {
        const fieldError = editor.querySelector('#proposal-error'); if (fieldError) fieldError.textContent = error.message;
        try { clearAttempt(sending.key); } catch {} editor.querySelectorAll('input,select,textarea,button').forEach(x => { x.disabled = false; }); open.disabled = Boolean(editor.querySelector('form'));
        if (!editor.querySelector('form')) open.disabled = false;
      } else showAttempt();
    } finally { if (root.isConnected) attemptPanel.querySelectorAll('button').forEach(b => { b.disabled = false; }); }
  }
  try {
    const saved = sessionStorage.getItem(storageKey);
    if (saved) { const value = JSON.parse(saved); if (value.owner !== session.account.maTaiKhoan || !value.key || !value.body) throw new Error('Invalid draft'); pending = value; showAttempt(); }
  } catch { open.disabled = true; success.textContent = 'Không đọc được yêu cầu đã lưu trên trình duyệt. Chưa gửi dữ liệu mới.'; attemptPanel.hidden = false; attemptPanel.append(button('Tạo đề xuất mới', newRequest)); }
  open.onclick = start;
  function start() {
    rows = []; editor.replaceChildren(); open.disabled = true; success.textContent = '';
    const form = node('form', undefined, 'card shopping-card proposal-form'); editor.append(form);
    form.addEventListener('invalid', event => { const input = event.target; const label = input.closest('label')?.firstChild?.textContent || 'thông tin'; input.setCustomValidity(input.name === 'soLuong' ? 'Vui lòng nhập định lượng lớn hơn 0, tối đa 3 chữ số thập phân.' : `Vui lòng bổ sung ${label}.`); }, true);
    form.addEventListener('input', event => { if (event.target.setCustomValidity) event.target.setCustomValidity(''); });
    const [nameWrap, name] = field('Tên món ăn', 'input', 'tenMon'); name.maxLength = 200;
    const [dietWrap, diet] = field('Phân loại chay/mặn', 'select', 'loaiChayMan'); for (const [value, text] of [['MAN', 'Mặn'], ['CHAY', 'Chay']]) { const o = node('option', text); o.value = value; diet.append(o); }
    const meals = node('fieldset'); meals.append(node('legend', 'Bữa ăn phù hợp (chọn ít nhất một)'));
    for (const [value, text] of Object.entries(mealLabels)) { const label = node('label', text, 'shopping-check'); const box = document.createElement('input'); box.type = 'checkbox'; box.name = 'buaAn'; box.value = value; label.prepend(box); meals.append(label); }
    const tools = node('fieldset'); tools.append(node('legend', 'Dụng cụ cần có (chọn ít nhất một)'));
    for (const tool of catalog.tools) { const label = node('label', tool.tenDungCu, 'shopping-check'); const box = document.createElement('input'); box.type = 'checkbox'; box.name = 'dungCu'; box.value = tool.maDungCu; label.prepend(box); tools.append(label); }
    const ingredients = node('div'); ingredients.id = 'proposal-ingredients';
    const mealError = node('p'), toolError = node('p'), ingredientError = node('p');
    for (const [error, id] of [[mealError, 'proposal-meals-error'], [toolError, 'proposal-tools-error'], [ingredientError, 'proposal-ingredients-error']]) { error.id = id; error.setAttribute('role', 'alert'); }
    meals.append(mealError); meals.setAttribute('aria-describedby', mealError.id);
    tools.append(toolError); tools.setAttribute('aria-describedby', toolError.id);
    ingredients.setAttribute('aria-describedby', ingredientError.id);
    meals.addEventListener('change', () => { mealError.textContent = ''; });
    tools.addEventListener('change', () => { toolError.textContent = ''; });
    const quote = node('p', 'Thêm nguyên liệu và định lượng để xem dự toán.'); quote.id = 'proposal-quote'; quote.setAttribute('role', 'status');
    const feedback = node('p'); feedback.id = 'proposal-error'; feedback.setAttribute('role', 'alert');
    const [instructionsWrap, instructions] = field('Các bước chế biến', 'textarea', 'huongDanCheBien'); instructions.rows = 5;
    const actions = node('div', undefined, 'editor-actions'), submit = node('button', 'Gửi đề xuất', 'auth-primary'); submit.type = 'submit';
    const cancel = button('Hủy', () => { clearTimeout(timer); ++sequence; editor.replaceChildren(); rows = []; open.disabled = false; }); actions.append(cancel, submit);
    form.append(nameWrap, dietWrap, meals, ingredients, ingredientError, button('Thêm nguyên liệu', () => addRow()), button('Đề xuất nguyên liệu mới', newIngredient), tools, quote, instructionsWrap, feedback, actions);
    function lines() { return rows.map(row => row.value()); }
    function schedule() { ingredientError.textContent = ''; clearTimeout(timer); ++sequence; quote.textContent = 'Đang cập nhật dự toán…'; timer = setTimeout(calculate, 300); }
    async function calculate() {
      const request = ++sequence;
      if (!rows.length) { quote.textContent = 'Vui lòng thêm ít nhất một nguyên liệu.'; return; }
      try { const ingredients = lines(); const value = await profileRequest('/proposals/quote', { method: 'POST', csrf: session.csrfToken, body: { ingredients } }); if (!form.isConnected || request !== sequence) return; quote.textContent = value.complete ? `Chi phí dự kiến: ${money(value.tongDuKien)}` : value.message; }
      catch (error) { if (form.isConnected && request === sequence) quote.textContent = `Chưa tính được dự toán: ${error.message}`; }
    }
    function addRow(newSource) {
      const card = node('section', undefined, 'proposal-row'); let selected, unit, search;
      if (newSource) { card.append(node('strong', `Nguyên liệu đề xuất mới: ${newSource.tenNguyenLieuMoi}`), node('p', `${newSource.giaUocTinh} VNĐ / ${newSource.tenDonViDeXuat}`)); }
      else {
        const [searchWrap, searchInput] = field('Tìm nguyên liệu trong danh mục', 'input', 'search'); search = searchInput; search.required = false;
        const [selectWrap, selectInput] = field('Nguyên liệu có sẵn', 'select', 'maNguyenLieu'); selected = selectInput;
        const [unitWrap, unitInput] = field('Đơn vị', 'select', 'maDonVi'); unit = unitInput;
        let searchSequence = 0;
        async function choices() { clearTimeout(timer); ++sequence; quote.textContent = 'Đang tìm nguyên liệu…'; const request = ++searchSequence; selected.replaceChildren(); unit.replaceChildren(); const placeholder = node('option', 'Chọn nguyên liệu'); placeholder.value = ''; selected.append(placeholder); let matches = catalog.ingredients; if (search.value.trim()) { try { const found = await profileRequest(`/catalog/ingredients?q=${encodeURIComponent(search.value)}`); if (!card.isConnected || request !== searchSequence) return; const ids = new Set(found.map(x => x.maNguyenLieu)); matches = matches.filter(x => ids.has(x.maNguyenLieu)); } catch (error) { if (card.isConnected && request === searchSequence) quote.textContent = `Chưa tìm được nguyên liệu: ${error.message}`; return; } } for (const ingredient of matches) { const o = node('option', ingredient.tenNguyenLieu); o.value = ingredient.maNguyenLieu; selected.append(o); } schedule(); }
        search.oninput = choices; selected.onchange = () => { unit.replaceChildren(); const ingredient = catalog.ingredients.find(x => String(x.maNguyenLieu) === selected.value); for (const one of ingredient?.units || []) { const o = node('option', one.kyHieu); o.value = one.maDonVi; unit.append(o); } schedule(); }; choices(); card.append(searchWrap, selectWrap, unitWrap);
      }
      const [quantityWrap, quantity] = field('Định lượng cho một người', 'input', 'soLuong', 'number'); quantity.min = '.001'; quantity.step = '.001'; card.append(quantityWrap);
      const row = { value: () => { if (!quantity.value || Number(quantity.value) <= 0) throw new Error('Vui lòng nhập định lượng lớn hơn 0.'); if (newSource) return { ...newSource, soLuong: quantity.value }; if (!selected.value || !unit.value) throw new Error('Vui lòng chọn nguyên liệu và đơn vị tương ứng.'); return { maNguyenLieu: Number(selected.value), maDonVi: Number(unit.value), soLuong: quantity.value }; } };
      card.append(button('Bỏ dòng nguyên liệu', () => { rows = rows.filter(r => r !== row); card.remove(); schedule(); })); rows.push(row); ingredients.append(card); quantity.oninput = schedule; if (unit) unit.onchange = schedule; schedule();
    }
    function newIngredient() {
      const dialog = node('dialog', undefined, 'profile-dialog'); const child = document.createElement('form'); child.append(node('h2', 'Đề xuất nguyên liệu mới'));
      const [nWrap, n] = field('Tên nguyên liệu mới', 'input', 'tenNguyenLieuMoi'); n.maxLength = 200; const [uWrap, u] = field('Đơn vị tính', 'input', 'tenDonViDeXuat'); u.maxLength = 200;
      const [pWrap, p] = field('Giá ước tính theo đơn vị (VNĐ)', 'input', 'giaUocTinh', 'number'); p.min = '.01'; p.step = '.01'; const add = node('button', 'Thêm vào đề xuất', 'auth-primary'); add.type = 'submit';
      child.append(nWrap, uWrap, pWrap, button('Hủy', () => dialog.close()), add); dialog.append(child); root.append(dialog); dialog.onclose = () => dialog.remove(); child.onsubmit = e => { e.preventDefault(); if (!n.value.trim() || !u.value.trim()) { n.setCustomValidity('Vui lòng nhập tên và đơn vị.'); n.reportValidity(); return; } addRow({ tenNguyenLieuMoi: n.value.trim(), tenDonViDeXuat: u.value.trim(), giaUocTinh: p.value }); dialog.close(); }; n.oninput = () => n.setCustomValidity(''); u.oninput = () => n.setCustomValidity(''); dialog.showModal();
    }
    form.onsubmit = async event => {
      event.preventDefault(); feedback.textContent = ''; clearTimeout(timer); ++sequence;
      const buaAn = [...meals.querySelectorAll('input:checked')].map(x => x.value), dungCu = [...tools.querySelectorAll('input:checked')].map(x => Number(x.value));
      mealError.textContent = buaAn.length ? '' : 'Vui lòng bổ sung phân loại bữa ăn.';
      toolError.textContent = dungCu.length ? '' : 'Vui lòng bổ sung dụng cụ.';
      ingredientError.textContent = rows.length ? '' : 'Vui lòng bổ sung nguyên liệu.';
      for (const [input, label] of [[name, 'Tên món ăn'], [instructions, 'Các bước chế biến']]) {
        if (!input.value.trim()) { input.setCustomValidity(`Vui lòng bổ sung ${label}.`); input.reportValidity(); return; }
      }
      if (!buaAn.length || !dungCu.length || !rows.length) return;
      let body; try { body = { tenMon: name.value, loaiChayMan: diet.value, buaAn, dungCu, ingredients: lines(), huongDanCheBien: instructions.value }; } catch (error) { feedback.textContent = error.message; return; }
      try {
        const attempt = { owner: session.account.maTaiKhoan, key: crypto.randomUUID(), body };
        sessionStorage.setItem(storageKey, JSON.stringify(attempt)); pending = attempt;
      } catch { feedback.textContent = 'Chưa lưu được yêu cầu trên trình duyệt. Chưa gửi; hãy thử lại để tránh gửi trùng.'; return; }
      form.querySelectorAll('input,select,textarea,button').forEach(control => { control.disabled = true; });
      submit.textContent = 'Đang gửi…';
      showAttempt();
      try { await sendAttempt(); } finally { if (form.isConnected) submit.textContent = 'Gửi đề xuất'; }
    };
    addRow(); name.focus();
  }
}
