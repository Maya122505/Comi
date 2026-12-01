import { arrangeDialog, formatFriendlyQuantity } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { authRequest, profileRequest, replaceRouteHash } from './api.js?v=20261130-back-navigation-v1';
import { draft, bindDraft } from './drafts.js?v=20261107-drafts';
import { enhanceSelect } from './custom-select.js?v=20261130-dropdown-label-fix-v1';
import { enhanceDatePicker } from './custom-datepicker.js?v=20261128-ux-audit';
import { icon } from './icons.js?v=20261125-optionA-v12';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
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
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(text, action, primary = false) { const el = node('button', text, primary ? 'auth-primary' : 'auth-secondary'); el.type = 'button'; el.onclick = action; return el; }
function input(label, type, name) {
  const wrap = node('label', label); const el = document.createElement('input'); el.type = type; el.name = name; el.required = true;
  el.addEventListener('input', () => el.setCustomValidity(''));
  el.addEventListener('invalid', () => {
    el.setCustomValidity('');
    if (name === 'tenDot' && !el.value.trim()) el.setCustomValidity('Vui lòng nhập tên đợt mua.');
    else if (name === 'tongThucChi') el.setCustomValidity(el.validity.badInput || el.validity.rangeUnderflow || el.validity.stepMismatch ? 'Tổng tiền phải là số nguyên lớn hơn hoặc bằng 0.' : 'Vui lòng nhập tổng tiền thực tế của đợt mua.');
    else if (name === 'ngayMuaThucTe') el.setCustomValidity(el.validity.valueMissing ? 'Vui lòng chọn ngày mua thực tế.' : 'Ngày mua thực tế không hợp lệ.');
    else if (el.validity.valueMissing) el.setCustomValidity(`Vui lòng nhập ${label.toLocaleLowerCase('vi')}.`);
  });
  wrap.append(el);
  if (type === 'date') enhanceDatePicker(el);
  return [wrap, el];
}
const vietnamToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
const expenseScope = batchId => `shopping-actual-${batchId}`;
const displayBatchName = name => {
  if (!name) return '';
  const legacy = name.match(/^Tuần\s+([0-9/]+)[–-]([0-9/]+)\s*[·•.]\s*(Đợt\s+\d+)/i);
  if (legacy) return legacy[3];
  const generated = name.match(/^(Đợt\s+\d+)\s*\(\d{1,2}\/\d{1,2}\/\d{4}\s*[-–]\s*\d{1,2}\/\d{1,2}\/\d{4}\)$/i);
  if (generated) return generated[1];
  return name.replace(/\s*[·•]\s*/g, ' - ');
};

