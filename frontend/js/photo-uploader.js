import { getIngredientPhoto } from './dish-images.js?v=20261121-ingredient-photos-v162';

export function createIngredientPhotoUploader({
  labelText = 'Ảnh nguyên liệu',
  subText = 'Tải ảnh chụp thực tế hoặc hiển thị theo kho ảnh nguyên liệu',
  initialUrl = null,
  getName = () => '',
  getGroup = () => '',
  compact = false,
  onPhotoChange = () => {}
} = {}) {
  const section = document.createElement('div');
  section.className = `proposal-photo-section ingredient-photo-section${compact ? ' is-compact' : ''}`;

  const label = document.createElement('div');
  label.className = 'proposal-photo-label';
  const labelSpan = document.createElement('span');
  labelSpan.className = 'field-label-text';
  labelSpan.textContent = labelText;
  const subSpan = document.createElement('span');
  subSpan.className = 'proposal-photo-sub';
  subSpan.textContent = subText;
  label.append(labelSpan, subSpan);

  const dropzone = document.createElement('div');
  dropzone.className = 'proposal-dropzone';
  dropzone.id = 'ingredient-photo-dropzone-' + Math.random().toString(36).slice(2, 8);

  const fileInput = document.createElement('input');
  fileInput.type = 'file';
  fileInput.accept = 'image/jpeg,image/png,image/webp';
  fileInput.className = 'proposal-photo-file-input';
  fileInput.hidden = true;

  // Empty State
  const emptyState = document.createElement('div');
  emptyState.className = 'dropzone-empty-state';
  const iconCircle = document.createElement('div');
  iconCircle.className = 'dropzone-icon-circle';
  iconCircle.innerHTML = `
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
      <circle cx="12" cy="13" r="4"/>
    </svg>
  `;
  const textGroup = document.createElement('div');
  textGroup.className = 'dropzone-text-group';
  textGroup.innerHTML = `
    <span class="dropzone-primary-text">Bấm để tải ảnh lên <span class="dropzone-muted-text desktop-only">hoặc kéo thả vào đây</span></span>
    <span class="dropzone-sub-text">Hỗ trợ JPG, PNG, WebP (tối đa 5MB)</span>
  `;
  emptyState.append(iconCircle, textGroup);

  // Preview State
  const previewState = document.createElement('div');
  previewState.className = 'dropzone-preview-state';
  previewState.hidden = true;
  const previewImg = document.createElement('img');
  previewImg.className = 'dropzone-preview-img';
  previewImg.alt = labelText;
  previewImg.loading = 'lazy';

  const previewActions = document.createElement('div');
  previewActions.className = 'dropzone-preview-actions';
  const changeBtn = document.createElement('button');
  changeBtn.type = 'button';
  changeBtn.className = 'dropzone-action-btn change-btn';
  changeBtn.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
      <path d="M3 3v5h5"/>
      <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>
      <path d="M16 21v-5h5"/>
    </svg>
    <span>Đổi ảnh</span>
  `;

  const removeBtn = document.createElement('button');
  removeBtn.type = 'button';
  removeBtn.className = 'dropzone-action-btn remove-btn';
  removeBtn.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M3 6h18m-2 0v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6m3 0V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>
    </svg>
    <span>Bỏ ảnh</span>
  `;

  previewActions.append(changeBtn, removeBtn);
  previewState.append(previewImg, previewActions);

  dropzone.append(fileInput, emptyState, previewState);
  section.append(label, dropzone);

  let customImageDataUrl = null;
  let isCustom = false;
  let changed = false;
  let readSequence = 0;

  function setPreview(url, custom = false) {
    if (custom) {
      customImageDataUrl = url;
      isCustom = true;
    }
    if (url) {
      previewImg.src = url;
      emptyState.hidden = true;
      previewState.hidden = false;
      dropzone.classList.add('has-preview');
    } else {
      fileInput.value = '';
      previewImg.src = '';
      emptyState.hidden = false;
      previewState.hidden = true;
      dropzone.classList.remove('has-preview');
    }
  }

  // Initial preview
  if (initialUrl) {
    setPreview(initialUrl, false);
  } else {
    const curName = getName();
    if (curName) {
      setPreview(getIngredientPhoto(curName, getGroup()), false);
    }
  }

  function handleFile(file) {
    if (!file) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      alert('Vui lòng chọn tệp hình ảnh (JPG, PNG, WebP).');
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      alert('Kích thước ảnh tối đa là 5MB.');
      return;
    }
    const reader = new FileReader();
    const current = ++readSequence;
    reader.onload = (e) => {
      if (current !== readSequence || !section.isConnected) return;
      const dataUrl = e.target?.result;
      changed = true;
      setPreview(dataUrl, true);
      onPhotoChange(dataUrl);
    };
    reader.readAsDataURL(file);
  }

  dropzone.onclick = (e) => {
    if (e.target.closest('.remove-btn')) {
      e.stopPropagation();
      e.preventDefault();
      customImageDataUrl = null;
      changed = true;
      ++readSequence;
      isCustom = false;
      fileInput.value = '';
      const curName = getName();
      if (curName) {
        setPreview(getIngredientPhoto(curName, getGroup()), false);
      } else {
        setPreview(null, false);
      }
      onPhotoChange(null);
      return;
    }
    fileInput.click();
  };

  fileInput.onchange = () => {
    handleFile(fileInput.files?.[0]);
  };

  dropzone.ondragover = (e) => {
    e.preventDefault();
    dropzone.classList.add('is-dragover');
  };

  dropzone.ondragleave = (e) => {
    e.preventDefault();
    dropzone.classList.remove('is-dragover');
  };

  dropzone.ondrop = (e) => {
    e.preventDefault();
    dropzone.classList.remove('is-dragover');
    const file = e.dataTransfer?.files?.[0];
    handleFile(file);
  };

  return {
    element: section,
    getDataUrl: () => customImageDataUrl,
    getImageValue: () => changed ? customImageDataUrl : initialUrl,
    isCustom: () => isCustom,
    getCurrentUrl: () => previewImg.src || null,
    syncFromCatalog: () => {
      if (isCustom && customImageDataUrl) return; // Keep user's custom photo
      const curName = getName();
      if (curName) {
        setPreview(getIngredientPhoto(curName, getGroup()), false);
      } else if (!initialUrl) {
        setPreview(null, false);
      }
    },
    setPhoto: (dataUrl) => {
      changed = true;
      setPreview(dataUrl, Boolean(dataUrl));
    }
  };
}
