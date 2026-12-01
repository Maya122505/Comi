import { fitPickerPopup } from "./picker-position.js?v=20261128-picker-fit";

// Comi Custom Datepicker Component
// Replaces ugly native browser datepicker popup with a warm, elegant Comi calendar dropdown.
// Keeps 100% synchronization with the underlying native <input type="date">.

const MONTH_NAMES = [
  'Tháng 1', 'Tháng 2', 'Tháng 3', 'Tháng 4',
  'Tháng 5', 'Tháng 6', 'Tháng 7', 'Tháng 8',
  'Tháng 9', 'Tháng 10', 'Tháng 11', 'Tháng 12'
];

const WEEKDAY_NAMES = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];

function formatDateDisplay(isoStr) {
  if (!isoStr || !/^\d{4}-\d{2}-\d{2}$/.test(isoStr)) return 'Chọn ngày';
  const [y, m, d] = isoStr.split('-');
  return `${d}/${m}/${y}`;
}

function getTodayISO() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export function enhanceDatePicker(input) {
  if (!input || input.dataset.customDatepicker === 'true') {
    if (input && input._customDateSync) input._customDateSync();
    return;
  }
  if (!input.parentNode) {
    queueMicrotask(() => {
      if (input.parentNode && input.dataset.customDatepicker !== 'true') {
        enhanceDatePicker(input);
      }
    });
    return;
  }
  input.dataset.customDatepicker = 'true';

  const wrapper = document.createElement('div');
  wrapper.className = 'custom-datepicker-wrapper';
  if (input.id) wrapper.dataset.for = input.id;
  if (input.className) {
    input.className.split(' ').filter(Boolean).forEach(c => wrapper.classList.add(`${c}-wrapper`));
  }

  input.parentNode.insertBefore(wrapper, input);
  wrapper.appendChild(input);
  input.classList.add('custom-datepicker-native');

  // Trigger button
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-datepicker-trigger';
  trigger.setAttribute('aria-haspopup', 'dialog');
  trigger.setAttribute('aria-expanded', 'false');

  const label = document.createElement('span');
  label.className = 'custom-datepicker-label';
  label.textContent = formatDateDisplay(input.value);

  const icon = document.createElement('span');
  icon.className = 'custom-datepicker-icon';
  icon.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`;

  trigger.append(label, icon);

  // Popup Calendar
  const popup = document.createElement('div');
  popup.className = 'custom-datepicker-popup';
  popup.setAttribute('role', 'dialog');
  popup.setAttribute('aria-label', 'Lịch chọn ngày');
  popup.hidden = true;

  wrapper.append(trigger, popup);

  // Internal calendar view state
  let viewYear = 2026;
  let viewMonth = 10; // 0-indexed (10 = November)

  function initViewState() {
    if (input.value && /^\d{4}-\d{2}-\d{2}$/.test(input.value)) {
      const [y, m] = input.value.split('-').map(Number);
      viewYear = y;
      viewMonth = m - 1;
    } else {
      const now = new Date();
      viewYear = now.getFullYear();
      viewMonth = now.getMonth();
    }
  }

  function renderCalendar() {
    popup.replaceChildren();

    // 1. Header (Prev, Title, Next)
    const header = document.createElement('div');
    header.className = 'datepicker-header';

    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'datepicker-nav-btn';
    prevBtn.setAttribute('aria-label', 'Tháng trước');
    prevBtn.innerHTML = `‹`;
    prevBtn.onclick = (e) => {
      e.stopPropagation();
      viewMonth--;
      if (viewMonth < 0) {
        viewMonth = 11;
        viewYear--;
      }
      renderCalendar();
    };

    const title = document.createElement('div');
    title.className = 'datepicker-month-title';
    title.textContent = `${MONTH_NAMES[viewMonth]}, ${viewYear}`;

    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'datepicker-nav-btn';
    nextBtn.setAttribute('aria-label', 'Tháng sau');
    nextBtn.innerHTML = `›`;
    nextBtn.onclick = (e) => {
      e.stopPropagation();
      viewMonth++;
      if (viewMonth > 11) {
        viewMonth = 0;
        viewYear++;
      }
      renderCalendar();
    };

    header.append(prevBtn, title, nextBtn);
    popup.append(header);

    // 2. Weekday header
    const weekdaysRow = document.createElement('div');
    weekdaysRow.className = 'datepicker-weekdays';
    for (const name of WEEKDAY_NAMES) {
      const dayName = document.createElement('span');
      dayName.textContent = name;
      weekdaysRow.append(dayName);
    }
    popup.append(weekdaysRow);

    // 3. Days Grid
    const daysGrid = document.createElement('div');
    daysGrid.className = 'datepicker-days-grid';

    // Monday = 1, Sunday = 7
    // First day of current month
    const firstDay = new Date(Date.UTC(viewYear, viewMonth, 1));
    let dayOfWeek = firstDay.getUTCDay(); // 0 is Sunday
    if (dayOfWeek === 0) dayOfWeek = 7;
    const startOffset = dayOfWeek - 1; // 0 for Monday, 6 for Sunday

    // Days in current month
    const daysInMonth = new Date(Date.UTC(viewYear, viewMonth + 1, 0)).getUTCDate();
    // Days in previous month
    const daysInPrevMonth = new Date(Date.UTC(viewYear, viewMonth, 0)).getUTCDate();

    const todayISO = getTodayISO();
    const selectedISO = input.value;

    // Previous month overflow days
    for (let i = startOffset - 1; i >= 0; i--) {
      const d = daysInPrevMonth - i;
      const prevM = viewMonth === 0 ? 12 : viewMonth;
      const prevY = viewMonth === 0 ? viewYear - 1 : viewYear;
      const iso = `${prevY}-${String(prevM).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const dayBtn = createDayButton(d, iso, true);
      daysGrid.append(dayBtn);
    }

    // Current month days
    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${viewYear}-${String(viewMonth + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const dayBtn = createDayButton(d, iso, false);
      daysGrid.append(dayBtn);
    }

    // Next month overflow days (fill up to multiple of 7, up to 42 cells)
    const totalRendered = startOffset + daysInMonth;
    const remaining = totalRendered % 7 === 0 ? 0 : 7 - (totalRendered % 7);
    for (let d = 1; d <= remaining; d++) {
      const nextM = viewMonth === 11 ? 1 : viewMonth + 2;
      const nextY = viewMonth === 11 ? viewYear + 1 : viewYear;
      const iso = `${nextY}-${String(nextM).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
      const dayBtn = createDayButton(d, iso, true);
      daysGrid.append(dayBtn);
    }

    popup.append(daysGrid);

    // 4. Footer actions (Hôm nay, Đóng)
    const footer = document.createElement('div');
    footer.className = 'datepicker-footer';

    const todayBtn = document.createElement('button');
    todayBtn.type = 'button';
    todayBtn.className = 'datepicker-action-btn datepicker-today-btn';
    todayBtn.textContent = 'Hôm nay';
    todayBtn.onclick = (e) => {
      e.stopPropagation();
      selectDate(todayISO);
    };

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'datepicker-action-btn datepicker-close-btn';
    closeBtn.textContent = 'Đóng';
    closeBtn.onclick = (e) => {
      e.stopPropagation();
      closePopup();
    };

    footer.append(todayBtn, closeBtn);
    popup.append(footer);
    if (!popup.hidden) fitPickerPopup(trigger, popup);
  }

  function createDayButton(dayNum, iso, isOtherMonth) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'datepicker-day-cell';
    btn.textContent = dayNum;
    btn.dataset.date = iso;

    if (isOtherMonth) btn.classList.add('other-month');
    if (iso === input.value) btn.classList.add('selected');
    if (iso === getTodayISO()) btn.classList.add('today');

    btn.onclick = (e) => {
      e.stopPropagation();
      selectDate(iso);
    };
    return btn;
  }

  function selectDate(iso) {
    input.value = iso;
    syncFromInput();
    closePopup();

    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function openPopup() {
    initViewState();
    renderCalendar();
    popup.hidden = false;
    wrapper.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');

    fitPickerPopup(trigger, popup);
  }

  function closePopup() {
    popup.hidden = true;
    wrapper.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  }

  trigger.onclick = (e) => {
    e.stopPropagation();
    if (popup.hidden) openPopup();
    else closePopup();
  };

  // Close when clicking outside
  document.addEventListener('click', (e) => {
    if (!wrapper.contains(e.target)) {
      closePopup();
    }
  });

  // Close on Escape key
  wrapper.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !popup.hidden) {
      e.stopPropagation();
      closePopup();
      trigger.focus();
    }
  });

  function syncFromInput() {
    label.textContent = formatDateDisplay(input.value);
    const selectedBtn = popup.querySelector('.datepicker-day-cell.selected');
    if (selectedBtn) selectedBtn.classList.remove('selected');
    const newBtn = popup.querySelector(`.datepicker-day-cell[data-date="${input.value}"]`);
    if (newBtn) newBtn.classList.add('selected');
  }

  input._customDateSync = syncFromInput;
  input.addEventListener('change', syncFromInput);
  input.addEventListener('input', syncFromInput);

  // Intercept input.value setter to stay synced
  const descriptor = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  if (descriptor && descriptor.set) {
    const originalSet = descriptor.set;
    Object.defineProperty(input, 'value', {
      set(val) {
        originalSet.call(this, val);
        syncFromInput();
      },
      get() {
        return descriptor.get.call(this);
      },
      configurable: true
    });
  }

  syncFromInput();
}

export function enhanceMonthPicker(input) {
  if (!input || input.dataset.customMonthpicker === 'true') {
    if (input && input._customMonthSync) input._customMonthSync();
    return;
  }
  if (!input.parentNode) {
    queueMicrotask(() => {
      if (input.parentNode && input.dataset.customMonthpicker !== 'true') {
        enhanceMonthPicker(input);
      }
    });
    return;
  }
  input.dataset.customMonthpicker = 'true';

  const wrapper = document.createElement('div');
  wrapper.className = 'custom-datepicker-wrapper custom-monthpicker-wrapper';
  if (input.id) wrapper.dataset.for = input.id;
  if (input.className) {
    input.className.split(' ').filter(Boolean).forEach(c => wrapper.classList.add(`${c}-wrapper`));
  }

  input.parentNode.insertBefore(wrapper, input);
  wrapper.appendChild(input);
  input.classList.add('custom-datepicker-native');

  // Trigger button
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-datepicker-trigger';
  trigger.setAttribute('aria-haspopup', 'dialog');
  trigger.setAttribute('aria-expanded', 'false');

  function formatMonthDisplay(val) {
    if (!val || !/^\d{4}-\d{2}$/.test(val)) return 'Chọn tháng';
    const [y, m] = val.split('-');
    return `Tháng ${parseInt(m, 10)}/${y}`;
  }

  const label = document.createElement('span');
  label.className = 'custom-datepicker-label';
  label.textContent = formatMonthDisplay(input.value);

  const icon = document.createElement('span');
  icon.className = 'custom-datepicker-icon';
  icon.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>`;

  trigger.append(label, icon);

  // Popup Dialog
  const popup = document.createElement('div');
  popup.className = 'custom-datepicker-popup custom-monthpicker-popup';
  popup.setAttribute('role', 'dialog');
  popup.setAttribute('aria-label', 'Lịch chọn tháng');
  popup.hidden = true;

  wrapper.append(trigger, popup);

  let viewYear = 2026;

  function initViewState() {
    if (input.value && /^\d{4}-\d{2}$/.test(input.value)) {
      const [y] = input.value.split('-').map(Number);
      viewYear = y;
    } else {
      viewYear = new Date().getFullYear();
    }
  }

  function renderMonthGrid() {
    popup.replaceChildren();

    // 1. Header with Year Navigator
    const header = document.createElement('div');
    header.className = 'datepicker-header';

    const prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'datepicker-nav-btn';
    prevBtn.setAttribute('aria-label', 'Năm trước');
    prevBtn.innerHTML = `‹`;
    prevBtn.onclick = (e) => {
      e.stopPropagation();
      viewYear--;
      renderMonthGrid();
    };

    const title = document.createElement('div');
    title.className = 'datepicker-month-title';
    title.textContent = `Năm ${viewYear}`;

    const nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'datepicker-nav-btn';
    nextBtn.setAttribute('aria-label', 'Năm sau');
    nextBtn.innerHTML = `›`;
    nextBtn.onclick = (e) => {
      e.stopPropagation();
      viewYear++;
      renderMonthGrid();
    };

    header.append(prevBtn, title, nextBtn);
    popup.append(header);

    // 2. 12 Months Grid
    const grid = document.createElement('div');
    grid.className = 'monthpicker-grid';

    const now = new Date();
    const currentYear = now.getFullYear();
    const currentMonth = now.getMonth() + 1;

    for (let m = 1; m <= 12; m++) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'monthpicker-cell';
      btn.textContent = `Tháng ${m}`;
      
      const mStr = String(m).padStart(2, '0');
      const val = `${viewYear}-${mStr}`;
      btn.dataset.month = val;

      if (input.value === val) {
        btn.classList.add('selected');
      }
      if (viewYear === currentYear && m === currentMonth) {
        btn.classList.add('current');
      }

      btn.onclick = (e) => {
        e.stopPropagation();
        input.value = val;
        syncFromInput();
        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.dispatchEvent(new Event('change', { bubbles: true }));
        closePopup();
      };

      grid.append(btn);
    }
    popup.append(grid);

    // 3. Footer with "Tháng này" shortcut
    const footer = document.createElement('div');
    footer.className = 'datepicker-footer';
    const thisMonthBtn = document.createElement('button');
    thisMonthBtn.type = 'button';
    thisMonthBtn.className = 'datepicker-today-btn';
    thisMonthBtn.textContent = 'Tháng hiện tại';
    thisMonthBtn.onclick = (e) => {
      e.stopPropagation();
      const thisMonthVal = `${currentYear}-${String(currentMonth).padStart(2, '0')}`;
      input.value = thisMonthVal;
      viewYear = currentYear;
      syncFromInput();
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      closePopup();
    };
    footer.append(thisMonthBtn);
    popup.append(footer);
    if (!popup.hidden) fitPickerPopup(trigger, popup);
  }

  function openPopup() {
    initViewState();
    renderMonthGrid();
    popup.hidden = false;
    wrapper.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');
    fitPickerPopup(trigger, popup);
  }

  function closePopup() {
    popup.hidden = true;
    wrapper.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  }

  trigger.onclick = (e) => {
    e.stopPropagation();
    if (popup.hidden) openPopup();
    else closePopup();
  };

  document.addEventListener('click', (e) => {
    if (!wrapper.contains(e.target)) closePopup();
  });

  wrapper.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !popup.hidden) {
      e.stopPropagation();
      closePopup();
      trigger.focus();
    }
  });

  function syncFromInput() {
    label.textContent = formatMonthDisplay(input.value);
    const selectedBtn = popup.querySelector('.monthpicker-cell.selected');
    if (selectedBtn) selectedBtn.classList.remove('selected');
    const newBtn = popup.querySelector(`.monthpicker-cell[data-month="${input.value}"]`);
    if (newBtn) newBtn.classList.add('selected');
  }

  input._customMonthSync = syncFromInput;
  input.addEventListener('change', syncFromInput);
  input.addEventListener('input', syncFromInput);

  const descriptor = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  if (descriptor && descriptor.set) {
    const originalSet = descriptor.set;
    Object.defineProperty(input, 'value', {
      set(val) {
        originalSet.call(this, val);
        syncFromInput();
      },
      get() {
        return descriptor.get.call(this);
      },
      configurable: true
    });
  }

  syncFromInput();
}
