import { authRequest, profileRequest } from './api.js';
import { mountPlanning } from './planning.js';
const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const money = (value) => `${new Intl.NumberFormat('vi-VN').format(BigInt(String(value).split('.')[0]))} VNĐ`;
const dateName = (date) => new Intl.DateTimeFormat('vi-VN', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' }).format(new Date(`${date}T00:00:00Z`));
export async function mountMenus(root, initialStart = '', savedNotice = '') {
  let session, data, tab = 'day', day, sequence = 0;
  const pendingCooked = new Set(), pendingFavorites = new Set();
  root.innerHTML = '<p role="status">Đang tải thực đơn…</p>';
  try { session = await authRequest('me'); }
  catch (error) {
    if (!root.isConnected) return;
    root.innerHTML = '<section class="card"><p role="alert"></p><a class="soft-link" href="#/profile">Đăng nhập tại Hồ sơ</a></section>';
    root.querySelector('p').textContent = error.message;
    return;
  }
  if (!root.isConnected) return;
  root.innerHTML = '<section class="card menu-toolbar"><label>Chọn ngày trong tuần<input type="date" id="menu-week"></label><p class="auth-copy" id="menu-period" role="status"></p><button type="button" class="auth-primary" id="menu-create">Tạo thực đơn</button><div class="menu-tabs"><button type="button" class="auth-secondary" data-tab="day">Theo ngày</button><button type="button" class="auth-secondary" data-tab="week">Tổng quan tuần</button></div><p id="menu-message" role="status" aria-live="polite"></p></section><div id="menu-body"></div>';
  const proposalLink = document.createElement('a'); proposalLink.href = '#/dishes'; proposalLink.className = 'soft-link'; proposalLink.textContent = 'Đề xuất món mới'; root.querySelector('.menu-toolbar').append(proposalLink);
  const picker = root.querySelector('#menu-week'), body = root.querySelector('#menu-body'), feedback = root.querySelector('#menu-message');
  const create = () => { ++sequence; mountPlanning(root, { session, start: picker.value, onCancel: () => mountMenus(root, picker.value), onSaved: (start) => mountMenus(root, start, 'Lưu thực đơn tuần thành công!') }); };
  root.querySelector('#menu-create').onclick = create;
  picker.onchange = () => load(picker.value);
  root.querySelectorAll('[data-tab]').forEach(button => { button.onclick = () => { tab = button.dataset.tab; render(); }; });
  async function load(start = '') {
    const request = ++sequence; body.innerHTML = '<p role="status">Đang tải thực đơn…</p>'; feedback.textContent = '';
    data = null;
    root.querySelector('#menu-period').textContent = 'Đang tải tuần…';
    root.querySelector('#menu-create').disabled = true;
    root.querySelectorAll('[data-tab]').forEach(button => { button.disabled = true; });
    try {
      const next = await profileRequest(`/menus/week${start ? `?start=${encodeURIComponent(start)}` : ''}`);
      if (!root.isConnected || request !== sequence) return;
      data = next; picker.value = data.start; root.querySelector('#menu-create').disabled = Boolean(data.plan);
      root.querySelector('#menu-period').textContent = `Tuần từ ${data.start} đến ${data.end}`;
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
    root.querySelectorAll('[data-tab]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.tab === tab)));
    body.replaceChildren();
    if (!data.plan) {
      body.innerHTML = '<section class="card"><h2>Bạn chưa có thực đơn cho tuần này.</h2><p class="auth-copy">Bạn có thể chọn tuần khác để xem.</p><button type="button" class="auth-primary">Tạo thực đơn</button></section>';
      body.querySelector('button').onclick = create;
      return;
    }
    const summary = document.createElement('section'); summary.className = 'card menu-summary';
    summary.textContent = `Ngân sách đã chốt: ${money(data.plan.nganSachChot)} · Dự toán: ${money(data.plan.tongDuToan)} · Chênh lệch: ${money(data.plan.chenhLech)}`; body.append(summary);
    const days = document.createElement('div'); days.className = 'menu-day-picker';
    for (const one of data.days) {
      const button = document.createElement('button'); button.type = 'button'; button.className = 'auth-secondary'; button.textContent = dateName(one.date); button.dataset.date = one.date; button.setAttribute('aria-pressed', String(one.date === day && tab === 'day'));
      button.onclick = () => { day = one.date; tab = 'day'; render(); }; days.append(button);
    }
    body.append(days);
    const list = document.createElement('div'); list.className = 'menu-day-list'; body.append(list);
    for (const one of data.days.filter(x => tab === 'week' || x.date === day)) {
      const section = document.createElement('section'); section.className = 'menu-day';
      const heading = document.createElement('h2'); heading.textContent = dateName(one.date); section.append(heading);
      for (const [kind, title] of Object.entries(mealNames)) {
        const card = document.createElement('article'); card.className = 'card meal-card'; const meal = one.meals.find(x => x.loaiBua === kind);
        const h3 = document.createElement('h3'); h3.textContent = title; card.append(h3);
        if (!meal) { const p = document.createElement('p'); p.textContent = 'Không'; card.append(p); }
        else {
          const label = document.createElement('label'); label.className = 'auth-checkbox'; const checkbox = document.createElement('input'); checkbox.type = 'checkbox'; checkbox.checked = meal.daNau; checkbox.dataset.cooked = meal.maBuaAn;
          checkbox.disabled = pendingCooked.has(meal.maBuaAn);
          label.append(checkbox, document.createTextNode('Đã nấu')); card.append(label);
          checkbox.onchange = async () => {
            const next = checkbox.checked, actionSequence = sequence; checkbox.checked = meal.daNau;
            if (pendingCooked.has(meal.maBuaAn)) return;
            pendingCooked.add(meal.maBuaAn); checkbox.disabled = true; feedback.textContent = 'Đang lưu…';
            try { const saved = await profileRequest(`/meals/${meal.maBuaAn}/cooked`, { method: 'PUT', body: { daNau: next }, csrf: session.csrfToken }); if (!root.isConnected || actionSequence !== sequence || !data) return; meal.daNau = saved.daNau; feedback.textContent = 'Đã lưu trạng thái bữa ăn.'; }
            catch { if (root.isConnected && actionSequence === sequence) feedback.textContent = 'Chưa thể cập nhật trạng thái bữa ăn. Vui lòng thử lại.'; }
            finally { pendingCooked.delete(meal.maBuaAn); if (root.isConnected && actionSequence === sequence && data) render(); }
          };
          for (const dish of meal.dishes) {
            const row = document.createElement('div'); row.className = 'menu-dish';
            const name = document.createElement('strong'); name.textContent = dish.tenMon;
            const type = document.createElement('span'); type.className = 'auth-copy'; type.textContent = `${dish.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'} · ${money(dish.chiPhiChot)}`;
            const recipe = document.createElement('button'); recipe.type = 'button'; recipe.className = 'auth-secondary'; recipe.textContent = 'Xem công thức'; recipe.onclick = () => showRecipe(dish.maMonTrongBua);
            const heart = document.createElement('button'); heart.type = 'button'; heart.className = 'auth-secondary favorite-button'; heart.dataset.dish = dish.maMon; heart.setAttribute('aria-label', `Yêu thích ${dish.tenMon}`); heart.setAttribute('aria-pressed', String(dish.yeuThich)); heart.textContent = dish.yeuThich ? '♥' : '♡';
            heart.disabled = pendingFavorites.has(dish.maMon);
            heart.onclick = async () => {
              if (pendingFavorites.has(dish.maMon)) return;
              const actionSequence = sequence; pendingFavorites.add(dish.maMon);
              const all = [...root.querySelectorAll('[data-dish]')].filter(x => x.dataset.dish === String(dish.maMon)); all.forEach(x => { x.disabled = true; });
              try {
                const saved = await profileRequest(`/dishes/${dish.maMon}/favorite`, { method: 'PUT', body: { yeuThich: !dish.yeuThich }, csrf: session.csrfToken });
                if (!root.isConnected || actionSequence !== sequence || !data) return;
                data.days.forEach(x => x.meals.forEach(m => m.dishes.filter(d => d.maMon === dish.maMon).forEach(d => { d.yeuThich = saved.yeuThich; })));
                all.forEach(x => { x.textContent = saved.yeuThich ? '♥' : '♡'; x.setAttribute('aria-pressed', String(saved.yeuThich)); }); feedback.textContent = 'Đã cập nhật món yêu thích.';
              } catch { if (root.isConnected && actionSequence === sequence) feedback.textContent = 'Chưa thể cập nhật món yêu thích. Vui lòng thử lại.'; }
              finally { pendingFavorites.delete(dish.maMon); if (root.isConnected && actionSequence === sequence && data) render(); }
            };
            row.append(name, type, recipe, heart); card.append(row);
          }
        }
        section.append(card);
      }
      list.append(section);
    }
  }
  async function showRecipe(id) {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog recipe-dialog';
    dialog.innerHTML = '<h2>Chi tiết công thức</h2><div class="recipe-body" role="status">Đang tải công thức…</div><button type="button" class="auth-secondary">Đóng</button>';
    dialog.setAttribute('aria-label', 'Chi tiết công thức'); root.append(dialog); dialog.showModal();
    dialog.querySelector('button').onclick = () => dialog.close(); dialog.onclose = () => dialog.remove();
    async function fetchRecipe() {
      const panel = dialog.querySelector('.recipe-body');
      try {
        const recipe = await profileRequest(`/menu-items/${id}/recipe`); if (!dialog.isConnected) return;
        panel.replaceChildren(); const heading = document.createElement('h3'); heading.textContent = `${recipe.tenMon} · ${recipe.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'}`; panel.append(heading);
        const ingredients = document.createElement('ul'); recipe.ingredients.forEach(item => { const li = document.createElement('li'); li.textContent = `${item.tenNguyenLieu}: ${item.soLuong} ${item.donVi}`; ingredients.append(li); }); panel.append(ingredients);
        const tools = document.createElement('p'); tools.textContent = `Dụng cụ: ${recipe.tools.join(', ')}`; const steps = document.createElement('p'); steps.className = 'recipe-steps'; steps.textContent = recipe.huongDanCheBien; panel.append(tools, steps);
      } catch {
        panel.innerHTML = '<p role="alert">Chưa thể tải công thức. Vui lòng thử lại.</p><button type="button" class="auth-secondary">Thử lại</button>'; panel.querySelector('button').onclick = fetchRecipe;
      }
    }
    fetchRecipe();
  }
  await load(initialStart);
}
