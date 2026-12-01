import { fitPickerPopup } from "./picker-position.js?v=20261128-picker-fit";

// Comi Custom Select / Dropdown Component
// Synchronizes 100% with native <select> while providing modern warm Comi dropdown UI.

export function enhanceSelect(select) {
  if (!select || select.dataset.customized === 'true') {
    if (select && select._customSync) select._customSync();
    return;
  }
  if (!select.parentNode) {
    queueMicrotask(() => {
      if (select.parentNode && select.dataset.customized !== 'true') {
        enhanceSelect(select);
      }
    });
    return;
  }
  select.dataset.customized = 'true';

  const wrapper = document.createElement('div');
  wrapper.className = 'custom-select-wrapper';
  if (select.id) wrapper.dataset.for = select.id;
  if (select.name) wrapper.classList.add(`${select.name}-wrapper`);
  if (select.className) {
    select.className.split(' ').filter(Boolean).forEach(c => wrapper.classList.add(`${c}-wrapper`));
  }

  select.parentNode.insertBefore(wrapper, select);
  wrapper.appendChild(select);
  select.classList.add('custom-select-native');

  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-select-trigger';
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');

  const label = document.createElement('span');
  label.className = 'custom-select-label';

  const arrow = document.createElement('span');
  arrow.className = 'custom-select-arrow';
  arrow.innerHTML = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 4.5L6 8L9.5 4.5"/></svg>';
  arrow.setAttribute('aria-hidden', 'true');

  trigger.append(label, arrow);

  const menu = document.createElement('div');
  menu.className = 'custom-select-menu';
  menu.setAttribute('role', 'listbox');

  wrapper.append(trigger, menu);

  function syncOptions() {
    menu.replaceChildren();
    const options = Array.from(select.options);
    const selectedIndex = select.selectedIndex >= 0 ? select.selectedIndex : 0;
    const currentOpt = options[selectedIndex];
    label.textContent = currentOpt ? currentOpt.textContent : '';

    options.forEach(opt => {
      const item = document.createElement('div');
      item.className = 'custom-select-item';
      item.dataset.value = opt.value;
      item.setAttribute('role', 'option');
      const isSelected = opt.selected || opt.value === select.value;
      if (isSelected) item.classList.add('selected');
      item.setAttribute('aria-selected', String(isSelected));

      const text = document.createElement('span');
      text.className = 'item-text';
      text.textContent = opt.textContent;
      item.appendChild(text);

      if (isSelected) {
        const check = document.createElement('span');
        check.className = 'item-check';
        check.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
        check.setAttribute('aria-hidden', 'true');
        item.appendChild(check);
      }

      item.onclick = e => {
        e.preventDefault();
        e.preventDefault();
        e.stopPropagation();
        if (select.value !== opt.value) {
          select.value = opt.value;
          select.dispatchEvent(new Event('change', { bubbles: true }));
        }
        closeMenu();
        trigger.focus();
      };

      menu.appendChild(item);
    });

    trigger.disabled = select.disabled;
    if (select.disabled) wrapper.classList.add('disabled');
    else wrapper.classList.remove('disabled');
  }

  function openMenu() {
    if (trigger.disabled || select.disabled) return;
    document.querySelectorAll('.custom-select-wrapper.open').forEach(w => {
      if (w !== wrapper) {
        w.classList.remove('open');
        w.querySelector('.custom-select-trigger')?.setAttribute('aria-expanded', 'false');
      }
    });
    wrapper.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');

    fitPickerPopup(trigger, menu);
  }

  function closeMenu() {
    wrapper.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  }

  trigger.onclick = e => {
    e.stopPropagation();
    if (wrapper.classList.contains('open')) closeMenu();
    else openMenu();
  };

  trigger.onkeydown = e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!wrapper.classList.contains('open')) {
        openMenu();
      } else {
        const items = Array.from(menu.querySelectorAll('.custom-select-item'));
        const curIdx = items.findIndex(i => i.classList.contains('selected'));
        let nextIdx = curIdx;
        if (e.key === 'ArrowDown') nextIdx = Math.min(items.length - 1, curIdx + 1);
        else if (e.key === 'ArrowUp') nextIdx = Math.max(0, curIdx - 1);
        if (nextIdx !== curIdx && items[nextIdx]) {
          const val = items[nextIdx].dataset.value;
          if (select.value !== val) {
            select.value = val;
            select.dispatchEvent(new Event('change', { bubbles: true }));
          }
        }
      }
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (wrapper.classList.contains('open')) closeMenu();
      else openMenu();
    } else if (e.key === 'Escape') {
      closeMenu();
    }
  };

  select.addEventListener('change', syncOptions);

  const observer = new MutationObserver(() => syncOptions());
  observer.observe(select, { childList: true, subtree: true, attributes: true });

  select._customSync = syncOptions;
  syncOptions();
}

if (typeof document !== 'undefined') {
  document.addEventListener('click', e => {
    if (!e.target.closest('.custom-select-wrapper')) {
      document.querySelectorAll('.custom-select-wrapper.open').forEach(w => {
        w.classList.remove('open');
        w.querySelector('.custom-select-trigger')?.setAttribute('aria-expanded', 'false');
      });
    }
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.custom-select-wrapper.open').forEach(w => {
        w.classList.remove('open');
        w.querySelector('.custom-select-trigger')?.setAttribute('aria-expanded', 'false');
      });
    }
  });
}
