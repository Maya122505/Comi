import { dat_vi_tri_hop_chon } from './vi_tri_hop_chon.js?v=20261224-hero-contrast-fix';

// Comi Custom Select / Dropdown Component
// Synchronizes 100% with native <select> while providing modern warm Comi dropdown UI.

function cai_dat_lua_chon(o_chon) {
  if (!o_chon || o_chon.dataset.customized === 'true') {
    if (o_chon && o_chon._customSync) o_chon._customSync();
    return;
  }
  if (!o_chon.parentNode) {
    queueMicrotask(() => {
      if (o_chon.parentNode && o_chon.dataset.customized !== 'true') {
        cai_dat_lua_chon(o_chon);
      }
    });
    return;
  }
  o_chon.dataset.customized = 'true';
  const khung = document.createElement('div');
  khung.className = 'custom-select-wrapper';
  if (o_chon.id) khung.dataset.for = o_chon.id;
  if (o_chon.name) khung.classList.add(`${o_chon.name}-wrapper`);
  if (o_chon.className) {
    o_chon.className
      .split(' ')
      .filter(Boolean)
      .forEach((c) => khung.classList.add(`${c}-wrapper`));
  }
  o_chon.parentNode.insertBefore(khung, o_chon);
  khung.appendChild(o_chon);
  o_chon.classList.add('custom-select-native');
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'custom-select-trigger';
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  const nhan = document.createElement('span');
  nhan.className = 'custom-select-label';
  const arrow = document.createElement('span');
  arrow.className = 'custom-select-arrow';
  arrow.innerHTML =
    '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 4.5L6 8L9.5 4.5"/></svg>';
  arrow.setAttribute('aria-hidden', 'true');
  trigger.append(nhan, arrow);
  const thuc_don = document.createElement('div');
  thuc_don.className = 'custom-select-menu';
  thuc_don.setAttribute('role', 'listbox');
  khung.append(trigger, thuc_don);
  function dong_bo_cac_lua_chon() {
    thuc_don.replaceChildren();
    const tuy_chon = Array.from(o_chon.options);
    const da_chon_vi_tri = o_chon.selectedIndex >= 0 ? o_chon.selectedIndex : 0;
    const hien_tai_lua_chon = tuy_chon[da_chon_vi_tri];
    nhan.textContent = hien_tai_lua_chon ? hien_tai_lua_chon.textContent : '';
    tuy_chon.forEach((lua_chon) => {
      const muc = document.createElement('div');
      muc.className = 'custom-select-item';
      muc.dataset.value = lua_chon.value;
      muc.setAttribute('role', 'option');
      const la_da_chon = lua_chon.selected || lua_chon.value === o_chon.value;
      if (la_da_chon) muc.classList.add('selected');
      muc.setAttribute('aria-selected', String(la_da_chon));
      const van_ban = document.createElement('span');
      van_ban.className = 'item-text';
      van_ban.textContent = lua_chon.textContent;
      muc.appendChild(van_ban);
      if (la_da_chon) {
        const o_danh_dau = document.createElement('span');
        o_danh_dau.className = 'item-check';
        o_danh_dau.innerHTML =
          '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
        o_danh_dau.setAttribute('aria-hidden', 'true');
        muc.appendChild(o_danh_dau);
      }
      muc.onclick = (e) => {
        e.preventDefault();
        e.preventDefault();
        e.stopPropagation();
        if (o_chon.value !== lua_chon.value) {
          o_chon.value = lua_chon.value;
          o_chon.dispatchEvent(
            new Event('change', {
              bubbles: true,
            }),
          );
        }
        dong_thuc_don();
        trigger.focus();
      };
      thuc_don.appendChild(muc);
    });
    trigger.disabled = o_chon.disabled;
    if (o_chon.disabled) khung.classList.add('disabled');
    else khung.classList.remove('disabled');
  }
  function mo_thuc_don() {
    if (trigger.disabled || o_chon.disabled) return;
    document.querySelectorAll('.custom-select-wrapper.open').forEach((w) => {
      if (w !== khung) {
        w.classList.remove('open');
        w.querySelector('.custom-select-trigger')?.setAttribute('aria-expanded', 'false');
      }
    });
    khung.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');
    dat_vi_tri_hop_chon(trigger, thuc_don);
  }
  function dong_thuc_don() {
    khung.classList.remove('open');
    trigger.setAttribute('aria-expanded', 'false');
  }
  trigger.onclick = (e) => {
    e.stopPropagation();
    if (khung.classList.contains('open')) dong_thuc_don();
    else mo_thuc_don();
  };
  trigger.onkeydown = (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!khung.classList.contains('open')) {
        mo_thuc_don();
      } else {
        const cac_muc = Array.from(thuc_don.querySelectorAll('.custom-select-item'));
        const hien_tai_vi_tri = cac_muc.findIndex((i) => i.classList.contains('selected'));
        let tiep_theo_vi_tri = hien_tai_vi_tri;
        if (e.key === 'ArrowDown')
          tiep_theo_vi_tri = Math.min(cac_muc.length - 1, hien_tai_vi_tri + 1);
        else if (e.key === 'ArrowUp') tiep_theo_vi_tri = Math.max(0, hien_tai_vi_tri - 1);
        if (tiep_theo_vi_tri !== hien_tai_vi_tri && cac_muc[tiep_theo_vi_tri]) {
          const gia_tri = cac_muc[tiep_theo_vi_tri].dataset.value;
          if (o_chon.value !== gia_tri) {
            o_chon.value = gia_tri;
            o_chon.dispatchEvent(
              new Event('change', {
                bubbles: true,
              }),
            );
          }
        }
      }
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      if (khung.classList.contains('open')) dong_thuc_don();
      else mo_thuc_don();
    } else if (e.key === 'Escape') {
      dong_thuc_don();
    }
  };
  o_chon.addEventListener('change', dong_bo_cac_lua_chon);
  const observer = new MutationObserver(() => dong_bo_cac_lua_chon());
  observer.observe(o_chon, {
    childList: true,
    subtree: true,
    attributes: true,
  });
  o_chon._customSync = dong_bo_cac_lua_chon;
  dong_bo_cac_lua_chon();
}
export { cai_dat_lua_chon };
if (typeof document !== 'undefined') {
  document.addEventListener('click', (e) => {
    if (!e.target.closest('.custom-select-wrapper')) {
      document.querySelectorAll('.custom-select-wrapper.open').forEach((w) => {
        w.classList.remove('open');
        w.querySelector('.custom-select-trigger')?.setAttribute('aria-expanded', 'false');
      });
    }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.custom-select-wrapper.open').forEach((w) => {
        w.classList.remove('open');
        w.querySelector('.custom-select-trigger')?.setAttribute('aria-expanded', 'false');
      });
    }
  });
}
