import { authRequest, profileRequest } from './api.js';
import { draft } from './drafts.js?v=20261125-real-photos-v96';
import { showMealRecipe, mealDiet, inferDayDiet } from './meal-recipe.js?v=20261130-recipe-icons-v1';
import { showMealSwapModal, showAddMealDishModal } from './meal-swap.js?v=20261125-dish-constraints-v88';
import { saveEatOutWithConfirm } from './eatout-confirm.js?v=20261125-eatout-popup-v57';
import { mountPlanning } from './planning.js?v=20261130-planning-clean-preview-v1';
import { getDishPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { icon } from './icons.js?v=20261128-meal-icons';
import { enhanceDatePicker } from './custom-datepicker.js?v=20261128-ux-audit';
import { arrangeDialog } from './student-dialog.js?v=20261130-recipe-icons-v1';
const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const dateName = (date) => new Intl.DateTimeFormat('vi-VN', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' }).format(new Date(`${date}T00:00:00Z`));
const formatVnd = (v) => {
  const n = Math.ceil(Number(v || 0));
  const ceiled = n > 0 ? Math.ceil(n / 1000) * 1000 : 0;
  return `${new Intl.NumberFormat('vi-VN').format(ceiled)} VNĐ`;
};
let menuToastTimer;
function showMenuToast(message) {
  clearTimeout(menuToastTimer);
  document.querySelector('.menu-toast')?.remove();
  const toast = document.createElement('div');
  toast.className = 'comi-toast menu-toast';
  toast.setAttribute('role', 'status');
  toast.textContent = message;
  document.body.append(toast);
  menuToastTimer = setTimeout(() => toast.remove(), 4000);
}
export async function mountMenus(root, initialStart = '', savedNotice = '', params = new URLSearchParams()) {
  let session, data, profileData = null, favSet = new Set(), tab = 'day', day, sequence = 0, batchNoticeShown = false;
  root.innerHTML = '<p role="status">Đang tải thực đơn…</p>';
  try { session = await authRequest('me'); }
  catch (error) {
    if (!root.isConnected) return;
    root.innerHTML = '<section class="card"><p role="alert"></p><a class="soft-link" href="#/profile">Đăng nhập tại Hồ sơ</a></section>';
    root.querySelector('p').textContent = error.message;
    return;
  }
  if (!root.isConnected) return;
  const pending=draft('planning').read();
  if(pending?.start&&!initialStart){try{const week=await profileRequest(`/menus/week?start=${encodeURIComponent(pending.start)}`);if(!week.plan){return mountPlanning(root,{session,start:pending.start,onCancel:()=>mountMenus(root,pending.start),onSaved:s=>mountMenus(root,s,'Lưu thực đơn tuần thành công!')});}draft('planning').clear();initialStart=pending.start;}catch{/* Keep draft; regular loader offers retry. */}}
  const previousView=draft('menus-view').read();if(!initialStart)initialStart=previousView?.start||'';if(previousView?.tab==='week')tab='week';day=previousView?.day;
  root.innerHTML = '<section class="card menu-toolbar menu-topbar"><div class="menu-week-controls"><label>Chọn ngày trong tuần<input type="date" id="menu-week"></label><p class="auth-copy" id="menu-period" role="status"></p></div><div class="menu-actions"><button type="button" class="auth-primary" id="menu-create">Tạo thực đơn</button><a class="soft-link menu-proposal-link" href="#/dishes">Đề xuất món mới</a></div></section><p id="menu-message" class="workspace-notice" role="status" aria-live="polite"></p><div class="menu-workspace"><section class="card menu-content-panel"><div class="menu-content-heading"><h2>Lịch bữa ăn</h2><div class="menu-tabs"><button type="button" class="auth-secondary" data-tab="day">Theo ngày</button><button type="button" class="auth-secondary" data-tab="week">Tổng quan tuần</button></div></div><div id="menu-body"></div></section></div>';

  const picker = root.querySelector('#menu-week'), body = root.querySelector('#menu-body'), feedback = root.querySelector('#menu-message');
  const createButton = root.querySelector('#menu-create');
  const menuTabs = root.querySelector('.menu-tabs');
  menuTabs.hidden = true;
  const create = () => { ++sequence; mountPlanning(root, { session, start: picker.value, onCancel: () => mountMenus(root, picker.value), onSaved: (start) => mountMenus(root, start, 'Lưu thực đơn tuần thành công!') }); };
  createButton.onclick = create;
  picker.onchange = () => load(picker.value);

  async function showEmptyPantryDialog(mealId) {
    const endpoint = `/meals/${mealId}/pantry-items`;
    const {items} = await profileRequest(endpoint);
    if (!root.isConnected) return;
    if (!items.length) {
      feedback.textContent = 'Không có nguyên liệu nào trong bữa này cần cập nhật tủ lạnh.';
      return;
    }

    const dialog = document.createElement('dialog');
    dialog.className = 'profile-dialog';
    const form = document.createElement('form');
    const heading = document.createElement('h2');
    heading.textContent = 'Cập nhật tủ lạnh';
    const description = document.createElement('p');
    description.textContent = 'Chọn nguyên liệu bạn đã dùng hết khi nấu bữa này.';
    const error = document.createElement('p');
    error.setAttribute('role', 'alert');
    const fields = document.createElement('fieldset');
    fields.className = 'pantry-empty-fields';
    const legend = document.createElement('legend');
    legend.textContent = 'Nguyên liệu trong bữa này';
    fields.append(legend);
    for (const item of items) {
      const label = document.createElement('label');
      label.className = 'pantry-empty-item';
      const input = document.createElement('input');
      input.type = 'checkbox';
      input.name = 'ingredients';
      input.value = item.maNguyenLieu;
      label.append(input, document.createTextNode(item.tenNguyenLieu));
      fields.append(label);
    }
    const actions = document.createElement('div');
    actions.className = 'editor-actions';
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'auth-secondary';
    cancel.textContent = 'Hủy';
    cancel.onclick = () => dialog.close();
    const save = document.createElement('button');
    save.type = 'submit';
    save.className = 'auth-primary';
    save.textContent = 'Cập nhật tủ lạnh';
    save.disabled = true;
    fields.onchange = () => { save.disabled = !fields.querySelector('input:checked'); };
    actions.append(cancel, save);
    form.append(heading, description, fields, error, actions);
    dialog.append(form);
    root.append(dialog);
    arrangeDialog(dialog);
    dialog.addEventListener('close', () => dialog.remove());
    form.onsubmit = async event => {
      event.preventDefault();
      const ingredients = new FormData(form).getAll('ingredients');
      if (!ingredients.length || save.disabled) return;
      save.disabled = cancel.disabled = fields.disabled = true;
      error.textContent = '';
      try {
        const result = await profileRequest(`${endpoint}/empty`, {
          method: 'POST',
          body: {ingredients},
          csrf: session.csrfToken,
        });
        dialog.close();
        feedback.textContent = result.message;
      } catch (err) {
        error.textContent = err.message || 'Chưa thể cập nhật tủ lạnh. Vui lòng thử lại.';
        save.disabled = cancel.disabled = fields.disabled = false;
      }
    };
    dialog.addEventListener('cancel', event => {
      if (fields.disabled) event.preventDefault();
    });
    dialog.showModal();
  }
  enhanceDatePicker(picker);
  root.querySelectorAll('[data-tab]').forEach(button => { button.onclick = () => { tab = button.dataset.tab; render(); }; });
  async function load(start = '') {
    const request = ++sequence; body.innerHTML = '<p role="status">Đang tải thực đơn…</p>'; feedback.textContent = '';
    data = null;
    root.querySelector('#menu-period').textContent = 'Đang tải tuần…';
    createButton.disabled = true;
    root.querySelectorAll('[data-tab]').forEach(button => { button.disabled = true; });
    try {
      const [next, prof, favRes] = await Promise.all([
        profileRequest(`/menus/week${start ? `?start=${encodeURIComponent(start)}` : ''}`),
        profileData ? Promise.resolve(profileData) : profileRequest('/profile').catch(() => null),
        profileRequest('/favorites').catch(() => null),
      ]);
      if (!root.isConnected || request !== sequence) return;
      if (prof) profileData = prof;
      if (Array.isArray(favRes?.favorites)) favSet = new Set(favRes.favorites);
      data = next; picker.value = data.start; createButton.disabled = Boolean(data.plan);
      root.querySelector('#menu-period').textContent = `Tuần ${data.start.split('-').reverse().join('/')} – ${data.end.split('-').reverse().join('/')}`;
      root.querySelectorAll('[data-tab]').forEach(button => { button.disabled = false; });
      const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
      if (!data.days.some(x => x.date === day)) day = data.days.some(x => x.date === today) ? today : data.start;
      render();
      if (savedNotice) { feedback.textContent = savedNotice; savedNotice = ''; }
    } catch (error) {
      if (!root.isConnected || request !== sequence) return;
      root.querySelector('#menu-period').textContent = 'Chưa thể tải tuần đã chọn.';
      body.innerHTML = '<section class="card"><p role="alert">Chưa thể tải thực đơn. Vui lòng thử lại.</p><button type="button" class="auth-secondary">Thử lại</button></section>';
      body.querySelector('button').onclick = () => load(start);
    }
  }
  function render() {
    if (!data) return;
    draft('menus-view').write({start:data.start,tab,day});
    menuTabs.hidden = !data.plan;
    root.querySelectorAll('[data-tab]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.tab === tab)));
    body.replaceChildren();
    if (!data.plan) {
      body.innerHTML = `<section class="card menu-empty-hero">
        <h2>Chưa có thực đơn tuần này</h2>
        <div class="menu-empty-actions"></div>
      </section>`;
      createButton.classList.add('menu-empty-btn');
      body.querySelector('.menu-empty-actions').append(createButton);
      const renderedWeek = data;
      const dStart = new Date(`${data.start}T00:00:00Z`);
      dStart.setUTCDate(dStart.getUTCDate() - 7);
      const prevStart = dStart.toISOString().slice(0, 10);
      profileRequest(`/menus/week?start=${encodeURIComponent(prevStart)}`).then(prevWeek => {
        if (!root.isConnected || data !== renderedWeek || !prevWeek?.plan) return;
        const actionsWrap = body.querySelector('.menu-empty-actions');
        if (!actionsWrap || actionsWrap.querySelector('#menu-copy-prev')) return;
        const copyBtn = document.createElement('button');
        copyBtn.type = 'button';
        copyBtn.id = 'menu-copy-prev';
        copyBtn.className = 'auth-secondary menu-empty-btn';
        copyBtn.textContent = 'Dùng lại lịch tuần trước';
        copyBtn.onclick = () => {
          ++sequence;
          mountPlanning(root, { session, start: picker.value, presetDays: prevWeek.days, onCancel: () => mountMenus(root, picker.value), onSaved: (s) => mountMenus(root, s, 'Lưu thực đơn tuần thành công!') });
        };
        actionsWrap.append(copyBtn);
      }).catch(() => {});
      return;
    }

    const days = document.createElement('div'); days.className = 'menu-day-picker';
    for (const one of data.days) {
      const button = document.createElement('button'); button.type = 'button'; button.className = 'auth-secondary'; button.dataset.date = one.date; button.setAttribute('aria-pressed', String(one.date === day && tab === 'day')); button.setAttribute('aria-label', dateName(one.date));
      const weekday = document.createElement('span'), date = document.createElement('strong'), parsed = new Date(`${one.date}T00:00:00Z`); weekday.textContent = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'][parsed.getUTCDay()]; date.textContent = `${one.date.slice(8, 10)}/${one.date.slice(5, 7)}`; button.append(weekday, date);
      button.onclick = () => { day = one.date; tab = 'day'; render(); }; days.append(button);
    }
    body.append(days);
    const list = document.createElement('div'); list.className = 'menu-day-list'; list.dataset.mode = tab; body.append(list);
    for (const one of data.days.filter(x => tab === 'week' || x.date === day)) {
      const section = document.createElement('section'); section.className = 'menu-day';
      const selfCookCost = one.meals.flatMap(m => m.dishes || []).reduce((s, d) => s + Number(d.chiPhiChot || d.giaDuKien || 0), 0);
      const eatOutCost = (data.eatOutMeals || []).filter(e => e.ngayAn === one.date).reduce((s, e) => s + Number(e.chiPhi || 0), 0);
      const dayTotal = selfCookCost + eatOutCost;
      const dayHead = document.createElement('div');
      dayHead.className = 'menu-day-heading';
      const heading = document.createElement('h2'); heading.textContent = dateName(one.date);
      const costBadge = document.createElement('span');
      costBadge.className = 'menu-day-cost';
      costBadge.textContent = eatOutCost > 0
        ? `Ước tính ngày: ${formatVnd(dayTotal)} (tự nấu ${formatVnd(selfCookCost)} + ăn ngoài ${formatVnd(eatOutCost)})`
        : `Ước tính ngày (tự nấu): ${formatVnd(dayTotal)}`;
      dayHead.append(heading, costBadge);
      section.append(dayHead);
      for (const [kind, title] of Object.entries(mealNames)) {
        const card = document.createElement('article'); card.className = 'card meal-card'; const meal = one.meals.find(x => x.loaiBua === kind);
        const accountEatOut = (data.eatOutMeals || []).find(e => e.ngayAn === one.date && e.loaiBua === kind);
        const header = document.createElement('div'); header.className = 'meal-heading';
        const h3 = document.createElement('h3'); h3.textContent = title; header.append(h3);
        if (meal?.daNau) {
          header.classList.add('has-cooked-meal');
          const canUndo = Boolean(session?.csrfToken && meal.maBuaAn);
          const cooked = document.createElement(canUndo ? 'button' : 'span');
          cooked.className = 'meal-diet is-chay meal-cooked-badge';
          cooked.textContent = 'Đã nấu';
          if (canUndo) {
            cooked.type = 'button';
            cooked.classList.add('meal-cooked-undo');
            cooked.title = 'Đánh dấu chưa nấu';
            cooked.setAttribute('aria-label', `Đã nấu. Đánh dấu bữa ${title.toLowerCase()} là chưa nấu`);
            cooked.onclick = async () => {
              cooked.disabled = true;
              try {
                await profileRequest(`/meals/${meal.maBuaAn}/cooked`, {
                  method: 'PUT',
                  body: { daNau: false },
                  csrf: session.csrfToken,
                });
                await load(picker.value);
              } catch (error) {
                feedback.textContent = error.message || 'Chưa thể đổi trạng thái bữa ăn.';
              } finally {
                cooked.disabled = false;
              }
            };
          }
          header.append(cooked);
        }
        card.append(header);

        const curMult = meal ? (meal.heSoNauGop || 1) : 1;

        const dbReused = (data.reusedMeals || []).find(r => r.ngayAn === one.date && r.loaiBua === kind);
        const targetSrcRef = dbReused ? { date: dbReused.sourceDate, kind: dbReused.sourceKind } : null;
const srcDayObj = targetSrcRef ? data.days.find(d => d.date === targetSrcRef.date) : null;
        const srcMealObj = srcDayObj ? srcDayObj.meals.find(m => m.loaiBua === targetSrcRef.kind) : null;

        if (!meal) {
          if (srcMealObj?.dishes?.length) {
            const reuseBadge = document.createElement('span');
            reuseBadge.className = 'menu-dish-badge badge-batch';
            reuseBadge.innerHTML = `${icon('repeat')} Ăn lại món bữa ${mealNames[targetSrcRef.kind]} ${targetSrcRef.date.slice(8, 10)}/${targetSrcRef.date.slice(5, 7)}`;
            header.append(reuseBadge);
            for (const dish of srcMealObj.dishes) {
              const row = document.createElement('div'); row.className = 'menu-dish';
              const img = document.createElement('img'); img.className = 'menu-dish-photo';
              img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
              img.alt = dish.tenMon; img.loading = 'lazy';
              const name = document.createElement('strong'); name.textContent = dish.tenMon;
              const recipe = document.createElement('button'); recipe.type = 'button'; recipe.className = 'auth-secondary';
              recipe.classList.add('meal-icon-action'); recipe.title = 'Công thức'; recipe.innerHTML = `<span class="meal-action-label">Công thức</span> ${icon('arrow', 'meal-action-label')} ${icon('book', 'meal-action-icon')}`; recipe.setAttribute('aria-label', `Xem công thức: ${dish.tenMon}`);
              recipe.onclick = () => showMealRecipe(root, srcMealObj, dish);
              row.append(img, name, recipe); card.append(row);
            }
          } else {
            const dbEat = accountEatOut;
            const isEatout = Boolean(dbEat);
            if (!isEatout) card.classList.add('meal-empty');
            if (targetSrcRef) {
              const p = document.createElement('p');
              p.className = 'meal-reused-note';
              p.innerHTML = `${icon('repeat')} Dùng lại món từ ${mealNames[targetSrcRef.kind]} ${targetSrcRef.date.slice(8, 10)}/${targetSrcRef.date.slice(5, 7)} (đã ghép bữa)`;
              card.append(p);
            } else {
            const dayDietText = one.dayDiet === 'CHAY' ? 'Chay' : one.dayDiet === 'MAN' ? 'Mặn' : inferDayDiet(one.meals, one.date, profileData);
            if (dayDietText) {
              const dietCls = dayDietText === 'Chay' ? 'is-chay' : dayDietText === 'Mặn' ? 'is-man' : 'is-mixed';
              const diet = document.createElement('span');
              diet.className = `meal-diet ${dietCls}`;
              diet.textContent = dayDietText;
              header.append(diet);
            }
            const statusTag = document.createElement('span');
            statusTag.className = 'meal-not-cook-tag';
            statusTag.textContent = 'Không tự nấu';
            statusTag.hidden = isEatout;
            header.append(statusTag);
            if (!isEatout) {
              if (session?.csrfToken && data.plan?.maThucDon) {
                const addCookBtn = document.createElement('button');
                addCookBtn.type = 'button';
                addCookBtn.className = 'auth-secondary meal-add-dish-btn';
                addCookBtn.textContent = '+ Chọn món tự nấu';
                addCookBtn.onclick = () => showAddMealDishModal(root, data.plan.maThucDon, one.date, kind, title, session, () => load(picker.value));
                card.append(addCookBtn);
              }
            }
            const eatoutRow = document.createElement('div'); eatoutRow.className = 'meal-eatout-row' + (isEatout ? ' is-active' : '');
            const eatoutTop = document.createElement('div'); eatoutTop.className = 'meal-eatout-top';
            const eatoutLabel = document.createElement('label'); eatoutLabel.className = 'meal-eatout-label';
            const eatoutCheck = document.createElement('input'); eatoutCheck.type = 'checkbox'; eatoutCheck.className = 'meal-eatout-check';
            eatoutCheck.checked = isEatout;
            const eatoutText = document.createElement('span'); eatoutText.className = 'meal-eatout-text';
            eatoutText.textContent = 'Ăn ngoài';
            const eatoutPrice = document.createElement('span'); eatoutPrice.className = 'home-eatout-price';
            eatoutPrice.textContent = isEatout ? formatVnd(dbEat.chiPhi) : '';
            eatoutPrice.hidden = !isEatout;
            const summaryBox = document.createElement('div');
            summaryBox.className = 'home-eatout-summary';
            summaryBox.hidden = !isEatout;
            const summaryName = document.createElement('strong');
            summaryName.textContent = dbEat?.ghiChu || 'Ăn ngoài';
            const eatoutEdit = document.createElement('button');
            eatoutEdit.type = 'button';
            eatoutEdit.className = 'home-eatout-edit-link';
            eatoutEdit.textContent = 'Sửa';
            summaryBox.append(summaryName, eatoutEdit);

            const eatoutNote = document.createElement('input'); eatoutNote.type = 'text'; eatoutNote.maxLength = 120;
            eatoutNote.placeholder = kind === 'SANG' ? 'Tên món (vd: Mỳ Quảng)' : 'Tên món (vd: Cơm tiệm)';
            eatoutNote.className = 'meal-eatout-note';
            eatoutNote.value = dbEat?.ghiChu || '';
            eatoutNote.setAttribute('aria-label', `Tên món ăn ngoài ${title}`);
            eatoutNote.hidden = true;
            const eatoutInput = document.createElement('input'); eatoutInput.type = 'number'; eatoutInput.min = '0'; eatoutInput.step = '1000';
            eatoutInput.placeholder = 'Nhập tiền (đ)'; eatoutInput.className = 'meal-eatout-input';
            eatoutInput.value = dbEat ? String(dbEat.chiPhi).split('.')[0] : '';
            eatoutInput.setAttribute('aria-label', `Chi phí ăn ngoài ${title} (VNĐ)`);
            eatoutInput.hidden = true;
            const eatoutSave = document.createElement('button'); eatoutSave.type = 'button';
            eatoutSave.className = 'auth-secondary home-eatout-save';
            eatoutSave.textContent = 'Lưu';
            eatoutSave.hidden = true;
            eatoutEdit.onclick = () => {
              summaryBox.hidden = true;
              eatoutNote.hidden = false;
              eatoutInput.hidden = false;
              eatoutSave.hidden = false;
              eatoutNote.focus();
            };
            const saveEatOut = async (active) => {
              if (!session?.csrfToken) return;
              try {
                if (active) {
                  const res = await saveEatOutWithConfirm(
                    root,
                    { ngayAn: one.date, loaiBua: kind, chiPhi: Number(eatoutInput.value || 0), ghiChu: eatoutNote.value.trim() || null },
                    session.csrfToken,
                    eatoutRow,
                  );
                  if (res.saved) {
                    await load(picker.value);
                  } else if (dbEat) {
                    eatoutInput.value = String(dbEat.chiPhi).split('.')[0];
                    eatoutNote.value = dbEat.ghiChu || '';
                  }
                } else {
                  await profileRequest(`/eat-out?ngayAn=${one.date}&loaiBua=${kind}`, { method: 'DELETE', csrf: session.csrfToken });
                  await load(picker.value);
                }
              } catch (err) { feedback.textContent = err.message; }
            };
            eatoutCheck.onchange = async () => {
              card.classList.toggle('meal-empty', !eatoutCheck.checked);
              statusTag.hidden = eatoutCheck.checked;
              eatoutPrice.hidden = !eatoutCheck.checked;
              summaryBox.hidden = true;
              eatoutNote.hidden = !eatoutCheck.checked;
              eatoutInput.hidden = !eatoutCheck.checked;
              eatoutSave.hidden = !eatoutCheck.checked;
              eatoutRow.classList.toggle('is-active', eatoutCheck.checked);
              if (eatoutCheck.checked) {
                eatoutNote.focus();
              } else {
                await saveEatOut(false);
              }
            };
            eatoutSave.onclick = async () => {
              if (!eatoutCheck.checked) return;
              eatoutSave.disabled = true;
              try { await saveEatOut(true); } finally { eatoutSave.disabled = false; }
            };
            eatoutLabel.append(eatoutCheck, eatoutText);
            eatoutTop.append(eatoutLabel, eatoutPrice);
            eatoutRow.append(eatoutTop, summaryBox, eatoutNote, eatoutInput, eatoutSave);
            card.append(eatoutRow);
          }
          }
        } else {
          const dietText = one.dayDiet === 'CHAY' ? 'Chay' : one.dayDiet === 'MAN' ? 'Mặn' : mealDiet(meal);
          const dietCls = dietText === 'Chay' ? 'is-chay' : dietText === 'Mặn' ? 'is-man' : 'is-mixed';
          const diet = document.createElement('span'); diet.className = `meal-diet ${dietCls}`; diet.textContent = dietText; header.append(diet);

          if (curMult > 1) {
            const batchBadge = document.createElement('span');
            batchBadge.className = 'menu-dish-badge badge-batch';
            batchBadge.innerHTML = `${icon('repeat')} Nấu cho ${curMult} bữa`;
            header.append(batchBadge);
          }

          let pantryAction;
          const actionsFooter = document.createElement('div');
          actionsFooter.className = 'meal-card-actions';

          if ((kind === 'SANG' || kind === 'TRUA' || kind === 'TOI') && session?.csrfToken) {
            const batchSel = document.createElement('select');
            batchSel.className = 'meal-batch-inline-select';
            batchSel.setAttribute('aria-label', `Ghép bữa ${title} ${dateName(one.date)}`);
            const opts = kind === 'SANG'
              ? [['1', 'Nấu 1 bữa'], ['2', 'Gộp Trưa nay (×2)'], ['3', 'Gộp đến Tối nay (×3)']]
              : kind === 'TRUA'
                ? [['1', 'Nấu 1 bữa'], ['2', 'Gộp Tối nay (×2)'], ['3', 'Gộp đến Trưa mai (×3)'], ['4', 'Gộp 2 ngày (×4)']]
                : [['1', 'Nấu 1 bữa'], ['2', 'Để Trưa mai (×2)'], ['3', 'Để Trưa+Tối mai (×3)'], ['4', 'Gộp 2 ngày (×4)']];
            for (const [v, t] of opts) batchSel.add(new Option(t, v));
            const maxMult = kind === 'SANG' ? 3 : 4;
            batchSel.value = String(curMult >= 1 && curMult <= maxMult ? curMult : 1);
            if (meal.daNau) {
              batchSel.disabled = true;
              if (!batchNoticeShown) {
                showMenuToast('Bữa đã nấu nên không thể đổi số bữa nấu gộp.');
                batchNoticeShown = true;
              }
            }
            batchSel.onchange = async () => {
              const nextMult = Number(batchSel.value);
              const releasedMeals = nextMult === 1 && curMult > 1
                ? (data.reusedMeals || []).filter(item => item.sourceDate === one.date && item.sourceKind === kind)
                : [];
              batchSel.disabled = true;
              try {
                await profileRequest(`/meals/${meal.maBuaAn}/batch-dinner`, {
                  method: 'POST',
                  body: { multiplier: nextMult, previousMultiplier: curMult },
                  csrf: session.csrfToken,
                });
                await load(picker.value);
                if (!root.isConnected || !data?.plan || !releasedMeals.length) return;
                feedback.textContent = 'Đã chuyển sang nấu một bữa. Các bữa sau sẽ trống.';
                for (const target of releasedMeals) {
                  const mealName = mealNames[target.loaiBua];
                  const button = document.createElement('button');
                  button.type = 'button';
                  button.className = 'auth-secondary';
                  button.textContent = `Chọn món · ${mealName} ${dateName(target.ngayAn)}`;
                  button.onclick = async () => {
                    const targetDate = target.ngayAn;
                    const targetKind = target.loaiBua;
                    const reload = () => load(picker.value);
                    if (!data.days.some(item => item.date === targetDate)) {
                      day = targetDate;
                      tab = 'day';
                      await load(targetDate);
                    }
                    if (!root.isConnected || !data) return;
                    if (!data.plan) {
                      feedback.textContent = 'Hãy tạo thực đơn cho tuần này để chọn món.';
                      return;
                    }
                    showAddMealDishModal(root, data.plan.maThucDon, targetDate, targetKind, mealName, session, reload);
                  };
                  feedback.append(document.createElement('br'), button);
                }
                feedback.scrollIntoView({ block: 'nearest' });
              } catch (err) {
                batchSel.disabled = false;
                batchSel.value = String(curMult);
                showMenuToast(err.message || 'Không đổi được chế độ nấu gộp.');
              }
            };
            actionsFooter.append(batchSel);
          }

          if (meal.daMuaNguyenLieu) {
            const lockedNotice = document.createElement('p');
            lockedNotice.className = 'meal-purchased-notice';
            lockedNotice.textContent = 'Một số nguyên liệu của bữa này đã mua, nên tạm khóa đổi/bỏ món để tránh lệch tiền.';
            card.append(lockedNotice);
          }
          if (session?.csrfToken) {
            const skipOnlyBtn = document.createElement('button');
            skipOnlyBtn.type = 'button';
            skipOnlyBtn.className = 'meal-skip-link';
            skipOnlyBtn.textContent = 'Không nấu';
            skipOnlyBtn.disabled = Boolean(meal.daNau || meal.daMuaNguyenLieu);
            skipOnlyBtn.title = meal.daNau
              ? 'Bữa đã nấu, hãy đánh dấu chưa nấu trước khi hủy bữa'
              : meal.daMuaNguyenLieu
              ? 'Bữa ăn thuộc đợt mua đã có nguyên liệu Đã mua, không thể hủy bữa'
              : 'Hủy nấu bữa này (có thể bỏ bữa hoặc tích Ăn ngoài)';
            skipOnlyBtn.onclick = async () => {
              skipOnlyBtn.disabled = true;
              skipOnlyBtn.textContent = 'Đang hủy…';
              try {
                await profileRequest(`/meals/${meal.maBuaAn}/skip`, { method: 'POST', csrf: session.csrfToken });
                await load(picker.value);
              } catch (err) {
                skipOnlyBtn.disabled = false;
                skipOnlyBtn.textContent = 'Không nấu';
                feedback.textContent = err.message || 'Không hủy được bữa ăn.';
              }
            };
            actionsFooter.append(skipOnlyBtn);
          }

          if (session?.csrfToken && meal.maBuaAn && meal.dishes?.length) {
            const cookedButton = document.createElement('button');
            cookedButton.type = 'button';
            cookedButton.className = `meal-consume-btn${meal.daNau ? ' is-cooked' : ''}`;
            cookedButton.textContent = meal.daNau ? 'Trừ tủ lạnh' : 'Nấu xong';
            cookedButton.onclick = async () => {
              cookedButton.disabled = true;
              try {
                if (meal.daNau) {
                  await showEmptyPantryDialog(meal.maBuaAn);
                } else {
                  await profileRequest(`/meals/${meal.maBuaAn}/cooked`, {
                    method: 'PUT',
                    body: {daNau: true},
                    csrf: session.csrfToken,
                  });
                  await load(picker.value);
                  feedback.textContent = 'Đã đánh dấu bữa đã nấu.';
                }
              } catch (err) {
                feedback.textContent = err.message || 'Chưa thể cập nhật bữa ăn. Vui lòng thử lại.';
              } finally {
                cookedButton.disabled = false;
              }
            };
            pantryAction = cookedButton;
          }

          for (const dish of meal.dishes) {
            const row = document.createElement('div'); row.className = 'menu-dish';
            const img = document.createElement('img');
            img.className = 'menu-dish-photo';
            img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
            img.alt = dish.tenMon; img.loading = 'lazy';
            const bodyCol = document.createElement('div');
            bodyCol.className = 'menu-dish-body';
            const name = document.createElement('strong'); name.textContent = dish.tenMon;

            const dishActions = document.createElement('div');
            dishActions.className = 'meal-dish-actions';
            if (session?.csrfToken && dish.maPhienBan && !meal.daNau && !meal.daMuaNguyenLieu) {
              const swapBtn = document.createElement('button');
              swapBtn.type = 'button';
              swapBtn.className = 'meal-swap-btn';
              swapBtn.classList.add('meal-icon-action');
              swapBtn.title = 'Đổi món';
              swapBtn.innerHTML = `<span class="meal-action-label">Đổi món</span>${icon('repeat', 'meal-action-icon')}`;
              swapBtn.setAttribute('aria-label', `Đổi món khác thay cho ${dish.tenMon}`);
              swapBtn.onclick = () => showMealSwapModal(root, meal, dish, session, () => load(picker.value));
              dishActions.append(swapBtn);
              if (meal.dishes.length > 1) {
                const removeBtn = document.createElement('button');
                removeBtn.type = 'button';
                removeBtn.className = 'meal-remove-btn';
                removeBtn.classList.add('meal-icon-action');
                removeBtn.title = 'Bỏ món';
                removeBtn.innerHTML = `<span class="meal-action-label">Bỏ món</span>${icon('trash', 'meal-action-icon')}`;
                removeBtn.setAttribute('aria-label', `Bỏ ${dish.tenMon} khỏi bữa`);
                removeBtn.onclick = async () => {
                  removeBtn.disabled = true;
                  try {
                    await profileRequest(`/meals/${meal.maBuaAn}/dishes/${dish.maPhienBan}`, { method: 'DELETE', csrf: session.csrfToken });
                    await load(picker.value);
                  } catch (err) {
                    removeBtn.disabled = false;
                    feedback.textContent = err.message || 'Không bỏ được món.';
                  }
                };
                dishActions.append(removeBtn);
              }
            }
            const recipe = document.createElement('button'); recipe.type = 'button'; recipe.className = 'auth-secondary'; recipe.classList.add('meal-icon-action'); recipe.title = 'Công thức'; recipe.innerHTML = `<span class="meal-action-label">Công thức</span> ${icon('arrow', 'meal-action-label')} ${icon('book', 'meal-action-icon')}`; recipe.setAttribute('aria-label', `Xem công thức: ${dish.tenMon}`); recipe.onclick = () => showMealRecipe(root, meal, dish);
            dishActions.append(recipe);
            if (session?.csrfToken && dish.maMon) {
              const favBtn = document.createElement('button');
              favBtn.type = 'button';
              const isFav = favSet.has(dish.maMon);
              favBtn.className = 'dish-fav-inline' + (isFav ? ' is-fav' : '');
              favBtn.textContent = isFav ? '♥' : '♡';
              favBtn.setAttribute('aria-pressed', String(isFav));
              favBtn.setAttribute('aria-label', isFav ? `Bỏ yêu thích ${dish.tenMon}` : `Yêu thích ${dish.tenMon}`);
              favBtn.onclick = async () => {
                favBtn.disabled = true;
                try {
                  const res = await profileRequest(`/favorites/${dish.maMon}/toggle`, { method: 'POST', csrf: session.csrfToken });
                  favSet = new Set(res.favorites || []);
                  const nowFav = favSet.has(dish.maMon);
                  favBtn.classList.toggle('is-fav', nowFav);
                  favBtn.textContent = nowFav ? '♥' : '♡';
                  favBtn.setAttribute('aria-pressed', String(nowFav));
                  feedback.textContent = res.message || '';
                } catch { /* ignore */ } finally {
                  favBtn.disabled = false;
                }
              };
              dishActions.append(favBtn);
            }
            const dishHead = document.createElement('div');
            dishHead.className = 'menu-dish-head';
            dishHead.append(name);
            const rawDishCost = Number(dish.chiPhiChot ?? dish.giaDuKien ?? 0);
            if (rawDishCost > 0) {
              const costSpan = document.createElement('span');
              costSpan.className = 'meal-dish-cost';
              costSpan.textContent = formatVnd(rawDishCost);
              dishHead.append(costSpan);
            }
            bodyCol.append(dishHead, dishActions);
            row.append(img, bodyCol); card.append(row);
          }
          if (pantryAction || actionsFooter.childElementCount > 0) {
            const cardFooter = document.createElement('div');
            cardFooter.className = 'meal-card-footer';
            if (pantryAction) cardFooter.append(pantryAction);
            if (actionsFooter.childElementCount > 0) {
              const moreDetails = document.createElement('details');
              moreDetails.className = 'meal-more-menu';
              const moreSummary = document.createElement('summary');
              moreSummary.className = 'meal-more-trigger';
              moreSummary.textContent = '⋯ Tùy chọn bữa';
              const morePanel = document.createElement('div');
              morePanel.className = 'meal-more-panel';
              while (actionsFooter.firstChild) morePanel.append(actionsFooter.firstChild);
              moreDetails.append(moreSummary, morePanel);
              cardFooter.append(moreDetails);
            }
            card.append(cardFooter);
          }
        }
        section.append(card);
      }
      list.append(section);
    }
  }
  await load(initialStart);
  if (params.get('open') === 'plan' && data && !data.plan) {
    create();
  }
}

