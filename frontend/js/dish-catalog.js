import { authRequest, profileRequest } from './api.js';
import { installFieldValidation, validateTrimmedFields, requiredGroup } from './form-validation.js';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function n(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(text, action) { const el = n('button', text, 'auth-secondary'); el.type = 'button'; el.onclick = async () => { el.disabled = true; try { await action(); } finally { if (el.isConnected) el.disabled = false; } };  return el; }
function field(text, tag, name, value = '') { const label = n('label', text), el = document.createElement(tag); el.name = name; el.required = true; el.value = value; label.append(el); return [label, el]; }
export async function mountDishCatalog(root) {
  let session, catalog, ticket = 0, dirty = false;
  root.innerHTML = '<section class="card shopping-card"><h1>Quản lý món ăn</h1><form id="dish-search" class="proposal-form"><label>Tìm tên món<input name="q" type="search"></label><label>Trạng thái<select name="state"><option value="">Tất cả</option><option value="CONG_KHAI">Công khai</option><option value="NGUNG_PHUC_VU">Ngừng phục vụ</option></select></label><button class="auth-secondary">Tìm kiếm</button></form><button type="button" id="dish-create" class="auth-primary">Thêm món ăn</button><p id="dish-status" role="status"></p><div id="dish-list"></div></section><div id="dish-editor"></div>';
  const status = root.querySelector('#dish-status'), list = root.querySelector('#dish-list'), editor = root.querySelector('#dish-editor');
  const api = (path, method = 'GET', body) => profileRequest('/admin/dishes' + path, { method, body, csrf: session?.csrfToken });
  async function load() {
    const request = ++ticket; status.textContent = 'Đang tải…'; list.replaceChildren();
    try {
      const params = new URLSearchParams(new FormData(root.querySelector('#dish-search'))); for (const [k, v] of [...params]) if (!v) params.delete(k);
      const data = await api('?' + params); if (!root.isConnected || request !== ticket) return;
      list.replaceChildren(); status.textContent = data.length ? `${data.length} món ăn` : 'Không có món phù hợp.';
      for (const row of data) { const card = n('section', undefined, 'shopping-card'); card.append(n('h2', row.tenMon), n('p', `Phiên bản ${row.soPhienBan} · ${row.trangThai === 'CONG_KHAI' ? 'Công khai' : 'Ngừng phục vụ'}`), button('Chỉnh sửa', () => edit(row.maMon)), button(row.trangThai === 'CONG_KHAI' ? 'Ngừng phục vụ' : 'Kích hoạt', () => availability(row.maMon, row.trangThai !== 'CONG_KHAI'))); list.append(card); }
    } catch (error) { if (request === ticket) status.textContent = error.message; }
  }
  async function availability(id, activate) {
    try {
      const row = await api(`/${id}`);
      if (!window.confirm(activate ? `Bạn có muốn công khai lại món ${row.tenMon}?` : `Bạn có chắc chắn muốn ngừng phục vụ món ${row.tenMon}? Món ăn sẽ không được sử dụng cho các lượt đề xuất mới. Thông tin trong thực đơn đã xác nhận vẫn được giữ nguyên.`)) return;
      const result = await api(`/${id}/${activate ? 'activate' : 'stop'}`, 'POST', { expectedToken: row.token }); await load(); status.textContent += ' · ' + result.message;
    } catch (error) { status.textContent = error.message; }
  }
  async function edit(id) {
    if (dirty && !window.confirm('Bỏ các thay đổi chưa lưu?')) return;
    try {
      const [data, options] = await Promise.all([id ? api(`/${id}`) : null, profileRequest('/admin/options')]); catalog = options;
      if (!root.isConnected) return;
      editor.replaceChildren(); const form = n('form', undefined, 'card shopping-card proposal-form'); editor.append(form); installFieldValidation(form);
      form.append(n('h2', data ? 'Chỉnh sửa món ăn' : 'Thêm món ăn'), n('p', 'Công thức cho một người. Dự toán theo giá tham chiếu hiện hành; thực đơn đã xác nhận giữ nguyên.'));
      const [nw, name] = field('Tên món ăn', 'input', 'tenMon', data?.tenMon ?? ''); name.maxLength = 200;
      const [dw, diet] = field('Phân loại chay/mặn', 'select', 'loaiChayMan'); diet.add(new Option('Mặn', 'MAN')); diet.add(new Option('Chay', 'CHAY')); diet.value = data?.loaiChayMan ?? 'MAN';
      const mealBox = n('fieldset'); mealBox.append(n('legend', 'Bữa ăn phù hợp (ít nhất một)'));
      const toolBox = n('fieldset'); toolBox.append(n('legend', 'Dụng cụ cần có (ít nhất một)'));
      function check(parent, text, value, checked) { const label = n('label', text, 'shopping-check'), el = document.createElement('input'); el.type = 'checkbox'; el.value = value; el.checked = checked; label.prepend(el); parent.append(label); }
      for (const [value, text] of Object.entries(meals)) check(mealBox, text, value, data?.buaAn.includes(value) ?? false);
      for (const tool of catalog.tools) check(toolBox, tool.tenDungCu, tool.maDungCu, data?.dungCu.includes(tool.maDungCu) ?? false);
      for (const id of data?.dungCu ?? []) if (!catalog.tools.some(t => t.maDungCu === id)) check(toolBox, 'Dụng cụ không còn sử dụng — bỏ chọn và chọn thay thế', id, true);
      const ingredientArea = n('fieldset'); ingredientArea.append(n('legend', 'Nguyên liệu cho một người')); const rows = [];
      const validateMeals = requiredGroup(mealBox, 'bữa ăn phù hợp'), validateTools = requiredGroup(toolBox, 'dụng cụ'), validateIngredients = requiredGroup(ingredientArea, 'nguyên liệu');
      const quote = n('p', 'Nhập đủ công thức để xem dự toán.'); quote.id = 'dish-quote'; quote.setAttribute('role', 'status');
      const feedback = n('p'); feedback.id = 'dish-error'; feedback.setAttribute('role', 'alert');
      const [iw, instructions] = field('Hướng dẫn chế biến', 'textarea', 'huongDanCheBien', data?.huongDanCheBien ?? ''); instructions.rows = 5;
      let quoteTicket = 0, timer;
      function payload() { return { tenMon: name.value, loaiChayMan: diet.value, huongDanCheBien: instructions.value, buaAn: [...mealBox.querySelectorAll('input:checked')].map(x => x.value), dungCu: [...toolBox.querySelectorAll('input:checked')].map(x => Number(x.value)), ingredients: rows.filter(r => r.el.isConnected).map(r => ({ maNguyenLieu: Number(r.ingredient.value), maDonVi: Number(r.unit.value), soLuong: r.quantity.value })) }; }
      function schedule() { clearTimeout(timer); const seq = ++quoteTicket; quote.textContent = 'Đang cập nhật dự toán…'; timer = setTimeout(async () => { try { const result = await api('/quote', 'POST', payload()); if (form.isConnected && seq === quoteTicket) quote.textContent = `Dự toán: ${new Intl.NumberFormat('vi-VN').format(BigInt(result.tongDuKien))} VNĐ`; } catch (error) { if (form.isConnected && seq === quoteTicket) quote.textContent = error.message; } }, 300); }
      function addRow(value) {
        const el = n('section', undefined, 'proposal-row');
        const [sw, search] = field('Tìm nguyên liệu', 'input', 'ingredientSearch'); search.required = false;
        const [aw, ingredient] = field('Nguyên liệu danh mục', 'select', 'ingredient');
        const [uw, unit] = field('Đơn vị', 'select', 'unit'); const [qw, quantity] = field('Định lượng cho một người', 'input', 'soLuong', value?.soLuong ?? ''); quantity.type = 'number'; quantity.min = '.001'; quantity.step = '.001';
        function choices() {
          const selected = ingredient.value || String(value?.maNguyenLieu ?? ''); ingredient.replaceChildren(new Option('Chọn nguyên liệu', ''));
          const key = search.value.normalize('NFC').toLocaleLowerCase('vi').trim(); const found = catalog.ingredients.filter(x => x.tenNguyenLieu.normalize('NFC').toLocaleLowerCase('vi').includes(key));
          for (const item of found) ingredient.add(new Option(item.tenNguyenLieu, item.maNguyenLieu));
          if (value && !catalog.ingredients.some(x => x.maNguyenLieu === value.maNguyenLieu)) ingredient.add(new Option('Nguyên liệu không còn sử dụng — chọn thay thế', value.maNguyenLieu));
          ingredient.value = selected; if (!found.length && key) quote.textContent = 'Không tìm thấy nguyên liệu phù hợp.';
        }
        function units() { const previous = unit.value || String(value?.maDonVi ?? ''); unit.replaceChildren(new Option('Chọn đơn vị', '')); for (const u of catalog.ingredients.find(x => String(x.maNguyenLieu) === ingredient.value)?.units ?? []) unit.add(new Option(u.kyHieu, u.maDonVi)); unit.value = previous; }
        search.oninput = () => { choices(); units(); }; ingredient.onchange = () => { value = null; unit.value = ''; units(); schedule(); }; quantity.oninput = schedule; unit.onchange = schedule;
        choices(); units(); el.append(sw, aw, uw, qw, button('Bỏ nguyên liệu', () => { el.remove(); dirty = true; schedule(); })); ingredientArea.append(el); rows.push({ el, ingredient, unit, quantity });
      }
      const cancel = button('Hủy', () => { if (!dirty || window.confirm('Bỏ các thay đổi chưa lưu?')) { clearTimeout(timer); ++quoteTicket; dirty = false; editor.replaceChildren(); } });
      const submit = n('button', 'Lưu món ăn', 'auth-primary'); submit.type = 'submit';
      const link = n('a', 'Đến quản lý nguyên liệu (thẻ mới)', 'soft-link'); link.href = '#/admin/ingredients'; link.target = '_blank'; link.rel = 'noopener';
      form.append(nw, dw, mealBox, ingredientArea, button('Thêm nguyên liệu', () => { addRow(); dirty = true; schedule(); }), link, toolBox, iw, quote, feedback, submit, cancel);
      if (data) data.ingredients.forEach(addRow); else addRow();
      form.oninput = () => { dirty = true; schedule(); }; form.onchange = () => { dirty = true; schedule(); }; dirty = false; schedule();
      form.onsubmit = async event => {
        event.preventDefault(); clearTimeout(timer); ++quoteTicket; const body = payload(); if (data) body.expectedToken = data.token;
        const groupsValid = [validateMeals(body.buaAn.length), validateTools(body.dungCu.length), validateIngredients(body.ingredients.length)].every(Boolean); if (!validateTrimmedFields(form) || !groupsValid) return;
        const controls = [...form.querySelectorAll('input,select,textarea,button')]; controls.forEach(x => { x.disabled = true; }); submit.textContent = 'Đang lưu…';
        try { const result = await api(id ? `/${id}` : '', id ? 'PUT' : 'POST', body); if (!form.isConnected) return; dirty = false; editor.replaceChildren(); await load(); status.textContent += ' · ' + result.message; }
        catch (error) { if (form.isConnected) feedback.textContent = error.status === 0 || error.status >= 500 ? (id ? 'Chưa thể lưu thay đổi. Vui lòng thử lại' : 'Chưa thể lưu món ăn. Vui lòng thử lại.') : error.message; }
        finally { controls.forEach(x => { x.disabled = false; }); submit.textContent = 'Lưu món ăn'; }
      };
      editor.scrollIntoView({ block: 'start' }); name.focus();
    } catch (error) { status.textContent = error.message; }
  }
  root.querySelector('#dish-search').onsubmit = event => { event.preventDefault(); load(); };
  root.querySelector('#dish-create').onclick = () => edit();
  try { session = await authRequest('me'); await load(); } catch (error) { status.textContent = error.message; }
}
