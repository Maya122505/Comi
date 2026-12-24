import { dat_vi_tri_hop_chon } from './vi_tri_hop_chon.js?v=20261224-hero-contrast-fix';

const _activePickers = new Set();
let _pickerDocBound = false;
function _dang_ky_dong_ngoai(khung, dong_hop_noi) {
  _activePickers.add({ khung, dong_hop_noi });
  if (!_pickerDocBound && typeof document !== 'undefined') {
    _pickerDocBound = true;
    document.addEventListener('click', (e) => {
      for (const entry of _activePickers) {
        if (!entry.khung.isConnected) {
          _activePickers.delete(entry);
          continue;
        }
        if (!entry.khung.contains(e.target)) {
          entry.dong_hop_noi();
        }
      }
    });
  }
}

// Comi Custom Datepicker Component
// Replaces ugly native browser datepicker popup with a warm, elegant Comi calendar dropdown.
// Keeps 100% synchronization with the underlying native <input type="date">.

const thang_cac_ten = [
  'Tháng 1',
  'Tháng 2',
  'Tháng 3',
  'Tháng 4',
  'Tháng 5',
  'Tháng 6',
  'Tháng 7',
  'Tháng 8',
  'Tháng 9',
  'Tháng 10',
  'Tháng 11',
  'Tháng 12',
];
const thu_cac_ten = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
function dinh_dang_ngay(isoStr) {
  if (!isoStr || !/^\d{4}-\d{2}-\d{2}$/.test(isoStr)) return 'Chọn ngày';
  const [y, m, d] = isoStr.split('-');
  return `${d}/${m}/${y}`;
}
function ngay_hom_nay_iso() {
  const hien_tai = new Date();
  const y = hien_tai.getFullYear();
  const m = String(hien_tai.getMonth() + 1).padStart(2, '0');
  const d = String(hien_tai.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}
function cai_dat_chon_ngay(o_nhap) {
  if (!o_nhap || o_nhap.dataset.customDatepicker === 'true') {
    if (o_nhap && o_nhap._customDateSync) o_nhap._customDateSync();
    return;
  }
  if (!o_nhap.parentNode) {
    queueMicrotask(() => {
      if (o_nhap.parentNode && o_nhap.dataset.customDatepicker !== 'true') {
        cai_dat_chon_ngay(o_nhap);
      }
    });
    return;
  }
  o_nhap.dataset.customDatepicker = 'true';
  const khung = document.createElement('div');
  khung.className = 'custom-datepicker-wrapper';
  if (o_nhap.id) khung.dataset.for = o_nhap.id;
  if (o_nhap.className) {
    o_nhap.className
      .split(' ')
      .filter(Boolean)
      .forEach((c) => khung.classList.add(`${c}-wrapper`));
  }
  o_nhap.parentNode.insertBefore(khung, o_nhap);
  khung.appendChild(o_nhap);
  o_nhap.classList.add('custom-datepicker-native');

  // Trigger button
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-datepicker-trigger';
  trigger.setAttribute('aria-haspopup', 'dialog');
  trigger.setAttribute('aria-expanded', 'false');
  const nhan = document.createElement('span');
  nhan.className = 'custom-datepicker-label';
  nhan.textContent = dinh_dang_ngay(o_nhap.value);
  const bieu_tuong = document.createElement('span');
  bieu_tuong.className = 'custom-datepicker-icon';
  bieu_tuong.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`;
  trigger.append(nhan, bieu_tuong);

  // Popup Calendar
  const hop_noi = document.createElement('div');
  hop_noi.className = 'custom-datepicker-popup';
  hop_noi.setAttribute('role', 'dialog');
  hop_noi.setAttribute('aria-label', 'Lịch chọn ngày');
  hop_noi.hidden = true;
  khung.append(trigger, hop_noi);

  // Internal calendar view state
  let giao_dien_nam = 2026;
  let giao_dien_thang = 10; // 0-indexed (10 = November)

  function khoi_tao_giao_dien_trang_thai() {
    if (o_nhap.value && /^\d{4}-\d{2}-\d{2}$/.test(o_nhap.value)) {
      const [y, m] = o_nhap.value.split('-').map(Number);
      giao_dien_nam = y;
      giao_dien_thang = m - 1;
    } else {
      const hien_tai = new Date();
      giao_dien_nam = hien_tai.getFullYear();
      giao_dien_thang = hien_tai.getMonth();
    }
  }
  function hien_thi_lich() {
    hop_noi.replaceChildren();

    // 1. Header (Prev, Title, Next)
    const dau = document.createElement('div');
    dau.className = 'datepicker-header';
    const truoc_nut = document.createElement('button');
    truoc_nut.type = 'button';
    truoc_nut.className = 'datepicker-nav-btn';
    truoc_nut.setAttribute('aria-label', 'Tháng trước');
    truoc_nut.innerHTML = `‹`;
    truoc_nut.onclick = (e) => {
      e.stopPropagation();
      giao_dien_thang--;
      if (giao_dien_thang < 0) {
        giao_dien_thang = 11;
        giao_dien_nam--;
      }
      hien_thi_lich();
    };
    const tieu_de = document.createElement('div');
    tieu_de.className = 'datepicker-month-title';
    tieu_de.textContent = `${thang_cac_ten[giao_dien_thang]}, ${giao_dien_nam}`;
    const tiep_theo_nut = document.createElement('button');
    tiep_theo_nut.type = 'button';
    tiep_theo_nut.className = 'datepicker-nav-btn';
    tiep_theo_nut.setAttribute('aria-label', 'Tháng sau');
    tiep_theo_nut.innerHTML = `›`;
    tiep_theo_nut.onclick = (e) => {
      e.stopPropagation();
      giao_dien_thang++;
      if (giao_dien_thang > 11) {
        giao_dien_thang = 0;
        giao_dien_nam++;
      }
      hien_thi_lich();
    };
    dau.append(truoc_nut, tieu_de, tiep_theo_nut);
    hop_noi.append(dau);

    // 2. Weekday header
    const cac_thu_dong = document.createElement('div');
    cac_thu_dong.className = 'datepicker-weekdays';
    for (const ten of thu_cac_ten) {
      const ngay_ten = document.createElement('span');
      ngay_ten.textContent = ten;
      cac_thu_dong.append(ngay_ten);
    }
    hop_noi.append(cac_thu_dong);

    // 3. Days Grid
    const daysGrid = document.createElement('div');
    daysGrid.className = 'datepicker-days-grid';

    // Monday = 1, Sunday = 7
    // First day of current month
    const dau_ngay = new Date(Date.UTC(giao_dien_nam, giao_dien_thang, 1));
    let ngay_cua_tuan = dau_ngay.getUTCDay(); // 0 is Sunday
    if (ngay_cua_tuan === 0) ngay_cua_tuan = 7;
    const startOffset = ngay_cua_tuan - 1; // 0 for Monday, 6 for Sunday

    // Days in current month
    const cac_ngay_trong_thang = new Date(
      Date.UTC(giao_dien_nam, giao_dien_thang + 1, 0),
    ).getUTCDate();
    // Days in previous month
    const cac_ngay_trong_truoc_thang = new Date(
      Date.UTC(giao_dien_nam, giao_dien_thang, 0),
    ).getUTCDate();
    const todayISO = ngay_hom_nay_iso();
    const selectedISO = o_nhap.value;

    // Previous month overflow days
    for (let i = startOffset - 1; i >= 0; i--) {
      const d = cac_ngay_trong_truoc_thang - i;
      const prevM = giao_dien_thang === 0 ? 12 : giao_dien_thang;
      const prevY = giao_dien_thang === 0 ? giao_dien_nam - 1 : giao_dien_nam;
      const iso = `${prevY}-${String(prevM).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const ngay_nut = tao_ngay_nut(d, iso, true);
      daysGrid.append(ngay_nut);
    }

    // Current month days
    for (let d = 1; d <= cac_ngay_trong_thang; d++) {
      const iso = `${giao_dien_nam}-${String(giao_dien_thang + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const ngay_nut = tao_ngay_nut(d, iso, false);
      daysGrid.append(ngay_nut);
    }

    // Next month overflow days (fill up to multiple of 7, up to 42 cells)
    const totalRendered = startOffset + cac_ngay_trong_thang;
    const con_lai = totalRendered % 7 === 0 ? 0 : 7 - (totalRendered % 7);
    for (let d = 1; d <= con_lai; d++) {
      const nextM = giao_dien_thang === 11 ? 1 : giao_dien_thang + 2;
      const nextY = giao_dien_thang === 11 ? giao_dien_nam + 1 : giao_dien_nam;
      const iso = `${nextY}-${String(nextM).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const ngay_nut = tao_ngay_nut(d, iso, true);
      daysGrid.append(ngay_nut);
    }
    hop_noi.append(daysGrid);

    // 4. Footer actions (Hôm nay, Đóng)
    const chan = document.createElement('div');
    chan.className = 'datepicker-footer';
    const hom_nay_nut = document.createElement('button');
    hom_nay_nut.type = 'button';
    hom_nay_nut.className = 'datepicker-action-btn datepicker-today-btn';
    hom_nay_nut.textContent = 'Hôm nay';
    hom_nay_nut.onclick = (e) => {
      e.stopPropagation();
      o_chon_ngay(todayISO);
    };
    const dong_nut = document.createElement('button');
    dong_nut.type = 'button';
    dong_nut.className = 'datepicker-action-btn datepicker-close-btn';
    dong_nut.textContent = 'Đóng';
    dong_nut.onclick = (e) => {
      e.stopPropagation();
      dong_hop_noi();
    };
    chan.append(hom_nay_nut, dong_nut);
    hop_noi.append(chan);
    if (!hop_noi.hidden) dat_vi_tri_hop_chon(trigger, hop_noi);
  }
  function tao_ngay_nut(ngay_so, iso, la_khac_thang) {
    const nut = document.createElement('button');
    nut.type = 'button';
    nut.className = 'datepicker-day-cell';
    nut.textContent = ngay_so;
    nut.dataset.date = iso;
    if (la_khac_thang) nut.classList.add('other-month');
    if (iso === o_nhap.value) nut.classList.add('selected');
    if (iso === ngay_hom_nay_iso()) nut.classList.add('today');
    nut.onclick = (e) => {
      e.stopPropagation();
      o_chon_ngay(iso);
    };
    return nut;
  }
  function o_chon_ngay(iso) {
    o_nhap.value = iso;
    dong_bo_tu_o_nhap();
    dong_hop_noi();
    o_nhap.dispatchEvent(
      new Event('input', {
        bubbles: true,
      }),
    );
    o_nhap.dispatchEvent(
      new Event('change', {
        bubbles: true,
      }),
    );
  }
  function mo_hop_noi() {
    khoi_tao_giao_dien_trang_thai();
    hien_thi_lich();
    hop_noi.hidden = false;
    khung.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');
    dat_vi_tri_hop_chon(trigger, hop_noi);
  }
  function dong_hop_noi() {
    hop_noi.hidden = true;
    khung.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  }
  trigger.onclick = (e) => {
    e.stopPropagation();
    if (hop_noi.hidden) mo_hop_noi();
    else dong_hop_noi();
  };

  // Close when clicking outside
  _dang_ky_dong_ngoai(khung, dong_hop_noi);

  // Close on Escape key
  khung.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !hop_noi.hidden) {
      e.stopPropagation();
      dong_hop_noi();
      trigger.focus();
    }
  });
  function dong_bo_tu_o_nhap() {
    nhan.textContent = dinh_dang_ngay(o_nhap.value);
    const da_chon_nut = hop_noi.querySelector('.datepicker-day-cell.selected');
    if (da_chon_nut) da_chon_nut.classList.remove('selected');
    const moi_nut = hop_noi.querySelector(`.datepicker-day-cell[data-date="${o_nhap.value}"]`);
    if (moi_nut) moi_nut.classList.add('selected');
  }
  o_nhap._customDateSync = dong_bo_tu_o_nhap;
  o_nhap.addEventListener('change', dong_bo_tu_o_nhap);
  o_nhap.addEventListener('input', dong_bo_tu_o_nhap);

  // Intercept input.value setter to stay synced
  const descriptor = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  if (descriptor && descriptor.set) {
    const originalSet = descriptor.set;
    Object.defineProperty(o_nhap, 'value', {
      set(gia_tri) {
        originalSet.call(this, gia_tri);
        dong_bo_tu_o_nhap();
      },
      get() {
        return descriptor.get.call(this);
      },
      configurable: true,
    });
  }
  dong_bo_tu_o_nhap();
}
export { cai_dat_chon_ngay };
function cai_dat_chon_thang(o_nhap) {
  if (!o_nhap || o_nhap.dataset.customMonthpicker === 'true') {
    if (o_nhap && o_nhap._customMonthSync) o_nhap._customMonthSync();
    return;
  }
  if (!o_nhap.parentNode) {
    queueMicrotask(() => {
      if (o_nhap.parentNode && o_nhap.dataset.customMonthpicker !== 'true') {
        cai_dat_chon_thang(o_nhap);
      }
    });
    return;
  }
  o_nhap.dataset.customMonthpicker = 'true';
  const khung = document.createElement('div');
  khung.className = 'custom-datepicker-wrapper custom-monthpicker-wrapper';
  if (o_nhap.id) khung.dataset.for = o_nhap.id;
  if (o_nhap.className) {
    o_nhap.className
      .split(' ')
      .filter(Boolean)
      .forEach((c) => khung.classList.add(`${c}-wrapper`));
  }
  o_nhap.parentNode.insertBefore(khung, o_nhap);
  khung.appendChild(o_nhap);
  o_nhap.classList.add('custom-datepicker-native');

  // Trigger button
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-datepicker-trigger';
  trigger.setAttribute('aria-haspopup', 'dialog');
  trigger.setAttribute('aria-expanded', 'false');
  function dinh_dang_thang(gia_tri) {
    if (!gia_tri || !/^\d{4}-\d{2}$/.test(gia_tri)) return 'Chọn tháng';
    const [y, m] = gia_tri.split('-');
    return `Tháng ${parseInt(m, 10)}/${y}`;
  }
  const nhan = document.createElement('span');
  nhan.className = 'custom-datepicker-label';
  nhan.textContent = dinh_dang_thang(o_nhap.value);
  const bieu_tuong = document.createElement('span');
  bieu_tuong.className = 'custom-datepicker-icon';
  bieu_tuong.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`;
  trigger.append(nhan, bieu_tuong);

  // Popup Dialog
  const hop_noi = document.createElement('div');
  hop_noi.className = 'custom-datepicker-popup custom-monthpicker-popup';
  hop_noi.setAttribute('role', 'dialog');
  hop_noi.setAttribute('aria-label', 'Lịch chọn tháng');
  hop_noi.hidden = true;
  khung.append(trigger, hop_noi);
  let giao_dien_nam = 2026;
  function khoi_tao_giao_dien_trang_thai() {
    if (o_nhap.value && /^\d{4}-\d{2}$/.test(o_nhap.value)) {
      const [y] = o_nhap.value.split('-').map(Number);
      giao_dien_nam = y;
    } else {
      giao_dien_nam = new Date().getFullYear();
    }
  }
  function hien_thi_lich_thang() {
    hop_noi.replaceChildren();

    // 1. Header with Year Navigator
    const dau = document.createElement('div');
    dau.className = 'datepicker-header';
    const truoc_nut = document.createElement('button');
    truoc_nut.type = 'button';
    truoc_nut.className = 'datepicker-nav-btn';
    truoc_nut.setAttribute('aria-label', 'Năm trước');
    truoc_nut.innerHTML = `‹`;
    truoc_nut.onclick = (e) => {
      e.stopPropagation();
      giao_dien_nam--;
      hien_thi_lich_thang();
    };
    const tieu_de = document.createElement('div');
    tieu_de.className = 'datepicker-month-title';
    tieu_de.textContent = `Năm ${giao_dien_nam}`;
    const tiep_theo_nut = document.createElement('button');
    tiep_theo_nut.type = 'button';
    tiep_theo_nut.className = 'datepicker-nav-btn';
    tiep_theo_nut.setAttribute('aria-label', 'Năm sau');
    tiep_theo_nut.innerHTML = `›`;
    tiep_theo_nut.onclick = (e) => {
      e.stopPropagation();
      giao_dien_nam++;
      hien_thi_lich_thang();
    };
    dau.append(truoc_nut, tieu_de, tiep_theo_nut);
    hop_noi.append(dau);

    // 2. 12 Months Grid
    const grid = document.createElement('div');
    grid.className = 'monthpicker-grid';
    const hien_tai = new Date();
    const hien_tai_nam = hien_tai.getFullYear();
    const hien_tai_thang = hien_tai.getMonth() + 1;
    for (let m = 1; m <= 12; m++) {
      const nut = document.createElement('button');
      nut.type = 'button';
      nut.className = 'monthpicker-cell';
      nut.textContent = `Tháng ${m}`;
      const mStr = String(m).padStart(2, '0');
      const gia_tri = `${giao_dien_nam}-${mStr}`;
      nut.dataset.month = gia_tri;
      if (o_nhap.value === gia_tri) {
        nut.classList.add('selected');
      }
      if (giao_dien_nam === hien_tai_nam && m === hien_tai_thang) {
        nut.classList.add('current');
      }
      nut.onclick = (e) => {
        e.stopPropagation();
        o_nhap.value = gia_tri;
        dong_bo_tu_o_nhap();
        o_nhap.dispatchEvent(
          new Event('input', {
            bubbles: true,
          }),
        );
        o_nhap.dispatchEvent(
          new Event('change', {
            bubbles: true,
          }),
        );
        dong_hop_noi();
      };
      grid.append(nut);
    }
    hop_noi.append(grid);

    // 3. Footer with "Tháng này" shortcut
    const chan = document.createElement('div');
    chan.className = 'datepicker-footer';
    const thisMonthBtn = document.createElement('button');
    thisMonthBtn.type = 'button';
    thisMonthBtn.className = 'datepicker-today-btn';
    thisMonthBtn.textContent = 'Tháng hiện tại';
    thisMonthBtn.onclick = (e) => {
      e.stopPropagation();
      const thisMonthVal = `${hien_tai_nam}-${String(hien_tai_thang).padStart(2, '0')}`;
      o_nhap.value = thisMonthVal;
      giao_dien_nam = hien_tai_nam;
      dong_bo_tu_o_nhap();
      o_nhap.dispatchEvent(
        new Event('input', {
          bubbles: true,
        }),
      );
      o_nhap.dispatchEvent(
        new Event('change', {
          bubbles: true,
        }),
      );
      dong_hop_noi();
    };
    chan.append(thisMonthBtn);
    hop_noi.append(chan);
    if (!hop_noi.hidden) dat_vi_tri_hop_chon(trigger, hop_noi);
  }
  function mo_hop_noi() {
    khoi_tao_giao_dien_trang_thai();
    hien_thi_lich_thang();
    hop_noi.hidden = false;
    khung.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');
    dat_vi_tri_hop_chon(trigger, hop_noi);
  }
  function dong_hop_noi() {
    hop_noi.hidden = true;
    khung.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  }
  trigger.onclick = (e) => {
    e.stopPropagation();
    if (hop_noi.hidden) mo_hop_noi();
    else dong_hop_noi();
  };
  _dang_ky_dong_ngoai(khung, dong_hop_noi);
  khung.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !hop_noi.hidden) {
      e.stopPropagation();
      dong_hop_noi();
      trigger.focus();
    }
  });
  function dong_bo_tu_o_nhap() {
    nhan.textContent = dinh_dang_thang(o_nhap.value);
    const da_chon_nut = hop_noi.querySelector('.monthpicker-cell.selected');
    if (da_chon_nut) da_chon_nut.classList.remove('selected');
    const moi_nut = hop_noi.querySelector(`.monthpicker-cell[data-month="${o_nhap.value}"]`);
    if (moi_nut) moi_nut.classList.add('selected');
  }
  o_nhap._customMonthSync = dong_bo_tu_o_nhap;
  o_nhap.addEventListener('change', dong_bo_tu_o_nhap);
  o_nhap.addEventListener('input', dong_bo_tu_o_nhap);
  const descriptor = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  if (descriptor && descriptor.set) {
    const originalSet = descriptor.set;
    Object.defineProperty(o_nhap, 'value', {
      set(gia_tri) {
        originalSet.call(this, gia_tri);
        dong_bo_tu_o_nhap();
      },
      get() {
        return descriptor.get.call(this);
      },
      configurable: true,
    });
  }
  dong_bo_tu_o_nhap();
}
export { cai_dat_chon_thang };
