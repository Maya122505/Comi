import { confirmAdmin, adminForm, arrangeDialog, adminToast, enhanceSelect, paginateAdmin } from './admin-ui.js?v=20261201-recipe-media-v2';
import { sessionFetch, authRequest, profileRequest } from './api.js?v=20261202-student-data-v1';
import { draft, bindDraft } from './drafts.js?v=20261125-real-photos-v96';
import { installFieldValidation, validateTrimmedFields, requiredGroup } from './form-validation.js';
import { getDishPhoto, getIngredientPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { createIngredientPhotoUploader } from './photo-uploader.js?v=20261201-recipe-media-v2';
import { renderRecipeContent } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { openExcelImportDialog } from './csv-import.js?v=20261130-remove-csv-create-v1';
import { parseRecipeInstructions } from './proposals.js?v=20261202-student-data-v1';
import { persistImage } from './image-upload.js?v=20261202-student-data-v1';
const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function n(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(text, action, primary = false) { const el = n('button', text, primary ? 'auth-primary' : 'auth-secondary'); el.type = 'button'; el.onclick = action; return el; }
const key = value => (value || '').normalize('NFC').trim().replace(/\s+/gu, ' ').toLocaleLowerCase('vi-VN');
const fold = value => (value || '').normalize('NFD').replace(/[\u0300-\u036f]/gu, '').replace(/đ/gu, 'd').replace(/Đ/gu, 'D').trim().replace(/\s+/gu, ' ').toLowerCase();

function field(text, tag, name, value = '', required = true) {
  const label = n('label', text);
  const el = document.createElement(tag);
  el.name = name;
  el.required = Boolean(required);
  if (tag === 'input') el.type = 'text';
  el.value = value;
  label.append(el);
  return [label, el];
}
export function formatSourceQuantity(value) {
  const match = /^(\d+)(?:\.(\d+))?$/u.exec(String(value).trim());
  if (!match) return String(value);
  const fraction = (match[2] || '').replace(/0+$/u, '');
  return fraction ? `${match[1]},${fraction}` : match[1];
}
export async function mountModeration(root, verifiedSession) {
  let session, catalog, ingredientMeta = { groups: [], units: [] }, sequence = 0;
  root.textContent = 'Đang kiểm tra quyền quản trị…';
  try {
    session = verifiedSession ?? await authRequest('me');
    if (session.account.vaiTro !== 'QUAN_TRI_VIEN') throw new Error('Chức năng này dành cho Quản trị viên.');
    [catalog, ingredientMeta] = await Promise.all([
      profileRequest('/admin/options'),
      profileRequest('/admin/ingredients/meta').catch(() => ({ groups: [], units: [] }))
    ]);
  }
  catch (error) { if (root.isConnected) { root.replaceChildren(n('p', error.message)); const link = n('a', 'Đến Hồ sơ để đăng nhập', 'soft-link'); link.href = '#/profile'; root.append(link); } return; }
  if (!root.isConnected) return;
  const api = (path, method = 'GET', body) => profileRequest(`/admin${path}`, { method, body, csrf: session.csrfToken });
  async function list() {
    const request = ++sequence; root.textContent = 'Đang tải đề xuất chờ duyệt…';
    try {
      const rows = await api('/proposals');
      if (!root.isConnected || request !== sequence) return;
      root.replaceChildren();
      const excelToolbar = n('div', undefined, 'moderation-excel-toolbar');
      const downloadButton = button('Xuất đề xuất', async () => {
        downloadButton.disabled = true;
        try {
          const response = await sessionFetch('/api/admin/proposals/excel', {
            credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }
          });
          if (!response.ok) {
            const data = await response.json();
            throw new Error(data?.error?.message || 'Chưa thể tải file Excel.');
          }
          const url = URL.createObjectURL(await response.blob());
          const link = document.createElement('a');
          link.href = url;
          link.download = 'comi-de-xuat.xlsx';
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) {
          adminToast(error.message);
        } finally {
          downloadButton.disabled = false;
        }
      });
      const uploadButton = button('Nhập bản cập nhật', () => {
        openExcelImportDialog({
          root,
          title: 'Nhập duyệt đề xuất',
          label: 'Chọn file Excel (.xlsx)',
          onSubmit: async file => {
            const response = await sessionFetch('/api/admin/proposals/excel', {
              method: 'POST',
              credentials: 'same-origin',
              cache: 'no-store',
              headers: {
                Accept: 'application/json',
                'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'X-CSRF-Token': session.csrfToken
              },
              body: file
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data?.error?.message || 'Chưa thể xử lý file Excel.');
            await list();
            if (!(data.failed > 0)) {
              adminToast(`Đã xử lý: duyệt ${data.approved}, từ chối ${data.rejected}, bỏ qua ${data.skipped}.`);
            }
            return data;
          }
        });
      }, true);
      excelToolbar.append(downloadButton, uploadButton);
      root.append(excelToolbar);
      if (!rows.length) {
        root.append(n('p', 'Không có đề xuất đang chờ duyệt.', 'card shopping-card'));
      } else {
        const listEl = n('div', undefined, 'moderation-grid');
        listEl.id = 'moderation-list';
        root.append(listEl);
        paginateAdmin(listEl, rows, (row) => {
          const card = n('section', undefined, 'card catalog-dish admin-proposal-card');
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
          titleRow.append(n('h2', row.tenMon));

          const senderP = n('p', `Người gửi: ${row.nguoiGui}`, 'proposal-sender');

          const actionBtn = button('Xem xét đề xuất', () => edit(row.maDeXuat), true);
          actionBtn.className = 'auth-primary catalog-view-btn';

          body.append(titleRow, senderP, actionBtn);
          card.append(photoWrap, body);
          listEl.append(card);
        }, 21);
      }
    }
    catch (error) { if (root.isConnected && request === sequence) root.replaceChildren(n('p', error.message), button('Thử lại', () => list())); }
  }
  async function edit(identity) {
    const pending = draft('moderation-editor').read();
    if (pending && pending.meta.identity !== identity) draft('moderation-editor').clear();
    const request = ++sequence; root.textContent = 'Đang tải chi tiết…';
    let data; try { data = await api(`/proposals/${identity}`); } catch (error) { if (root.isConnected) root.replaceChildren(n('p', error.message), button('Về danh sách', () => list())); return; }
    if (!root.isConnected || request !== sequence) return;
    let dirty = false, quoteSequence = 0, timer, savedDraft; const mappings = [], normalized = new Map(pending?.meta?.identity === identity ? pending.extra?.normalized || [] : []); root.replaceChildren();
    const form = n('form', undefined, 'card shopping-card proposal-form'); root.append(form); installFieldValidation(form);

    const parsed = parseRecipeInstructions(data);
    const photoUrl = getDishPhoto(data.tenMon, data.loaiChayMan || 'MAN', data.loaiMon || '');

    // 0. Hero Header Card with Dish Photo & Info
    const hero = n('div', undefined, 'recipe-hero admin-proposal-hero');
    const imgWrap = n('div', undefined, 'recipe-hero-image-wrap');
    const img = document.createElement('img');
    img.className = 'recipe-hero-img';
    img.src = photoUrl;
    img.alt = data.tenMon;
    imgWrap.append(img);

    const heroInfo = n('div', undefined, 'recipe-hero-info');
    const titleRow = n('div', undefined, 'recipe-title-row');
    const isChay = data.loaiChayMan === 'CHAY';
    const dietBadge = n('span', isChay ? 'Chay' : 'Mặn', `recipe-diet ${isChay ? 'diet-chay' : 'diet-man'}`);
    titleRow.append(n('h2', `Xét duyệt: ${data.tenMon}`), dietBadge);

    const timeStr = data.thoiGianTao ? new Date(data.thoiGianTao).toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' }) : new Date().toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' });
    const submitted = n('p', `Người gửi: ${data.nguoiGui} — Thời điểm gửi: ${timeStr} (Giờ Việt Nam)`, 'proposal-sender-info');
    submitted.id = 'moderation-submitted';

    const summaryPills = n('div', undefined, 'admin-proposal-summary-pills');
    if (parsed.prepTime) summaryPills.append(n('span', `Chuẩn bị: ${parsed.prepTime} phút`, 'summary-pill'));
    if (parsed.cookTime) summaryPills.append(n('span', `Nấu: ${parsed.cookTime} phút`, 'summary-pill'));
    if (parsed.difficulty) summaryPills.append(n('span', parsed.difficulty, 'summary-pill'));

    heroInfo.append(titleRow, submitted);
    if (summaryPills.hasChildNodes()) heroInfo.append(summaryPills);
    hero.append(imgWrap, heroInfo);

    // Section 1: Thông tin cơ bản & Phân loại
    const [nameWrap, name] = field('Tên món chuẩn hóa', 'input', 'tenMon', data.tenMon, true); name.maxLength = 200;
    const [dietWrap, diet] = field('Chay/mặn', 'select', 'loaiChayMan', data.loaiChayMan, true);
    for (const [value, text] of [['MAN', 'Mặn'], ['CHAY', 'Chay']]) { const o = n('option', text); o.value = value; diet.append(o); }
    diet.value = data.loaiChayMan;
    enhanceSelect(diet);
    const [typeWrap, type] = field('Loại món', 'select', 'loaiMon', data.loaiMon || '', false);
    for (const [value, label] of [['', 'Chưa phân loại'], ['CANH', 'Canh'], ['KHO', 'Kho'], ['XAO', 'Xào'], ['CHIEN_RAN', 'Chiên/rán'], ['LUOC_HAP', 'Luộc/hấp'], ['MON_NUOC', 'Món nước'], ['MON_TINH_BOT', 'Cơm/bún/mì'], ['KHAC', 'Khác']]) {
      const o = n('option', label); o.value = value; type.append(o);
    }
    type.value = data.loaiMon || '';
    enhanceSelect(type);

    function updateHeroPhoto() {
      img.src = getDishPhoto(name.value.trim() || data.tenMon, diet.value, type.value);
      const isChayNow = diet.value === 'CHAY';
      dietBadge.textContent = isChayNow ? 'Chay' : 'Mặn';
      dietBadge.className = `recipe-diet ${isChayNow ? 'diet-chay' : 'diet-man'}`;
    }
    name.addEventListener('input', updateHeroPhoto);
    diet.addEventListener('change', updateHeroPhoto);
    type.addEventListener('change', updateHeroPhoto);

    const meals = n('fieldset', undefined, 'proposal-fieldset');
    meals.append(n('legend', 'Bữa ăn phù hợp *'));
    const mealChips = n('div', undefined, 'proposal-chips-group');
    for (const [value, text] of Object.entries(mealNames)) {
      const label = n('label', undefined, 'proposal-chip');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.name = 'buaAn';
      box.value = value;
      box.checked = data.buaAn.includes(value);
      const span = n('span', text, 'chip-text');
      label.append(box, span);
      mealChips.append(label);
    }
    meals.append(mealChips);

    const [descWrap, shortDesc] = field('Giới thiệu món ăn (mô tả ngắn)', 'textarea', 'moTaNgan', parsed.description || '', false);
    shortDesc.rows = 2;
    shortDesc.placeholder = 'Ví dụ: Món canh thanh mát giải nhiệt, đậm đà bắt cơm, nguyên liệu dễ tìm cho sinh viên…';

    const sourceArea = n('fieldset'); sourceArea.append(n('legend', 'Dữ liệu gốc và liên kết nguyên liệu'));
    const normalizedArea = n('fieldset'); normalizedArea.append(n('legend', 'Công thức cuối cho một người'));

    async function openQuickAddIngredient(defaultName = '', targetMapping = null) {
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
      const intro = n('p', 'Thêm trực tiếp vào danh mục để liên kết ngay với đề xuất này mà không cần rời trang.', 'workflow-note');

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
      const targetUnitSymbol = (targetMapping?.source?.donViDeXuat || '').toLowerCase().trim();
      const matchedUnit = ingredientMeta.units?.find(u => u.kyHieu.toLowerCase().trim() === targetUnitSymbol);
      if (matchedUnit) {
        unitField.value = String(matchedUnit.maDonVi);
      } else {
        const defaultG = ingredientMeta.units?.find(u => u.kyHieu.toLowerCase() === 'g');
        if (defaultG) unitField.value = String(defaultG.maDonVi);
      }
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

      const note = n('p', 'Đơn vị chuẩn và tính giá sẽ dùng chung đơn vị này. Quy đổi khác có thể bổ sung sau tại trang Nguyên liệu.', 'auth-copy');
      const errAlert = n('p');
      errAlert.setAttribute('role', 'alert');
      errAlert.className = 'planning-error';

      const actions = n('div', undefined, 'editor-actions');
      const cancelBtn = button('Hủy', () => dialog.close());
      const submitBtn = n('button', 'Lưu', 'auth-primary');
      submitBtn.type = 'submit';
      actions.append(cancelBtn, submitBtn);

      box.append(title, intro, nameWrap, groupWrap, unitWrap, priceWrap, note, errAlert, actions);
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
            duongDanAnh: targetMapping?.source?.duongDanAnh || null,
            tenNguyenLieu: nameField.value.trim(),
            maNhom: Number(groupField.value),
            maDonViChuan: Number(unitField.value),
            maDonViTinhGia: Number(unitField.value),
            giaThamChieu: priceField.value.trim(),
            factors: []
          };
          const created = await api('/ingredients', 'POST', body);
          catalog = await profileRequest('/admin/options');
          for (const m of mappings) {
            const curVal = m.select.value;
            m.select.replaceChildren(new Option('Chọn nguyên liệu đang sử dụng', ''));
            for (const ing of catalog.ingredients) {
              m.select.add(new Option(ing.tenNguyenLieu, ing.maNguyenLieu));
            }
            m.select.value = curVal;
            m.populateDatalist?.();
          }
          if (targetMapping) {
            targetMapping.select.value = String(created.maNguyenLieu);
            targetMapping.input.value = created.tenNguyenLieu;
          }
          dirty = true;
          savedDraft?.save?.();
          renderNormalized();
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

    for (const source of data.ingredients) {
      const row = n('section', undefined, 'proposal-row');
      const isNewProposed = !source.maNguyenLieuGoiY;
      const labelText = isNewProposed ? `Nguyên liệu đề xuất mới: ${source.tenNguyenLieuDeXuat}` : source.tenNguyenLieuDeXuat;
      const p = n('p');
      p.append(n('strong', labelText), document.createTextNode(`: ${formatSourceQuantity(source.soLuong)} ${source.donViDeXuat}`));
      if (!isNewProposed) {
        p.append(n('span', '✓ Khớp tự động từ sinh viên', 'admin-auto-mapped-badge'));
      }
      row.append(p);

      const [wrap, select] = field('Chọn nguyên liệu danh mục tương ứng', 'select', 'mapping');
      select.className = 'admin-visually-hidden-select';

      const empty = n('option', 'Chọn nguyên liệu đang sử dụng'); empty.value = ''; select.append(empty);
      for (const ingredient of catalog.ingredients) {
        const o = n('option', ingredient.tenNguyenLieu);
        o.value = ingredient.maNguyenLieu;
        select.append(o);
      }
      select.value = String(source.maNguyenLieuGoiY ?? '');

      const datalistId = `mapping-dl-${Math.random().toString(36).slice(2, 9)}`;
      const input = document.createElement('input');
      input.type = 'text';
      input.className = 'mapping-input';
      input.placeholder = 'Chọn nguyên liệu đang sử dụng';
      input.setAttribute('list', datalistId);
      input.autocomplete = 'off';

      const thumb = document.createElement('img');
      thumb.className = 'row-ingredient-thumb';
      thumb.src = source.duongDanAnh || getIngredientPhoto(source.tenNguyenLieuDeXuat);
      thumb.alt = source.tenNguyenLieuDeXuat;
      thumb.loading = 'lazy';

      const thumbBox = n('div', undefined, 'ingredient-input-thumb-box');
      thumbBox.append(thumb, input);

      function updateThumb() {
        const val = input.value.trim();
        const match = catalog.ingredients.find(i => String(i.maNguyenLieu) === select.value || key(i.tenNguyenLieu) === key(val));
        thumb.src = match
          ? getIngredientPhoto(match.tenNguyenLieu)
          : (val ? getIngredientPhoto(val) : getIngredientPhoto(source.tenNguyenLieuDeXuat));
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
        const match = catalog.ingredients.find(i => String(i.maNguyenLieu) === select.value);
        input.value = match ? match.tenNguyenLieu : '';
        updateThumb();
      }

      function handleInput() {
        const val = input.value.trim();
        populateDatalist(val);
        const match = catalog.ingredients.find(i => key(i.tenNguyenLieu) === key(val));
        if (match) {
          select.value = String(match.maNguyenLieu);
        } else if (!val) {
          select.value = '';
        }
        updateThumb();
        dirty = true;
        savedDraft?.save?.();
        renderNormalized();
        schedule();
      }

      input.addEventListener('input', handleInput);
      input.addEventListener('change', () => {
        const val = input.value.trim();
        const match = catalog.ingredients.find(i => key(i.tenNguyenLieu) === key(val));
        if (match) {
          select.value = String(match.maNguyenLieu);
          input.value = match.tenNguyenLieu;
        } else if (!val) {
          select.value = '';
          input.value = '';
        }
        updateThumb();
        dirty = true;
        savedDraft?.save?.();
        renderNormalized();
        schedule();
      });

      input.addEventListener('focus', () => {
        populateDatalist('');
      });

      select.addEventListener('change', () => {
        syncFromSelect();
        dirty = true;
        renderNormalized();
        schedule();
      });

      syncFromSelect();

      wrap.append(thumbBox, datalist);
      row.append(wrap);

      const mappingEntry = {
        source,
        select,
        input,
        populateDatalist,
        syncFromSelect
      };
      mappings.push(mappingEntry);

      if (isNewProposed) {
        const quickAddBtn = n('button', `+ Thêm nhanh "${source.tenNguyenLieuDeXuat}" vào kho`, 'proposal-quick-add-btn');
        quickAddBtn.type = 'button';
        quickAddBtn.onclick = () => openQuickAddIngredient(source.tenNguyenLieuDeXuat, mappingEntry);
        row.append(quickAddBtn);
      }

      sourceArea.append(row);
    }
    function renderNormalized() {
      const groups = new Map(); for (const entry of mappings) { if (entry.select.value) { const id = entry.select.value; if (!groups.has(id)) groups.set(id, []); groups.get(id).push(entry.source); } }
      normalizedArea.querySelectorAll('section').forEach(el => el.remove());
      for (const [id, sources] of groups) {
        const ingredient = catalog.ingredients.find(x => String(x.maNguyenLieu) === id);
        const signature = sources.map(source => source.soDong).join(',');
        let state = normalized.get(id);
        if (state?.signature !== signature) {
          const source = sources.length === 1 ? sources[0] : null;
          const unit = source && ingredient.units.find(choice =>
            String(source.maNguyenLieuGoiY) === id
              ? String(choice.maDonVi) === String(source.maDonViGoiY)
              : choice.kyHieu === source.donViDeXuat
          );
          state = { quantity: source ? String(source.soLuong) : '', unit: unit ? String(unit.maDonVi) : '', signature };
          normalized.set(id, state);
        }
        const row = n('section', undefined, 'proposal-row'); row.append(n('strong', ingredient.tenNguyenLieu)); if (sources.length > 1) row.append(n('p', 'Có nhiều nguồn liên kết. Nhập tổng lượng chuẩn hóa phù hợp; không tự cộng các đơn vị khác nhau.'));
        const [qtyWrap, qty] = field('Định lượng cuối', 'input', 'finalQuantity', state.quantity); qty.type = 'number'; qty.min = '.001'; qty.step = '.001';
        const [unitWrap, unit] = field('Đơn vị cuối', 'select', 'finalUnit'); const blank = n('option', 'Chọn đơn vị'); blank.value = ''; unit.append(blank); for (const choice of ingredient.units) { const o = n('option', choice.kyHieu); o.value = choice.maDonVi; unit.append(o); } unit.value = state.unit;
        enhanceSelect(unit);
        qty.oninput = () => { state.quantity = qty.value; schedule(); }; unit.onchange = () => { state.unit = unit.value; schedule(); }; row.append(qtyWrap, unitWrap); normalizedArea.append(row);
      }
    }
    const tools = n('fieldset', undefined, 'proposal-fieldset');
    tools.append(n('legend', 'Dụng cụ cần có *'));
    const toolChips = n('div', undefined, 'proposal-chips-group proposal-tool-chips');
    for (const tool of catalog.tools) {
      const label = n('label', undefined, 'proposal-chip');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.name = 'dungCu';
      box.value = tool.maDungCu;
      box.checked = data.dungCu.includes(tool.maDungCu);
      const span = n('span', tool.tenDungCu, 'chip-text');
      label.append(box, span);
      toolChips.append(label);
    }
    tools.append(toolChips);

    const toolMappings = new Map();
    const toolChecks = new Map([...tools.querySelectorAll('input')].map(box => [Number(box.value), box]));
    for (const proposed of data.dungCuMoi || []) {
      const [label, select] = field(`Liên kết dụng cụ: ${proposed}`, 'select', 'toolMapping');
      select.append(new Option('Chọn dụng cụ trong danh mục', ''));
      for (const tool of catalog.tools) select.append(new Option(tool.tenDungCu, tool.maDungCu));
      enhanceSelect(select);
      toolMappings.set(proposed, select);
      tools.append(label);
    }
    if (toolMappings.size) {
      for (const [proposed, select] of toolMappings) {
        tools.append(button(`Thêm vào danh mục: ${proposed}`, async event => {
          const add = event.currentTarget;
          add.disabled = true;
          feedback.textContent = '';
          try {
            const tool = await api('/dishes/tools', 'POST', { tenDungCu: proposed });
            if (!form.isConnected) return;
            catalog.tools.push(tool);
            for (const field of toolMappings.values()) {
              field.append(new Option(tool.tenDungCu, tool.maDungCu));
            }
            select.value = String(tool.maDungCu);
            dirty = true;
            savedDraft.save();
            schedule();
          } catch (error) { feedback.textContent = error.message; }
          finally { add.disabled = false; }
        }));
      }
    }
    function selectedTools() {
      return [...new Set([
        ...[...toolChecks].filter(([, box]) => box.checked).map(([id]) => id),
        ...[...toolMappings.values()].filter(select => select.value).map(select => Number(select.value)),
      ])];
    }
    const validateMeals = requiredGroup(meals, 'bữa ăn phù hợp'), validateTools = requiredGroup(tools, 'dụng cụ');

    // Section 3: Thời gian, Độ khó & Cách chế biến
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

    const [instructionsWrap, instructions] = field('Các bước nấu chi tiết', 'textarea', 'huongDanCheBien', parsed.instructions || data.huongDanCheBien || '', true);
    instructions.rows = 6;
    instructions.placeholder = 'Ví dụ:\n1. Sơ chế nguyên liệu...\n2. Bắt chảo xào chín, nêm nếm vừa ăn...\n3. Trình bày ra đĩa thưởng thức.';

    function recipeDetails() {
      return {
        huongDanCheBien: instructions.value.trim(),
        moTaNgan: shortDesc.value.trim(),
        thoiGianChuanBi: prepTime.value.trim() === '' ? null : Number(prepTime.value),
        thoiGianNau: cookTime.value.trim() === '' ? null : Number(cookTime.value),
        doKho: difficulty.value,
        meoNau: cookingTips.value.trim(),
      };
    }

    const quote = n('p', 'Hoàn thiện nguyên liệu chuẩn hóa để xem dự toán.'); quote.id = 'admin-quote'; const feedback = n('p'); feedback.id = 'admin-error'; feedback.setAttribute('role', 'alert');
    function previewRecipe() {
      const dialog = n('dialog', undefined, 'profile-dialog recipe-dialog');
      dialog.setAttribute('aria-label', 'Xem trước công thức');
      const panel = n('div', undefined, 'student-recipe');
      const close = n('button', 'Đóng', 'auth-secondary');
      close.type = 'button';
      close.onclick = () => dialog.close();
      dialog.append(n('h2', 'Xem trước giao diện công thức'), panel, close);
      root.append(dialog);
      dialog.onclose = () => dialog.remove();
      arrangeDialog(dialog, { size: 'wide' });
      const previewData = {
        tenMon: name.value || data.tenMon,
        loaiChayMan: diet.value,
        loaiMon: type.value || '',
        ...recipeDetails(),
        buaAn: [...meals.querySelectorAll('input:checked')].map(x => x.value),
        tools: selectedTools().map(id => {
          const t = catalog.tools.find(x => x.maDungCu === id);
          return t ? t.tenDungCu : `Dụng cụ #${id}`;
        }),
        ingredients: data.ingredients.map(ing => ({
          tenNguyenLieu: ing.tenNguyenLieuDeXuat,
          soLuong: formatSourceQuantity(ing.soLuong),
          donVi: ing.donViDeXuat
        }))
      };
      renderRecipeContent(panel, previewData);
      dialog.showModal();
    }
    const cancel = button('Hủy', async () => { if (!dirty || await confirmAdmin('Bỏ các thay đổi chưa lưu?')) { savedDraft.clear(); draft('moderation-rejection').clear(); clearTimeout(timer); ++quoteSequence; list(); } });
    const reject = button('Từ chối', rejectionDialog);
    const previewBtn = button('Xem trước', previewRecipe);
    previewBtn.setAttribute('aria-label', 'Xem trước công thức');
    const approve = n('button', 'Duyệt', 'auth-primary');
    approve.type = 'submit';
    approve.setAttribute('aria-label', 'Duyệt và công khai');
    const actions = n('div', undefined, 'editor-actions');
    actions.append(cancel, reject, previewBtn, approve);

    const overview = n('section', undefined, 'moderation-section');
    const facts = n('div', undefined, 'moderation-facts');
    facts.append(nameWrap, dietWrap, typeWrap);
    overview.append(n('h3', '1. Thông tin cơ bản'), facts, meals);

    const ingredients = n('section', undefined, 'moderation-section');
    ingredients.append(
      n('h3', '2. Dụng cụ & Đối chiếu nguyên liệu'),
      n('p', 'Nếu danh mục chưa có nguyên liệu, hãy bổ sung và dùng giá tham chiếu trước khi duyệt.', 'workflow-note'),
      tools, sourceArea, normalizedArea, quote,
    );

    const cooking = n('section', undefined, 'moderation-section');
    cooking.append(n('h3', '3. Cách nấu món ăn *'), instructionsWrap);

    const modPhotoUploader = createIngredientPhotoUploader({
      labelText: 'Ảnh món ăn',
      subText: 'Tải ảnh chụp thực tế hoặc giữ nguyên ảnh đề xuất',
      initialUrl: data?.duongDanAnh || null,
      getName: () => name.value.trim(),
      compact: true,
      onPhotoChange: () => {
        const custom = modPhotoUploader.isCustom() ? modPhotoUploader.getDataUrl() : null;
        img.src = custom || data?.duongDanAnh || getDishPhoto(name.value.trim() || data.tenMon, diet.value, type.value);
        dirty = true;
      }
    });

    const detailsSection = n('section', undefined, 'moderation-section');
    detailsSection.append(
      n('h3', '4. Thêm chi tiết'),
      modPhotoUploader.element,
      cookingMeta,
      descWrap,
      tipsWrap
    );

    form.append(hero, overview, ingredients, cooking, detailsSection, feedback, actions);

    function payload() {
      const mapping = mappings.map(entry => { if (!entry.select.value) throw new Error('Vui lòng liên kết tất cả nguyên liệu nguồn.'); return { soDong: entry.source.soDong, maNguyenLieu: entry.select.value }; });
      const ids = [...new Set(mapping.map(x => x.maNguyenLieu))];
      const ingredients = ids.map(id => { const state = normalized.get(id); if (!state?.quantity || !state.unit) throw new Error('Vui lòng nhập lượng và đơn vị cuối.'); return { maNguyenLieu: id, maDonVi: Number(state.unit), soLuong: state.quantity }; });
      const photoValue = modPhotoUploader.getImageValue();
      return {
        tenMon: name.value,
        loaiChayMan: diet.value,
        loaiMon: type.value || null,
        ...recipeDetails(),
        duongDanAnh: photoValue || null,
        buaAn: [...meals.querySelectorAll('input:checked')].map(x => x.value),
        dungCu: selectedTools(),
        toolMapping: Object.fromEntries([...toolMappings].map(([key, select]) => { if (!select.value) throw new Error('Vui lòng liên kết tất cả dụng cụ mới.'); return [key, Number(select.value)]; })),
        ingredients,
        mapping
      };
    }
    function schedule() {
      dirty = true; clearTimeout(timer); ++quoteSequence; quote.textContent = 'Đang cập nhật dự toán…';
      timer = setTimeout(async () => {
        const seq = ++quoteSequence;
        try {
          const result = await api('/quote', 'POST', { ...payload(), duongDanAnh: null });
          if (!form.isConnected || seq !== quoteSequence) return;
          quote.textContent = result.complete ? `Dự toán chuẩn hóa: ${new Intl.NumberFormat('vi-VN').format(BigInt(result.tongDuKien))} VNĐ` : result.message;
        } catch (error) { if (form.isConnected && seq === quoteSequence) quote.textContent = `Chưa tính được dự toán: ${error.message}`; }
      }, 300);
    }
    async function process(action, body, dialog) {
      clearTimeout(timer); ++quoteSequence;
      const controls = [...form.querySelectorAll('input,textarea,select,button')];
      controls.forEach(el => { el.disabled = true; }); feedback.textContent = '';
      if (dialog) dialog.querySelectorAll('button,input,textarea').forEach(el => { el.disabled = true; });
      try {
        if (action === 'approve') body.duongDanAnh = await persistImage(body.duongDanAnh, session.csrfToken);
        const result = await api(`/proposals/${identity}/${action}`, 'POST', body);
        savedDraft.clear(); draft('moderation-rejection').clear();
        if (dialog) dialog.close(); adminToast(result.message);
        list(result.notificationSaved ? '' : 'Chưa lưu được thông báo; kết quả xử lý đã được giữ.');
      } catch (error) {
        const message = error.status === 0 || error.status >= 500 ? 'Chưa thể lưu kết quả xử lý. Vui lòng thử lại' : error.message;
        feedback.textContent = message;
        if (dialog) dialog.querySelector('[role=alert]').textContent = message;
      } finally {
        controls.forEach(el => { el.disabled = false; });
        if (dialog) dialog.querySelectorAll('button,input,textarea').forEach(el => { el.disabled = false; });
      }
    }
    function rejectionDialog() {
      const dialog = n('dialog', undefined, 'profile-dialog'), child = document.createElement('form'), [wrap, reason] = field('Lý do từ chối', 'textarea', 'lyDo');
      reason.addEventListener('invalid', () => reason.setCustomValidity('Vui lòng nhập lý do từ chối'));
      reason.addEventListener('input', () => reason.setCustomValidity(''));
      child.append(n('h2', 'Từ chối đề xuất'), wrap);
      const error = n('p'); error.setAttribute('role', 'alert');
      const confirm = n('button', 'Xác nhận từ chối', 'auth-primary'); confirm.type = 'submit';
      child.append(error, button('Hủy', async () => dialog.close()), confirm);
      dialog.append(child); root.append(dialog);
      const childDraft = bindDraft(child, 'moderation-rejection');
      dialog.onclose = () => { childDraft.clear(); dialog.remove(); };
      dialog.oncancel = e => { if (confirm.disabled) e.preventDefault(); };
      child.onsubmit = e => {
        e.preventDefault();
        if (!reason.value.trim()) { error.textContent = 'Vui lòng nhập lý do từ chối.'; return; }
        process('reject', { lyDo: reason.value }, dialog);
      };
      arrangeDialog(dialog, { size: 'compact' }); dialog.showModal();
    }
    adminForm(form);
    form.onsubmit = e => {
      e.preventDefault();
      const groupsValid = [validateMeals(meals.querySelectorAll('input:checked').length), validateTools(selectedTools().length)].every(Boolean);
      if (!validateTrimmedFields(form) || !groupsValid) return;
      try { process('approve', payload()); } catch (error) { feedback.textContent = error.message; }
    };
    form.addEventListener('input', () => { dirty = true; schedule(); });
    form.addEventListener('change', () => { dirty = true; schedule(); });
    renderNormalized(); schedule(); dirty = false;
    savedDraft = bindDraft(form, 'moderation-editor', { meta: { identity }, extra: () => ({ normalized: [...normalized] }) });
    for (const m of mappings) {
      m.syncFromSelect?.();
    }
    if (draft('moderation-rejection').read()) rejectionDialog();
  }
  await list();
  const pending = draft('moderation-editor').read();
  if (pending?.meta?.identity) await edit(pending.meta.identity);
}
