import { lay_anh_nguyen_lieu } from './anh_mon_an.js?v=20261204-oop-v1';
function tao_o_tai_anh_nguyen_lieu({
  labelText: nhan_van_ban = 'Ảnh nguyên liệu',
  subText = 'Tải ảnh chụp thực tế hoặc hiển thị theo kho ảnh nguyên liệu',
  initialUrl: ban_dau_dia_chi = null,
  getName: lay_ten = () => '',
  getGroup: lay_nhom = () => '',
  compact = false,
  onPhotoChange = () => {},
} = {}) {
  const phan = document.createElement('div');
  phan.className = `proposal-photo-section ingredient-photo-section${compact ? ' is-compact' : ''}`;
  const nhan = document.createElement('div');
  nhan.className = 'proposal-photo-label';
  const labelSpan = document.createElement('span');
  labelSpan.className = 'field-label-text';
  labelSpan.textContent = nhan_van_ban;
  const subSpan = document.createElement('span');
  subSpan.className = 'proposal-photo-sub';
  subSpan.textContent = subText;
  nhan.append(labelSpan, subSpan);
  const dropzone = document.createElement('div');
  dropzone.className = 'proposal-dropzone';
  dropzone.id = 'ingredient-photo-dropzone-' + Math.random().toString(36).slice(2, 8);
  const tep_o_nhap = document.createElement('input');
  tep_o_nhap.type = 'file';
  tep_o_nhap.accept = 'image/jpeg,image/png,image/webp';
  tep_o_nhap.className = 'proposal-photo-file-input';
  tep_o_nhap.hidden = true;

  // Empty State
  const rong_trang_thai = document.createElement('div');
  rong_trang_thai.className = 'dropzone-empty-state';
  const iconCircle = document.createElement('div');
  iconCircle.className = 'dropzone-icon-circle';
  iconCircle.innerHTML = `
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
      <circle cx="12" cy="13" r="4"/>
    </svg>
  `;
  const van_ban_nhom = document.createElement('div');
  van_ban_nhom.className = 'dropzone-text-group';
  van_ban_nhom.innerHTML = `
    <span class="dropzone-primary-text">Bấm để tải ảnh lên <span class="dropzone-muted-text desktop-only">hoặc kéo thả vào đây</span></span>
    <span class="dropzone-sub-text">Hỗ trợ JPG, PNG, WebP (tối đa 5MB)</span>
  `;
  rong_trang_thai.append(iconCircle, van_ban_nhom);

  // Preview State
  const xem_truoc_trang_thai = document.createElement('div');
  xem_truoc_trang_thai.className = 'dropzone-preview-state';
  xem_truoc_trang_thai.hidden = true;
  const xem_truoc_anh = document.createElement('img');
  xem_truoc_anh.className = 'dropzone-preview-img';
  xem_truoc_anh.alt = nhan_van_ban;
  xem_truoc_anh.loading = 'lazy';
  const xem_truoc_cac_thao_tac = document.createElement('div');
  xem_truoc_cac_thao_tac.className = 'dropzone-preview-actions';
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
  const xoa_nut = document.createElement('button');
  xoa_nut.type = 'button';
  xoa_nut.className = 'dropzone-action-btn remove-btn';
  xoa_nut.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M3 6h18m-2 0v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6m3 0V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>
    </svg>
    <span>Bỏ ảnh</span>
  `;
  xem_truoc_cac_thao_tac.append(changeBtn, xoa_nut);
  xem_truoc_trang_thai.append(xem_truoc_anh, xem_truoc_cac_thao_tac);
  dropzone.append(tep_o_nhap, rong_trang_thai, xem_truoc_trang_thai);
  phan.append(nhan, dropzone);
  let tuy_chon_anh_du_lieu_dia_chi = null;
  let la_tuy_chon = false;
  let changed = false;
  let doc_thu_tu = 0;
  function tap_xem_truoc(dia_chi, tuy_chon = false) {
    if (tuy_chon) {
      tuy_chon_anh_du_lieu_dia_chi = dia_chi;
      la_tuy_chon = true;
    }
    if (dia_chi) {
      xem_truoc_anh.src = dia_chi;
      rong_trang_thai.hidden = true;
      xem_truoc_trang_thai.hidden = false;
      dropzone.classList.add('has-preview');
    } else {
      tep_o_nhap.value = '';
      xem_truoc_anh.src = '';
      rong_trang_thai.hidden = false;
      xem_truoc_trang_thai.hidden = true;
      dropzone.classList.remove('has-preview');
    }
  }

  // Initial preview
  if (ban_dau_dia_chi) {
    tap_xem_truoc(ban_dau_dia_chi, false);
  } else {
    const hien_tai_ten = lay_ten();
    if (hien_tai_ten) {
      tap_xem_truoc(lay_anh_nguyen_lieu(hien_tai_ten, lay_nhom()), false);
    }
  }
  function xu_ly_tep(tep) {
    if (!tep) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(tep.type)) {
      alert('Vui lòng chọn tệp hình ảnh (JPG, PNG, WebP).');
      return;
    }
    if (tep.size > 5 * 1024 * 1024) {
      alert('Kích thước ảnh tối đa là 5MB.');
      return;
    }
    const reader = new FileReader();
    const hien_tai = ++doc_thu_tu;
    reader.onload = (e) => {
      if (hien_tai !== doc_thu_tu || !phan.isConnected) return;
      const du_lieu_dia_chi = e.target?.result;
      changed = true;
      tap_xem_truoc(du_lieu_dia_chi, true);
      onPhotoChange(du_lieu_dia_chi);
    };
    reader.readAsDataURL(tep);
  }
  dropzone.onclick = (e) => {
    if (e.target.closest('.remove-btn')) {
      e.stopPropagation();
      e.preventDefault();
      tuy_chon_anh_du_lieu_dia_chi = null;
      changed = true;
      ++doc_thu_tu;
      la_tuy_chon = false;
      tep_o_nhap.value = '';
      const hien_tai_ten = lay_ten();
      if (hien_tai_ten) {
        tap_xem_truoc(lay_anh_nguyen_lieu(hien_tai_ten, lay_nhom()), false);
      } else {
        tap_xem_truoc(null, false);
      }
      onPhotoChange(null);
      return;
    }
    tep_o_nhap.click();
  };
  tep_o_nhap.onchange = () => {
    xu_ly_tep(tep_o_nhap.files?.[0]);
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
    const tep = e.dataTransfer?.files?.[0];
    xu_ly_tep(tep);
  };
  return {
    element: phan,
    getDataUrl: () => tuy_chon_anh_du_lieu_dia_chi,
    getImageValue: () => (changed ? tuy_chon_anh_du_lieu_dia_chi : ban_dau_dia_chi),
    isCustom: () => la_tuy_chon,
    getCurrentUrl: () => xem_truoc_anh.src || null,
    syncFromCatalog: () => {
      if (la_tuy_chon && tuy_chon_anh_du_lieu_dia_chi) return; // Keep user's custom photo
      const hien_tai_ten = lay_ten();
      if (hien_tai_ten) {
        tap_xem_truoc(lay_anh_nguyen_lieu(hien_tai_ten, lay_nhom()), false);
      } else if (!ban_dau_dia_chi) {
        tap_xem_truoc(null, false);
      }
    },
    setPhoto: (du_lieu_dia_chi) => {
      changed = true;
      tap_xem_truoc(du_lieu_dia_chi, Boolean(du_lieu_dia_chi));
    },
  };
}
export { tao_o_tai_anh_nguyen_lieu };
