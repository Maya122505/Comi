import { authRequest, profileRequest } from './api.js';
import { installFieldValidation, validateTrimmedFields } from './form-validation.js';

export async function mountIngredients(root) {
  root.innerHTML = '<section class="card"><h1>Quản lý nguyên liệu</h1><p>Mã NL được cấp tự động và giữ nguyên.</p><form id="ingredient-search"><label>Tìm tên <input name="q" type="search"></label><label>Nhóm <select name="group"><option value="">Tất cả</option></select></label><label>Trạng thái <select name="state"><option value="">Tất cả</option><option value="DANG_SU_DUNG">Đang sử dụng</option><option value="NGUNG_SU_DUNG">Ngừng sử dụng</option></select></label><button class="auth-secondary">Tìm kiếm</button></form><button id="ingredient-create" class="auth-primary" type="button">Thêm nguyên liệu</button><p role="status" id="ingredient-status"></p><div id="ingredient-list"></div><div id="ingredient-editor"></div></section>';
  const status = root.querySelector('#ingredient-status');
  const list = root.querySelector('#ingredient-list');
  const editor = root.querySelector('#ingredient-editor');
  let meta, session, searchSequence = 0, dirty = false;
  const options = (select, rows, key, label, selected) => { for (const row of rows) { const o = new Option(row[label], row[key]); o.selected = row[key] === selected; select.add(o); } };
  const button = (parent, text, fn) => { const b = document.createElement('button'); b.type = 'button'; b.className = 'auth-secondary'; b.textContent = text; b.onclick = fn; parent.append(b); return b; };
  async function load() {
    const ticket = ++searchSequence;
    status.textContent = 'Đang tải…'; list.replaceChildren();
    try {
      const params = new URLSearchParams(new FormData(root.querySelector('#ingredient-search')));
      for (const [k, v] of [...params]) if (!v) params.delete(k);
      const rows = await profileRequest('/admin/ingredients?' + params);
      if (!root.isConnected || ticket !== searchSequence) return;
      list.replaceChildren(); status.textContent = rows.length ? `${rows.length} nguyên liệu` : 'Không có nguyên liệu phù hợp.';
      for (const row of rows) {
        const card = document.createElement('section'); card.className = 'shopping-card';
        const title = document.createElement('h2'); title.textContent = `${row.maNghiepVu} · ${row.tenNguyenLieu}`; card.append(title);
        const info = document.createElement('p');
        const unit = id => meta.units.find(u => u.maDonVi === id)?.kyHieu ?? '';
        info.textContent = `${meta.groups.find(g => g.maNhom === row.maNhom)?.tenNhom ?? ''} · Đơn vị chuẩn: ${unit(row.maDonViChuan)} · Giá: ${row.giaThamChieu ?? 'Chưa có'} VND/${unit(row.maDonViTinhGia)} · ${row.trangThai === 'DANG_SU_DUNG' ? 'Đang sử dụng' : 'Ngừng sử dụng'}`;
        card.append(info); button(card, 'Cập nhật', () => edit(row.maNguyenLieu));
        if (row.trangThai === 'DANG_SU_DUNG') button(card, 'Ngừng sử dụng', () => stop(row.maNguyenLieu));
        list.append(card);
      }
    } catch (e) { if (ticket === searchSequence) status.textContent = e.message; }
  }
  async function edit(id) {
    if (dirty && !window.confirm('Bỏ các thay đổi chưa lưu?')) return;
    try {
      const row = id ? await profileRequest(`/admin/ingredients/${id}`) : null;
      editor.innerHTML = '<h2></h2><form class="proposal-form"><label>Tên nguyên liệu<input name="tenNguyenLieu" required maxlength="200"></label><label>Nhóm<select name="maNhom" required></select></label><label>Đơn vị chuẩn<select name="maDonViChuan" required></select></label><label>Đơn vị tính giá<select name="maDonViTinhGia" required></select></label><label>Giá tham chiếu (VND)<input name="giaThamChieu" type="number" min="0.01" step="0.01" required></label><p>Hệ số là số đơn vị chuẩn tương đương 1 đơn vị được chọn. Quy đổi đã có được giữ lại; không xóa liên kết lịch sử.</p><div id="ingredient-factors"></div><button type="button" id="add-factor" class="auth-secondary">Thêm quy đổi</button><p role="alert"></p><button class="auth-primary">Lưu nguyên liệu</button><button type="button" id="cancel-ingredient" class="auth-secondary">Hủy</button></form>';
      editor.querySelector('h2').textContent = row ? `Cập nhật ${row.maNghiepVu}` : 'Thêm nguyên liệu';
      const form = editor.querySelector('form'); installFieldValidation(form);
      options(form.elements.maNhom, meta.groups, 'maNhom', 'tenNhom', row?.maNhom);
      for (const k of ['maDonViChuan', 'maDonViTinhGia']) options(form.elements[k], meta.units, 'maDonVi', 'kyHieu', row?.[k]);
      for (const k of ['tenNguyenLieu', 'giaThamChieu']) form.elements[k].value = row?.[k] ?? '';
      function addFactor(value) {
        const line = document.createElement('label'); line.className = 'ingredient-factor'; line.textContent = 'Quy đổi ';
        const unit = document.createElement('select'); options(unit, meta.units, 'maDonVi', 'kyHieu', value?.maDonVi);
        const factor = document.createElement('input'); factor.type = 'number'; factor.min = '0.000001'; factor.step = '0.000001'; factor.required = true; factor.setAttribute('aria-label', 'Hệ số quy đổi'); factor.value = value?.heSoQuyDoi ?? '';
        line.append(unit, factor); editor.querySelector('#ingredient-factors').append(line);
      }
      row?.factors.forEach(addFactor);
      editor.querySelector('#add-factor').onclick = () => { addFactor(); dirty = true; };
      dirty = false; form.oninput = () => { dirty = true; };
      editor.querySelector('#cancel-ingredient').onclick = () => { if (!dirty || window.confirm('Bỏ các thay đổi chưa lưu?')) { editor.replaceChildren(); dirty = false; } };
      form.onsubmit = async event => {
        event.preventDefault(); if (!validateTrimmedFields(form)) return; const submit = form.querySelector('button.auth-primary'); submit.disabled = true; submit.textContent = 'Đang lưu…';
        const body = Object.fromEntries(new FormData(form));
        for (const k of ['maNhom', 'maDonViChuan', 'maDonViTinhGia']) body[k] = Number(body[k]);
        body.factors = [...form.querySelectorAll('.ingredient-factor')].map(line => ({ maDonVi: Number(line.querySelector('select').value), heSoQuyDoi: line.querySelector('input').value }));
        if (row) body.expectedToken = row.token;
        try { await profileRequest('/admin/ingredients' + (id ? `/${id}` : ''), { method: id ? 'PUT' : 'POST', body, csrf: session.csrfToken }); dirty = false; editor.replaceChildren(); await load(); status.textContent += id ? ' · Cập nhật nguyên liệu thành công' : ' · Thêm nguyên liệu thành công'; }
        catch (e) { form.querySelector('[role="alert"]').textContent = e.status === 0 || e.status >= 500 ? 'Chưa thể lưu thay đổi. Vui lòng thử lại' : e.message; }
        finally { submit.disabled = false; submit.textContent = 'Lưu nguyên liệu'; }
      };
      editor.scrollIntoView({ block: 'start' }); form.elements.tenNguyenLieu.focus();
    } catch (e) { status.textContent = e.message; }
  }
  async function stop(id) {
    try {
      const impact = await profileRequest(`/admin/ingredients/${id}/impact`);
      const recipes = impact.recipes.map(r => `${r.tenMon} (phiên bản ${r.soPhienBan})`).join('\n');
      if (!window.confirm(`Ngừng sử dụng ${impact.ingredient.maNghiepVu}?\nCác món chứa nguyên liệu này sẽ không được đề xuất cho đến khi cập nhật công thức.\n${recipes || 'Chưa được sử dụng trong công thức.'}`)) return;
      await profileRequest(`/admin/ingredients/${id}/stop`, { method: 'POST', body: { expectedToken: impact.ingredient.token }, csrf: session.csrfToken });
      await load();
    } catch (e) { status.textContent = e.message; }
  }
  root.querySelector('#ingredient-search').onsubmit = event => { event.preventDefault(); load(); };
  root.querySelector('#ingredient-create').onclick = () => edit();
  try {
    [meta, session] = await Promise.all([profileRequest('/admin/ingredients/meta'), authRequest('me')]);
    if (!root.isConnected) return;
    options(root.querySelector('[name="group"]'), meta.groups, 'maNhom', 'tenNhom'); await load();
  } catch (e) { status.textContent = e.message; button(root, 'Thử lại', () => mountIngredients(root)); }
}
