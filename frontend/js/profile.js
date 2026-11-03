import { profileRequest } from './api.js';

const loads = new WeakMap();
const dietNames = { AN_MAN: 'Ăn mặn', CHAY_TRUONG: 'Ăn chay trường', CHAY_LINH_HOAT: 'Ăn chay linh hoạt' };
const editorTitles = { budget: 'Ngân sách mua thực phẩm', tools: 'Cập nhật dụng cụ nấu nướng', diet: 'Cập nhật chế độ ăn', avoid: 'Cập nhật nguyên liệu cần tránh' };
const savedMessages = { budget: 'Cập nhật ngân sách thành công!', tools: 'Cập nhật dụng cụ nấu nướng thành công', diet: 'Cập nhật chế độ ăn thành công!', avoid: 'Cập nhật nguyên liệu cần tránh thành công!' };
const saveErrors = { budget: 'Chưa thể lưu ngân sách. Vui lòng thử lại.', tools: 'Chưa thể cập nhật dụng cụ nấu nướng. Vui lòng thử lại', diet: 'Chưa thể cập nhật chế độ ăn. Vui lòng thử lại.', avoid: 'Chưa thể cập nhật nguyên liệu cần tránh. Vui lòng thử lại.' };
const currency = (value) => value == null ? 'Chưa thiết lập' : `${new Intl.NumberFormat('vi-VN').format(BigInt(String(value).split('.')[0]))} VNĐ / tuần`;
export async function showProfile(root, session) {
  const load = (loads.get(root) || 0) + 1; loads.set(root, load);
  root.innerHTML = '';
  if (!session) { root.innerHTML = '<p class="auth-copy">Đăng nhập để cập nhật hồ sơ ăn uống.</p>'; return; }
  if (session.account.vaiTro === 'QUAN_TRI_VIEN') { root.innerHTML = '<section class="card shopping-card"><h2>Quản trị viên</h2><a class="soft-link" href="#/admin/proposals">Mở quản trị đề xuất</a></section>'; return; }
  root.innerHTML = '<p role="status">Đang tải hồ sơ ăn uống…</p>';
  let profile;
  try { profile = await profileRequest('/profile'); }
  catch (error) {
    if (!root.isConnected || loads.get(root) !== load) return;
    root.innerHTML = '<section class="card"><p role="alert"></p><button type="button" class="auth-secondary">Thử lại</button></section>';
    root.querySelector('p').textContent = error.message;
    root.querySelector('button').onclick = () => showProfile(root, session);
    return;
  }
  if (!root.isConnected || loads.get(root) !== load) return;
  root.innerHTML = '<p id="profile-feedback" role="status" aria-live="polite"></p><div class="profile-grid"></div>';
  const grid = root.querySelector('.profile-grid');
  const sections = [
    ['budget', 'Ngân sách mỗi tuần', currency(profile.nganSachTuan)],
    ['tools', 'Dụng cụ nấu nướng', profile.dungCu.map(x => x.tenDungCu).join(', ') || 'Chưa khai báo dụng cụ'],
    ['diet', 'Chế độ ăn', dietNames[profile.cheDoAn] || 'Chưa thiết lập'],
    ['avoid', 'Nguyên liệu cần tránh', `Dị ứng: ${profile.diUng.length} · Không muốn ăn: ${profile.khongMuonAn.length}`],
  ];
  for (const [kind, title, summary] of sections) {
    const card = document.createElement('section'); card.className = 'card profile-card';
    card.innerHTML = '<h2></h2><p></p><button type="button" class="auth-secondary">Cập nhật</button>';
    card.querySelector('h2').textContent = title; card.querySelector('p').textContent = summary;
    card.querySelector('button').dataset.edit = kind;
    card.querySelector('button').onclick = () => openEditor(kind, title);
    grid.append(card);
  }
  async function openEditor(kind, title) {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog';
    dialog.innerHTML = '<form novalidate><h2 id="editor-title"></h2><div class="editor-fields"></div><p class="editor-error" role="alert" aria-live="polite"></p><div class="editor-actions"><button class="auth-secondary" type="button">Hủy</button><button class="auth-primary" type="submit">Lưu</button></div></form>';
    dialog.setAttribute('aria-labelledby', 'editor-title');
    dialog.querySelector('h2').textContent = editorTitles[kind];
    const form = dialog.querySelector('form'); const fields = dialog.querySelector('.editor-fields'); const feedback = dialog.querySelector('.editor-error');
    let payload = () => ({});
    let ready = true;
    form.querySelector('[type=button]').onclick = () => dialog.close();
    dialog.addEventListener('close', () => dialog.remove());
    root.append(dialog); dialog.showModal();
    if (kind === 'budget') {
      fields.innerHTML = '<label>Ngân sách mua thực phẩm (VNĐ/tuần)<input name="nganSachTuan" type="text" inputmode="numeric" autocomplete="off" placeholder="Nhập số tiền"></label>';
      fields.querySelector('input').value = profile.nganSachTuan == null ? '' : new Intl.NumberFormat('vi-VN').format(BigInt(profile.nganSachTuan.split('.')[0]));
      payload = () => {
        const text = fields.querySelector('input').value.trim();
        if (!text) { fields.querySelector('input').focus(); throw new Error('Vui lòng nhập ngân sách mua thực phẩm.'); }
        if (!/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(text) || BigInt(text.replaceAll('.', '')) <= 0n) throw new Error('Ngân sách phải là số lớn hơn 0');
        return { nganSachTuan: text.replaceAll('.', '') };
      };
    } else if (kind === 'tools') {
      ready = false; fields.textContent = 'Đang tải danh mục dụng cụ…';
      form.querySelector('[type=submit]').disabled = true;
      try {
        const catalog = await profileRequest('/catalog/tools');
        if (!dialog.isConnected) return;
        fields.innerHTML = '<p>Chọn ít nhất một dụng cụ bạn hiện có.</p>';
        if (!catalog.length) { fields.append('Chưa có danh mục dụng cụ.'); }
        for (const tool of catalog) {
          const label = document.createElement('label'); label.className = 'auth-checkbox';
          const checkbox = document.createElement('input'); checkbox.type = 'checkbox'; checkbox.value = tool.maDungCu;
          checkbox.checked = profile.dungCu.some(x => x.maDungCu === tool.maDungCu);
          label.append(checkbox, document.createTextNode(tool.tenDungCu)); fields.append(label);
        }
        ready = catalog.length > 0;
        form.querySelector('[type=submit]').disabled = !ready;
      } catch (error) {
        feedback.textContent = error.status === 401 ? error.message : 'Chưa thể tải danh sách dụng cụ. Vui lòng thử lại';
        const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại';
        retry.onclick = () => { dialog.close(); openEditor(kind, title); }; fields.replaceChildren(retry);
      }
      payload = () => {
        const dungCu = [...fields.querySelectorAll('input:checked')].map(x => Number(x.value));
        if (!dungCu.length) throw new Error('Vui lòng chọn ít nhất một dụng cụ nấu nướng.');
        return { dungCu };
      };
    } else if (kind === 'diet') {
      fields.innerHTML = '<p>Chọn chế độ ăn của bạn.</p>';
      const chosenDates = new Set(profile.ngayAnChay);
      const calendar = document.createElement('section'); calendar.className = 'diet-calendar';
      calendar.innerHTML = '<label>Chọn ngày trong tuần<input type="date" class="week-picker"></label><p class="calendar-status" role="status"></p><div class="calendar-days"></div><p class="auth-copy calendar-selected"></p>';
      let calendarSequence = 0;
      const selectedText = () => { calendar.querySelector('.calendar-selected').textContent = `Đã chọn ${chosenDates.size} ngày trên các tuần.`; };
      async function loadWeek(start = '') {
        const version = ++calendarSequence;
        const status = calendar.querySelector('.calendar-status'); status.textContent = 'Đang tải lịch…';
        calendar.querySelector('.calendar-days').replaceChildren();
        try {
          const data = await profileRequest(`/calendar/week${start ? `?start=${encodeURIComponent(start)}` : ''}`);
          if (!dialog.isConnected || version !== calendarSequence) return;
          calendar.querySelector('.week-picker').value = data.start;
          status.textContent = `Tuần từ ${data.start} · Lịch Việt Nam (UTC+7)`;
          for (const day of data.days) {
            const label = document.createElement('label'); label.className = 'calendar-day';
            const check = document.createElement('input'); check.type = 'checkbox'; check.value = day.date; check.checked = chosenDates.has(day.date);
            const solar = document.createElement('span'); solar.textContent = new Intl.DateTimeFormat('vi-VN', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' }).format(new Date(`${day.date}T00:00:00Z`));
            const lunar = document.createElement('small'); lunar.textContent = day.lunar ? `Âm: ${day.lunar.day}/${day.lunar.month}${day.lunar.leap ? ' nhuận' : ''}` : 'Âm lịch ngoài miền hỗ trợ';
            check.onchange = () => { if (check.checked) chosenDates.add(day.date); else chosenDates.delete(day.date); selectedText(); };
            label.append(check, solar, lunar); calendar.querySelector('.calendar-days').append(label);
          }
        } catch (error) { if (version === calendarSequence) status.textContent = error.message; }
      }
      calendar.querySelector('.week-picker').onchange = (event) => { if (event.target.value) loadWeek(event.target.value); };
      for (const [code, name] of Object.entries(dietNames)) {
        const label = document.createElement('label'); label.className = 'auth-checkbox';
        const radio = document.createElement('input'); radio.type = 'radio'; radio.name = 'cheDoAn'; radio.value = code;
        radio.checked = profile.cheDoAn === code;
        radio.onchange = () => { calendar.hidden = code !== 'CHAY_LINH_HOAT'; if (!calendar.hidden) loadWeek(calendar.querySelector('.week-picker').value); };
        label.append(radio, document.createTextNode(name)); fields.append(label);
      }
      fields.append(calendar); calendar.hidden = profile.cheDoAn !== 'CHAY_LINH_HOAT'; selectedText();
      if (!calendar.hidden) loadWeek(profile.ngayAnChay[0] || '');
      const note = document.createElement('p'); note.className = 'auth-copy'; note.textContent = 'Lưu chế độ khác sẽ xóa các ngày ăn chay riêng đã lưu.'; fields.append(note);
      payload = () => {
        const selected = fields.querySelector('input[name="cheDoAn"]:checked');
        if (!selected) throw new Error('Vui lòng chọn chế độ ăn.');
        if (selected.value === 'CHAY_LINH_HOAT' && !chosenDates.size) throw new Error('Vui lòng chọn ít nhất một ngày ăn chay hoặc lựa chọn chế độ ăn khác.');
        return { cheDoAn: selected.value, ngayAnChay: selected.value === 'CHAY_LINH_HOAT' ? [...chosenDates].sort() : [] };
      };
    } else {
      const selected = { diUng: new Map(profile.diUng.map(x => [x.maNguyenLieu, x])), khongMuonAn: new Map(profile.khongMuonAn.map(x => [x.maNguyenLieu, x])) };
      for (const [group, name] of [['diUng', 'Nguyên liệu gây dị ứng'], ['khongMuonAn', 'Nguyên liệu không muốn ăn']]) {
        const section = document.createElement('section'); section.className = 'avoid-group';
        section.innerHTML = '<h3></h3><div class="ingredient-chips"></div><label>Tìm nguyên liệu<input type="search" placeholder="Nhập tên nguyên liệu" autocomplete="off"></label><div class="ingredient-results"></div>';
        section.querySelector('h3').textContent = name; section.dataset.group = group;
        const chips = section.querySelector('.ingredient-chips'); const results = section.querySelector('.ingredient-results');
        function renderChips() {
          chips.replaceChildren();
          if (!selected[group].size) chips.textContent = 'Chưa khai báo nguyên liệu cần tránh.';
          for (const [id, item] of selected[group]) {
            const chip = document.createElement('button'); chip.type = 'button'; chip.className = 'ingredient-chip'; chip.textContent = `${item.tenNguyenLieu} ×`; chip.setAttribute('aria-label', `Bỏ ${item.tenNguyenLieu}`);
            chip.onclick = () => { selected[group].delete(id); renderChips(); results.replaceChildren(); }; chips.append(chip);
          }
        }
        renderChips(); let sequence = 0; let timer;
        section.querySelector('input').oninput = () => {
          clearTimeout(timer); const query = section.querySelector('input').value.trim(); const version = ++sequence;
          if (!query) { results.replaceChildren(); return; }
          timer = setTimeout(async () => {
            try {
              const items = await profileRequest(`/catalog/ingredients?q=${encodeURIComponent(query)}`);
              if (!dialog.isConnected || version !== sequence) return;
              results.replaceChildren();
              if (!items.length) results.textContent = 'Không tìm thấy nguyên liệu phù hợp.';
              for (const item of items) {
                const button = document.createElement('button'); button.type = 'button'; button.className = 'auth-secondary'; button.disabled = selected[group].has(item.maNguyenLieu); button.textContent = item.tenNguyenLieu + (button.disabled ? ' · Đã chọn' : '');
                button.onclick = () => { selected[group].set(item.maNguyenLieu, item); section.querySelector('input').value = ''; results.replaceChildren(); renderChips(); }; results.append(button);
              }
            } catch (error) { if (version === sequence) results.textContent = error.message; }
          }, 200);
        };
        fields.append(section);
      }
      payload = () => ({ diUng: [...selected.diUng.keys()], khongMuonAn: [...selected.khongMuonAn.keys()] });
    }
    form.onsubmit = async (event) => {
      event.preventDefault(); if (!ready) return;
      let data;
      try { data = payload(); } catch (error) { feedback.textContent = error.message; return; }
      const buttons = form.querySelectorAll('.editor-actions button'); buttons.forEach(x => { x.disabled = true; });
      form.querySelector('[type=submit]').textContent = 'Đang lưu…';
      feedback.textContent = 'Đang lưu…';
      const closing = (event) => event.preventDefault(); dialog.addEventListener('cancel', closing);
      try {
        await profileRequest(`/profile/${kind}`, { method: 'PUT', body: data, csrf: session.csrfToken });
        dialog.close(); await showProfile(root, session);
        const savedFeedback = root.querySelector('#profile-feedback');
        if (root.isConnected && savedFeedback) savedFeedback.textContent = savedMessages[kind];
      } catch (error) {
        feedback.textContent = error.status === 0 || error.status >= 500 ? saveErrors[kind] : error.message;
        if (error.status === 422 && kind === 'tools') feedback.textContent = 'Danh sách dụng cụ đã thay đổi. Vui lòng tải lại và kiểm tra lựa chọn';
        if (error.status === 422 && kind === 'avoid') feedback.textContent = 'Danh sách nguyên liệu không hợp lệ. Vui lòng kiểm tra lại.';
        form.querySelector('[type=submit]').textContent = 'Lưu';
        buttons.forEach(x => { x.disabled = false; });
      }
      finally { dialog.removeEventListener('cancel', closing); }
    };
  }
}
