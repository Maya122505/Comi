import { arrangeDialog } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { authRequest, profileRequest } from './api.js?v=20261130-back-navigation-v1';
import { draft, bindDraft } from './drafts.js?v=20261125-real-photos-v96';
import { getDishPhoto, getIngredientPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { createIngredientPhotoUploader } from './photo-uploader.js?v=20261201-recipe-media-v2';
import { persistImage } from './image-upload.js?v=20261201-recipe-media-v2';

const mealLabels = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function field(label, tag, name, type = 'text', required = true) {
  const wrap = node('label', undefined);
  const textSpan = node('span', label, 'field-label-text');
  if (required) {
    const star = node('span', ' *', 'required-mark');
    star.setAttribute('aria-hidden', 'true');
    textSpan.append(star);
  }
  wrap.append(textSpan);
  const input = document.createElement(tag);
  input.name = name;
  if (tag === 'input') input.type = type;
  input.required = Boolean(required);
  wrap.append(input);
  return [wrap, input];
}
function button(label, action) {
  const b = node('button', label, 'auth-secondary');
  b.type = 'button';
  b.onclick = action;
  return b;
}
const money = value => {
  if (value === null || value === undefined || value === '') return '0 VNĐ';
  try {
    const [whole, frac] = String(value).split('.');
    let raw = BigInt(whole || '0');
    if (frac && /[1-9]/.test(frac)) raw += 1n;
    if (raw <= 0n) return '0 VNĐ';
    const ceiled = ((raw + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(ceiled)} VNĐ`;
  } catch {
    return '0 VNĐ';
  }
};
const proposalStatus = {
  CHO_DUYET: 'Chờ duyệt công khai',
  DA_DUYET: 'Đã công khai',
  TU_CHOI: 'Từ chối công khai'
};

export function parseRecipeInstructions(text) {
  if (text && typeof text === 'object') {
    const legacy = parseRecipeInstructions(text.huongDanCheBien);
    return {
      ...legacy,
      description: text.moTaNgan ?? legacy.description,
      prepTime: text.thoiGianChuanBi == null ? legacy.prepTime : String(text.thoiGianChuanBi),
      cookTime: text.thoiGianNau == null ? legacy.cookTime : String(text.thoiGianNau),
      difficulty: text.doKho ?? legacy.difficulty,
      tip: text.meoNau ?? legacy.tip,
    };
  }
  let cleanText = text || '';
  let description = '', prepTime = '', cookTime = '', difficulty = '', tip = '';

  const descMatch = cleanText.match(/\[MÔ TẢ:\s*([^\]]+)\]/i);
  if (descMatch) {
    description = descMatch[1].trim();
    cleanText = cleanText.replace(descMatch[0], '').trim();
  }

  const metaMatch = cleanText.match(/\[(?:CHUẨN BỊ:\s*([^|\]]+))?(?:\s*\|\s*)?(?:(?:NẤU|THỜI GIAN):\s*([^|\]]+))?(?:\s*\|\s*)?(?:ĐỘ KHÓ:\s*([^\]]+))?\]/i);
  if (metaMatch) {
    if (metaMatch[1]) prepTime = metaMatch[1].replace(/phút/gi, '').trim();
    if (metaMatch[2]) cookTime = metaMatch[2].replace(/phút/gi, '').trim();
    if (metaMatch[3]) difficulty = metaMatch[3].trim();
    cleanText = cleanText.replace(metaMatch[0], '').trim();
  } else {
    const tgMatch = cleanText.match(/\[THỜI GIAN:\s*([^\]]+)\]/i);
    if (tgMatch) {
      cookTime = tgMatch[1].replace(/phút/gi, '').trim();
      cleanText = cleanText.replace(tgMatch[0], '').trim();
    }
  }

  const tipMatch = cleanText.match(/\[MẸO:\s*([^\]]+)\]/i);
  if (tipMatch) {
    tip = tipMatch[1].trim();
    cleanText = cleanText.replace(tipMatch[0], '').trim();
  }

  return { instructions: cleanText.trim(), description, prepTime, cookTime, difficulty, tip };
}

let activeEditorLoader = null;
let pendingOpenProposal = null;

export function openProposalInEditor(proposalData, mode = 'create') {
  if (activeEditorLoader) {
    activeEditorLoader(proposalData, mode);
  } else {
    pendingOpenProposal = { proposalData, mode };
    if (!location.hash.startsWith('#/dishes')) {
      location.hash = '#/dishes';
    }
  }
}

export function openProposalHistory(root, onChecked, autoExpand = false, targetDishName = '') {
  const dialog = node('dialog', undefined, 'profile-dialog');
  const title = node('h2', 'Đề xuất của tôi'), results = node('div');
  title.id = 'proposal-history-title';
  dialog.setAttribute('aria-labelledby', title.id);
  dialog.append(title, results);
  dialog.addEventListener('close', () => dialog.remove());
  root.append(dialog);
  arrangeDialog(dialog, { size: 'compact' });
  dialog.showModal();

  async function load(before) {
    results.replaceChildren(node('p', 'Đang tải đề xuất…'));
    try {
      const data = await profileRequest(before ? `/proposals?before=${encodeURIComponent(before)}` : '/proposals');
      if (!dialog.open) return;
      results.replaceChildren();
      if (!data.items.length) results.append(node('p', 'Bạn chưa gửi đề xuất nào.'));
      if (data.items.some(item => item.trangThaiDuyet !== 'DA_DUYET')) {
        results.append(node('p', 'Quản trị viên duyệt để chia sẻ món với mọi người. Món đã có trong Kho món ăn của bạn thì bạn dùng riêng được ngay.', 'auth-copy'));
      }
      let openedTarget = false;
      const cleanTarget = (targetDishName || '').trim().toLowerCase();

      for (const item of data.items) {
        const row = node('section', undefined, 'proposal-row');
        row.dataset.status = item.trangThaiDuyet;
        row.setAttribute('role', 'button');
        row.setAttribute('tabindex', '0');
        row.setAttribute('aria-label', `Xem chi tiết đề xuất ${item.tenMon}`);

        const summary = node('div', undefined, 'proposal-summary');
        const main = node('div', undefined, 'proposal-main');
        
        const titleLine = node('div', undefined, 'proposal-title-line');
        const dishHeading = node('strong', item.tenMon, 'proposal-dish-name');
        
        const badgeCls = item.trangThaiDuyet === 'TU_CHOI' ? 'badge-rejected' : (item.trangThaiDuyet === 'DA_DUYET' ? 'badge-approved' : 'badge-pending');
        const statusBadge = node('span', proposalStatus[item.trangThaiDuyet] || item.trangThaiDuyet, `proposal-status-badge ${badgeCls}`);
        titleLine.append(dishHeading, statusBadge);

        main.append(titleLine);

        const chevron = node('span', '›', 'proposal-chevron');
        chevron.setAttribute('aria-hidden', 'true');

        const openInEditor = () => {
          dialog.close();
          openProposalInEditor(item, item.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
        };

        row.onclick = openInEditor;
        row.onkeydown = (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            openInEditor();
          }
        };

        summary.append(main, chevron);
        row.append(summary);

        const matchesTarget = cleanTarget && item.tenMon.toLowerCase().includes(cleanTarget);
        if (matchesTarget && !openedTarget) {
          openedTarget = true;
          setTimeout(() => row.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 50);
        }

        results.append(row);
      }
      if (before) results.append(button('Về danh sách mới nhất', () => load()));
      if (data.nextBefore) results.append(button('Xem đề xuất cũ hơn', () => load(data.nextBefore)));
      if (!before) onChecked?.();
    } catch (error) {
      if (dialog.open) results.replaceChildren(node('p', error.message), button('Thử lại', () => load(before)));
    }
  }
  load();
}

export async function mountProposals(root, onReady = () => {}, verifiedSession) {
  let session, catalog, rows = [], sequence = 0, timer;
  root.textContent = 'Đang tải danh mục nguyên liệu và dụng cụ…';
  try {
    session = verifiedSession ?? await authRequest('me');
    catalog = await profileRequest('/proposals/options');
  } catch (error) {
    if (!root.isConnected) return;
    root.replaceChildren(node('p', error.message));
    const link = node('a', 'Đến Hồ sơ để đăng nhập', 'soft-link');
    link.href = '#/profile';
    root.append(link, button('Thử lại', () => mountProposals(root, onReady)));
    return;
  }
  if (!root.isConnected) return;

  root.innerHTML = '<section class="card shopping-card"><h2>Đề xuất món ăn</h2><button type="button" id="proposal-open" class="auth-primary">Đề xuất món ăn</button><p id="proposal-success" role="status"></p></section><div id="proposal-editor"></div>';
  const editor = root.querySelector('#proposal-editor'), success = root.querySelector('#proposal-success'), open = root.querySelector('#proposal-open');
  open.onclick = () => start(null, 'create');
  onReady(open, root.querySelector('section'));

  activeEditorLoader = (proposalData, mode) => {
    start(proposalData, mode);
    setTimeout(() => {
      editor.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 50);
  };

  function start(proposalData = null, mode = 'create') {
    const isEditMode = mode === 'edit';
    const isViewMode = mode === 'view';
    const isCustomMode = Boolean(proposalData);

    const pending = isCustomMode ? null : draft('proposal-editor').read();
    let uncertain = false;
    rows = [];
    editor.replaceChildren();
    open.disabled = true;
    success.textContent = '';

    const form = node('form', undefined, `card shopping-card proposal-form ${isViewMode ? 'is-view-mode' : ''}`);
    editor.append(form);

    const topBar = node('div', undefined, 'proposal-top-bar');
    const topBack = node(
      'button',
      isCustomMode ? '← Quay lại Đề xuất của tôi' : '← Quay lại danh sách món',
      'soft-link proposal-top-back-btn'
    );
    topBack.type = 'button';
    topBack.onclick = () => closeEditor();
    topBar.append(topBack);
    form.append(topBar);

    // 1. Top status banner for review or editing rejected proposals
    if (proposalData) {
      const banner = node('div', undefined, 'proposal-status-banner');
      if (isEditMode) {
        banner.classList.add('banner-rejected');
        const badgeRow = node('div', undefined, 'banner-badge-row');
        badgeRow.append(
          node('span', 'Từ chối công khai', 'proposal-status-badge badge-rejected'),
          node('strong', 'Đề xuất cần chỉnh sửa để duyệt lại')
        );
        const reasonBox = node('div', undefined, 'banner-reason-box');
        reasonBox.append(
          node('strong', 'Lý do từ chối: '),
          node('span', proposalData.lyDoTuChoi || 'Vui lòng bổ sung thêm thông tin theo yêu cầu.', 'proposal-reason')
        );
        const hint = node('p', 'Bạn có thể chỉnh sửa các thông tin bên dưới (nguyên liệu, cách nấu, định lượng...) rồi bấm "Gửi lại đề xuất" để Quản trị viên duyệt lại.', 'banner-tip');
        banner.append(badgeRow, reasonBox, hint);
      } else if (proposalData.trangThaiDuyet === 'DA_DUYET') {
        banner.classList.add('banner-approved');
        const badgeRow = node('div', undefined, 'banner-badge-row');
        badgeRow.append(
          node('span', 'Đã công khai', 'proposal-status-badge badge-approved'),
          node('strong', 'Đề xuất đã được duyệt và đưa vào kho món')
        );
        const hint = node('p', 'Công thức món ăn này đã được phê duyệt và công khai trong kho món chung để mọi sinh viên cùng tham khảo. Bạn đang xem lại nội dung đã gửi.', 'banner-tip');
        banner.append(badgeRow, hint);
      } else {
        banner.classList.add('banner-pending');
        const badgeRow = node('div', undefined, 'banner-badge-row');
        badgeRow.append(
          node('span', 'Đang chờ duyệt', 'proposal-status-badge badge-pending'),
          node('strong', 'Đề xuất đang chờ Quản trị viên xem xét')
        );
        const hint = node('p', 'Đề xuất của bạn đang trong danh sách chờ duyệt. Dưới đây là thông tin chi tiết bạn đã gửi.', 'banner-tip');
        banner.append(badgeRow, hint);
      }
      form.append(banner);
    }

    form.addEventListener('invalid', event => {
      const input = event.target;
      const label = input.closest('label')?.querySelector('.field-label-text')?.textContent || input.closest('label')?.firstChild?.textContent || 'thông tin';
      const cleanLabel = label.replace(/\*/g, '').trim();
      input.setCustomValidity(input.name === 'soLuong' ? 'Vui lòng nhập định lượng lớn hơn 0, tối đa 3 chữ số thập phân.' : `Vui lòng bổ sung ${cleanLabel}.`);
    }, true);
    form.addEventListener('input', event => {
      if (event.target.setCustomValidity) event.target.setCustomValidity('');
    });

    // --- Section 1: Thông tin cơ bản ---
    const [nameWrap, name] = field('Tên món ăn', 'input', 'tenMon', 'text', true);
    name.maxLength = 200;
    name.placeholder = 'Ví dụ: Canh rau ngót nấu thịt băm';

    const [peopleWrap, people] = field('Khẩu phần', 'input', 'soNguoiCongThuc', 'number', true);
    people.min = '1';
    people.step = '1';
    people.value = '1';
    people.placeholder = 'Số người ăn (ví dụ: 2)';

    const [dietWrap, diet] = field('Chế độ ăn', 'select', 'loaiChayMan', 'text', true);
    for (const [value, text] of [['MAN', 'Mặn'], ['CHAY', 'Chay']]) {
      const o = node('option', text);
      o.value = value;
      diet.append(o);
    }

    const [typeWrap, type] = field('Loại món', 'select', 'loaiMon', 'text', true);
    for (const [value, label] of [['', 'Chọn loại món'], ['CANH', 'Canh'], ['KHO', 'Kho'], ['XAO', 'Xào'], ['CHIEN_RAN', 'Chiên/rán'], ['LUOC_HAP', 'Luộc/hấp'], ['MON_NUOC', 'Món nước'], ['MON_TINH_BOT', 'Cơm/bún/mì'], ['KHAC', 'Khác']]) {
      const option = node('option', label);
      option.value = value;
      type.append(option);
    }

    // Modern Photo Uploader Component
    const photoSection = node('div', undefined, 'proposal-photo-section');
    const photoLabel = node('label', undefined, 'proposal-photo-label');
    photoLabel.append(
      node('span', 'Ảnh món ăn', 'field-label-text')
    );

    const dropzone = node('div', undefined, 'proposal-dropzone');
    dropzone.id = 'proposal-photo-dropzone';

    const fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = 'image/*';
    fileInput.className = 'proposal-photo-file-input';
    fileInput.hidden = true;

    // 1. Empty State
    const emptyState = node('div', undefined, 'dropzone-empty-state');
    const iconCircle = node('div', undefined, 'dropzone-icon-circle');
    iconCircle.innerHTML = `
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
        <circle cx="12" cy="13" r="4"/>
      </svg>
    `;
    const textGroup = node('div', undefined, 'dropzone-text-group');
    textGroup.innerHTML = `
      <span class="dropzone-primary-text">Bấm để tải ảnh lên <span class="dropzone-muted-text desktop-only">hoặc kéo thả vào đây</span></span>
      <span class="dropzone-sub-text">Hỗ trợ JPG, PNG, WebP (tối đa 5MB)</span>
    `;
    emptyState.append(iconCircle, textGroup);

    // 2. Preview State
    const previewState = node('div', undefined, 'dropzone-preview-state');
    previewState.hidden = true;
    const previewImg = document.createElement('img');
    previewImg.className = 'dropzone-preview-img';
    previewImg.alt = 'Ảnh món ăn';
    previewImg.loading = 'lazy';

    const previewActions = node('div', undefined, 'dropzone-preview-actions');
    const changeBtn = node('button', undefined, 'dropzone-action-btn change-btn');
    changeBtn.type = 'button';
    changeBtn.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        <path d="M3 3v5h5"/>
        <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>
        <path d="M16 21v-5h5"/>
      </svg>
      <span>Đổi ảnh</span>
    `;

    const removeBtn = node('button', undefined, 'dropzone-action-btn remove-btn');
    removeBtn.type = 'button';
    removeBtn.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 6h18m-2 0v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6m3 0V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>
      </svg>
      <span>Bỏ ảnh</span>
    `;
    previewActions.append(changeBtn, removeBtn);
    previewState.append(previewImg, previewActions);

    dropzone.append(fileInput, emptyState, previewState);
    photoSection.append(photoLabel, dropzone);

    let customImageDataUrl = null;

    const setPhoto = (dataUrl) => {
      customImageDataUrl = dataUrl;
      if (dataUrl) {
        previewImg.src = dataUrl;
        emptyState.hidden = true;
        previewState.hidden = false;
        dropzone.classList.add('has-preview');
      } else {
        fileInput.value = '';
        emptyState.hidden = false;
        previewState.hidden = true;
        dropzone.classList.remove('has-preview');
      }
    };

    dropzone.onclick = (e) => {
      if (isViewMode) return;
      if (e.target.closest('.remove-btn')) {
        e.stopPropagation();
        setPhoto(null);
        return;
      }
      fileInput.click();
    };

    fileInput.onchange = () => {
      const file = fileInput.files?.[0];
      if (!file) return;
      if (!file.type.startsWith('image/')) {
        alert('Vui lòng chọn tệp hình ảnh (JPG, PNG, WebP).');
        return;
      }
      const reader = new FileReader();
      reader.onload = (e) => {
        setPhoto(e.target?.result);
      };
      reader.readAsDataURL(file);
    };

    dropzone.ondragover = (e) => {
      if (isViewMode) return;
      e.preventDefault();
      dropzone.classList.add('is-dragover');
    };
    dropzone.ondragleave = () => {
      dropzone.classList.remove('is-dragover');
    };
    dropzone.ondrop = (e) => {
      if (isViewMode) return;
      e.preventDefault();
      dropzone.classList.remove('is-dragover');
      const file = e.dataTransfer?.files?.[0];
      if (!file) return;
      if (!file.type.startsWith('image/')) {
        alert('Vui lòng chọn tệp hình ảnh (JPG, PNG, WebP).');
        return;
      }
      const reader = new FileReader();
      reader.onload = (event) => {
        setPhoto(event.target?.result);
      };
      reader.readAsDataURL(file);
    };

    if (proposalData) {
      const defaultUrl = proposalData.duongDanAnh || getDishPhoto(proposalData.tenMon || '', proposalData.loaiChayMan || 'MAN', proposalData.loaiMon || '');
      setPhoto(defaultUrl);
    }

    const [descWrap, shortDesc] = field('Giới thiệu món', 'textarea', 'moTaNgan', 'text', false);
    shortDesc.rows = 2;
    shortDesc.placeholder = 'Ví dụ: Món canh thanh mát giải nhiệt, đậm đà bắt cơm, nguyên liệu dễ tìm cho sinh viên…';

    const meals = node('fieldset', undefined, 'proposal-fieldset');
    const mealLegend = node('legend', undefined, 'proposal-legend');
    const mealLegendText = node('span', 'Bữa ăn phù hợp', 'field-label-text');
    const mealStar = node('span', ' *', 'required-mark');
    mealStar.setAttribute('aria-hidden', 'true');
    mealLegendText.append(mealStar);
    mealLegend.append(mealLegendText);
    meals.append(mealLegend);

    const mealChips = node('div', undefined, 'proposal-chips-group');
    for (const [value, text] of Object.entries(mealLabels)) {
      const label = node('label', undefined, 'proposal-chip');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.name = 'buaAn';
      box.value = value;
      const textSpan = node('span', text, 'chip-text');
      label.append(box, textSpan);
      mealChips.append(label);
    }
    meals.append(mealChips);

    // --- Section 2: Dụng cụ & Cách nấu ---
    const tools = node('fieldset', undefined, 'proposal-fieldset');
    const toolLegend = node('legend', undefined, 'proposal-legend');
    const toolLegendText = node('span', 'Dụng cụ cần có', 'field-label-text');
    const toolStar = node('span', ' *', 'required-mark');
    toolStar.setAttribute('aria-hidden', 'true');
    toolLegendText.append(toolStar);
    toolLegend.append(toolLegendText);
    tools.append(toolLegend);

    const toolOptions = node('div', undefined, 'proposal-chips-group proposal-tool-chips');
    for (const tool of catalog.tools) {
      const label = node('label', undefined, 'proposal-chip');
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.name = 'dungCu';
      box.value = tool.maDungCu;
      const textSpan = node('span', tool.tenDungCu, 'chip-text');
      label.append(box, textSpan);
      toolOptions.append(label);
    }

    const toolDraft = pending?.extra?.newTools || [];
    const newTools = node('div', undefined, 'proposal-new-tools');
    function addTool(value = '') {
      const [label, input] = field('Tên dụng cụ mới', 'input', 'dungCuMoi');
      input.maxLength = 200;
      input.value = value;
      const row = node('div', undefined, 'proposal-new-tool');
      input.placeholder = 'Ví dụ: Nồi áp suất';
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'proposal-tool-remove';
      remove.setAttribute('aria-label', 'Bỏ dụng cụ mới');
      remove.innerHTML = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
      remove.onclick = () => {
        row.remove();
        savedDraft?.save();
        addNewTool.focus();
      };
      row.append(label, remove);
      newTools.append(row);
      return input;
    }
    toolDraft.forEach(addTool);
    const addNewTool = button('+ Đề xuất dụng cụ khác', () => addTool().focus());
    addNewTool.id = 'proposal-new-tool-btn';
    addNewTool.type = 'button';
    addNewTool.className = 'proposal-chip proposal-chip-add';
    toolOptions.append(addNewTool);
    tools.append(toolOptions, newTools);

    // --- Section 3: Nguyên liệu & Định lượng ---
    const servingNote = node('p', '', 'workflow-note proposal-serving-note');
    servingNote.hidden = true;
    servingNote.style.display = 'none';
    const ingredients = node('div');
    ingredients.id = 'proposal-ingredients';
    const mealError = node('p'), toolError = node('p'), ingredientError = node('p');
    for (const [error, id] of [[mealError, 'proposal-meals-error'], [toolError, 'proposal-tools-error'], [ingredientError, 'proposal-ingredients-error']]) {
      error.id = id;
      error.setAttribute('role', 'alert');
    }
    meals.append(mealError);
    meals.setAttribute('aria-describedby', mealError.id);
    tools.append(toolError);
    tools.setAttribute('aria-describedby', toolError.id);
    ingredients.setAttribute('aria-describedby', ingredientError.id);
    meals.addEventListener('change', () => { mealError.textContent = ''; });
    tools.addEventListener('change', () => { toolError.textContent = ''; });

    const quote = node('p', 'Thêm nguyên liệu và định lượng để xem dự toán.');
    quote.id = 'proposal-quote';
    quote.setAttribute('role', 'status');
    const feedback = node('p');
    feedback.id = 'proposal-error';
    feedback.setAttribute('role', 'alert');

    function openUncertainNotice() {
      const dialog = node('dialog', undefined, 'profile-dialog');
      const box = node('div');
      box.append(
        node('h2', 'Chưa xác định được kết quả gửi'),
        node('p', 'Nội dung đề xuất của bạn vẫn được giữ trong bản nháp. Nếu thấy món trong danh sách đã gửi, hãy hủy bản nháp; nếu chưa thấy, đợi một lúc rồi gửi lại để tránh trùng đề xuất.')
      );
      const retrySend = button('Cho phép gửi lại', () => {
        uncertain = false;
        submit.disabled = false;
        dialog.close();
        submit.focus();
      });
      retrySend.hidden = true;
      const checkHistory = button('Kiểm tra đề xuất đã gửi', () => {
        openProposalHistory(root, () => { retrySend.hidden = false; });
      });
      const closeBtn = button('Đóng', () => dialog.close());
      const actRow = node('div', undefined, 'editor-actions');
      actRow.append(checkHistory, retrySend, closeBtn);
      box.append(actRow);
      dialog.append(box);
      root.append(dialog);
      arrangeDialog(dialog, { size: 'compact' });
      dialog.addEventListener('close', () => dialog.remove(), { once: true });
      dialog.showModal();
    }

    // --- Cooking Metadata (Prep time, Cook time, Difficulty) ---
    const cookingMeta = node('div', undefined, 'proposal-cooking-meta proposal-grid-3');
    const [prepWrap, prepTime] = field('Chuẩn bị (phút)', 'input', 'thoiGianChuanBi', 'number', false);
    prepTime.min = '1';
    prepTime.placeholder = 'Ví dụ: 10';

    const [cookWrap, cookingTime] = field('Nấu (phút)', 'input', 'thoiGianNau', 'number', false);
    cookingTime.min = '1';
    cookingTime.placeholder = 'Ví dụ: 15';

    const [diffWrap, difficulty] = field('Độ khó', 'select', 'doKho', 'text', false);
    for (const [val, label] of [['', 'Chưa chọn độ khó'], ['Dễ', 'Dễ'], ['Trung bình', 'Trung bình'], ['Cần khéo tay', 'Cần khéo tay']]) {
      const opt = node('option', label);
      opt.value = val;
      difficulty.append(opt);
    }
    cookingMeta.append(prepWrap, cookWrap, diffWrap);

    const [instructionsWrap, instructions] = field('Các bước nấu', 'textarea', 'huongDanCheBien', 'text', true);
    instructions.rows = 5;
    instructions.placeholder = 'Ví dụ:\n1. Sơ chế nguyên liệu: Rửa sạch rau, thái nhỏ thịt...\n2. Bắt chảo xào chín, nêm nếm vừa ăn...\n3. Trình bày ra đĩa thưởng thức.';

    const [tipsWrap, cookingTips] = field('Mẹo nấu ngon', 'textarea', 'meoNau', 'text', false);
    cookingTips.rows = 2;
    cookingTips.placeholder = 'Ví dụ: Phi thơm tỏi trước khi cho rau vào, xào lửa lớn để giữ màu xanh và độ giòn ngọt…';

    const actions = node('div', undefined, 'editor-actions');
    const submit = node('button', isEditMode ? 'Gửi lại đề xuất' : 'Gửi đề xuất', 'auth-primary');
    submit.type = 'submit';

    const closeEditor = () => {
      if (!isCustomMode) {
        savedDraft?.clear();
        draft('proposal-new-ingredient').clear();
      }
      clearTimeout(timer);
      ++sequence;
      editor.replaceChildren();
      rows = [];
      open.disabled = false;
      if (isCustomMode) {
        openProposalHistory(root);
      } else {
        root.querySelector('.catalog-heading')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    };

    const cancel = button(isViewMode ? '← Quay lại Đề xuất của tôi' : (isEditMode ? 'Hủy sửa' : 'Hủy'), closeEditor);
    actions.append(cancel);

    if (isViewMode) {
      const newFromHere = node('button', 'Tạo đề xuất mới', 'auth-primary');
      newFromHere.type = 'button';
      newFromHere.onclick = () => start(null, 'create');
      actions.append(newFromHere);
    } else {
      actions.append(submit);
    }

    const ingredientActions = node('div', undefined, 'proposal-ingredient-actions');
    const addIngBtn = button('+ Thêm nguyên liệu', () => addRow());
    ingredientActions.append(addIngBtn);

    // Section 1: Thông tin cơ bản
    const s1 = node('section', undefined, 'proposal-section proposal-card');
    const h1 = node('div', undefined, 'proposal-card-header');
    h1.append(node('h3', '1. Thông tin cơ bản'));
    const facts = node('div', undefined, 'proposal-facts');
    facts.append(nameWrap, peopleWrap, dietWrap, typeWrap);
    s1.append(h1, facts, meals);

    // Section 2: Dụng cụ & Nguyên liệu
    const s2 = node('section', undefined, 'proposal-section proposal-card');
    const h2 = node('div', undefined, 'proposal-card-header');
    h2.append(node('h3', '2. Dụng cụ & Nguyên liệu *'));
    quote.classList.add('proposal-estimate');
    s2.append(h2, tools, servingNote, ingredients, ingredientError, ingredientActions, quote);

    // Section 3: Cách nấu món ăn
    const s3 = node('section', undefined, 'proposal-section proposal-card');
    const h3 = node('div', undefined, 'proposal-card-header');
    h3.append(node('h3', '3. Cách nấu món ăn *'));
    s3.append(h3, instructionsWrap);

    // Section 4: Thêm chi tiết
    const s4 = node('section', undefined, 'proposal-section proposal-card');
    const h4 = node('div', undefined, 'proposal-card-header');
    h4.append(node('h3', '4. Thêm chi tiết'));
    s4.append(h4, photoSection, cookingMeta, descWrap, tipsWrap);

    form.append(s1, s2, s3, s4, feedback, actions);

    function showUncertain() {
      submit.disabled = uncertain;
      if (uncertain) {
        feedback.textContent = 'Chưa xác định được kết quả gửi. Nội dung của bạn vẫn được giữ trong bản nháp.';
        openUncertainNotice();
      } else {
        feedback.textContent = '';
      }
    }

    function peopleCount() {
      const v = people.value.trim();
      if (!/^[1-9][0-9]*$/.test(v) || BigInt(v) > 9223372036854775807n) {
        throw new Error('Số người của công thức phải là số nguyên từ 1 trở lên.');
      }
      if (BigInt(v) > BigInt(Number.MAX_SAFE_INTEGER)) {
        throw new Error('Số người quá lớn để nhập chính xác trên trình duyệt.');
      }
      return Number(v);
    }
    function syncServingNote() {
      const v = people.value.trim();
      const valid = /^[1-9][0-9]*$/.test(v) && BigInt(v) >= 2n;
      servingNote.hidden = !valid;
      servingNote.style.display = valid ? '' : 'none';
      if (valid) {
        servingNote.textContent = `Bạn đang nhập cho ${v} người ăn — hãy điền tổng lượng nguyên liệu cho cả ${v} người, Comi sẽ tự chia cho 1 người khi lưu.`;
      }
    }
    syncServingNote();
    people.oninput = schedule;

    function lines() { return rows.map(row => row.value()); }
    function schedule() {
      syncServingNote();
      rows.forEach(row => row.refreshLabel());
      ingredientError.textContent = '';
      clearTimeout(timer);
      ++sequence;
      quote.textContent = 'Đang cập nhật dự toán…';
      timer = setTimeout(calculate, 300);
    }

    async function calculate() {
      const request = ++sequence;
      if (!rows.length) {
        quote.textContent = 'Vui lòng thêm ít nhất một nguyên liệu.';
        return;
      }
      try {
        const ingredientsData = lines();
        const value = await profileRequest('/proposals/quote', {
          method: 'POST',
          csrf: session.csrfToken,
          body: { ingredients: ingredientsData, soNguoiCongThuc: peopleCount() }
        });
        if (!form.isConnected || request !== sequence) return;
        quote.textContent = value.complete
          ? `Chi phí dự kiến cho cả công thức (${value.soNguoiCongThuc} người): ${money(value.tongCaCongThuc)}`
          : value.message;
      } catch (error) {
        if (form.isConnected && request === sequence) {
          quote.textContent = `Chưa tính được dự toán: ${error.message}`;
        }
      }
    }

    function addRow(newSource = null, prefill = null) {
      const card = node('section', undefined, 'proposal-row');
      let selected, unit;
      if (newSource) {
        card.classList.add('proposal-new-source');
        const photoUrl = newSource.anhNguyenLieu || getIngredientPhoto(newSource.tenNguyenLieuMoi);
        const thumb = document.createElement('img');
        thumb.className = 'proposal-ingredient-thumb';
        thumb.src = photoUrl;
        thumb.alt = newSource.tenNguyenLieuMoi;
        const details = node('div', undefined, 'proposal-new-source-details');
        details.append(
          node('strong', `Nguyên liệu đề xuất mới: ${newSource.tenNguyenLieuMoi}`),
          node('p', `${newSource.giaUocTinh} VNĐ / ${newSource.tenDonViDeXuat}`)
        );
        card.append(thumb, details);
      } else {
        const [selectWrap, input] = field('Tên nguyên liệu', 'input', 'nguyenLieu');
        selectWrap.className = 'proposal-ingredient-select';
        input.placeholder = 'Nhập tên và chọn nguyên liệu';
        input.autocomplete = 'off';

        const thumb = document.createElement('img');
        thumb.className = 'row-ingredient-thumb';
        thumb.src = '/assets/ingredients/default-ingredient.jpg';
        thumb.alt = 'Ảnh nguyên liệu';
        thumb.loading = 'lazy';

        const thumbBox = node('div', undefined, 'ingredient-input-thumb-box');
        input.remove();
        thumbBox.append(thumb, input);
        selectWrap.append(thumbBox);

        const options = node('datalist');
        options.id = `ingredient-options-${crypto.randomUUID()}`;
        input.setAttribute('list', options.id);
        for (const ingredient of catalog.ingredients) {
          const option = node('option');
          option.value = ingredient.tenNguyenLieu;
          options.append(option);
        }
        selected = document.createElement('input');
        selected.type = 'hidden';
        selected.name = 'maNguyenLieu';
        const [unitWrap, unitInput] = field('Đơn vị', 'select', 'maDonVi');
        unit = unitInput;
        unitWrap.className = 'proposal-unit';

        const notFoundBox = node('div', undefined, 'proposal-not-found-prompt');
        notFoundBox.hidden = true;
        const suggestionsBox = node('div', undefined, 'proposal-suggestions');
        const notFoundMsg = node('span', 'Chưa có trong kho? ', 'not-found-msg');
        const notFoundBtn = node('button', 'Đề xuất nguyên liệu mới', 'not-found-btn');
        notFoundBtn.type = 'button';
        notFoundBtn.onclick = () => {
          newIngredient(input.value.trim(), card);
        };
        notFoundBox.append(suggestionsBox, notFoundMsg, notFoundBtn);

        const key = value => (value || '').normalize('NFC').trim().replace(/\s+/gu, ' ').toLocaleLowerCase('vi-VN');
        const fold = value => (value || '').normalize('NFD').replace(/[\u0300-\u036f]/gu, '').replace(/đ/gu, 'd').replace(/Đ/gu, 'D').trim().replace(/\s+/gu, ' ').toLowerCase();
        const updateIngredientSelection = () => {
          const val = input.value.trim();
          const queryKey = key(val);
          const queryFold = fold(val);
          let ingredient = catalog.ingredients.find(item => key(item.tenNguyenLieu) === queryKey);
          if (!ingredient && queryFold) {
            ingredient = catalog.ingredients.find(item => fold(item.tenNguyenLieu) === queryFold);
          }
          selected.value = ingredient ? String(ingredient.maNguyenLieu) : '';
          thumb.src = ingredient
            ? (ingredient.duongDanAnh || getIngredientPhoto(ingredient.tenNguyenLieu))
            : (val ? getIngredientPhoto(val) : '/assets/ingredients/default-ingredient.jpg');
          unit.replaceChildren();
          for (const one of ingredient?.units || []) {
            const option = node('option', one.kyHieu);
            option.value = one.maDonVi;
            unit.append(option);
          }
          if (ingredient) {
            notFoundBox.hidden = true;
            suggestionsBox.replaceChildren();
            input.setCustomValidity('');
          } else if (val) {
            notFoundBox.hidden = false;
            const partials = catalog.ingredients.filter(item => {
              const itemFold = fold(item.tenNguyenLieu);
              return itemFold.includes(queryFold) || (queryFold.length >= 2 && queryFold.includes(itemFold));
            }).slice(0, 4);

            suggestionsBox.replaceChildren();
            if (partials.length > 0) {
              const suggTitle = node('span', 'Gợi ý từ kho: ', 'suggestions-title');
              suggestionsBox.append(suggTitle);
              for (const p of partials) {
                const chip = node('button', p.tenNguyenLieu, 'proposal-suggestion-chip');
                chip.type = 'button';
                chip.onclick = () => {
                  input.value = p.tenNguyenLieu;
                  updateIngredientSelection();
                  schedule();
                };
                suggestionsBox.append(chip);
              }
              suggestionsBox.hidden = false;
            } else {
              suggestionsBox.hidden = true;
            }
            notFoundMsg.textContent = `Chưa có "${val}" trong danh mục? `;
            notFoundBtn.textContent = `+ Đề xuất "${val}" là nguyên liệu mới`;
            input.setCustomValidity('Vui lòng chọn nguyên liệu trong danh sách hoặc bấm "Đề xuất nguyên liệu mới".');
          } else {
            notFoundBox.hidden = true;
            suggestionsBox.replaceChildren();
            input.setCustomValidity('');
          }
        };
        input.addEventListener('input', () => {
          updateIngredientSelection();
          schedule();
        });
        card.append(selectWrap, options, selected, unitWrap, notFoundBox);

        if (prefill) {
          input.value = prefill.tenNguyenLieu || '';
          updateIngredientSelection();
          if (prefill.donVi && unit) {
            const matchingOpt = [...unit.options].find(opt => opt.textContent.trim() === prefill.donVi.trim() || String(opt.value) === String(prefill.maDonVi));
            if (matchingOpt) unit.value = matchingOpt.value;
          }
        }
      }

      const [quantityWrap, quantity] = field('Định lượng', 'input', 'soLuong', 'number', true);
      quantityWrap.className = 'proposal-quantity';
      quantity.placeholder = newSource ? `Số ${newSource.tenDonViDeXuat}, ví dụ: 0.5` : 'Ví dụ: 100';
      quantity.min = '.001';
      quantity.step = '.001';
      if (prefill?.soLuong) {
        quantity.value = prefill.soLuong;
      }
      card.append(quantityWrap);

      const refreshLabel = () => {
        const textSpan = quantityWrap.querySelector('.field-label-text');
        if (textSpan) {
          textSpan.textContent = 'Định lượng';
          const star = node('span', ' *', 'required-mark');
          star.setAttribute('aria-hidden', 'true');
          textSpan.append(star);
        }
      };

      const row = {
        card,
        refreshLabel,
        source: newSource || null,
        value: () => {
          if (!quantity.value || Number(quantity.value) <= 0) throw new Error('Vui lòng nhập định lượng lớn hơn 0.');
          if (newSource) {
            const { anhNguyenLieu: _ignored, ...cleanSource } = newSource;
            return { ...cleanSource, soLuong: quantity.value };
          }
          if (!selected.value || !unit.value) throw new Error('Vui lòng chọn nguyên liệu và đơn vị tương ứng.');
          return { maNguyenLieu: selected.value, maDonVi: Number(unit.value), soLuong: quantity.value };
        }
      };

      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'proposal-remove';
      remove.setAttribute('aria-label', 'Bỏ dòng nguyên liệu');
      remove.title = 'Bỏ dòng nguyên liệu';
      remove.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18m-2 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>';
      remove.onclick = () => {
        rows = rows.filter(r => r !== row);
        card.remove();
        schedule();
      };
      card.append(remove);
      rows.push(row);
      ingredients.append(card);
      quantity.oninput = schedule;
      if (unit) unit.onchange = schedule;

      if (isViewMode) {
        remove.hidden = true;
        quantity.disabled = true;
        if (unit) unit.disabled = true;
        const ingInput = card.querySelector('[name=nguyenLieu]');
        if (ingInput) ingInput.disabled = true;
      }

      schedule();
    }

    function newIngredient(defaultName = '', originCard = null) {
      const dialog = node('dialog', undefined, 'profile-dialog');
      const child = document.createElement('form');
      child.append(node('h2', 'Đề xuất nguyên liệu mới'));

      const photoUploader = createIngredientPhotoUploader({
        labelText: 'Ảnh nguyên liệu mới',
        subText: 'Tải ảnh chụp thực tế lên hoặc xem trước theo kho ảnh Comi',
        initialUrl: defaultName ? getIngredientPhoto(defaultName) : null,
        getName: () => n.value.trim(),
        getGroup: () => '',
        compact: true
      });

      const [nWrap, n] = field('Tên nguyên liệu mới', 'input', 'tenNguyenLieuMoi', 'text', true);
      n.maxLength = 200;
      if (defaultName) n.value = defaultName;

      const dupWarning = node('div', undefined, 'proposal-dup-warning');
      dupWarning.hidden = true;

      const key = value => (value || '').normalize('NFC').trim().replace(/\s+/gu, ' ').toLocaleLowerCase('vi-VN');
      const fold = value => (value || '').normalize('NFD').replace(/[\u0300-\u036f]/gu, '').replace(/đ/gu, 'd').replace(/Đ/gu, 'D').trim().replace(/\s+/gu, ' ').toLowerCase();
      function checkDuplicateName() {
        const val = n.value.trim();
        const queryKey = key(val);
        const queryFold = fold(val);
        let existing = catalog.ingredients.find(item => key(item.tenNguyenLieu) === queryKey);
        if (!existing && queryFold) {
          existing = catalog.ingredients.find(item => fold(item.tenNguyenLieu) === queryFold);
        }
        if (existing) {
          dupWarning.hidden = false;
          dupWarning.replaceChildren();
          dupWarning.append(
            node('p', `💡 Nguyên liệu "${existing.tenNguyenLieu}" đã có sẵn trong kho! Bạn có thể chọn dùng ngay:`),
            button(`Dùng "${existing.tenNguyenLieu}" từ kho`, () => {
              if (originCard && originCard.isConnected) {
                const ingInput = originCard.querySelector('[name=nguyenLieu]');
                if (ingInput) {
                  ingInput.value = existing.tenNguyenLieu;
                  ingInput.dispatchEvent(new Event('input'));
                }
              }
              childDraft.clear();
              dialog.close();
            })
          );
        } else {
          dupWarning.hidden = true;
        }
      }
      n.addEventListener('input', () => {
        n.setCustomValidity('');
        checkDuplicateName();
        photoUploader.syncFromCatalog();
      });

      const [uWrap, u] = field('Đơn vị tính', 'input', 'tenDonViDeXuat', 'text', true);
      u.maxLength = 200;
      const [pWrap, p] = field('Giá ước tính theo đơn vị (VNĐ)', 'input', 'giaUocTinh', 'number', true);
      p.min = '.01';
      p.step = '.01';
      const add = node('button', 'Thêm vào đề xuất', 'auth-primary');
      add.type = 'submit';
      child.append(photoUploader.element, nWrap, dupWarning, uWrap, pWrap, button('Hủy', () => dialog.close()), add);
      dialog.append(child);
      root.append(dialog);
      const childDraft = bindDraft(child, 'proposal-new-ingredient');
      checkDuplicateName();
      dialog.onclose = () => {
        childDraft.clear();
        dialog.remove();
      };
      child.onsubmit = e => {
        e.preventDefault();
        if (!n.value.trim() || !u.value.trim()) {
          n.setCustomValidity('Vui lòng nhập tên và đơn vị.');
          n.reportValidity();
          return;
        }
        if (originCard && originCard.isConnected && !originCard.querySelector('[name=maNguyenLieu]')?.value) {
          const cardIdx = rows.findIndex(r => r.card === originCard);
          if (cardIdx !== -1) rows.splice(cardIdx, 1);
          originCard.remove();
        }
        const photoData = photoUploader.getDataUrl();
        addRow({
          tenNguyenLieuMoi: n.value.trim(),
          tenDonViDeXuat: u.value.trim(),
          giaUocTinh: p.value,
          anhNguyenLieu: photoData || photoUploader.getCurrentUrl()
        });
        savedDraft?.save();
        childDraft.clear();
        dialog.close();
      };
      u.oninput = () => u.setCustomValidity('');
      arrangeDialog(dialog, { size: 'compact' });
      dialog.showModal();
    }

    // Prefill data if editing or viewing an existing proposal
    if (proposalData) {
      name.value = proposalData.tenMon || '';
      people.value = String(proposalData.soNguoiCongThuc || 1);
      diet.value = proposalData.loaiChayMan || 'MAN';
      if (proposalData.loaiMon) type.value = proposalData.loaiMon;

      const parsed = parseRecipeInstructions(proposalData);
      shortDesc.value = parsed.description || '';
      prepTime.value = parsed.prepTime || '';
      cookingTime.value = parsed.cookTime || '';
      if (parsed.difficulty) difficulty.value = parsed.difficulty;
      instructions.value = parsed.instructions || '';
      cookingTips.value = parsed.tip || '';

      for (const box of meals.querySelectorAll('input[type="checkbox"]')) {
        box.checked = (proposalData.meals || []).includes(box.value);
      }

      for (const box of toolOptions.querySelectorAll('input[type="checkbox"]')) {
        const toolObj = catalog.tools.find(t => String(t.maDungCu) === box.value);
        box.checked = toolObj && (proposalData.tools || []).includes(toolObj.tenDungCu);
      }

      if (proposalData.ingredients?.length) {
        for (const ing of proposalData.ingredients) {
          const isCatalog = catalog.ingredients.some(ci => ci.tenNguyenLieu.toLowerCase() === (ing.tenNguyenLieu || '').toLowerCase());
          if (isCatalog) {
            addRow(null, ing);
          } else {
            addRow({ tenNguyenLieuMoi: ing.tenNguyenLieu, tenDonViDeXuat: ing.donVi, giaUocTinh: ing.giaUocTinh || '10000', anhNguyenLieu: ing.duongDanAnh }, ing);
          }
        }
      } else {
        addRow();
      }

      if (isViewMode) {
        form.classList.add('is-view-mode');
        for (const input of form.querySelectorAll('input, select, textarea')) {
          input.disabled = true;
        }
        ingredientActions.hidden = true;
        addNewTool.hidden = true;
        previewActions.hidden = true;
      }
    } else {
      if (pending?.extra?.sources) pending.extra.sources.forEach(addRow);
      else addRow();
    }

    form.onsubmit = async event => {
      event.preventDefault();
      if (uncertain || submit.disabled) return;
      feedback.textContent = '';
      clearTimeout(timer);
      ++sequence;

      const buaAn = [...meals.querySelectorAll('input:checked')].map(x => x.value);
      const dungCu = [...tools.querySelectorAll('input:checked')].map(x => Number(x.value));
      mealError.textContent = buaAn.length ? '' : 'Vui lòng bổ sung phân loại bữa ăn.';
      const dungCuMoi = [...newTools.querySelectorAll('input')].map(input => input.value.trim());
      toolError.textContent = dungCu.length || dungCuMoi.length ? '' : 'Vui lòng bổ sung dụng cụ.';
      ingredientError.textContent = rows.length ? '' : 'Vui lòng bổ sung nguyên liệu.';

      for (const [input, label] of [[name, 'Tên món ăn'], [instructions, 'Các bước nấu']]) {
        if (!input.value.trim()) {
          input.setCustomValidity(`Vui lòng bổ sung ${label}.`);
          input.reportValidity();
          return;
        }
      }
      if (!buaAn.length || (!dungCu.length && !dungCuMoi.length) || !rows.length) return;


      const rawImage = customImageDataUrl;
      let body;
      try {
        body = {
          tenMon: name.value,
          soNguoiCongThuc: peopleCount(),
          loaiMon: type.value,
          loaiChayMan: diet.value,
          duongDanAnh: null,
          buaAn,
          dungCu,
          dungCuMoi,
          ingredients: lines(),
          huongDanCheBien: instructions.value.trim(),
          moTaNgan: shortDesc.value.trim(),
          thoiGianChuanBi: prepTime.value.trim() === '' ? null : Number(prepTime.value),
          thoiGianNau: cookingTime.value.trim() === '' ? null : Number(cookingTime.value),
          doKho: difficulty.value,
          meoNau: cookingTips.value.trim(),
        };
      } catch (error) {
        feedback.textContent = error.message;
        return;
      }

      const controls = [...form.querySelectorAll('input,select,textarea,button')];
      controls.forEach(x => { x.disabled = true; });
      submit.textContent = 'Đang gửi…';
      uncertain = true;
      if (!isCustomMode) savedDraft?.save();

      try {
        body.duongDanAnh = await persistImage(rawImage, session.csrfToken);
        for (let index = 0; index < body.ingredients.length; index++) {
          const image = rows[index]?.source?.anhNguyenLieu;
          if (image) body.ingredients[index].duongDanAnh = await persistImage(image, session.csrfToken);
        }
        const result = await profileRequest('/proposals', { method: 'POST', csrf: session.csrfToken, body });
        if (!root.isConnected) return;
        if (!isCustomMode) {
          savedDraft?.clear();
          draft('proposal-new-ingredient').clear();
        }
        editor.replaceChildren();
        rows = [];
        open.disabled = false;
        success.replaceChildren();
        if (result.privateReady) {
          success.append(
            document.createTextNode('Bạn đã có thể dùng riêng món này. Comi vẫn đang chờ duyệt để chia sẻ món với mọi người. '),
            (() => {
              const a = node('a', 'Xem trong Kho món ăn', 'soft-link');
              a.href = '#/dishes';
              return a;
            })(),
            document.createTextNode(' · '),
            (() => {
              const a = node('a', 'Lập thực đơn ngay', 'soft-link');
              a.href = '#/menu';
              return a;
            })()
          );
        } else {
          success.textContent = result.message;
        }
      } catch (error) {
        uncertain = !error.status || error.status >= 500;
        if (form.isConnected && !uncertain) feedback.textContent = error.message;
      } finally {
        controls.forEach(x => { x.disabled = false; });
        submit.textContent = isEditMode ? 'Gửi lại đề xuất' : 'Gửi đề xuất';
        if (form.isConnected) {
          showUncertain();
          if (!isCustomMode) savedDraft?.save();
        }
      }
    };

    let savedDraft = null;
    if (!isCustomMode) {
      savedDraft = bindDraft(form, 'proposal-editor', {
        extra: () => ({
          sources: rows.map(r => r.source),
          uncertain,
          newTools: [...newTools.querySelectorAll('input')].map(input => input.value)
        })
      });
    }

    if (!isCustomMode && draft('proposal-new-ingredient').read()) newIngredient();
    name.focus();
  }

  if (pendingOpenProposal) {
    const { proposalData, mode } = pendingOpenProposal;
    pendingOpenProposal = null;
    activeEditorLoader(proposalData, mode);
  } else if (draft('proposal-editor').read()) {
    start();
  }
}

