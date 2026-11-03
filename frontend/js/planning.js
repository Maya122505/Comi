import { profileRequest } from './api.js';
const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const money = (value) => `${new Intl.NumberFormat('vi-VN').format(BigInt(String(value).split('.')[0]))} VNĐ`;
const dayName = (date) => new Intl.DateTimeFormat('vi-VN', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' }).format(new Date(`${date}T00:00:00Z`));
export async function mountPlanning(root, { session, start, onSaved, onCancel }) {
  let profile, calendar, model = null, sequence = 0;
  const chosen = new Map();
  root.innerHTML = '<p role="status">Đang tải điều kiện lập thực đơn…</p>';
  try { [profile, calendar] = await Promise.all([profileRequest('/profile'), profileRequest(`/calendar/week${start ? `?start=${encodeURIComponent(start)}` : ''}`)]); }
  catch (error) {
    if (!root.isConnected) return;
    root.innerHTML = '<section class="card"><p role="alert"></p><button class="auth-secondary" type="button">Quay lại</button></section>'; root.querySelector('p').textContent = error.message; root.querySelector('button').onclick = onCancel; return;
  }
  if (!root.isConnected) return;
  if (!profile.complete) {
    const missing = [];
    if (profile.nganSachTuan == null) missing.push('ngân sách mua thực phẩm');
    if (!profile.dungCu.length) missing.push('dụng cụ nấu nướng');
    if (!profile.cheDoAn) missing.push('chế độ ăn');
    if (profile.cheDoAn === 'CHAY_LINH_HOAT' && !profile.ngayAnChay.length) missing.push('ngày ăn chay');
    root.innerHTML = '<section class="card"><h2>Hồ sơ chưa đủ thông tin để lập thực đơn</h2><p id="planning-missing"></p><a class="soft-link" href="#/profile">Cập nhật hồ sơ</a></section>';
    root.querySelector('#planning-missing').textContent = missing.length ? `Thông tin còn thiếu: ${missing.join(', ')}.` : 'Vui lòng kiểm tra lại hồ sơ ăn uống.';
    return;
  }
  function renderConfig() {
    if (!root.isConnected) return;
    root.innerHTML = '<section class="card planner"><h2>Tạo thực đơn cho một người</h2><label>Chọn ngày trong tuần<input id="planning-week" type="date"></label><p id="planning-profile"></p><p class="auth-copy">Chọn các bữa tự nấu. Mỗi bữa được chọn có ít nhất 1 món; bạn có thể đặt số món khác nhau.</p><div id="planning-days"></div><p id="planning-feedback" role="alert" aria-live="polite"></p><div class="editor-actions"><button type="button" class="auth-secondary" id="planning-cancel">Hủy</button><button type="button" class="auth-primary" id="planning-generate">Tạo thực đơn</button></div></section>';
    root.querySelector('#planning-profile').textContent = `Ngân sách tuần: ${money(profile.nganSachTuan)} · ${profile.cheDoAn === 'AN_MAN' ? 'Ăn mặn' : profile.cheDoAn === 'CHAY_TRUONG' ? 'Ăn chay trường' : 'Ăn chay linh hoạt'}`;
    const picker = root.querySelector('#planning-week'); picker.value = calendar.start;
    picker.onchange = async () => {
      const version = ++sequence; const button = root.querySelector('#planning-generate'); button.disabled = true;
      try { const next = await profileRequest(`/calendar/week?start=${encodeURIComponent(picker.value)}`); if (!root.isConnected || version !== sequence) return; if (next.start !== calendar.start) chosen.clear(); calendar = next; renderConfig(); }
      catch (error) { if (root.isConnected && version === sequence) { root.querySelector('#planning-feedback').textContent = error.message; button.disabled = false; } }
    };
    for (const day of calendar.days) {
      const group = document.createElement('section'); group.className = 'planning-day';
      const heading = document.createElement('h3'); heading.textContent = `${dayName(day.date)}${profile.cheDoAn === 'CHAY_TRUONG' || profile.ngayAnChay.includes(day.date) ? ' · Ăn chay' : ''}`; group.append(heading);
      const lunar = document.createElement('small'); lunar.className = 'auth-copy'; lunar.textContent = day.lunar ? `Âm lịch ${day.lunar.day}/${day.lunar.month}${day.lunar.leap ? ' nhuận' : ''}` : 'Âm lịch ngoài miền hỗ trợ'; group.append(lunar);
      for (const [kind, name] of Object.entries(mealNames)) {
        const key = `${day.date}:${kind}`; const row = document.createElement('div'); row.className = 'planning-meal';
        const label = document.createElement('label'); const check = document.createElement('input'); check.type = 'checkbox'; check.dataset.meal = key; check.checked = chosen.has(key); label.append(check, document.createTextNode(name));
        const countLabel = document.createElement('label'); countLabel.append(document.createTextNode('Số món'));
        const count = document.createElement('input'); count.type = 'number'; count.min = '1'; count.step = '1'; count.inputMode = 'numeric'; count.value = chosen.get(key) || '1'; count.disabled = !check.checked; count.dataset.count = key; count.setAttribute('aria-label', `Số món ${name} ${dayName(day.date)}`); countLabel.append(count);
        check.onchange = () => { count.disabled = !check.checked; if (check.checked) chosen.set(key, count.value); else chosen.delete(key); };
        count.oninput = () => { if (check.checked) chosen.set(key, count.value); };
        row.append(label, countLabel); group.append(row);
      }
      root.querySelector('#planning-days').append(group);
    }
    root.scrollIntoView({ block: 'start' });
    root.querySelector('#planning-cancel').onclick = onCancel;
    root.querySelector('#planning-generate').onclick = async (event) => {
      const feedback = root.querySelector('#planning-feedback');
      if (!chosen.size) { feedback.textContent = 'Vui lòng chọn ít nhất một bữa tự nấu.'; return; }
      const meals = [];
      for (const [key, value] of chosen) {
        if (!/^[0-9]+$/.test(value) || BigInt(value) < 1n) { feedback.textContent = 'Số món của mỗi bữa phải là số nguyên từ 1 trở lên.'; return; }
        const [date, kind] = key.split(':');
        // Emit a validated integer literal instead of converting through a lossy JS Number.
        meals.push(`{"date":${JSON.stringify(date)},"loaiBua":${JSON.stringify(kind)},"count":${BigInt(value).toString()}}`);
      }
      const payload = `{"start":${JSON.stringify(calendar.start)},"meals":[${meals.join(',')}]}`;
      const button = event.currentTarget; button.disabled = true; picker.disabled = true; feedback.textContent = 'Đang tạo thực đơn…';
      try { model = await profileRequest('/planning/preview', { method: 'POST', body: payload, csrf: session.csrfToken }); renderPreview(); }
      catch (error) { if (root.isConnected) { feedback.textContent = error.message; button.disabled = false; picker.disabled = false; } }
    };
  }
  function renderPreview() {
    if (!root.isConnected) return;
    root.innerHTML = '<section class="card planner"><h2>Xem trước thực đơn</h2><p class="preview-budget"></p><div id="preview-meals"></div><p id="planning-feedback" role="alert" aria-live="polite"></p><div class="editor-actions"><button type="button" class="auth-secondary" id="preview-cancel">Hủy</button><button type="button" class="auth-secondary" id="preview-edit">Điều chỉnh</button><button type="button" class="auth-primary" id="preview-save">Lưu</button></div></section>';
    root.querySelector('.preview-budget').textContent = `Ngân sách: ${money(model.nganSach)} · Dự toán: ${money(model.tongDuToan)} · Chênh lệch: ${money(model.chenhLech)}`;
    model.meals.forEach((meal, mealIndex) => {
      const card = document.createElement('section'); card.className = 'meal-card'; const heading = document.createElement('h3'); heading.textContent = `${dayName(meal.date)} · ${mealNames[meal.loaiBua]} · ${meal.count} món`; card.append(heading);
      meal.dishes.forEach((dish, slotIndex) => {
        const row = document.createElement('div'); row.className = 'menu-dish'; const text = document.createElement('strong'); text.textContent = dish.tenMon;
        const cost = document.createElement('span'); cost.textContent = `${dish.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'} · ${money(dish.chiPhi)}`;
        const button = document.createElement('button'); button.type = 'button'; button.className = 'auth-secondary'; button.textContent = 'Đổi món'; button.dataset.swap = `${mealIndex}:${slotIndex}`; button.onclick = () => chooseReplacement(mealIndex, slotIndex);
        row.append(text, cost, button); card.append(row);
      });
      root.querySelector('#preview-meals').append(card);
    });
    root.scrollIntoView({ block: 'start' });
    root.querySelector('#preview-cancel').onclick = onCancel;
    root.querySelector('#preview-edit').onclick = () => { model = null; renderConfig(); };
    root.querySelector('#preview-save').onclick = confirmDialog;
  }
  function chooseReplacement(mealIndex, slotIndex) {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog'; dialog.innerHTML = '<h2>Chọn món thay thế</h2><div class="replacement-choices" role="status">Đang tải…</div><p role="alert" class="replace-error"></p><button type="button" class="auth-secondary">Đóng</button>';
    dialog.setAttribute('aria-label', 'Chọn món thay thế'); root.append(dialog); dialog.showModal(); dialog.querySelector('button').onclick = () => dialog.close(); dialog.onclose = () => dialog.remove();
    async function fetchOptions() {
      const panel = dialog.querySelector('.replacement-choices');
      try {
        const data = await profileRequest('/planning/alternatives', { method: 'POST', body: { proof: model.proof, mealIndex, slotIndex }, csrf: session.csrfToken }); if (!dialog.isConnected) return; panel.replaceChildren();
        if (!data.choices.length) panel.textContent = 'Chưa có món thay thế đáp ứng các điều kiện của kế hoạch.';
        for (const dish of data.choices) {
          const button = document.createElement('button'); button.type = 'button'; button.className = 'auth-secondary'; button.textContent = `${dish.tenMon} · ${money(dish.chiPhi)}`;
          button.onclick = async () => {
            const buttons = dialog.querySelectorAll('button'); buttons.forEach(x => { x.disabled = true; });
            try { model = await profileRequest('/planning/swap', { method: 'POST', body: { proof: model.proof, mealIndex, slotIndex, maPhienBan: dish.maPhienBan }, csrf: session.csrfToken }); dialog.close(); renderPreview(); }
            catch (error) { dialog.querySelector('.replace-error').textContent = error.message; buttons.forEach(x => { x.disabled = false; }); }
          }; panel.append(button);
        }
      } catch (error) {
        panel.textContent = error.message; const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại'; retry.onclick = fetchOptions; panel.append(retry);
      }
    }
    fetchOptions();
  }
  function confirmDialog() {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog'; dialog.setAttribute('aria-label', 'Xác nhận lưu thực đơn');
    dialog.innerHTML = '<h2>Xác nhận lưu thực đơn</h2><p>Sau khi xác nhận, thực đơn và dự toán của kế hoạch này sẽ được giữ nguyên. Bạn có muốn lưu?</p><p class="confirm-error" role="alert"></p><div class="editor-actions"><button type="button" class="auth-secondary" id="confirm-back">Quay lại</button><button type="button" class="auth-primary" id="confirm-save">Xác nhận</button></div>';
    root.append(dialog); dialog.showModal(); dialog.onclose = () => dialog.remove(); dialog.querySelector('#confirm-back').onclick = () => dialog.close();
    let saving = false; dialog.oncancel = (event) => { if (saving) event.preventDefault(); };
    dialog.querySelector('#confirm-save').onclick = async () => {
      if (saving) return; saving = true; const buttons = dialog.querySelectorAll('button'); buttons.forEach(x => { x.disabled = true; }); dialog.querySelector('.confirm-error').textContent = 'Đang lưu…';
      try { const saved = await profileRequest('/planning/confirm', { method: 'POST', body: { proof: model.proof }, csrf: session.csrfToken }); dialog.close(); if (root.isConnected) onSaved(saved.start); }
      catch (error) { dialog.querySelector('.confirm-error').textContent = error.status === 0 || error.status >= 500 ? 'Chưa thể lưu thực đơn. Vui lòng thử lại.' : error.message; buttons.forEach(x => { x.disabled = false; }); saving = false; }
    };
  }
  renderConfig();
}
