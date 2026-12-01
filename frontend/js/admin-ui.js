import { arrangeDialog } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { enhanceSelect } from './custom-select.js?v=20261130-dropdown-label-fix-v1';
import { enhanceDatePicker } from './custom-datepicker.js?v=20261128-ux-audit';

export { enhanceSelect, enhanceDatePicker };

export function enhanceAdminControls(root) {
  if (!root) return;
  root.querySelectorAll('select:not(.admin-visually-hidden-select):not(.custom-select-native)').forEach(enhanceSelect);
  root.querySelectorAll('input[type="date"]:not(.custom-datepicker-native)').forEach(enhanceDatePicker);
}

export function confirmAdmin(message, { title = 'Xác nhận thao tác', accept = 'Xác nhận' } = {}) {
  return new Promise(resolve => {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog admin-confirm';
    const heading = document.createElement('h2'); heading.textContent = title;
    const copy = document.createElement('p'); copy.textContent = message; copy.style.whiteSpace = 'pre-line';
    const actions = document.createElement('div'); actions.className = 'editor-actions';
    const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'auth-secondary'; cancel.textContent = 'Quay lại';
    const submit = document.createElement('button'); submit.type = 'button'; submit.className = 'auth-primary'; submit.textContent = accept;
    let accepted = false;
    cancel.onclick = () => dialog.close(); submit.onclick = () => { accepted = true; dialog.close(); };
    actions.append(cancel, submit); dialog.append(heading, copy, actions); document.body.append(dialog);
    const routeChanged = () => dialog.close(); window.addEventListener('hashchange', routeChanged);
    arrangeDialog(dialog, { size: 'compact' }); dialog.addEventListener('close', () => { window.removeEventListener('hashchange', routeChanged); dialog.remove(); resolve(accepted); }, { once: true }); dialog.showModal();
  });
}
export { arrangeDialog };

export function adminForm(form) {
  form.classList.add('admin-editor-form');
  let actions = form.querySelector(':scope > .editor-actions, :scope > .admin-form-actions');
  if (!actions) {
    actions = document.createElement('div'); actions.className = 'editor-actions';
    for (const el of [...form.children]) if (el.tagName === 'BUTTON' && (el.type === 'submit' || /^(Hủy|Lưu)/.test(el.textContent))) actions.append(el);
    if (actions.children.length) form.append(actions);
  }
  if (actions) actions.classList.add('admin-form-actions');
  enhanceAdminControls(form);
}

export function paginateAdmin(list, rows, render, pageSize = 21) {
  list.nextElementSibling?.classList.contains('admin-pagination') && list.nextElementSibling.remove();
  const pager = document.createElement('nav'); pager.className = 'admin-pagination'; pager.setAttribute('aria-label', 'Phân trang danh sách');
  let page = 1; const size = pageSize; const pages = Math.max(1, Math.ceil(rows.length / size));
  function goTo(p) { page = p; draw(); list.scrollIntoView({ block: 'start' }); }
  function draw() {
    list.replaceChildren(); rows.slice((page - 1) * size, page * size).forEach(render); pager.replaceChildren();
    if (pages < 2) return;
    const prev = document.createElement('button');
    prev.type = 'button'; prev.className = 'catalog-page-arrow'; prev.textContent = '‹';
    prev.setAttribute('aria-label', 'Trang trước'); prev.disabled = page === 1;
    prev.onclick = () => goTo(page - 1);
    pager.append(prev);

    function addPageBtn(p) {
      if (p === page) {
        const current = document.createElement('span');
        current.className = 'catalog-page-current';
        current.textContent = String(p);
        current.setAttribute('aria-label', `Trang ${p}`);
        current.setAttribute('aria-current', 'page');
        current.setAttribute('aria-live', 'polite');
        pager.append(current);
      } else {
        const numBtn = document.createElement('button');
        numBtn.type = 'button';
        numBtn.className = 'catalog-page-num';
        numBtn.textContent = String(p);
        numBtn.setAttribute('aria-label', `Đến trang ${p}`);
        numBtn.onclick = () => goTo(p);
        pager.append(numBtn);
      }
    }

    function addEllipsis() {
      const el = document.createElement('span');
      el.className = 'catalog-page-ellipsis';
      el.textContent = '…';
      el.setAttribute('aria-hidden', 'true');
      pager.append(el);
    }

    if (pages <= 7) {
      for (let p = 1; p <= pages; p++) addPageBtn(p);
    } else {
      addPageBtn(1);
      if (page > 3) addEllipsis();
      const start = Math.max(2, page - 1);
      const end = Math.min(pages - 1, page + 1);
      for (let p = start; p <= end; p++) addPageBtn(p);
      if (page < pages - 2) addEllipsis();
      addPageBtn(pages);
    }

    const next = document.createElement('button');
    next.type = 'button'; next.className = 'catalog-page-arrow'; next.textContent = '›';
    next.setAttribute('aria-label', 'Trang sau'); next.disabled = page === pages;
    next.onclick = () => goTo(page + 1);
    pager.append(next);
  }
  list.after(pager); draw();
}

export function adminPageHeader(title, action, description='', backHref='') {
  const header=document.createElement('header');header.className='admin-page-header';const copy=document.createElement('div');title.before(header);
  if (backHref) {
    const titleRow = document.createElement('div');
    titleRow.className = 'admin-title-row';
    const back = document.createElement('a');
    back.className = 'soft-link admin-back-btn';
    back.href = backHref;
    back.setAttribute('aria-label', 'Quay về');
    back.title = 'Quay về';
    back.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg>';
    back.onclick = (e) => {
      e.preventDefault();
      if (window.history.length > 1) {
        window.history.back();
      } else {
        window.location.hash = backHref;
      }
    };
    titleRow.append(back, title);
    copy.append(titleRow);
  } else {
    copy.append(title);
  }
  if(description){const p=document.createElement('p');p.className='auth-copy';p.textContent=description;copy.append(p);}header.append(copy);if(action)header.append(action);
}
export function adminToast(message) {
  document.querySelector('.admin-toast')?.remove();const toast=document.createElement('div');toast.className='admin-toast';toast.setAttribute('role','status');const text=document.createElement('span');text.textContent=message;const close=document.createElement('button');close.type='button';close.textContent='×';close.setAttribute('aria-label','Đóng thông báo');close.onclick=()=>toast.remove();toast.append(text,close);document.body.append(toast);const timer=setTimeout(()=>toast.remove(),6000);const clear=()=>{clearTimeout(timer);toast.remove();window.removeEventListener('hashchange',clear);};window.addEventListener('hashchange',clear,{once:true});
}
