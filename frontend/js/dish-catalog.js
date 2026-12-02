import { confirmAdmin, adminForm, paginateAdmin, adminPageHeader, adminToast, enhanceSelect } from './admin-ui.js?v=20261201-recipe-media-v2';
import { authRequest, profileRequest } from './api.js?v=20261202-student-data-v1';
import { draft, bindDraft } from './drafts.js?v=20261125-real-photos-v96';
import { openBulkImportDialog } from './csv-import.js?v=20261130-remove-csv-create-v1';
import { installFieldValidation, validateTrimmedFields, requiredGroup } from './form-validation.js';
import { getDishPhoto, getIngredientPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { createIngredientPhotoUploader } from './photo-uploader.js?v=20261201-recipe-media-v2';
import { persistImage } from './image-upload.js?v=20261202-student-data-v1';
import { arrangeDialog, renderRecipeContent } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { parseRecipeInstructions } from './proposals.js?v=20261202-student-data-v1';
import { icon } from './icons.js?v=20261130-recipe-icons-v1';
const dishTypes = {CANH:'Canh',KHO:'Kho',XAO:'Xào',CHIEN_RAN:'Chiên/rán',LUOC_HAP:'Luộc/hấp',MON_NUOC:'Món nước',MON_TINH_BOT:'Cơm/bún/mì',KHAC:'Khác'};
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function n(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(text, action) { const el = n('button', text, 'auth-secondary'); el.type = 'button'; el.onclick = async () => { el.disabled = true; try { await action(); } finally { if (el.isConnected) el.disabled = false; } };  return el; }
function field(text, tag, name, value = '', required = true) { const label = n('label', text), el = document.createElement(tag); el.name = name; el.required = Boolean(required); el.value = value; if (tag === 'input') el.type = 'text'; label.append(el); return [label, el]; }
const key = value => (value || '').normalize('NFC').trim().replace(/\s+/gu, ' ').toLocaleLowerCase('vi-VN');
const fold = value => (value || '').normalize('NFD').replace(/[\u0300-\u036f]/gu, '').replace(/đ/gu, 'd').replace(/Đ/gu, 'D').trim().replace(/\s+/gu, ' ').toLowerCase();
export async function mountDishCatalog(root, verifiedSession) {
  let session, catalog, ticket = 0, dirty = false, ingredientMeta = null;
  root.innerHTML = `
    <section class="card catalog-toolbar admin-catalog-toolbar">
      <header class="admin-page-header admin-page-title-wrap">
        <h1>Quản lý món ăn</h1>
      </header>
      <div class="admin-toolbar-controls">
        <form id="dish-search" class="admin-catalog-search">
          <div class="search-input-box">
            <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7"></circle>
              <path d="m21 21-4.35-4.35"></path>
            </svg>
            <input name="q" type="search" placeholder="Nhập tên món ăn cần tìm…" aria-label="Tìm tên món">
            <button type="submit" class="catalog-search-btn">
              <svg class="btn-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <circle cx="11" cy="11" r="7"></circle>
                <path d="m21 21-4.35-4.35"></path>
              </svg>
              <span>Tìm kiếm</span>
            </button>
          </div>
          <div class="admin-filter-wrap">
            <select name="state" aria-label="Trạng thái" class="admin-state-select">
              <option value="">Tất cả trạng thái</option>
              <option value="CONG_KHAI">Công khai</option>
              <option value="NGUNG_PHUC_VU">Ngừng phục vụ</option>
            </select>
          </div>
        </form>
        <button type="button" id="dish-create" class="auth-primary">Thêm món ăn</button>
      </div>
      <div class="admin-bulk-bar">
        <a id="dish-export" class="auth-secondary" href="/api/admin/dishes/export" title="Tải danh sách món ăn dạng CSV" download="mon-an-comi.csv">Xuất món ăn</a>
        <button type="button" id="dish-bulk-import" class="auth-secondary">Nhập bản cập nhật</button>
      </div>
      <p id="dish-status" role="status"></p>
      <div id="dish-list"></div>
    </section>
    <div id="dish-editor"></div>
  `;
  const status = root.querySelector('#dish-status'), list = root.querySelector('#dish-list'), editor = root.querySelector('#dish-editor');
  enhanceSelect(root.querySelector('select[name=state]'));
  const api = (path, method = 'GET', body) => profileRequest('/admin/dishes' + path, { method, body, csrf: session?.csrfToken });
  async function detail(id) {
    const dialog = n('dialog', undefined, 'profile-dialog recipe-dialog');
    dialog.setAttribute('aria-label', 'Công thức món ăn');
    const panel = n('div', 'Đang tải công thức…');
    panel.setAttribute('role', 'status');
    const close = n('button', 'Đóng', 'auth-secondary');
    close.type = 'button';
    close.onclick = () => dialog.close();
    dialog.append(n('h2', 'Công thức món ăn'), panel, close);
    root.append(dialog);
    dialog.onclose = () => dialog.remove();
    arrangeDialog(dialog, { size: 'wide' });
    dialog.showModal();
    async function loadDetail() {
      panel.textContent = 'Đang tải công thức…';
      try {
        const data = await api(`/${id}`);
        if (!dialog.isConnected) return;
        renderRecipeContent(panel, data);
      } catch (error) {
        if (!dialog.isConnected) return;
        panel.textContent = error.message;
        const retry = n('button', 'Thử lại công thức', 'auth-secondary');
        retry.type = 'button';
        retry.onclick = loadDetail;
        panel.append(retry);
      }
    }
    loadDetail();
  }
  async function load() {
    const request = ++ticket; status.textContent = 'Đang tải…'; list.replaceChildren();
    try {
      const params = new URLSearchParams(new FormData(root.querySelector('#dish-search'))); for (const [k, v] of [...params]) if (!v) params.delete(k);
      const data = await api('?' + params); if (!root.isConnected || request !== ticket) return;
      list.replaceChildren(); status.textContent = data.length ? `${data.length} món ăn` : 'Không có món phù hợp.';
      paginateAdmin(list, data, row => {
        const card = n('section', undefined, 'card catalog-dish admin-dish-card');
        const photoWrap = n('div', undefined, 'dish-photo-wrap admin-dish-photo-wrap');
        const img = document.createElement('img');
        img.className = 'dish-photo admin-dish-photo';
        img.src = row.duongDanAnh || getDishPhoto(row.tenMon, row.loaiChayMan || 'MAN', row.loaiMon || '');
        img.alt = row.tenMon;
        img.loading = 'lazy';

        const isChay = row.loaiChayMan === 'CHAY';
        const typeBadge = n('span', isChay ? 'Chay' : 'Mặn', 'dish-type ' + (isChay ? 'is-chay' : 'is-man'));
        photoWrap.append(img, typeBadge);

        const body = n('div', undefined, 'dish-card-body admin-dish-info');
        const titleRow = n('div', undefined, 'dish-title-row');
        const titleEl = n('h2', row.tenMon);
        titleEl.title = row.tenMon;
        const stateBadge = n('span', row.trangThai === 'CONG_KHAI' ? 'Công khai' : 'Ngừng phục vụ', 'admin-state ' + (row.trangThai === 'CONG_KHAI' ? 'state-active' : 'state-stopped'));
        const versionShim = n('span', `Phiên bản ${row.soPhienBan || row.maPhienBan || 1}`, 'sr-only');
        titleRow.append(titleEl, stateBadge, versionShim);

        const view = n('button', undefined, 'auth-secondary catalog-view-btn admin-dish-view-btn');
        view.type = 'button';
        view.innerHTML = '<svg class="recipe-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path></svg><span>Xem công thức</span>';
        view.onclick = () => detail(row.maMon);

        const actions = n('div', undefined, 'admin-card-actions');
        actions.append(
          button('Chỉnh sửa', () => edit(row.maMon)),
          button(row.trangThai === 'CONG_KHAI' ? 'Ngừng phục vụ' : 'Kích hoạt', () => availability(row.maMon, row.trangThai !== 'CONG_KHAI'))
        );

        body.append(titleRow, view, actions);
        card.append(photoWrap, body);
        list.append(card);
      });
    } catch (error) { if (request === ticket) status.textContent = error.message; }
  }
  async function availability(id, activate) {
    try {
      const row = await api(`/${id}`);
      if (!root.isConnected) return;
      if (!await confirmAdmin(activate ? `Bạn có muốn công khai lại món ${row.tenMon}?` : `Bạn có chắc chắn muốn ngừng phục vụ món ${row.tenMon}? Món ăn sẽ không được sử dụng cho các lượt đề xuất mới. Thông tin trong thực đơn đã xác nhận vẫn được giữ nguyên.`)) return;
      if (!root.isConnected) return;
      const result = await api(`/${id}/${activate ? 'activate' : 'stop'}`, 'POST', { expectedToken: row.token }); await load(); adminToast(result.message);
    } catch (error) { status.textContent = error.message; }
  }
  async function edit(id) {
    if (dirty && !await confirmAdmin('Bỏ các thay đổi chưa lưu?')) return;
    try {
      const prior = draft('admin-dish-editor').read(), pending = prior?.meta?.id === (id || null) ? prior : null;
      if (!pending) draft('admin-dish-editor').clear();
      const [data, options, meta] = await Promise.all([
        id ? api(`/${id}`) : null,
        profileRequest('/admin/options'),
        ingredientMeta ? Promise.resolve(ingredientMeta) : profileRequest('/admin/ingredients/meta').catch(() => ({ groups: [], units: [] }))
      ]);
      catalog = options;
      if (meta) ingredientMeta = meta;
      if (!root.isConnected) return;
      editor.replaceChildren();
      const form = n('form', undefined, 'card shopping-card admin-editor-form proposal-form');
      editor.append(form);
      installFieldValidation(form);

      const parsed = parseRecipeInstructions(data || '');
      const photoUrl = getDishPhoto(data?.tenMon || '', data?.loaiChayMan || 'MAN', data?.loaiMon || '');

      // 0. Hero Header Card with Dish Photo & Info
      const hero = n('div', undefined, 'recipe-hero admin-proposal-hero');
      const imgWrap = n('div', undefined, 'recipe-hero-image-wrap');
      const img = document.createElement('img');
      img.className = 'recipe-hero-img';
      img.src = photoUrl;
      img.alt = data ? data.tenMon : 'Món ăn mới';
      imgWrap.append(img);

      const heroInfo = n('div', undefined, 'recipe-hero-info');
      const titleRow = n('div', undefined, 'recipe-title-row');
      const isChay = (data?.loaiChayMan ?? 'MAN') === 'CHAY';
      const dietBadge = n('span', isChay ? 'Chay' : 'Mặn', `recipe-diet ${isChay ? 'diet-chay' : 'diet-man'}`);
      const heroTitle = n('h2', data ? `Chỉnh sửa: ${data.tenMon}` : 'Thêm món ăn mới');
      titleRow.append(heroTitle, dietBadge);

      const subtitle = n('p', 'Công thức cho một người, dự toán theo giá tham chiếu hiện hành', 'proposal-sender-info');
      heroInfo.append(titleRow, subtitle);
      hero.append(imgWrap, heroInfo);

      // Section 1: Thông tin cơ bản & Phân loại
      const overview = n('section', undefined, 'moderation-section');
      const facts = n('div', undefined, 'moderation-facts');
      const [nw, name] = field('Tên món ăn', 'input', 'tenMon', data?.tenMon ?? '', true);
      name.maxLength = 200;
      name.placeholder = 'Ví dụ: Đậu hũ sốt cà chua';

      const [dw, diet] = field('Phân loại chay/mặn', 'select', 'loaiChayMan', data?.loaiChayMan ?? 'MAN', true);
      diet.add(new Option('Mặn', 'MAN'));
      diet.add(new Option('Chay', 'CHAY'));
      diet.value = data?.loaiChayMan ?? 'MAN';
      enhanceSelect(diet);

      const [tw, type] = field('Loại món chính', 'select', 'loaiMon', data?.loaiMon || '', false);
      type.add(new Option('Chưa phân loại', ''));
      for (const [code, label] of Object.entries(dishTypes)) type.add(new Option(label, code));
      type.value = data?.loaiMon || '';
      enhanceSelect(type);

      facts.append(nw, dw, tw);

      const mealBox = n('fieldset', undefined, 'proposal-fieldset');
      mealBox.append(n('legend', 'Bữa ăn phù hợp (ít nhất một) *'));
      const mealChips = n('div', undefined, 'proposal-chips-group');
      for (const [value, text] of Object.entries(meals)) {
        const label = n('label', undefined, 'proposal-chip');
        const box = document.createElement('input');
        box.type = 'checkbox';
        box.name = 'buaAn';
        box.value = value;
        box.checked = data?.buaAn.includes(value) ?? false;
        const span = n('span', text, 'chip-text');
        label.append(box, span);
        mealChips.append(label);
      }
      mealBox.append(mealChips);

      const [descWrap, shortDesc] = field('Giới thiệu món ăn (mô tả ngắn)', 'textarea', 'moTaNgan', parsed.description || '', false);
      shortDesc.rows = 2;
      shortDesc.placeholder = 'Ví dụ: Món canh thanh mát giải nhiệt, đậm đà bắt cơm, nguyên liệu dễ tìm cho sinh viên…';

      let dishPhotoUploader = null;
      dishPhotoUploader = createIngredientPhotoUploader({
        labelText: 'Ảnh món ăn',
        subText: 'Tải ảnh chụp thực tế hoặc để trống để dùng ảnh theo tên món',
        initialUrl: data?.duongDanAnh || null,
        getName: () => name.value.trim(),
        compact: true,
        onPhotoChange: () => {
          updateHeroPhoto();
          dirty = true;
          schedule();
        }
      });

      function updateHeroPhoto() {
        const custom = dishPhotoUploader?.isCustom() ? dishPhotoUploader.getDataUrl() : null;
        img.src = custom || data?.duongDanAnh || getDishPhoto(name.value.trim() || data?.tenMon || '', diet.value, type.value);
        const isChayNow = diet.value === 'CHAY';
        dietBadge.textContent = isChayNow ? 'Chay' : 'Mặn';
        dietBadge.className = `recipe-diet ${isChayNow ? 'diet-chay' : 'diet-man'}`;
        heroTitle.textContent = name.value.trim() ? (data ? `Chỉnh sửa: ${name.value.trim()}` : name.value.trim()) : (data ? 'Chỉnh sửa món ăn' : 'Thêm món ăn mới');
      }
      name.addEventListener('input', updateHeroPhoto);
      diet.addEventListener('change', updateHeroPhoto);
      type.addEventListener('change', updateHeroPhoto);

      overview.append(n('h3', '1. Thông tin cơ bản'), facts, mealBox);

      // Section 2: Dụng cụ & Nguyên liệu
      const ingredientsSection = n('section', undefined, 'moderation-section');
      const toolBox = n('fieldset', undefined, 'proposal-fieldset');
      toolBox.append(n('legend', 'Dụng cụ cần có (ít nhất một) *'));
      const toolChips = n('div', undefined, 'proposal-chips-group');
      for (const tool of catalog.tools) {
        const label = n('label', undefined, 'proposal-chip');
        const box = document.createElement('input');
        box.type = 'checkbox';
        box.name = 'dungCu';
        box.value = tool.maDungCu;
        box.checked = data?.dungCu.includes(tool.maDungCu) ?? false;
        label.append(box, n('span', tool.tenDungCu, 'chip-text'));
        toolChips.append(label);
      }
      for (const id of data?.dungCu ?? []) {
        if (!catalog.tools.some(t => t.maDungCu === id)) {
          const label = n('label', undefined, 'proposal-chip');
          const box = document.createElement('input');
          box.type = 'checkbox';
          box.name = 'dungCu';
          box.value = id;
          box.checked = true;
          label.append(box, n('span', 'Dụng cụ cũ #' + id, 'chip-text'));
          toolChips.append(label);
        }
      }
      toolBox.append(toolChips);

      const toolCreator = n('div', undefined, 'inline-tool-create');
      const toolLabel = n('label', 'Tên dụng cụ mới');
      const toolName = document.createElement('input');
      toolName.type = 'text';
      toolName.maxLength = 200;
      toolName.placeholder = 'Ví dụ: Nồi áp suất';
      toolName.setAttribute('aria-label', 'Tên dụng cụ mới');
      toolLabel.append(toolName);
      const toolMessage = n('p');
      toolMessage.setAttribute('role', 'status');
      const addTool = button('Thêm dụng cụ', async () => {
        const value = toolName.value.trim();
        if (!value) { toolMessage.textContent = 'Vui lòng nhập tên dụng cụ.'; toolName.focus(); return; }
        toolName.disabled = true; submit.disabled = true; toolMessage.textContent = 'Đang thêm dụng cụ…';
        try {
          const tool = await api('/tools', 'POST', { tenDungCu: value });
          if (!form.isConnected) return;
          catalog.tools.push(tool);
          const label = n('label', undefined, 'proposal-chip');
          const box = document.createElement('input');
          box.type = 'checkbox';
          box.name = 'dungCu';
          box.value = tool.maDungCu;
          box.checked = true;
          label.append(box, n('span', tool.tenDungCu, 'chip-text'));
          toolChips.append(label);
          toolName.value = ''; toolMessage.textContent = 'Đã thêm dụng cụ và chọn cho món này.'; dirty = true; schedule();
        } catch (error) { if (form.isConnected) toolMessage.textContent = error.message; }
        finally { toolName.disabled = false; submit.disabled = false; }
      });
      toolCreator.append(toolLabel, addTool, toolMessage);
      toolBox.append(toolCreator);

      const ingredientArea = n('div', undefined, 'proposal-ingredients-list');
      const rows = [];
      const quote = n('p', 'Nhập đủ công thức để xem dự toán.', 'dish-quote-box');
      quote.id = 'dish-quote';
      quote.setAttribute('role', 'status');

      async function openQuickAddIngredient(defaultName = '', targetRow = null) {
        if (!ingredientMeta?.groups?.length || !ingredientMeta?.units?.length) {
          try {
            ingredientMeta = await profileRequest('/admin/ingredients/meta');
          } catch {
            ingredientMeta = { groups: [], units: [] };
          }
        }
        const dialog = n('dialog', undefined, 'profile-dialog quick-ingredient-dialog');
        dialog.setAttribute('aria-label', 'Thêm nhanh nguyên liệu');
        const box = document.createElement('form');
        box.className = 'quick-ingredient-form';

        const title = n('h2', 'Thêm nhanh nguyên liệu vào kho');
        const intro = n('p', 'Thêm trực tiếp vào danh mục để liên kết ngay với món ăn này mà không cần rời trang.', 'workflow-note');

        const [nameWrap, nameField] = field('Tên nguyên liệu', 'input', 'tenNguyenLieu', defaultName.trim(), true);
        nameField.maxLength = 200;
        nameField.placeholder = 'Ví dụ: Dầu hào chay, Đậu hũ…';

        const [groupWrap, groupField] = field('Nhóm nguyên liệu', 'select', 'maNhom', '', true);
        for (const g of ingredientMeta.groups || []) {
          const opt = n('option', g.tenNhom);
          opt.value = g.maNhom;
          groupField.append(opt);
        }
        const lowerName = defaultName.toLowerCase();
        if (/hào|nước mắm|mắm|muối|đường|tiêu|hạt nêm|gia vị|dầu|xì dầu|tương/u.test(lowerName)) {
          const found = ingredientMeta.groups?.find(g => /gia vị/iu.test(g.tenNhom));
          if (found) groupField.value = String(found.maNhom);
        } else if (/rau|cải|hành|ngò|nấm|ớt|tỏi|cà chua|dưa|bầu|bí/u.test(lowerName)) {
          const found = ingredientMeta.groups?.find(g => /rau/iu.test(g.tenNhom));
          if (found) groupField.value = String(found.maNhom);
        } else if (/thịt|cá|tôm|trứng|bò|heo|gà/u.test(lowerName)) {
          const found = ingredientMeta.groups?.find(g => /thịt|thực phẩm/iu.test(g.tenNhom));
          if (found) groupField.value = String(found.maNhom);
        }
        enhanceSelect(groupField);

        const [unitWrap, unitField] = field('Đơn vị tính', 'select', 'maDonVi', '', true);
        for (const u of ingredientMeta.units || []) {
          const opt = n('option', `${u.kyHieu} (${u.tenDonVi})`);
          opt.value = u.maDonVi;
          unitField.append(opt);
        }
        const defaultG = ingredientMeta.units?.find(u => u.kyHieu.toLowerCase() === 'g');
        if (defaultG) unitField.value = String(defaultG.maDonVi);
        enhanceSelect(unitField);

        const [priceWrap, priceField] = field('Giá tham chiếu (VNĐ)', 'input', 'giaThamChieu', '', true);
        priceField.type = 'number';
        priceField.min = '0.01';
        priceField.step = '0.01';
        priceField.placeholder = 'Ví dụ: 15000';

        function syncPriceLabel() {
          const selectedOpt = unitField.selectedOptions[0]?.textContent?.split(' ')[0] || '';
          priceWrap.firstChild.textContent = `Giá cho 1 ${selectedOpt || 'đơn vị'} (VNĐ) *`;
        }
        unitField.addEventListener('change', syncPriceLabel);
        syncPriceLabel();

        const photoUploader = createIngredientPhotoUploader({
          labelText: 'Ảnh nguyên liệu',
          subText: 'Tải ảnh thực tế hoặc hiển thị theo kho ảnh Comi',
          initialUrl: defaultName ? getIngredientPhoto(defaultName) : null,
          getName: () => nameField.value.trim(),
          getGroup: () => groupField.selectedOptions[0]?.textContent || '',
          compact: true
        });
        nameField.addEventListener('input', () => photoUploader.syncFromCatalog());
        groupField.addEventListener('change', () => photoUploader.syncFromCatalog());

        const note = n('p', 'Đơn vị chuẩn và tính giá sẽ dùng chung đơn vị này. Quy đổi khác có thể bổ sung sau tại trang Nguyên liệu.', 'auth-copy');
        const errAlert = n('p');
        errAlert.setAttribute('role', 'alert');
        errAlert.className = 'planning-error';

        const actions = n('div', undefined, 'editor-actions');
        const cancelBtn = button('Hủy', () => dialog.close());
        const submitBtn = n('button', 'Lưu', 'auth-primary');
        submitBtn.type = 'submit';
        actions.append(cancelBtn, submitBtn);

        box.append(title, intro, photoUploader.element, nameWrap, groupWrap, unitWrap, priceWrap, note, errAlert, actions);
        dialog.append(box);
        root.append(dialog);
        dialog.onclose = () => dialog.remove();
        arrangeDialog(dialog, { size: 'compact' });
        dialog.showModal();

        box.onsubmit = async (e) => {
          e.preventDefault();
          errAlert.textContent = '';
          if (!nameField.value.trim()) {
            errAlert.textContent = 'Vui lòng nhập tên nguyên liệu.';
            return;
          }
          if (!priceField.value.trim() || Number(priceField.value) <= 0) {
            errAlert.textContent = 'Vui lòng nhập giá tham chiếu hợp lệ lớn hơn 0.';
            return;
          }
          submitBtn.disabled = true;
          cancelBtn.disabled = true;
          submitBtn.textContent = 'Đang lưu…';
          try {
            const body = {
              tenNguyenLieu: nameField.value.trim(),
              maNhom: Number(groupField.value),
              maDonViChuan: Number(unitField.value),
              maDonViTinhGia: Number(unitField.value),
              giaThamChieu: priceField.value.trim(),
              factors: []
            };
            body.duongDanAnh = await persistImage(photoUploader.getDataUrl(), session.csrfToken);
            const created = await profileRequest('/admin/ingredients', { method: 'POST', body, csrf: session?.csrfToken });
            catalog = await profileRequest('/admin/options');
            for (const r of rows) {
              if (r.el.isConnected) {
                r.choices();
                r.units();
              }
            }
            if (targetRow && targetRow.el.isConnected) {
              targetRow.ingredient.value = String(created.maNguyenLieu);
              targetRow.syncFromSelect();
              targetRow.units();
              targetRow.unit.value = String(created.maDonViChuan || unitField.value);
            }
            dirty = true;
            schedule();
            dialog.close();
            adminToast(`Đã thêm nguyên liệu "${created.tenNguyenLieu}" và tự động liên kết.`);
          } catch (error) {
            errAlert.textContent = error.message;
          } finally {
            submitBtn.disabled = false;
            cancelBtn.disabled = false;
            submitBtn.textContent = 'Lưu';
          }
        };
      }

      function addRow(value) {
        const el = n('section', undefined, 'proposal-row');
        const [aw, ingredient] = field('Nguyên liệu *', 'select', 'ingredient', '', true);
        aw.className = 'mapping-field-wrap';
        ingredient.className = 'admin-visually-hidden-select';

        const datalistId = `dish-dl-${Math.random().toString(36).slice(2, 9)}`;
        const input = document.createElement('input');
        input.type = 'text';
        input.className = 'mapping-input';
        input.placeholder = 'Chọn hoặc gõ tìm nguyên liệu…';
        input.setAttribute('list', datalistId);
        input.autocomplete = 'off';

        const thumb = document.createElement('img');
        thumb.className = 'row-ingredient-thumb';
        thumb.src = '/assets/ingredients/default-ingredient.jpg';
        thumb.alt = 'Ảnh nguyên liệu';
        thumb.loading = 'lazy';

        const thumbBox = document.createElement('div');
        thumbBox.className = 'ingredient-input-thumb-box';
        thumbBox.append(thumb, input);

        function updateThumb() {
          const val = input.value.trim();
          const match = catalog.ingredients.find(i => String(i.maNguyenLieu) === ingredient.value || key(i.tenNguyenLieu) === key(val));
          thumb.src = match
            ? getIngredientPhoto(match.tenNguyenLieu)
            : (val ? getIngredientPhoto(val) : '/assets/ingredients/default-ingredient.jpg');
        }

        const datalist = document.createElement('datalist');
        datalist.id = datalistId;

        function populateDatalist(filterQuery = '') {
          datalist.replaceChildren();
          const qFold = fold(filterQuery);
          const filtered = qFold
            ? catalog.ingredients.filter(ing => fold(ing.tenNguyenLieu).includes(qFold))
            : catalog.ingredients;
          for (const ing of filtered) {
            const opt = document.createElement('option');
            opt.value = ing.tenNguyenLieu;
            datalist.append(opt);
          }
        }
        populateDatalist();

        function syncFromSelect() {
          const match = catalog.ingredients.find(i => String(i.maNguyenLieu) === ingredient.value);
          input.value = match ? match.tenNguyenLieu : '';
          updateThumb();
        }

        function handleInput() {
          const val = input.value.trim();
          populateDatalist(val);
          const match = catalog.ingredients.find(i => key(i.tenNguyenLieu) === key(val));
          if (match) {
            if (ingredient.value !== String(match.maNguyenLieu)) {
              ingredient.value = String(match.maNguyenLieu);
              units();
              dirty = true;
              schedule();
            }
          } else if (!val) {
            if (ingredient.value !== '') {
              ingredient.value = '';
              units();
              dirty = true;
              schedule();
            }
          }
          updateThumb();
        }

        input.addEventListener('input', handleInput);
        input.addEventListener('change', () => {
          const val = input.value.trim();
          const match = catalog.ingredients.find(i => key(i.tenNguyenLieu) === key(val));
          if (match) {
            ingredient.value = String(match.maNguyenLieu);
            input.value = match.tenNguyenLieu;
          } else if (!val) {
            ingredient.value = '';
            input.value = '';
          } else {
            syncFromSelect();
          }
          units();
          dirty = true;
          schedule();
          updateThumb();
        });
        input.addEventListener('focus', () => {
          populateDatalist('');
        });

        aw.append(thumbBox, datalist);

        const [uw, unit] = field('Đơn vị *', 'select', 'unit', '', true);
        const [qw, quantity] = field('Định lượng cho một người *', 'input', 'soLuong', value?.soLuong ?? '', true);
        quantity.type = 'number'; quantity.min = '.001'; quantity.step = '.001'; quantity.placeholder = 'Ví dụ: 100';

        const rowObj = { el, input, ingredient, unit, quantity, choices, units, syncFromSelect };

        function choices() {
          const selected = ingredient.value || String(value?.maNguyenLieu ?? '');
          ingredient.replaceChildren(new Option('Chọn nguyên liệu', ''));
          for (const item of catalog.ingredients) {
            ingredient.add(new Option(item.tenNguyenLieu, item.maNguyenLieu));
          }
          if (value && !catalog.ingredients.some(x => x.maNguyenLieu === value.maNguyenLieu)) {
            ingredient.add(new Option('Nguyên liệu không còn sử dụng — chọn thay thế', value.maNguyenLieu));
          }
          ingredient.value = selected;
          populateDatalist(input.value.trim());
          syncFromSelect();
        }

        function units() {
          const previous = unit.value || String(value?.maDonVi ?? '');
          unit.replaceChildren(new Option('Chọn đơn vị', ''));
          const availableUnits = catalog.ingredients.find(x => String(x.maNguyenLieu) === ingredient.value)?.units ?? [];
          for (const u of availableUnits) {
            unit.add(new Option(u.kyHieu, u.maDonVi));
          }
          if (previous && availableUnits.some(u => String(u.maDonVi) === previous)) {
            unit.value = previous;
          } else if (availableUnits.length === 1) {
            unit.value = String(availableUnits[0].maDonVi);
          } else {
            unit.value = '';
          }
        }

        ingredient.onchange = () => { value = null; unit.value = ''; units(); syncFromSelect(); schedule(); };
        quantity.oninput = schedule;
        unit.onchange = schedule;

        choices();
        units();
        enhanceSelect(unit);

        const removeBtn = button('Bỏ nguyên liệu', () => { el.remove(); dirty = true; schedule(); });
        removeBtn.className = 'auth-secondary proposal-remove-btn';
        el.append(aw, uw, qw, removeBtn);
        ingredientArea.append(el);
        rows.push(rowObj);
      }

      const addIngBtn = button('Thêm nguyên liệu', () => { addRow(); dirty = true; schedule(); });
      addIngBtn.className = 'auth-secondary proposal-add-row-btn';
      const quickAddBtn = button('+ Thêm nguyên liệu vào kho', () => {
        const lastRow = rows.filter(r => r.el.isConnected).slice(-1)[0];
        const val = lastRow && !lastRow.ingredient.value ? lastRow.input.value.trim() : '';
        openQuickAddIngredient(val, lastRow && !lastRow.ingredient.value ? lastRow : null);
      });
      quickAddBtn.className = 'auth-secondary proposal-quick-add-warehouse-btn';

      const ingActions = n('div', undefined, 'proposal-ingredient-actions');
      ingActions.append(addIngBtn, quickAddBtn);

      ingredientsSection.append(
        n('h3', '2. Dụng cụ & Nguyên liệu *'),
        n('p', 'Chọn dụng cụ cần có và định lượng nguyên liệu cho một người.', 'workflow-note'),
        toolBox,
        ingredientArea,
        ingActions,
        quote
      );

      // Section 3: Thời gian, Độ khó & Cách chế biến
      const cooking = n('section', undefined, 'moderation-section');
      const cookingMeta = n('div', undefined, 'proposal-cooking-meta');
      const [prepWrap, prepTime] = field('Chuẩn bị (phút)', 'input', 'thoiGianChuanBi', parsed.prepTime || '', false);
      prepTime.type = 'number'; prepTime.min = '1'; prepTime.placeholder = 'Ví dụ: 10';

      const [cookWrap, cookTime] = field('Nấu (phút)', 'input', 'thoiGianNau', parsed.cookTime || '', false);
      cookTime.type = 'number'; cookTime.min = '1'; cookTime.placeholder = 'Ví dụ: 15';

      const [diffWrap, difficulty] = field('Độ khó', 'select', 'doKho', parsed.difficulty || '', false);
      for (const [val, label] of [['', 'Chưa chọn độ khó'], ['Dễ', 'Dễ'], ['Trung bình', 'Trung bình'], ['Cần khéo tay', 'Cần khéo tay']]) {
        const opt = n('option', label); opt.value = val; difficulty.append(opt);
      }
      difficulty.value = parsed.difficulty || '';
      enhanceSelect(difficulty);
      cookingMeta.append(prepWrap, cookWrap, diffWrap);

      const [tipsWrap, cookingTips] = field('Mẹo nấu ngon', 'textarea', 'meoNau', parsed.tip || '', false);
      cookingTips.rows = 2;
      cookingTips.placeholder = 'Ví dụ: Phi thơm tỏi trước khi cho rau vào, xào lửa lớn để giữ màu xanh…';

      const [instructionsWrap, instructions] = field('Các bước nấu chi tiết *', 'textarea', 'huongDanCheBien', parsed.instructions || data?.huongDanCheBien || '', true);
      instructions.rows = 6;
      instructions.placeholder = 'Ví dụ:\n1. Sơ chế nguyên liệu...\n2. Bắt chảo xào chín, nêm nếm vừa ăn...\n3. Trình bày ra đĩa thưởng thức.';

      cooking.append(
        n('h3', '3. Cách nấu món ăn *'),
        instructionsWrap
      );

      // Section 4: Thêm chi tiết
      const detailsSection = n('section', undefined, 'moderation-section');
      detailsSection.append(
        n('h3', '4. Thêm chi tiết'),
        dishPhotoUploader.element,
        cookingMeta,
        descWrap,
        tipsWrap
      );


      let quoteTicket = 0, timer;
      function payload() {
        const photoValue = dishPhotoUploader?.getImageValue();
        return {
          loaiMon: type.value || null,
          tenMon: name.value.trim(),
          loaiChayMan: diet.value,
          huongDanCheBien: instructions.value.trim(),
          moTaNgan: shortDesc.value.trim(),
          thoiGianChuanBi: prepTime.value.trim() === '' ? null : Number(prepTime.value),
          thoiGianNau: cookTime.value.trim() === '' ? null : Number(cookTime.value),
          doKho: difficulty.value,
          meoNau: cookingTips.value.trim(),
          duongDanAnh: photoValue || null,
          buaAn: [...mealBox.querySelectorAll('input:checked')].map(x => x.value),
          dungCu: [...toolBox.querySelectorAll('input:checked')].map(x => Number(x.value)),
          ingredients: rows.filter(r => r.el.isConnected).map(r => ({
            maNguyenLieu: r.ingredient.value,
            maDonVi: Number(r.unit.value),
            soLuong: r.quantity.value
          }))
        };
      }

      function schedule() {
        clearTimeout(timer);
        const seq = ++quoteTicket;
        quote.textContent = 'Đang cập nhật dự toán…';
        timer = setTimeout(async () => {
          try {
            const result = await api('/quote', 'POST', { ...payload(), duongDanAnh: null });
            if (form.isConnected && seq === quoteTicket) {
              quote.textContent = `Dự toán: ${new Intl.NumberFormat('vi-VN').format(BigInt(result.tongDuKien))} VNĐ`;
            }
          } catch (error) {
            if (form.isConnected && seq === quoteTicket) quote.textContent = error.message;
          }
        }, 300);
      }

      const validateMeals = requiredGroup(mealBox, 'bữa ăn phù hợp'),
            validateTools = requiredGroup(toolBox, 'dụng cụ'),
            validateIngredients = requiredGroup(ingredientArea, 'nguyên liệu');

      const actions = n('div', undefined, 'editor-actions admin-form-actions');
      const cancel = button('Hủy', async () => {
        if (!dirty || await confirmAdmin('Bỏ các thay đổi chưa lưu?')) {
          clearTimeout(timer); ++quoteTicket; savedDraft.clear(); dirty = false; editor.replaceChildren();
        }
      });
      const submit = n('button', 'Lưu món ăn', 'auth-primary');
      submit.type = 'submit';
      actions.append(cancel, submit);

      const feedback = n('p');
      feedback.id = 'dish-error';
      feedback.setAttribute('role', 'alert');

      form.append(hero, overview, ingredientsSection, cooking, detailsSection, feedback, actions);

      if (pending?.extra?.rows !== undefined) {
        for (let i = 0; i < pending.extra.rows; i++) addRow(data?.ingredients[i]);
      } else if (data) {
        data.ingredients.forEach(addRow);
      } else {
        addRow();
      }

      adminForm(form);
      form.oninput = () => { dirty = true; schedule(); };
      form.onchange = () => { dirty = true; schedule(); };
      dirty = false; schedule();

      if (data && pending?.meta?.token) {
        if (data.token !== pending.meta.token) feedback.textContent = 'Dữ liệu đã thay đổi trong lúc bạn chỉnh sửa. Hệ thống sẽ kiểm tra lại khi lưu.';
        data.token = pending.meta.token;
      }
      const savedDraft = bindDraft(form, 'admin-dish-editor', {
        meta: { id: id || null, token: data?.token || null },
        extra: () => ({ rows: rows.filter(r => r.el.isConnected).length })
      });

      form.onsubmit = async event => {
        event.preventDefault(); clearTimeout(timer); ++quoteTicket; const body = payload(); if (data) body.expectedToken = data.token;
        const groupsValid = [validateMeals(body.buaAn.length), validateTools(body.dungCu.length), validateIngredients(body.ingredients.length)].every(Boolean); if (!validateTrimmedFields(form) || !groupsValid) return;
        const controls = [...form.querySelectorAll('input,select,textarea,button')]; controls.forEach(x => { x.disabled = true; }); submit.textContent = 'Đang lưu…';
        try {
          body.duongDanAnh = await persistImage(body.duongDanAnh, session.csrfToken);
          const result = await api(id ? `/${id}` : '', id ? 'PUT' : 'POST', body);
          if (!form.isConnected) return;
          savedDraft.clear(); dirty = false; editor.replaceChildren(); await load(); adminToast(result.message);
        } catch (error) {
          if (form.isConnected) feedback.textContent = error.status === 0 || error.status >= 500 ? (id ? 'Chưa thể lưu thay đổi. Vui lòng thử lại' : 'Chưa thể lưu món ăn. Vui lòng thử lại.') : error.message;
        } finally {
          controls.forEach(x => { x.disabled = false; }); submit.textContent = 'Lưu món ăn';
        }
      };
      editor.scrollIntoView({ block: 'start' }); name.focus();
    } catch (error) { status.textContent = error.message; }
  }
  root.querySelector('#dish-search').onsubmit = event => { event.preventDefault(); load(); };
  root.querySelector('#dish-search select[name=state]').onchange = () => load();
  root.querySelector('#dish-create').onclick = () => edit();
  root.querySelector('#dish-bulk-import').onclick = () => openBulkImportDialog({
    root,
    title: 'Nhập món ăn từ CSV',
    hint: 'Có maMon: cập nhật món cũ. Để trống maMon: thêm món mới (các dòng nguyên liệu cùng món để chung tenMon).',
    mapRow: r => {
      const rawId = String(r.maMon || '').trim();
      if (rawId) {
        const id = Number(rawId);
        if (!Number.isInteger(id) || id <= 0) return null;
        return {
          maMon: id,
          tenMon: r.tenMon || undefined,
          loaiMon: r.loaiMon || undefined,
          loaiChayMan: r.loaiChayMan || undefined,
          trangThai: r.trangThai || undefined,
          moTaNgan: r.moTaNgan || undefined,
          thoiGianChuanBi: r.thoiGianChuanBi || undefined,
          thoiGianNau: r.thoiGianNau || undefined,
          doKho: r.doKho || undefined,
          huongDanCheBien: r.huongDanCheBien || undefined,
          meoNau: r.meoNau || undefined,
        };
      }
      const name = String(r.tenMon || '').trim();
      if (!name) return null;
      return {
        maMon: null,
        tenMon: name,
        loaiMon: r.loaiMon || undefined,
        loaiChayMan: r.loaiChayMan || undefined,
        trangThai: r.trangThai || undefined,
        moTaNgan: r.moTaNgan || undefined,
        thoiGianChuanBi: r.thoiGianChuanBi || undefined,
        thoiGianNau: r.thoiGianNau || undefined,
        doKho: r.doKho || undefined,
        huongDanCheBien: r.huongDanCheBien || undefined,
        meoNau: r.meoNau || undefined,
        duongDanAnh: r.duongDanAnh || undefined,
        dungCu: r.dungCu || undefined,
        buaPhuHop: r.buaPhuHop || undefined,
        tenNguyenLieu: r.tenNguyenLieu || undefined,
        soLuong: r.soLuong || undefined,
        donVi: r.donVi || undefined,
      };
    },
    onSubmit: async rows => {
      const res = await profileRequest('/admin/dishes/bulk-import', {
        method: 'POST',
        body: { rows },
        csrf: session.csrfToken,
      });
      await load();
      adminToast(res.message || `Đã xử lý ${rows.length} dòng.`);
    },
  });
  try { session = verifiedSession ?? await authRequest('me');bindDraft(root.querySelector('#dish-search'),'admin-dish-search'); await load();const pending=draft('admin-dish-editor').read();if(pending&&!editor.querySelector('form'))await edit(pending.meta.id||undefined); } catch (error) { status.textContent = error.message; }
}
