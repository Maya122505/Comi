import { profileRequest, showNextStepPrompt, replaceRouteHash } from './api.js';
import { draft, bindDraft } from './drafts.js?v=20261107-drafts';
import { arrangeDialog } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { enhanceDatePicker } from './custom-datepicker.js?v=20261128-ux-audit';

const loads = new WeakMap();
const dietNames = { AN_MAN: 'Ăn bình thường', CHAY_TRUONG: 'Ăn chay trường', CHAY_LINH_HOAT: 'Ăn chay linh hoạt' };
const editorTitles = { budget: 'Cấu hình ngân sách mua thực phẩm', tools: 'Cấu hình dụng cụ nấu nướng', diet: 'Cấu hình chế độ ăn', avoid: 'Cấu hình nguyên liệu cần tránh' };
const savedMessages = { budget: 'Cấu hình ngân sách thành công!', tools: 'Cấu hình dụng cụ nấu nướng thành công!', diet: 'Cấu hình chế độ ăn thành công!', avoid: 'Cấu hình nguyên liệu cần tránh thành công!' };
const saveErrors = { budget: 'Chưa thể lưu ngân sách. Vui lòng thử lại.', tools: 'Chưa thể lưu cấu hình dụng cụ nấu nướng. Vui lòng thử lại', diet: 'Chưa thể lưu cấu hình chế độ ăn. Vui lòng thử lại.', avoid: 'Chưa thể lưu cấu hình nguyên liệu cần tránh. Vui lòng thử lại.' };
const dailyCurrency = value => {
  if (value == null) return 'Chưa thiết lập';
  try {
    const raw = BigInt(String(value).split('.')[0]) / 7n;
    if (raw <= 0n) return '0 VNĐ / ngày';
    const ceiled = ((raw + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(ceiled)} VNĐ / ngày`;
  } catch {
    return 'Chưa thiết lập';
  }
};
const currency = value => {
  if (value == null) return 'Chưa thiết lập';
  try {
    const raw = BigInt(String(value).split('.')[0]);
    if (raw <= 0n) return '0 VNĐ / tuần';
    const ceiled = ((raw + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(ceiled)} VNĐ / tuần`;
  } catch {
    return 'Chưa thiết lập';
  }
};
export async function showProfile(root, session) {
  const load = (loads.get(root) || 0) + 1; loads.set(root, load);
  root.innerHTML = '';
  if (!session) { root.innerHTML = '<p class="auth-copy">Đăng nhập để cấu hình hồ sơ ăn uống.</p>'; return; }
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
  root.innerHTML = `<div id="profile-feedback" class="profile-toast" role="status" aria-live="polite"></div>
    <section class="card profile-quick-bar ${!profile.complete ? 'is-highlight' : ''}">
      <div class="profile-quick-text">
        <h2>Thiết lập nhanh hồ sơ</h2>
        <p>Ngân sách, dụng cụ và chế độ ăn.</p>
      </div>
      <button type="button" class="${!profile.complete ? 'auth-primary' : 'auth-secondary'}" id="profile-quick-setup">${profile.complete ? 'Chỉnh sửa' : 'Bắt đầu'}</button>
    </section>
    <div class="profile-grid"></div>`;
  root.querySelector('#profile-quick-setup').onclick = () => openQuickSetup();
  if (window.location.hash.includes('quick=1')) {
    const [route, query] = window.location.hash.split('?', 2);
    const params = new URLSearchParams(query);
    params.delete('quick');
    replaceRouteHash(route + (params.size ? '?' + params : ''));
    openQuickSetup();
  }
  const grid = root.querySelector('.profile-grid');
  const sections = [
    ['budget', 'Ngân sách mỗi tuần', currency(profile.nganSachTuan)],
    ['tools', 'Dụng cụ nấu nướng', profile.dungCu.map(x => x.tenDungCu).join(', ') || 'Chưa khai báo dụng cụ'],
    ['diet', 'Chế độ ăn', dietNames[profile.cheDoAn] || 'Chưa thiết lập'],
    ['avoid', 'Nguyên liệu cần tránh', `Dị ứng: ${profile.diUng.length}`],
  ];
  for (const [kind, title, summary] of sections) {
    const card = document.createElement('section'); card.className = 'card profile-card';
    card.dataset.kind = kind;
    card.innerHTML = `<div class="profile-card-header"><h2></h2><button type="button" class="auth-secondary">Cấu hình</button></div><p class="profile-card-body"></p>`;
    card.querySelector('h2').textContent = title;
    const p = card.querySelector('p');

    if (kind === 'budget') {
      if (profile.nganSachTuan != null) {
        const valSpan = document.createElement('div');
        valSpan.className = 'profile-stat-main';
        const rawBudget = BigInt(String(profile.nganSachTuan).split('.')[0]);
        const ceiledBudget = rawBudget <= 0n ? 0n : ((rawBudget + 999n) / 1000n) * 1000n;
        valSpan.innerHTML = `<span class="profile-stat-number">${new Intl.NumberFormat('vi-VN').format(ceiledBudget)}</span> <span class="profile-stat-unit">VNĐ / tuần</span>`;
        p.append(valSpan);
      } else {
        p.innerHTML = `<div class="profile-stat-empty">Chưa thiết lập ngân sách tuần</div>`;
      }
    } else if (kind === 'tools') {
      if (profile.dungCu && profile.dungCu.length > 0) {
        const textDiv = document.createElement('div');
        textDiv.className = 'profile-stat-text';
        textDiv.textContent = profile.dungCu.map(x => x.tenDungCu).join(', ');
        p.append(textDiv);
      } else {
        p.innerHTML = `<div class="profile-stat-empty">Chưa khai báo dụng cụ nấu nướng</div>`;
      }
    } else if (kind === 'diet') {
      if (profile.cheDoAn) {
        const textDiv = document.createElement('div');
        textDiv.className = 'profile-stat-text profile-stat-diet';
        textDiv.textContent = dietNames[profile.cheDoAn] || summary;
        p.append(textDiv);
      } else {
        p.innerHTML = `<div class="profile-stat-empty">Chưa thiết lập chế độ ăn</div>`;
      }
    } else if (kind === 'avoid') {
      const textDiv = document.createElement('div');
      textDiv.className = 'profile-stat-text profile-stat-avoid';
      textDiv.innerHTML = `<span>Dị ứng: <strong>${profile.diUng.length}</strong>,</span> <span class="profile-summary-line">Không muốn ăn: <strong>${profile.khongMuonAn.length}</strong></span>`;
      p.append(textDiv);
    }

    const missing = (kind === 'budget' && profile.nganSachTuan == null)
      || (kind === 'tools' && !profile.dungCu.length)
      || (kind === 'diet' && !profile.cheDoAn);
    if (missing) {
      card.classList.add('profile-needs-setup');
      card.querySelector('button').classList.replace('auth-secondary', 'auth-primary');
    }
    card.querySelector('button').dataset.edit = kind;
    card.querySelector('button').onclick = () => openEditor(kind, title);
    grid.append(card);
  }
  async function openQuickSetup() {
    const firstSetup = !profile.complete;
    const dialog = document.createElement('dialog');
    dialog.className = 'profile-dialog quick-setup-dialog';
    dialog.setAttribute('aria-labelledby', 'quick-setup-title');
    dialog.innerHTML = `<form novalidate>
      <h2 id="quick-setup-title">Thiết lập nhanh hồ sơ ăn uống</h2>
      <p class="auth-copy">Chọn mức ngân sách hoặc nhập số tiền của bạn.</p>
      <div class="quick-setup-sections">
        <div class="quick-setup-block">
          <h3>1. Ngân sách &amp; Khẩu phần</h3>
          <div class="quick-preset-row" aria-label="Gợi ý ngân sách phổ biến">
            <button type="button" class="quick-chip" data-budget="300000">300.000đ / tuần</button>
            <button type="button" class="quick-chip" data-budget="500000">500.000đ / tuần</button>
            <button type="button" class="quick-chip" data-budget="700000">700.000đ / tuần</button>
          </div>
          <div class="quick-setup-row">
            <label>Ngân sách tuần (VNĐ)<input name="nganSachTuan" type="text" inputmode="numeric" placeholder="Ví dụ: 500.000"></label>
            <label>Số người ăn<input name="soNguoiAn" type="number" min="1" step="1" value="${profile.soNguoiAn || 1}"></label>
          </div>
        </div>
        <div class="quick-setup-block">
          <h3>2. Bạn có thể nấu bằng gì?</h3>
          <div class="quick-preset-row">
            <button type="button" class="quick-chip" data-tool-preset="ricecooker">Chỉ có Nồi cơm điện</button>
            <button type="button" class="quick-chip" data-tool-preset="basic">Nồi + Chảo + Bếp</button>
          </div>
          <details class="quick-tools-options">
            <summary>Chọn từng dụng cụ</summary>
            <div class="quick-tools-list">Đang tải dụng cụ…</div>
          </details>
        </div>
        <div class="quick-setup-block">
          <h3>3. Chế độ ăn</h3>
          <div class="quick-diet-row">
            ${Object.entries(dietNames).map(([val, lbl]) => `<label class="quick-radio-pill"><input type="radio" name="cheDoAn" value="${val}" ${(profile.cheDoAn || 'AN_MAN') === val ? 'checked' : ''}><span>${lbl}</span></label>`).join('')}
          </div>
        </div>
      </div>
      <p class="editor-error" role="alert" aria-live="polite"></p>
      <div class="editor-actions">
        <button type="button" class="auth-secondary" id="quick-setup-cancel">Hủy</button>
        <button type="submit" class="auth-primary" id="quick-setup-save">Lưu hồ sơ</button>
      </div>
    </form>`;
    const form = dialog.querySelector('form');
    const budgetInp = form.querySelector('[name=nganSachTuan]');
    if (profile.nganSachTuan != null) {
      budgetInp.value = new Intl.NumberFormat('vi-VN').format(BigInt(profile.nganSachTuan.split('.')[0]));
    }
    form.querySelectorAll('[data-budget]').forEach(btn => {
      btn.onclick = () => {
        budgetInp.value = new Intl.NumberFormat('vi-VN').format(BigInt(btn.dataset.budget));
      };
    });
    form.querySelector('#quick-setup-cancel').onclick = () => dialog.close();
    dialog.addEventListener('close', () => dialog.remove());
    arrangeDialog(dialog, { size: 'wide' });
    root.append(dialog);
    dialog.showModal();

    const toolsHost = form.querySelector('.quick-tools-list');
    let toolsCatalog = [];
    try {
      toolsCatalog = await profileRequest('/catalog/tools');
      if (!dialog.isConnected) return;
      toolsHost.replaceChildren();
      for (const tool of toolsCatalog) {
        const lbl = document.createElement('label');
        lbl.className = 'auth-checkbox';
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.value = tool.maDungCu;
        cb.dataset.toolName = tool.tenDungCu.toLowerCase();
        cb.checked = profile.dungCu.some(x => x.maDungCu === tool.maDungCu);
        lbl.append(cb, document.createTextNode(tool.tenDungCu));
        toolsHost.append(lbl);
      }
      form.querySelectorAll('[data-tool-preset]').forEach(btn => {
        btn.onclick = () => {
          const mode = btn.dataset.toolPreset;
          toolsHost.querySelectorAll('input[type=checkbox]').forEach(cb => {
            const name = cb.dataset.toolName || '';
            if (mode === 'ricecooker') cb.checked = name.includes('nồi cơm điện');
            else cb.checked = name.includes('nồi') || name.includes('chảo') || name.includes('bếp');
          });
        };
      });
    } catch (error) {
      toolsHost.textContent = error.message || 'Chưa tải được dụng cụ.';
    }

    form.onsubmit = async (e) => {
      e.preventDefault();
      const errEl = form.querySelector('.editor-error');
      const rawText = budgetInp.value.trim();
      if (!rawText || !/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(rawText) || BigInt(rawText.replaceAll('.', '')) <= 0n) {
        errEl.textContent = 'Vui lòng nhập ngân sách tuần lớn hơn 0.';
        budgetInp.focus();
        return;
      }
      const people = Number(form.querySelector('[name=soNguoiAn]').value || 1);
      if (!Number.isInteger(people) || people < 1) {
        errEl.textContent = 'Số người ăn phải là số nguyên từ 1 trở lên.';
        return;
      }
      const dungCu = [...toolsHost.querySelectorAll('input:checked')].map(x => Number(x.value));
      if (!dungCu.length) {
        toolsHost.closest('details').open = true;
        errEl.textContent = 'Vui lòng chọn ít nhất 1 dụng cụ nấu nướng.';
        return;
      }
      const cheDoAn = form.querySelector('[name=cheDoAn]:checked')?.value || 'AN_MAN';
      const btns = form.querySelectorAll('button');
      btns.forEach(b => { b.disabled = true; });
      errEl.textContent = 'Đang lưu cấu hình…';
      try {
        await profileRequest('/profile/budget', { method: 'PUT', body: { nganSachTuan: rawText.replaceAll('.', ''), soNguoiAn: people }, csrf: session.csrfToken });
        await profileRequest('/profile/tools', { method: 'PUT', body: { dungCu }, csrf: session.csrfToken });
        await profileRequest('/profile/diet', { method: 'PUT', body: { cheDoAn, ngayAnChay: profile.ngayAnChay || [], ngayKhongAnChay: profile.ngayKhongAnChay || [] }, csrf: session.csrfToken });
        dialog.close();
        if (!root.isConnected) return;
        await showProfile(root, session);
        if (!root.isConnected) return;
        if (firstSetup) {
          const next = document.createElement('dialog');
          next.className = 'profile-dialog pantry-setup-question';
          next.innerHTML = `<h2>Bạn có sẵn nguyên liệu không?</h2>
            <p>Thêm nguyên liệu đang có vào Kho để Comi chỉ tính tiền những thứ cần mua thêm.</p>
            <div class="editor-actions">
              <button type="button" class="auth-secondary" data-setup-no>Không, lập thực đơn</button>
              <button type="button" class="auth-primary" data-setup-yes>Có, thêm vào Kho</button>
            </div>`;
          next.querySelector('[data-setup-no]').onclick = () => { next.close(); window.location.hash = '#/menu?open=plan'; };
          next.querySelector('[data-setup-yes]').onclick = () => { next.close(); window.location.hash = '#/pantry?setup=1'; };
          next.addEventListener('close', () => next.remove());
          arrangeDialog(next);
          root.append(next);
          next.showModal();
          return;
        }
        showNextStepPrompt({
          title: 'Hồ sơ đã sẵn sàng!',
          body: 'Cấu hình đã được lưu. Bạn có thể tiếp tục lập thực đơn.',
          actions: [
            { label: 'Lập thực đơn ngay', href: '#/menu?open=plan', primary: true },
          ],
        });
      } catch (error) {
        errEl.textContent = error.message || 'Chưa thể lưu hồ sơ. Vui lòng thử lại.';
        btns.forEach(b => { b.disabled = false; });
      }
    };
  }
  async function openEditor(kind, title) {
    const prior=draft('profile-editor').read(),pending=prior?.meta?.kind===kind?prior:null;let captureExtra=()=>null,restoreExtra=()=>{};
    if(!pending)draft('profile-editor').clear();
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog';
    dialog.innerHTML = '<form novalidate><h2 id="editor-title"></h2><div class="editor-fields"></div><p class="editor-error" role="alert" aria-live="polite"></p><div class="editor-actions"><button class="auth-secondary" type="button">Hủy</button><button class="auth-primary" type="submit">Lưu</button></div></form>';
    dialog.setAttribute('aria-labelledby', 'editor-title');
    dialog.querySelector('h2').textContent = editorTitles[kind];
    const form = dialog.querySelector('form'); const fields = dialog.querySelector('.editor-fields'); const feedback = dialog.querySelector('.editor-error');
    let payload = () => ({});
    let ready = true;
    form.querySelector('[type=button]').onclick = () => dialog.close();
    dialog.addEventListener('close', () => dialog.remove());
    fields.dataset.kind = kind;
    arrangeDialog(dialog, { size: kind === 'budget' ? 'compact' : kind === 'diet' || kind === 'avoid' ? 'wide' : 'regular' });
    root.append(dialog); dialog.showModal();
    if (kind === 'budget') {
      fields.innerHTML = '<label>Tổng ngân sách mỗi tuần (VNĐ)<input name="nganSachTuan" type="text" inputmode="numeric" autocomplete="off" placeholder="Nhập tổng số tiền"></label><label>Số người ăn<input name="soNguoiAn" type="number" min="1" step="1" inputmode="numeric"></label>';
      fields.querySelector('[name=soNguoiAn]').value = profile.soNguoiAn || 1;
      fields.querySelector('input').value = profile.nganSachTuan == null ? '' : new Intl.NumberFormat('vi-VN').format(BigInt(profile.nganSachTuan.split('.')[0]));
      const dailyHint = document.createElement('p'); dailyHint.className = 'auth-copy budget-daily-note'; dailyHint.setAttribute('role', 'status'); fields.append(dailyHint);
      const showDaily = () => {
        const text = fields.querySelector('input').value.trim();
        const valid = /^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(text);
        const people = fields.querySelector('[name=soNguoiAn]').value;
        const validPeople = /^[0-9]+$/.test(people) && BigInt(people) >= 1n && BigInt(people) <= 2147483647n;
        if (valid && BigInt(text.replaceAll('.', '')) > 0n && validPeople) {
          const limit = document.createElement('strong');
          limit.textContent = `Mỗi ngày tối đa ${dailyCurrency(text.replaceAll('.', ''))}`;
          const detail = document.createElement('span');
          detail.textContent = BigInt(people) === 1n
            ? 'Mỗi món được tính cho 1 khẩu phần.'
            : `Mức này áp dụng cho cả ${people} người. Mỗi món được tính đủ ${people} khẩu phần.`;
          dailyHint.replaceChildren(limit, detail);
        } else {
          dailyHint.textContent = 'Nhập tổng ngân sách và số người ăn (ít nhất 1).';
        }
      };
      fields.querySelectorAll('input').forEach(input => input.addEventListener('input', showDaily)); showDaily();
      payload = () => {
        const text = fields.querySelector('input').value.trim();
        if (!text) { fields.querySelector('input').focus(); throw new Error('Vui lòng nhập ngân sách mua thực phẩm.'); }
        if (!/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(text) || BigInt(text.replaceAll('.', '')) <= 0n) throw new Error('Ngân sách phải là số lớn hơn 0');
        const people = fields.querySelector('[name=soNguoiAn]').value;
        if (!/^[0-9]+$/.test(people) || BigInt(people) < 1n || BigInt(people) > 2147483647n) throw new Error('Số người ăn phải là số nguyên từ 1 đến 2.147.483.647.');
        return { nganSachTuan: text.replaceAll('.', ''), soNguoiAn: Number(people) };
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
      fields.innerHTML = '<div class="diet-intro"><h3 class="diet-section-title">Chế độ ăn của bạn</h3><p>Chọn cách ăn để Comi gợi ý món phù hợp với bạn.</p></div>';
      const chosenDates = new Set(profile.ngayAnChay);
      const excludedDates = new Set(profile.ngayKhongAnChay || []);
      captureExtra=()=>({days:[...chosenDates],excluded:[...excludedDates]});
      if(pending?.extra){chosenDates.clear();excludedDates.clear();for(const d of pending.extra.days||[])chosenDates.add(d);for(const d of pending.extra.excluded||[])excludedDates.add(d);}
      const calendar = document.createElement('section'); calendar.className = 'diet-calendar';
      calendar.innerHTML = '<h3 class="diet-section-title">Lịch ăn chay</h3><label>Chọn ngày trong tuần<input type="date" class="week-picker"></label><p class="calendar-status" role="status"></p><p class="calendar-guide">Tích chọn những ngày bạn muốn ăn chay. Mùng 1 và 15 âm lịch được chọn sẵn; bạn có thể bỏ chọn.</p><div class="calendar-days"></div>';
      let calendarSequence = 0;
      async function loadWeek(start = '') {
        const version = ++calendarSequence;
        const status = calendar.querySelector('.calendar-status'); status.textContent = 'Đang tải lịch…';
        calendar.querySelector('.calendar-days').replaceChildren();
        try {
          const data = await profileRequest(`/calendar/week${start ? `?start=${encodeURIComponent(start)}` : ''}`);
          if (!dialog.isConnected || version !== calendarSequence) return;
          calendar.querySelector('.week-picker').value = data.start;
          status.textContent = `Tuần từ ${data.start.split('-').reverse().join('/')} — Lịch Việt Nam (UTC+7)`;
          for (const day of data.days) {
            const label = document.createElement('label'); label.className = 'calendar-day';
            const check = document.createElement('input'); check.type = 'checkbox'; check.value = day.date; check.checked = excludedDates.has(day.date) ? false : chosenDates.has(day.date) || Boolean(day.lunar && [1, 15].includes(day.lunar.day));
            const solar = document.createElement('span'); solar.textContent = new Intl.DateTimeFormat('vi-VN', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' }).format(new Date(`${day.date}T00:00:00Z`));
            const lunar = document.createElement('small'); lunar.textContent = day.lunar ? `Âm: ${day.lunar.day}/${day.lunar.month}${day.lunar.leap ? ' nhuận' : ''}` : 'Âm lịch ngoài miền hỗ trợ';
            check.onchange = () => { if (check.checked) { chosenDates.add(day.date); excludedDates.delete(day.date); } else { chosenDates.delete(day.date); excludedDates.add(day.date); } };
            label.append(check, solar, lunar); calendar.querySelector('.calendar-days').append(label);
          }
        } catch (error) { if (version === calendarSequence) status.textContent = error.message; }
      }
      calendar.querySelector('.week-picker').onchange = (event) => { if (event.target.value) loadWeek(event.target.value); };
      enhanceDatePicker(calendar.querySelector('.week-picker'));
      const dietOptions = document.createElement('div'); dietOptions.className = 'diet-options';
      for (const [code, name] of Object.entries(dietNames)) {
        const label = document.createElement('label'); label.className = 'auth-checkbox';
        const radio = document.createElement('input'); radio.type = 'radio'; radio.name = 'cheDoAn'; radio.value = code;
        radio.checked = profile.cheDoAn === code;
        radio.onchange = () => { calendar.hidden = code !== 'CHAY_LINH_HOAT'; if (!calendar.hidden) loadWeek(calendar.querySelector('.week-picker').value); };
        label.append(radio, document.createTextNode(name)); dietOptions.append(label);
      }
      fields.append(dietOptions, calendar); calendar.hidden = profile.cheDoAn !== 'CHAY_LINH_HOAT';
      if (!calendar.hidden) loadWeek(profile.ngayAnChay[0] || '');
      payload = () => {
        const selected = fields.querySelector('input[name="cheDoAn"]:checked');
        if (!selected) throw new Error('Vui lòng chọn chế độ ăn.');
        return { cheDoAn: selected.value, ngayAnChay: selected.value === 'CHAY_LINH_HOAT' ? [...chosenDates].sort() : [], ngayKhongAnChay: selected.value === 'CHAY_LINH_HOAT' ? [...excludedDates].sort() : [] };
      };
    } else {
      const selected = { diUng: new Map(profile.diUng.map(x => [x.maNguyenLieu, x])), khongMuonAn: new Map(profile.khongMuonAn.map(x => [x.maNguyenLieu, x])) };
      if(pending?.extra)for(const group of ['diUng','khongMuonAn'])selected[group]=new Map(pending.extra[group]||[]);
      captureExtra=()=>({diUng:[...selected.diUng],khongMuonAn:[...selected.khongMuonAn]});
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
    const savedDraft=bindDraft(form,'profile-editor',{meta:{kind},extra:captureExtra,restoreExtra});
    dialog.addEventListener('close',()=>savedDraft.clear());
    form.onsubmit = async (event) => {
      event.preventDefault(); if (!ready) return;
      let data;
      try { data = payload(); } catch (error) { feedback.textContent = error.message; return; }
      const buttons = form.querySelectorAll('.editor-actions button, .student-dialog-close'); buttons.forEach(x => { x.disabled = true; });
      form.querySelector('[type=submit]').textContent = 'Đang lưu…';
      feedback.textContent = 'Đang lưu…';
      const closing = (event) => event.preventDefault(); dialog.addEventListener('cancel', closing);
      try {
        await profileRequest(`/profile/${kind}`, { method: 'PUT', body: data, csrf: session.csrfToken });
        savedDraft.clear();dialog.close(); await showProfile(root, session);
        const savedFeedback = root.querySelector('#profile-feedback');
        if (root.isConnected && savedFeedback) {
          const message = document.createElement('span'); message.textContent = savedMessages[kind];
          const dismiss = document.createElement('button'); dismiss.type = 'button'; dismiss.className = 'profile-toast-close'; dismiss.setAttribute('aria-label', 'Đóng thông báo'); dismiss.textContent = '×';
          dismiss.onclick = () => savedFeedback.replaceChildren();
          savedFeedback.replaceChildren(message, dismiss);
          setTimeout(() => {
            if (savedFeedback.firstElementChild === message) savedFeedback.replaceChildren();
          }, 6000);
        }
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
  const pending=draft('profile-editor').read();if(pending?.meta?.kind in editorTitles)openEditor(pending.meta.kind,'');
}
