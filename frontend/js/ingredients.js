import { confirmAdmin, adminForm, paginateAdmin, adminPageHeader, adminToast, enhanceSelect } from './admin-ui.js?v=20261201-recipe-media-v2';
import { authRequest, profileRequest } from './api.js?v=20261202-student-data-v1';
import { draft, bindDraft } from './drafts.js?v=20261125-real-photos-v96';
import { openBulkImportDialog } from './csv-import.js?v=20261130-remove-csv-create-v1';
import { installFieldValidation, validateTrimmedFields } from './form-validation.js';
import { getIngredientPhoto, getIngredientGroupIcon } from './dish-images.js?v=20261125-real-photos-v96';
import { createIngredientPhotoUploader } from './photo-uploader.js?v=20261201-recipe-media-v2';
import { persistImage } from './image-upload.js?v=20261202-student-data-v1';

function priceText(value){const [whole,fraction]=String(value).split('.');const tail=(fraction||'').replace(/0+$/,'');return new Intl.NumberFormat('vi-VN').format(BigInt(whole))+(tail?','+tail:'');}
export async function mountIngredients(root, verifiedSession) {
  root.innerHTML = `
    <section class="card catalog-toolbar admin-catalog-toolbar">
      <header class="admin-page-header admin-page-title-wrap">
        <h1>Quản lý nguyên liệu</h1>
      </header>
      <div class="admin-toolbar-controls">
        <form id="ingredient-search" class="admin-catalog-search">
          <div class="search-input-box">
            <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7"></circle>
              <path d="m21 21-4.35-4.35"></path>
            </svg>
            <input name="q" type="search" placeholder="Nhập tên nguyên liệu cần tìm…" aria-label="Tìm tên nguyên liệu">
            <button type="submit" class="catalog-search-btn">
              <svg class="btn-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <circle cx="11" cy="11" r="7"></circle>
                <path d="m21 21-4.35-4.35"></path>
              </svg>
              <span>Tìm kiếm</span>
            </button>
          </div>
          <div class="admin-filter-wrap">
            <select name="group" aria-label="Nhóm nguyên liệu" class="admin-state-select">
              <option value="">Tất cả nhóm</option>
            </select>
            <select name="state" aria-label="Trạng thái" class="admin-state-select">
              <option value="">Tất cả trạng thái</option>
              <option value="DANG_SU_DUNG">Đang sử dụng</option>
              <option value="NGUNG_SU_DUNG">Ngừng sử dụng</option>
            </select>
          </div>
        </form>
        <button type="button" id="ingredient-create" class="auth-primary">Thêm nguyên liệu</button>
      </div>
      <div class="admin-bulk-bar">
        <a id="ingredient-export" class="auth-secondary" href="/api/admin/ingredients/export" title="Tải danh sách nguyên liệu dạng CSV" download="nguyen-lieu-comi.csv">Xuất nguyên liệu</a>
        <button type="button" id="ingredient-bulk-import" class="auth-secondary">Nhập bản cập nhật</button>
      </div>
      <p role="status" id="ingredient-status"></p>
      <div id="ingredient-list"></div>
    </section>
    <div id="ingredient-editor"></div>
  `;
  const status = root.querySelector('#ingredient-status');
  enhanceSelect(root.querySelector('select[name=group]'));
  enhanceSelect(root.querySelector('select[name=state]'));
  const list = root.querySelector('#ingredient-list');
  const editor = root.querySelector('#ingredient-editor');
  let meta, session, searchSequence = 0, editorSequence = 0, dirty = false, saving = false;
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
      paginateAdmin(list, rows, row => {
        const card = document.createElement('section');
        card.className = 'card catalog-dish admin-dish-card admin-ingredient-card';

        const groupObj = meta.groups.find(g => g.maNhom === row.maNhom);
        const groupName = groupObj?.tenNhom ?? 'Nguyên liệu';
        const photoUrl = row.duongDanAnh || getIngredientPhoto(row.tenNguyenLieu, groupName);

        const unit = id => meta.units.find(u => u.maDonVi === id)?.kyHieu ?? '';
        const standardUnit = unit(row.maDonViChuan) || 'g';
        const pricingUnit = unit(row.maDonViTinhGia) || standardUnit;
        const priceDisplay = row.giaThamChieu === null ? 'Chưa có' : `${priceText(row.giaThamChieu)} VNĐ/${pricingUnit}`;
        const isActive = row.trangThai === 'DANG_SU_DUNG';

        // 1. Photo Wrap with Real Raw Ingredient Image & Clean Status Badge
        const photoWrap = document.createElement('div');
        photoWrap.className = 'dish-photo-wrap admin-dish-photo-wrap ingredient-photo-wrap';
        const img = document.createElement('img');
        img.className = 'dish-photo admin-dish-photo ingredient-photo';
        img.src = photoUrl;
        img.alt = row.tenNguyenLieu;
        img.loading = 'lazy';

        const statusBadge = document.createElement('span');
        statusBadge.className = `admin-state ingredient-status-badge ${isActive ? 'state-active is-active' : 'state-stopped is-stopped'}`;
        statusBadge.textContent = isActive ? 'Đang sử dụng' : 'Ngừng sử dụng';

        photoWrap.append(img, statusBadge);

        // 2. Card Body (Cohesive Comi Admin Design)
        const body = document.createElement('div');
        body.className = 'dish-card-body admin-dish-info ingredient-card-body';

        const titleRow = document.createElement('div');
        titleRow.className = 'dish-title-row ingredient-title-row';

        const nameEl = document.createElement('h2');
        nameEl.className = 'ingredient-name';
        const capitalizedName = row.tenNguyenLieu.charAt(0).toUpperCase() + row.tenNguyenLieu.slice(1);
        nameEl.textContent = capitalizedName;
        nameEl.title = capitalizedName;

        const codeEl = document.createElement('span');
        codeEl.className = 'ingredient-code';
        codeEl.textContent = row.maNguyenLieu;

        titleRow.append(nameEl, codeEl);

        const groupRow = document.createElement('div');
        groupRow.className = 'ingredient-meta-row';
        groupRow.innerHTML = `Nhóm: <span class="ingredient-group-badge">${groupName}</span>`;

        const unitRow = document.createElement('div');
        unitRow.className = 'ingredient-meta-row';
        unitRow.innerHTML = `Đơn vị chuẩn: <strong>${standardUnit}</strong>`;

        const priceRow = document.createElement('div');
        priceRow.className = 'ingredient-price-row';
        priceRow.innerHTML = `Giá tham chiếu: <span class="ingredient-fact-value price">${priceDisplay}</span>`;

        const actions = document.createElement('div');
        actions.className = 'admin-card-actions ingredient-actions';
        const editBtn = button(actions, 'Cập nhật', () => edit(row.maNguyenLieu));
        editBtn.className = 'auth-secondary ingredient-edit-btn';
        if (isActive) {
          const stopBtn = button(actions, 'Ngừng sử dụng', () => stop(row.maNguyenLieu));
          stopBtn.className = 'auth-secondary ingredient-stop-btn';
        }

        body.append(titleRow, groupRow, unitRow, priceRow, actions);
        card.append(photoWrap, body);
        list.append(card);
      });
    } catch (e) { if (ticket === searchSequence) status.textContent = e.message; }
  }
  async function edit(id) {
    if (saving) return;
    const request = ++editorSequence;
    if (dirty && !await confirmAdmin('Bỏ các thay đổi chưa lưu?')) return;
    if (!root.isConnected || request !== editorSequence || saving) return;
    try {
      const prior=draft('admin-ingredient-editor').read(),pending=prior?.meta?.id===(id||null)?prior:null;if(!pending)draft('admin-ingredient-editor').clear();
      const row = id ? await profileRequest(`/admin/ingredients/${id}`) : null;
      if (!root.isConnected || request !== editorSequence || saving) return;
      editor.innerHTML = '<h2></h2><form class="proposal-form"><label>Tên nguyên liệu<input name="tenNguyenLieu" required maxlength="200"></label><label>Nhóm<select name="maNhom" required></select></label><label>Đơn vị chuẩn để quy đổi<select name="maDonViChuan" required></select></label><label>Đơn vị tính giá<select name="maDonViTinhGia" required></select></label><label>Giá tham chiếu (VND)<input name="giaThamChieu" type="number" min="0.01" step="0.01" required></label><p class="workflow-note"><strong>Quy đổi theo từng nguyên liệu.</strong> Nhập số đơn vị chuẩn tương đương. Ví dụ, nếu riêng nguyên liệu này có 1 bó ≈ 300 g, chọn bó và nhập 300.</p><div id="ingredient-factors"></div><button type="button" id="add-factor" class="auth-secondary">Thêm quy đổi</button><p role="alert"></p><button class="auth-primary">Lưu nguyên liệu</button><button type="button" id="cancel-ingredient" class="auth-secondary">Hủy</button></form>';
      editor.querySelector('h2').textContent = row ? `Cập nhật ${row.maNguyenLieu}` : 'Thêm nguyên liệu';
      const form = editor.querySelector('form'); installFieldValidation(form);
      const groupName = row?.maNhom ? meta.groups.find(g => g.maNhom === row.maNhom)?.tenNhom : '';
      const legacyPhoto = row ? getIngredientPhoto(row.tenNguyenLieu, groupName) : null;
      const photoUploader = createIngredientPhotoUploader({
        labelText: 'Ảnh nguyên liệu',
        subText: 'Tải ảnh thực tế của nguyên liệu hoặc hiển thị theo kho ảnh Comi',
        initialUrl: legacyPhoto?.startsWith('data:') ? legacyPhoto : row?.duongDanAnh || legacyPhoto,
        getName: () => form.elements.tenNguyenLieu?.value || '',
        getGroup: () => form.elements.maNhom?.selectedOptions[0]?.textContent || '',
        onPhotoChange: () => { dirty = true; }
      });
      form.prepend(photoUploader.element);
      form.elements.tenNguyenLieu.addEventListener('input', () => photoUploader.syncFromCatalog());
      form.elements.maNhom.addEventListener('change', () => photoUploader.syncFromCatalog());
      options(form.elements.maNhom, meta.groups, 'maNhom', 'tenNhom', row?.maNhom);
      for (const k of ['maDonViChuan', 'maDonViTinhGia']) options(form.elements[k], meta.units, 'maDonVi', 'kyHieu', row?.[k]);
      enhanceSelect(form.elements.maNhom);
      enhanceSelect(form.elements.maDonViChuan);
      enhanceSelect(form.elements.maDonViTinhGia);
      for (const k of ['tenNguyenLieu', 'giaThamChieu']) form.elements[k].value = row?.[k] ?? '';
      const priceLabel=form.elements.giaThamChieu.closest('label');const priceHint=document.createElement('small');priceHint.className='auth-copy';priceLabel.append(priceHint);
      function syncUnitHints(){const base=form.elements.maDonViChuan.selectedOptions[0]?.textContent||'';const priced=form.elements.maDonViTinhGia.selectedOptions[0]?.textContent||'';priceLabel.firstChild.textContent=`Giá cho 1 ${priced} (VNĐ)`;priceHint.textContent=`Nhập số tiền cho 1 ${priced}.`;
        form.querySelectorAll('.ingredient-factor-base').forEach(el=>{el.textContent=base;});
      }
      form.addEventListener('change',syncUnitHints);form.addEventListener('input',syncUnitHints);
      function addFactor(value) {
        const line = document.createElement('div'); line.className = 'ingredient-factor ingredient-equation'; const one=document.createElement('span');one.textContent='1';
        const unit = document.createElement('select');unit.title='Đơn vị cần quy đổi'; options(unit, meta.units, 'maDonVi', 'kyHieu', value?.maDonVi);
        enhanceSelect(unit);
        const factor = document.createElement('input'); factor.type = 'number'; factor.min = '0.000001'; factor.step = '0.000001'; factor.required = true; factor.setAttribute('aria-label', 'Hệ số quy đổi'); factor.value = value?.heSoQuyDoi ?? '';
        const equals=document.createElement('span');equals.textContent='≈';const base=document.createElement('span');base.className='ingredient-factor-base';line.append(one,unit,equals,factor,base); editor.querySelector('#ingredient-factors').append(line);syncUnitHints();
      }
      if(pending?.extra?.rows!==undefined){for(let i=0;i<pending.extra.rows;i++)addFactor(row?.factors[i]);}else row?.factors.forEach(addFactor);
      editor.querySelector('#add-factor').onclick = () => { addFactor(); dirty = true; };
      syncUnitHints();
      adminForm(form);
      dirty = false; form.oninput = () => { dirty = true; };
      if(row&&pending?.meta?.token)row.token=pending.meta.token;
      const savedDraft=bindDraft(form,'admin-ingredient-editor',{meta:{id:id||null,token:row?.token||null},extra:()=>({rows:form.querySelectorAll('.ingredient-factor').length})});
      editor.querySelector('#cancel-ingredient').onclick = async () => { if (!dirty || await confirmAdmin('Bỏ các thay đổi chưa lưu?')) { savedDraft.clear();editor.replaceChildren(); ++editorSequence; dirty = false; } };
      form.onsubmit = async event => {
        event.preventDefault(); if (saving || !validateTrimmedFields(form)) return; saving = true; ++editorSequence; const submit = form.querySelector('button.auth-primary'); const controls = [...form.querySelectorAll('input,select,button')]; const body = Object.fromEntries(new FormData(form)); controls.forEach(el => { el.disabled = true; }); submit.textContent = 'Đang lưu…';
        for (const k of ['maNhom', 'maDonViChuan', 'maDonViTinhGia']) body[k] = Number(body[k]);
        body.factors = [...form.querySelectorAll('.ingredient-factor')].map(line => ({ maDonVi: Number(line.querySelector('select').value), heSoQuyDoi: line.querySelector('input').value }));
        if (row) body.expectedToken = row.token;
        try {
          const photo = photoUploader.getImageValue();
          body.duongDanAnh = await persistImage(photo, session.csrfToken);
          await profileRequest('/admin/ingredients' + (id ? `/${id}` : ''), { method: id ? 'PUT' : 'POST', body, csrf: session.csrfToken });
          savedDraft.clear();dirty = false; editor.replaceChildren(); await load(); const notice=id?'Cập nhật nguyên liệu thành công':'Thêm nguyên liệu thành công';adminToast(notice);
        }
        catch (e) { form.querySelector('[role="alert"]').textContent = e.status === 0 || e.status >= 500 ? 'Chưa thể lưu thay đổi. Vui lòng thử lại' : e.message; }
        finally { saving = false; controls.forEach(el => { el.disabled = false; }); submit.textContent = 'Lưu nguyên liệu'; }
      };
      editor.scrollIntoView({ block: 'start' }); form.elements.tenNguyenLieu.focus();
    } catch (e) {
      if (root.isConnected && request === editorSequence) status.textContent = e.message;
    }
  }
  async function stop(id) {
    try {
      const impact = await profileRequest(`/admin/ingredients/${id}/impact`);
      const recipes = impact.recipes.map(r => `${r.tenMon}`).join('\n');
      if (!await confirmAdmin(`Ngừng sử dụng ${impact.ingredient.maNguyenLieu}?\nCác món chứa nguyên liệu này sẽ không được đề xuất cho đến khi cập nhật công thức.\n${recipes || 'Chưa được sử dụng trong công thức.'}`)) return;
      await profileRequest(`/admin/ingredients/${id}/stop`, { method: 'POST', body: { expectedToken: impact.ingredient.token }, csrf: session.csrfToken });
      await load();adminToast('Ngừng sử dụng nguyên liệu thành công');
    } catch (e) { status.textContent = e.message; }
  }
  root.querySelector('#ingredient-search').onsubmit = event => { event.preventDefault(); load(); };
  root.querySelector('#ingredient-create').onclick = () => edit();
  root.querySelector('#ingredient-bulk-import').onclick = () => openBulkImportDialog({
    root,
    title: 'Nhập nguyên liệu từ CSV',
    hint: 'Có maNguyenLieu: cập nhật nguyên liệu cũ. Để trống maNguyenLieu: thêm nguyên liệu mới (các dòng quy đổi cùng loại để chung tenNguyenLieu).',
    mapRow: r => {
      const rawId = String(r.maNguyenLieu || '').trim();
      if (rawId) {
        return {
          maNguyenLieu: rawId,
          tenNguyenLieu: r.tenNguyenLieu || undefined,
          maNhom: r.maNhom ? Number(r.maNhom) : undefined,
          maDonViChuan: r.maDonViChuan ? Number(r.maDonViChuan) : undefined,
          maDonViTinhGia: r.maDonViTinhGia ? Number(r.maDonViTinhGia) : undefined,
          giaThamChieu: r.giaThamChieu !== '' ? r.giaThamChieu : undefined,
          trangThai: r.trangThai || undefined,
        };
      }
      const name = String(r.tenNguyenLieu || '').trim();
      if (!name) return null;
      return {
        maNguyenLieu: null,
        tenNguyenLieu: name,
        maNhom: r.maNhom ? Number(r.maNhom) : undefined,
        tenNhom: r.tenNhom || undefined,
        maDonViChuan: r.maDonViChuan ? Number(r.maDonViChuan) : undefined,
        donViChuan: r.donViChuan || undefined,
        maDonViTinhGia: r.maDonViTinhGia ? Number(r.maDonViTinhGia) : undefined,
        donViTinhGia: r.donViTinhGia || undefined,
        giaThamChieu: r.giaThamChieu !== '' ? r.giaThamChieu : undefined,
        trangThai: r.trangThai || undefined,
        quyDoi_maDonVi: r.quyDoi_maDonVi ? Number(r.quyDoi_maDonVi) : undefined,
        quyDoi_kyHieu: r.quyDoi_kyHieu || undefined,
        quyDoi_heSo: r.quyDoi_heSo !== '' ? r.quyDoi_heSo : undefined,
      };
    },
    onSubmit: async rows => {
      const ids = [...new Set(rows.filter(row => row.maNguyenLieu && row.trangThai === 'NGUNG_SU_DUNG').map(row => row.maNguyenLieu))];
      const impacts = [];
      for (let offset = 0; offset < ids.length; offset += 8) {
        const results = await Promise.all(ids.slice(offset, offset + 8).map(
          id => profileRequest(`/admin/ingredients/${encodeURIComponent(id)}/impact`)
        ));
        impacts.push(...results.filter(result => result.ingredient.trangThai === 'DANG_SU_DUNG'));
      }
      if (impacts.length) {
        const recipes = new Map();
        for (const impact of impacts) {
          for (const recipe of impact.recipes) {
            if (recipe.trangThai === 'CONG_KHAI' && recipe.trangThaiPhienBan === 'HIEU_LUC') {
              recipes.set(recipe.maMon, recipe.tenMon);
            }
          }
        }
        const sample = [...recipes.values()].slice(0, 8);
        const summary = recipes.size
          ? `${recipes.size} món công khai có công thức đang dùng các nguyên liệu này và có thể không còn được đề xuất.`
          : 'Các nguyên liệu này chưa được dùng trong công thức hiện hành của món công khai.';
        const accepted = await confirmAdmin(
          [`File CSV yêu cầu ngừng sử dụng ${impacts.length} nguyên liệu.`, summary, ...sample,
            ...(recipes.size > sample.length ? [`Và ${recipes.size - sample.length} món khác.`] : [])].join('\n'),
          {title: 'Kiểm tra ảnh hưởng trước khi cập nhật', accept: 'Xác nhận cập nhật CSV'}
        );
        if (!accepted) return false;
      }
      if (!root.isConnected) return false;
      const res = await profileRequest('/admin/ingredients/bulk-import', {
        method: 'POST',
        body: { rows },
        csrf: session.csrfToken,
      });
      await load();
      adminToast(res.message || `Đã cập nhật ${res.updated ?? rows.length} nguyên liệu.`);
    },
  });
  try {
    [meta, session] = await Promise.all([profileRequest('/admin/ingredients/meta'), verifiedSession ?? authRequest('me')]);
    if (!root.isConnected) return;
    options(root.querySelector('[name="group"]'), meta.groups, 'maNhom', 'tenNhom');bindDraft(root.querySelector('#ingredient-search'),'admin-ingredient-search'); await load();const pending=draft('admin-ingredient-editor').read();if(pending&&!editor.querySelector('form'))await edit(pending.meta.id||undefined);
  } catch (e) { status.textContent = e.message; button(root, 'Thử lại', () => mountIngredients(root)); }
}