export async function mountShopping(root, params = new URLSearchParams()) {
  let session, data, sequence = 0;
  const remindedBatches = new Set();
  let pantryToast;
  function remindPantry(batch) {
    if (batch.maDotMua === 'ALL' || batch.tongThucChi != null || remindedBatches.has(batch.maDotMua)) return;
    if (!batch.ingredients.some(item => item.trongTuLanh && !item.daCoSan && !item.daMua)) return;
    remindedBatches.add(batch.maDotMua);
    pantryToast?.remove();
    const toast = node('div', 'Nếu nguyên liệu trong Kho đã đủ cho chuyến này, chọn “Đã có đủ”.', 'comi-toast shopping-pantry-toast');
    toast.setAttribute('role', 'status');
    root.append(toast);
    pantryToast = toast;
    setTimeout(() => toast.remove(), 6000);
  }
  root.textContent = 'Đang tải danh sách đi chợ…';
  try { session = await authRequest('me'); }
  catch (error) { if (!root.isConnected) return; root.replaceChildren(node('p', error.message, 'auth-copy')); const link = node('a', 'Đăng nhập tại Hồ sơ', 'soft-link'); link.href = '#/profile'; root.append(link); return; }
  if (!root.isConnected) return;
  root.innerHTML = '<section class="card menu-toolbar shopping-topbar"><div class="shopping-week-controls"><label>Chọn tuần<input type="date" id="shopping-week" aria-label="Chọn ngày để xem các đợt đi chợ trong tuần"></label></div><button type="button" class="auth-primary" id="shopping-create">Tạo chuyến đi chợ</button></section><p id="shopping-message" class="workspace-notice" role="status" aria-live="polite"></p><div class="shopping-layout"><aside class="card shopping-batch-sidebar" aria-labelledby="shopping-batches-title" hidden><h2 id="shopping-batches-title">Các chuyến đi chợ</h2><p id="shopping-batch-count" class="auth-copy"></p><div class="shopping-batch-mobile"><span id="shopping-batch-label">Chọn chuyến đi chợ</span><select id="shopping-batch-select" aria-label="Chọn chuyến đi chợ"></select></div><div id="shopping-batches"></div></aside><div id="shopping-body"></div></div>';

  const picker = root.querySelector('#shopping-week'), body = root.querySelector('#shopping-body'), message = root.querySelector('#shopping-message'), create = root.querySelector('#shopping-create');
  const weekEatoutNote = node('p', undefined, 'shopping-week-eatout');
  weekEatoutNote.hidden = true;
  root.querySelector('.shopping-week-controls').append(weekEatoutNote);
  const batchPicker = root.querySelector('.shopping-batch-sidebar'); batchPicker.classList.remove('card');
  const mobileBatchPicker = root.querySelector('.shopping-batch-mobile');
  root.querySelector('.shopping-topbar').insertBefore(batchPicker, create);
  const batchChoices = root.querySelector('#shopping-batch-select');
  const api = (path, method = 'GET', payload) => profileRequest(`/shopping${path}`, { method, body: payload, csrf: session.csrfToken });
  const syncBatchPickerLabel = () => {
    const trigger = batchChoices.closest('.custom-select-wrapper')?.querySelector('.custom-select-trigger');
    if (!trigger) return;
    const selected = batchChoices.selectedOptions[0]?.textContent?.trim();
    trigger.setAttribute('aria-label', selected ? `Chọn chuyến đi chợ: ${selected}` : 'Chọn chuyến đi chợ');
  };
  let peopleCount = 1;
  profileRequest('/profile').then(p => { if (p?.soNguoiAn) peopleCount = Math.max(1, Number(p.soNguoiAn) || 1); }).catch(() => {});
  picker.onchange = () => load(picker.value); create.onclick = createDialog; batchChoices.onchange = event => detail(event.target.value === 'ALL' ? 'ALL' : Number(event.target.value));
  batchChoices.addEventListener('change', syncBatchPickerLabel);
  enhanceSelect(batchChoices);
  enhanceDatePicker(picker);
  async function load(start = '', selectedId = null, recordExpense = false) {
    pantryToast?.remove();
    weekEatoutNote.hidden = true;
    weekEatoutNote.replaceChildren();
    const request = ++sequence; data = null; create.disabled = true; body.textContent = 'Đang tải…'; message.textContent = ''; root.querySelector('#shopping-batches').replaceChildren(); root.querySelector('.shopping-batch-sidebar').hidden = true; root.querySelector('.shopping-layout').classList.remove('has-batches');
    try {
      const next = await api(`/week${start ? `?start=${encodeURIComponent(start)}` : ''}`);
      if (!root.isConnected || request !== sequence) return;
      data = next; picker.value = data.start;
      const weekEatout = BigInt(String(data.eatOutTotal || '0').split('.')[0]);
      if (weekEatout > 0n) {
        const link = node('a', 'Xem');
        link.href = '#/menu';
        link.setAttribute('aria-label', 'Xem khoản ăn ngoài trong Thực đơn');
        weekEatoutNote.append(node('span', `Ăn ngoài tuần này: ${money(weekEatout.toString())}`), link);
        weekEatoutNote.hidden = false;
      }
      draft('shopping-view').write({start:data.start,batchId:selectedId});
      renderList();
      if (selectedId === 'ALL' && data.batches.length >= 2) {
        await detail('ALL', false);
      } else {
        const selected = data.batches.find(b => b.maDotMua === selectedId);
        if (data.batches.length) await detail(selected?.maDotMua ?? data.batches[0].maDotMua, Boolean(selected && recordExpense));
        if (recordExpense && !selected) message.textContent = 'Không tìm thấy đợt mua trong tuần đã chọn.';
      }
      const pending=draft('shopping-create').read();if(data.plan&&pending?.meta&&pending.meta.plan===data.plan.maThucDon&&pending.meta.start===data.start&&!root.querySelector('dialog[open]'))createDialog();
    } catch (error) {
      if (!root.isConnected || request !== sequence) return;
      body.replaceChildren(node('p', error.message)); body.append(button('Thử lại', () => load(start, selectedId, recordExpense)));
    }
  }
  function renderList() {
    const list = root.querySelector('#shopping-batches');
    batchPicker.insertBefore(mobileBatchPicker, list);
    body.replaceChildren(); create.disabled = !data.plan || !data.unallocatedMeals.length;
    list.replaceChildren(); const choices = root.querySelector('#shopping-batch-select'); choices.replaceChildren();
    const hasBatches = data.batches.length > 0;
    root.querySelector('.shopping-batch-sidebar').hidden = !hasBatches;
    root.querySelector('.shopping-layout').classList.toggle('has-batches', hasBatches);
    root.querySelector('#shopping-batch-count').textContent = `${data.batches.length} đợt trong tuần`;
    if (!data.plan) { const card = node('section', undefined, 'card shopping-empty'); card.append(node('h2', 'Chưa có thực đơn cho tuần này'), node('p', 'Lưu thực đơn trước để Comi biết các bữa cần mua nguyên liệu.')); const link = node('a', 'Mở Thực đơn', 'soft-link'); link.href = '#/menu'; card.append(link); body.append(card); return; }
    if (!hasBatches) {
      const empty = node('section', undefined, 'card shopping-empty');
      const hint = create.disabled
        ? 'Tuần này chưa có bữa tự nấu cần mua nguyên liệu.'
        : 'Tạo chuyến đi chợ để gom nguyên liệu theo bữa.';
      empty.append(node('h2', 'Chưa có chuyến đi chợ'), node('p', hint));
      body.append(empty);
    }
    if (data.batches.length >= 2) {
      const allOpt = node('option', 'Tất cả các đợt'); allOpt.value = 'ALL'; choices.append(allOpt);
      const allCard = node('article', undefined, 'shopping-batch-option'); allCard.dataset.batchId = 'ALL';
      const allBtn = button('Tất cả các đợt', () => detail('ALL')); allBtn.setAttribute('aria-pressed', 'false'); allBtn.classList.add('shopping-batch-select-row');
      allCard.append(allBtn); list.append(allCard);
    }
    for (const batch of data.batches) {
      const option = node('option', displayBatchName(batch.tenDot)); option.value = batch.maDotMua; choices.append(option);
      const card = node('article', undefined, 'shopping-batch-option'); card.dataset.batchId = batch.maDotMua;
      const select = button(displayBatchName(batch.tenDot), () => detail(batch.maDotMua)); select.setAttribute('aria-pressed', 'false'); select.classList.add('shopping-batch-select-row');
      card.append(select); list.append(card);
    }
    choices._customSync?.();
    syncBatchPickerLabel();
  }

  function dialog(title) {
    const el = node('dialog', undefined, 'profile-dialog'); const form = document.createElement('form'); const feedback = node('p'); feedback.setAttribute('role', 'alert'); form.append(node('h2', title)); el.append(form); root.append(el); el.addEventListener('close', () => el.remove());
    const actions = node('div', undefined, 'editor-actions'); const cancel = button('Hủy', () => el.close()); const save = node('button', 'Lưu', 'auth-primary'); save.type = 'submit'; actions.append(cancel, save); el.addEventListener('cancel', event => { if (save.disabled) event.preventDefault(); });
    form.append(feedback, actions); const content = arrangeDialog(el); const close = form.querySelector('.student-dialog-close');
    return { el, form, content, feedback, actions, save, cancel, close };
  }
  function createDialog() {
    if (!data?.plan || !data.unallocatedMeals.length) return;
    const d = dialog('Tạo chuyến đi chợ'); const [nameWrap, name] = input('Tên chuyến đi chợ', 'text', 'tenDot'); name.maxLength = 200; name.readOnly = true;
    name.value = `Đợt ${data.batches.length + 1}`;
    const list = node('fieldset'); list.append(node('legend', 'Chọn các bữa cần mua nguyên liệu')); d.content.prepend(nameWrap, list); d.save.textContent = 'Tạo chuyến đi chợ';
    const draw = selected => { list.querySelectorAll('label').forEach(el => el.remove()); for (const meal of data.unallocatedMeals) { const label = node('label', undefined, 'shopping-meal'); const box = document.createElement('input'); box.type = 'checkbox'; box.value = meal.maBuaAn; box.checked = selected?.has(String(meal.maBuaAn)) || false; label.append(box, node('span', `${meal.date} · ${meals[meal.loaiBua]} · ${meal.dishes.join(', ')}`)); list.append(label); } };
    draw();
    d.form.onsubmit = async event => {
      event.preventDefault(); const selected = [...list.querySelectorAll('input:checked')].map(el => Number(el.value));
      if (!name.value.trim()) { name.setCustomValidity('Vui lòng nhập tên đợt mua.'); name.reportValidity(); return; }
      if (!selected.length) { d.feedback.textContent = 'Vui lòng chọn ít nhất một bữa để tạo đợt mua.'; return; }
      d.save.disabled = true; d.cancel.disabled = true; d.close.disabled = true; d.save.textContent = 'Đang tạo…'; d.feedback.textContent = '';
      try { const result = await api('/batches', 'POST', { maThucDon: data.plan.maThucDon, meals: selected }); savedDraft.clear();d.el.close(); await load(picker.value, result.maDotMua); message.textContent = result.message; }
      catch (error) { d.feedback.textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể tạo đợt mua. Vui lòng thử lại.' : error.message; if (error.status === 409) { try { data = await api(`/week?start=${data.start}`); draw(new Set(selected.map(String))); } catch { /* Keep entered name/date and existing meal selection for retry. */ } } }
      finally { d.save.disabled = false; d.cancel.disabled = false; d.close.disabled = false; d.save.textContent = 'Tạo chuyến đi chợ'; }
    };
    const savedDraft=bindDraft(d.form,'shopping-create',{meta:{start:data.start,plan:data.plan.maThucDon}});d.el.addEventListener('close',savedDraft.clear);
    d.el.showModal();
  }
  function mergeBatches(batches) {
    const byIng = new Map();
    const allMeals = [];
    for (const b of batches) {
      allMeals.push(...(b.meals || []));
      for (const item of b.ingredients || []) {
        const key = item.maNguyenLieu;
        if (!byIng.has(key)) {
          byIng.set(key, {
            ...item,
            sources: [...(item.sources || [])],
            _batchEntries: [{ batchId: b.maDotMua, item: { ...item } }],
          });
        } else {
          const acc = byIng.get(key);
          acc._batchEntries.push({ batchId: b.maDotMua, item: { ...item } });
          acc.sources.push(...(item.sources || []));
          const costA = BigInt(String(acc.thanhTienDuKien || '0').split('.')[0]);
          const costB = BigInt(String(item.thanhTienDuKien || '0').split('.')[0]);
          acc.thanhTienDuKien = (costA + costB).toString();
          if (acc.quantitySummary && item.quantitySummary && acc.quantitySummary.donVi === item.quantitySummary.donVi) {
            const sumQty = (parseFloat(acc.quantitySummary.soLuong) || 0) + (parseFloat(item.quantitySummary.soLuong) || 0);
            acc.quantitySummary = { soLuong: String(Math.round(sumQty * 1000) / 1000), donVi: acc.quantitySummary.donVi };
          } else {
            acc.quantitySummary = null;
          }
          acc.daCoSan = acc._batchEntries.every(e => e.item.daCoSan);
          acc.daMua = !acc.daCoSan && acc._batchEntries.every(e => e.item.daMua);
        }
      }
    }
    const ingredients = [...byIng.values()];
    const tongDuToan = ingredients
      .flatMap(i => i._batchEntries)
      .reduce((sum, e) => sum + BigInt(String(e.item.thanhTienDuKien || '0').split('.')[0]), 0n)
      .toString();
    const tongCanChiDuKien = ingredients
      .flatMap(i => i._batchEntries)
      .filter(e => !e.item.daCoSan)
      .reduce((sum, e) => sum + BigInt(String(e.item.thanhTienDuKien || '0').split('.')[0]), 0n)
      .toString();
    return {
      maDotMua: 'ALL',
      tenDot: 'Tất cả các đợt',
      ngayMuaThucTe: null,
      tongThucChi: null,
      tongDuToan,
      tongCanChiDuKien,
      meals: allMeals,
      ingredients,
      total: ingredients.length,
      done: ingredients.filter(i => i.daMua).length,
      available: ingredients.filter(i => i.daCoSan).length,
      needed: ingredients.filter(i => !i.daMua && !i.daCoSan).length,
    };
  }
  async function detail(id, recordExpense = false) {
    pantryToast?.remove();
    batchPicker.insertBefore(mobileBatchPicker, root.querySelector('#shopping-batches'));
    const request = ++sequence; body.textContent = 'Đang tải đợt mua…'; create.disabled = !data?.plan || !data.unallocatedMeals.length;
    const isAll = id === 'ALL';
    try {
      const batch = isAll
        ? mergeBatches(await Promise.all(data.batches.map(b => api(`/batches/${b.maDotMua}`))))
        : await api(`/batches/${id}`);
      if (!root.isConnected || request !== sequence) return;
      draft('shopping-view').write({start:data.start,batchId:id});
      body.replaceChildren(); root.querySelector('#shopping-batch-select').value = String(id);
      root.querySelector('#shopping-batch-select')._customSync?.();
      syncBatchPickerLabel();
      for (const option of root.querySelectorAll('[data-batch-id]')) { const selected = String(option.dataset.batchId) === String(id); option.dataset.selected = String(selected); option.querySelector('button').setAttribute('aria-pressed', String(selected)); }
      const summary = node('section', undefined, 'card shopping-detail-summary');
      summary.append(mobileBatchPicker);
      if (!isAll) {
        const heading = node('div', undefined, 'shopping-detail-heading');
        const expenseAction = button(batch.tongThucChi === null ? 'Ghi tiền đã chi' : 'Cập nhật chi tiêu', () => actualDialog(batch));
        heading.append(expenseAction);
        summary.append(heading);
      }
      const totals = node('dl', undefined, 'shopping-detail-amounts');
      const purchaseDate = node('div', undefined, 'shopping-purchase-date');
      if (isAll) {
        purchaseDate.append(node('dt', 'Phạm vi:'), node('dd', `Gộp ${data.batches.length} đợt trong tuần`));
      } else {
        purchaseDate.append(node('dt', 'Ngày mua:'), node('dd', batch.ngayMuaThucTe ? batch.ngayMuaThucTe.split('-').reverse().join('/') : 'Chưa ghi nhận'));
      }
      totals.append(purchaseDate);
      const allocation = node('ul'); allocation.id = 'shopping-allocated-meals';
      for (const meal of [...batch.meals].sort((a, b) => a.date.localeCompare(b.date) || Object.keys(meals).indexOf(a.loaiBua) - Object.keys(meals).indexOf(b.loaiBua))) allocation.append(node('li', `${meal.date.split('-').reverse().join('/')} · ${meals[meal.loaiBua]}`));
      const allocated = button(`Xem các bữa (${batch.meals.length})`, () => {
        const modal = node('dialog', undefined, 'profile-dialog shopping-meals-dialog');
        modal.append(node('h2', 'Các bữa đã phân bổ'), allocation);
        const close = button('Đóng', () => modal.close()); modal.append(close); root.append(modal);
        modal.onclose = () => modal.remove(); arrangeDialog(modal, { size: 'compact' }); modal.showModal();
      }); allocated.classList.add('shopping-allocation');
      const estimate = node('div', undefined, 'shopping-extra-estimate');
      const estimateValue=node('strong',money(batch.tongCanChiDuKien));estimateValue.id='shopping-extra-amount';estimateValue.setAttribute('role','status');
      const estimateMain = node('div', undefined, 'shopping-estimate-main');
      estimateMain.append(node('span', 'Dự toán tiền cần mua thêm:'), estimateValue);
      const estimateSub = node('p', undefined, 'auth-copy shopping-estimate-sub');
      const savingsPill = node('div', undefined, 'shopping-savings-pill');
      const splitBox = node('div', undefined, 'shopping-split-box');
      const syncEstimateSub = () => {
        const totalEst = BigInt(String(batch.tongDuToan || batch.tongCanChiDuKien || '0').split('.')[0]);
        const needEst = BigInt(String(batch.tongCanChiDuKien || '0').split('.')[0]);
        const availSaved = totalEst > needEst ? totalEst - needEst : 0n;
        const availCount = (batch.ingredients || []).filter(i => i.daCoSan).length;
        estimateSub.textContent = `Tổng dự toán ${batch.meals.length} bữa: ${money(totalEst.toString())}`;
        savingsPill.hidden = availSaved <= 0n && availCount === 0;
        if (!savingsPill.hidden) {
          savingsPill.textContent = `Tiết kiệm từ tủ lạnh & đồ sẵn: ${money(availSaved.toString())}`;
        }
        splitBox.replaceChildren();
        const hasActualSpend = batch.tongThucChi !== null && batch.tongThucChi !== undefined;
        const baseForSplit = hasActualSpend
          ? BigInt(String(batch.tongThucChi).split('.')[0])
          : needEst;
        if (peopleCount >= 2 && baseForSplit > 0n) {
          const perPerson = (baseForSplit / BigInt(peopleCount)).toString();
          const splitKind = hasActualSpend ? 'thực chi' : 'dự kiến';
          const splitText = node('span', `Chia ${peopleCount} người${hasActualSpend ? '' : ' (dự kiến)'}: ~${money(perPerson)}/người`, 'shopping-split-text');
          const copyBtn = button('Copy', async () => {
            const buyDate = batch.ngayMuaThucTe ? ` (${batch.ngayMuaThucTe.split('-').reverse().join('/')})` : '';
            const buyItems = (batch.ingredients || []).filter(i => !i.daCoSan).map(i => i.displayLabel || i.tenNguyenLieu);
            const mealNames = [...batch.meals]
              .sort((a, b) => a.date.localeCompare(b.date))
              .map(m => `${meals[m.loaiBua] || m.loaiBua} ${m.date.slice(8, 10)}/${m.date.slice(5, 7)}`);
            const msg = [
              `Đi chợ ${isAll ? batch.tenDot : displayBatchName(batch.tenDot)}${buyDate}`,
              mealNames.length ? `- Các bữa: ${mealNames.join(', ')}` : '',
              buyItems.length
                ? `- Cần mua (${buyItems.length}): ${buyItems.slice(0, 8).join(', ')}${buyItems.length > 8 ? `… (+${buyItems.length - 8})` : ''}`
                : '- Đã có sẵn nguyên liệu trong tủ lạnh',
              `- Tổng ${splitKind}: ${money(baseForSplit.toString())}`,
              `- Chia ${peopleCount} người: ~${money(perPerson)}/người`,
            ].filter(Boolean).join('\n');
            let copied = false;
            if (navigator.clipboard?.writeText) {
              try {
                await navigator.clipboard.writeText(msg);
                copied = true;
              } catch { /* fall back to execCommand */ }
            }
            if (!copied) {
              const ta = document.createElement('textarea');
              ta.value = msg;
              ta.setAttribute('readonly', '');
              ta.style.position = 'fixed';
              ta.style.opacity = '0';
              document.body.append(ta);
              ta.select();
              try { copied = document.execCommand('copy'); } catch { copied = false; }
              ta.remove();
            }
            copyBtn.textContent = copied ? 'Đã copy' : 'Không copy được';
          });
          copyBtn.classList.add('shopping-copy-split-btn');
          splitBox.append(splitText, copyBtn);
        }
        splitBox.hidden = splitBox.childElementCount === 0;
      };
      syncEstimateSub();
      estimate.append(estimateMain, estimateSub, savingsPill, splitBox);
      const context = node('div', undefined, 'shopping-batch-context'); context.append(totals, allocated); summary.append(estimate, context); body.append(summary);
      const checklist = node('section', undefined, 'card shopping-checklist');
      const checklistHeading = node('div', undefined, 'shopping-checklist-heading'); checklistHeading.append(node('h2', 'Danh sách nguyên liệu'));
      checklist.append(checklistHeading);
      const groupList = node('div', undefined, 'shopping-groups-grid'); checklist.append(groupList); body.append(checklist);
      const filters=node('div',undefined,'shopping-state-filters');filters.setAttribute('role','group');filters.setAttribute('aria-label','Lọc trạng thái nguyên liệu');checklist.insertBefore(filters,groupList);
      const emptyFilter=node('p',undefined,'auth-copy');emptyFilter.setAttribute('role','status');emptyFilter.hidden=true;checklist.insertBefore(emptyFilter,groupList);
      const filterOptions=[['NEEDED','Cần mua'],['AVAILABLE','Đã có đủ'],['PURCHASED','Đã mua'],['ALL','Tất cả']];
      let activeFilter='NEEDED';const filterButtons=new Map(), filterRows=[];
      function applyFilter(){
        for(const [key,label] of filterOptions){const count=filterRows.filter(row=>key==='ALL'||row.state()===key).length;const b=filterButtons.get(key);b.textContent=`${label} (${count})`;b.setAttribute('aria-pressed',String(key===activeFilter));}
        for(const row of filterRows)row.card.hidden=activeFilter!=='ALL'&&row.state()!==activeFilter;
        for(const items of sections.values())items.parentElement.hidden=![...items.children].some(card=>!card.hidden);
        const visible=filterRows.some(row=>!row.card.hidden);emptyFilter.hidden=visible;emptyFilter.textContent=activeFilter==='NEEDED'?'Không còn nguyên liệu nào ở trạng thái Cần mua.':'Không có nguyên liệu trong mục này.';
      }
      for(const [key,label] of filterOptions){const b=button(label,()=>{activeFilter=key;applyFilter();});filterButtons.set(key,b);filters.append(b);}
      const sections = new Map();
      for (const ingredient of [...batch.ingredients].sort((a,b) => (a.group?.name || '').localeCompare(b.group?.name || '', 'vi') || a.displayLabel.localeCompare(b.displayLabel, 'vi'))) {
        const groupKey = ingredient.group?.id ?? 'other';
        if (!sections.has(groupKey)) {
          const section = node('details', undefined, 'shopping-ingredient-group'); section.open = true;
          const toggle = node('summary'); toggle.append(node('h3', ingredient.group?.name || 'Nguyên liệu khác'));
          const items = node('div', undefined, 'shopping-group-items'); section.append(toggle, items); sections.set(groupKey, items); groupList.append(section);
        }
        const card = node('article', undefined, 'shopping-ingredient'); const row = node('div', undefined, 'shopping-item-row'); const label = node('label', undefined, 'shopping-check'); const box = document.createElement('select'); box.className = 'shopping-ingredient-state'; box.dataset.ingredient = ingredient.maNguyenLieu; box.setAttribute('aria-label', `Trạng thái: ${ingredient.displayLabel}`);
        for (const [value, text] of [['NEEDED','Cần mua'],['AVAILABLE','Đã có đủ'],['PURCHASED','Đã mua']]) { const option = node('option', text); option.value = value; box.append(option); }
        const currentState = () => ingredient.daCoSan ? 'AVAILABLE' : ingredient.daMua ? 'PURCHASED' : 'NEEDED'; box.value = currentState(); filterRows.push({card,state:currentState});
        label.classList.add('shopping-ingredient-name'); label.append(node('strong', ingredient.displayLabel));
        if (ingredient.trongTuLanh) {
          label.append(node('span', 'Trong tủ lạnh', 'shopping-pantry-badge'));
        }
        const head = node('div', undefined, 'shopping-item-head');
        const rawCost = Number(ingredient.thanhTienDuKien || 0);
        head.append(label);
        if (rawCost > 0) {
          head.append(node('span', money(ingredient.thanhTienDuKien), 'shopping-item-cost'));
        }
        const meta = node('div', undefined, 'shopping-item-meta');
        const actionGroup = node('div', undefined, 'shopping-item-actions');
        meta.append(actionGroup);
        row.append(head, meta);
        if (session?.csrfToken && ingredient.maNguyenLieu && !ingredient.trongTuLanh) {
          const toPantryBtn = button('+ Tủ lạnh', async () => {
            toPantryBtn.disabled = true;
            try {
              await profileRequest('/pantry', { method: 'PUT', body: { maNguyenLieu: ingredient.maNguyenLieu }, csrf: session.csrfToken });
              ingredient.trongTuLanh = true;
              toPantryBtn.remove();
              if (!label.querySelector('.shopping-pantry-badge')) {
                label.append(node('span', 'Trong tủ lạnh', 'shopping-pantry-badge'));
              }
              message.textContent = `Đã cất ${ingredient.displayLabel} vào tủ lạnh!`;
            } catch {
              toPantryBtn.disabled = false;
            }
          });
          toPantryBtn.classList.add('shopping-to-pantry-btn', 'shopping-inline-kho-btn');
          label.append(toPantryBtn);
        }
        actionGroup.append(box);
        card.append(row);
        enhanceSelect(box);
        if (ingredient.isAggregateLabel) card.append(node('p', 'Đây là nhãn tổng hợp. Kiểm tra từng tên nguyên liệu trong chi tiết trước khi mua.', 'auth-copy'));
        const uniqueMeals = new Set(ingredient.sources.map(s => `${s.ngayAn}:${s.loaiBua}`));
        const batchMult = ingredient.sources.reduce((mx, source) => Math.max(mx, Number(source.heSoNauGop || 1)), 1);
        if (batchMult > 1) {
          const batchTag = node('span', undefined, 'shopping-batch-tag');
          batchTag.innerHTML = `${icon('repeat')}<span>×${batchMult} ghép bữa</span>`;
          batchTag.title = `Bữa ăn được ghép bữa cho ${batchMult} bữa — định lượng đã nhân ×${batchMult}`;
          label.append(batchTag);
        }
        const sources = node('details');
        sources.append(node('summary', uniqueMeals.size >= 2 ? `Chi tiết theo món/bữa (${uniqueMeals.size} bữa)` : 'Chi tiết theo món/bữa'));
        for (const source of ingredient.sources) {
          const d = source.ngayAn.includes('-') ? source.ngayAn.split('-').reverse().slice(0, 2).join('/') : source.ngayAn;
          const meal = meals[source.loaiBua] || source.loaiBua;
          const qtyText = formatFriendlyQuantity(source.soLuongChot, source.kyHieuDonViChot);
          const isDiffName = ingredient.isAggregateLabel && source.tenNguyenLieuChot.toLowerCase() !== ingredient.displayLabel.toLowerCase();
          const p = node('p', undefined, 'shopping-source');
          p.append(node('strong', `${meal} ${d}`), ` · ${source.tenMon}${isDiffName ? ` (${source.tenNguyenLieuChot})` : ''}: `, node('strong', qtyText));
          sources.append(p);
        }
        meta.prepend(sources);
        const feedback = node('p'); feedback.setAttribute('role', 'alert'); card.append(feedback); sections.get(groupKey).append(card);
        box.onchange = async () => {
          const old = currentState(); box.disabled = true; box._customSync?.(); feedback.textContent = '';
          try {
            const payload = { daMua: box.value === 'PURCHASED', daCoSan: box.value === 'AVAILABLE' };
            if (isAll) {
              const results = await Promise.all(ingredient._batchEntries.map(e => api(`/batches/${e.batchId}/ingredients/${ingredient.maNguyenLieu}`, 'PUT', payload)));
              results.forEach((res, idx) => { ingredient._batchEntries[idx].item.daMua = res.daMua; ingredient._batchEntries[idx].item.daCoSan = res.daCoSan; });
              ingredient.daCoSan = ingredient._batchEntries.every(e => e.item.daCoSan);
              ingredient.daMua = !ingredient.daCoSan && ingredient._batchEntries.every(e => e.item.daMua);
              batch.tongCanChiDuKien = batch.ingredients.flatMap(i => i._batchEntries).filter(e => !e.item.daCoSan).reduce((sum, e) => sum + BigInt(String(e.item.thanhTienDuKien || '0').split('.')[0]), 0n).toString();
            } else {
              const result = await api(`/batches/${id}/ingredients/${ingredient.maNguyenLieu}`, 'PUT', payload);
              batch.done += Number(result.daMua) - Number(ingredient.daMua); batch.available += Number(result.daCoSan) - Number(ingredient.daCoSan);
              ingredient.daMua = result.daMua; ingredient.daCoSan = result.daCoSan; batch.needed = batch.total - batch.done - batch.available;
              batch.tongCanChiDuKien = batch.ingredients.filter(item => !item.daCoSan).reduce((sum, item) => sum + BigInt(String(item.thanhTienDuKien).split('.')[0]), 0n).toString();
            }
            estimateValue.textContent = money(batch.tongCanChiDuKien);
            syncEstimateSub();
            const wasFocused = document.activeElement === box || box.closest('.custom-select-wrapper')?.contains(document.activeElement);
            applyFilter();
            if (card.hidden && wasFocused) filterButtons.get(activeFilter).focus();
          } catch (error) { box.value = old; box._customSync?.(); feedback.textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể cập nhật trạng thái nguyên liệu. Vui lòng thử lại.' : error.message; }
          finally {
            box.disabled = false;
            box._customSync?.();
          }
        };
      }
      applyFilter();
      if (!recordExpense) remindPantry(batch);
      if (!isAll) {
        const legacyDraft = draft('shopping-actual');
        const savedExpense = draft(expenseScope(id));
        const previousExpense = legacyDraft.read();
        if (previousExpense?.meta?.batch === id) {
          if (!savedExpense.read()) savedExpense.write(previousExpense);
          legacyDraft.clear();
        }
        if (((recordExpense && batch.tongThucChi === null) || savedExpense.read()) && !root.querySelector('dialog[open]')) actualDialog(batch);
        if (recordExpense && location.hash.startsWith('#/shopping?')) replaceRouteHash('#/shopping');
      }
    } catch (error) { if (!root.isConnected || request !== sequence) return; body.replaceChildren(node('p', error.message), button('Thử lại', () => detail(id, recordExpense)), button('Về danh sách', () => load(picker.value))); }
  }
  function actualDialog(batch) {
    const d = dialog(batch.tongThucChi === null ? 'Ghi nhận tổng tiền' : 'Cập nhật tổng tiền'); const [amountWrap, amount] = input('Tổng tiền thực tế (VNĐ)', 'number', 'tongThucChi'); amount.min = '0'; amount.step = '1'; amount.value = batch.tongThucChi === null ? '' : String(batch.tongThucChi).split('.')[0];
    const [dateWrap, date] = input('Ngày mua', 'date', 'ngayMuaThucTe'); date.max = vietnamToday(); date.value = batch.ngayMuaThucTe || ''; d.content.prepend(node('p', displayBatchName(batch.tenDot)), amountWrap, dateWrap);
    d.form.onsubmit = async event => { event.preventDefault(); d.save.disabled = true; d.cancel.disabled = true; d.close.disabled = true; d.save.textContent = 'Đang lưu…'; d.feedback.textContent = ''; try { await api(`/batches/${batch.maDotMua}/actual`, 'PUT', { tongThucChi: amount.value, ngayMuaThucTe: date.value }); savedDraft.clear();d.el.close(); const notice = batch.tongThucChi === null ? 'Ghi nhận tổng tiền thành công!' : 'Cập nhật thành công!'; await load(picker.value, batch.maDotMua); message.textContent = notice; } catch (error) { d.feedback.textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể lưu tổng tiền. Vui lòng thử lại.' : error.message; } finally { d.save.disabled = false; d.cancel.disabled = false; d.close.disabled = false; d.save.textContent = 'Lưu'; } };
    const savedDraft=bindDraft(d.form,expenseScope(batch.maDotMua),{meta:{batch:batch.maDotMua}});d.el.addEventListener('close',savedDraft.clear);
    d.el.showModal();
  }
  const previous = draft('shopping-view').read();
  const start = params.get('start'), batch = Number(params.get('batch'));
  if (/^\d{4}-\d{2}-\d{2}$/.test(start ?? '') && Number.isSafeInteger(batch) && batch > 0) await load(start, batch, true);
  else await load(previous?.start || '', previous?.batchId || null);
}
