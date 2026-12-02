import { arrangeDialog } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { profileRequest, showNextStepPrompt } from './api.js?v=20261202-student-data-v1';
import { draft } from './drafts.js?v=20261125-real-photos-v96';
import { getDishPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { enhanceDatePicker } from './custom-datepicker.js?v=20261128-ux-audit';
import { icon } from './icons.js?v=20261130-recipe-icons-v1';
const dishTypes = {CANH:"Canh",KHO:"Kho",XAO:"Xào",CHIEN_RAN:"Chiên/rán",LUOC_HAP:"Luộc/hấp",MON_NUOC:"Món nước",MON_TINH_BOT:"Cơm/bún/mì",KHAC:"Khác"};
const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const money = (value) => {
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
const dayName = (date) => new Intl.DateTimeFormat('vi-VN', { weekday: 'short', day: '2-digit', month: '2-digit', timeZone: 'UTC' }).format(new Date(`${date}T00:00:00Z`));
const draftOwners=new WeakMap();
export async function mountPlanning(root, { session, start, onSaved, onCancel, presetDays = null }) {
  const owner={};draftOwners.set(root,owner);
  const store=draft('planning'),saved=store.read();
  if(saved?.start&&!start)start=saved.start;
  let profile, calendar, model = null, sequence = 0, previewDay = null;
  const priorityOrder = new Set();
  function showError(element, message) {
    element.classList.add('planning-error'); element.textContent=message;
    element.setAttribute('tabindex','-1'); element.focus({preventScroll:true});
    element.scrollIntoView({block:'nearest',behavior:'smooth'});
  }
  const chosen = new Map();
  const counts = new Map();
  const requestedTypes = new Map();
  const riceChoices = new Map();
  const mealMinutes = new Map();
  const eatOutDraft = new Map();
  const batchDraft = new Map();
  const batchTargets = new Map();
  let activeDate = null;
  let planMode = 'quick';
  let customInitialized = false;
  const persist=()=>{if(draftOwners.get(root)!==owner||!root.isConnected){window.removeEventListener('pagehide',persist);return;}if(root.querySelector('.planner'))store.write({start:calendar?.start,chosen:[...chosen],counts:[...counts],types:[...requestedTypes],rice:[...riceChoices],mealMinutes:[...mealMinutes],eatOut:[...eatOutDraft],batch:[...batchDraft],batchTargets:[...batchTargets],priorityOrder:[...priorityOrder],activeDate,previewDay,planMode,customInitialized,model});};
  window.addEventListener('pagehide',persist);
  root.addEventListener('input',()=>queueMicrotask(persist));root.addEventListener('change',()=>queueMicrotask(persist));root.addEventListener('click',()=>queueMicrotask(persist));
  const cancel=()=>{store.clear();onCancel();};
  root.innerHTML = '<p role="status">Đang tải điều kiện lập thực đơn…</p>';
  try {
    const [profRes, calRes] = await Promise.all([
      profileRequest('/profile'),
      profileRequest(`/calendar/week${start ? `?start=${encodeURIComponent(start)}` : ''}`),
    ]);
    profile = profRes; calendar = calRes;
  }
  catch (error) {
    if (!root.isConnected) return;
    root.innerHTML = '<section class="card"><p role="alert"></p><button class="auth-secondary" type="button">Quay lại</button></section>'; root.querySelector('p').textContent = error.message; root.querySelector('button').onclick = onCancel; return;
  }
  if (!root.isConnected) return;
  const hasSavedSelection = saved?.start === calendar.start && Array.isArray(saved.chosen);
  if(saved&&saved.start===calendar.start){
    if (Array.isArray(saved.priorityOrder)) {
      for (const criterion of saved.priorityOrder) {
        if (['OWN', 'FAVORITES', 'PANTRY'].includes(criterion)) priorityOrder.add(criterion);
      }
    }
    for(const [map,entries] of [[chosen,saved.chosen],[counts,saved.counts],[requestedTypes,saved.types],[riceChoices,saved.rice],[mealMinutes,saved.mealMinutes],[eatOutDraft,saved.eatOut],[batchDraft,saved.batch],[batchTargets,saved.batchTargets]])if(Array.isArray(entries))for(const item of entries)if(Array.isArray(item)&&item.length===2)map.set(...item);
    activeDate=saved.activeDate;previewDay=saved.previewDay;
    if (saved.planMode === 'custom') planMode = 'custom';
    customInitialized = saved.customInitialized ?? (planMode === 'custom');
    if(saved.model?.proof){try{model=await profileRequest('/planning/restore',{method:'POST',body:{proof:saved.model.proof},csrf:session.csrfToken});}catch(error){model=null;if(![409,422].includes(error.status)){root.innerHTML='<section class="card"><p role="alert">Chưa thể kiểm tra bản xem trước. Bản nháp vẫn được giữ.</p><button type="button" class="auth-secondary">Thử lại</button></section>';root.querySelector('button').onclick=()=>mountPlanning(root,{session,start,onSaved,onCancel});return;}}}
  }
  if (Array.isArray(presetDays) && chosen.size === 0 && calendar?.days?.length) {
    const todayIso = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    calendar.days.forEach((dayObj, idx) => {
      if (dayObj.date < todayIso) return;
      const srcDay = presetDays[idx];
      if (!srcDay) return;
      for (const m of srcDay.meals || []) {
        const cnt = (m.dishes || []).filter(d => !/^cơm trắng/i.test((d.tenMon || '').trim())).length;
        if (cnt > 0) chosen.set(`${dayObj.date}:${m.loaiBua}`, String(Math.min(8, cnt)));
      }
    });
  }
  if (!profile.complete) {
    const missing = [];
    if (profile.nganSachTuan == null) missing.push('ngân sách mua thực phẩm');
    if (!profile.dungCu.length) missing.push('dụng cụ nấu nướng');
    if (!profile.cheDoAn) missing.push('chế độ ăn');
    root.innerHTML = `<section class="card">
      <h2>Chọn cấu hình trước khi lập thực đơn</h2>
      <p id="planning-missing"></p>
      <p class="auth-copy">Cấu hình gợi ý chỉ điền và lưu các mục còn thiếu. Kiểm tra các lựa chọn bên dưới trước khi áp dụng.</p>
      ${profile.nganSachTuan == null ? '<label>Ngân sách tuần (VNĐ)<input id="planning-instant-budget" type="number" inputmode="numeric" min="1" step="1" value="500000" required></label>' : ''}
      <p id="planning-default-values"></p>
      <p id="planning-instant-err" role="alert"></p>
      <div class="editor-actions">
        <a class="soft-link" href="#/profile?quick=1">Tự thiết lập</a>
        <button type="button" class="auth-primary" id="planning-instant-default">Lưu cấu hình gợi ý</button>
      </div>
    </section>`;
    root.querySelector('#planning-missing').textContent = missing.length ? `Hồ sơ còn thiếu: ${missing.join(', ')}.` : 'Vui lòng kiểm tra lại hồ sơ ăn uống.';
    const defaults = [];
    if (profile.nganSachTuan == null) defaults.push(`${profile.soNguoiAn || 1} người ăn`);
    if (!profile.dungCu.length) defaults.push('bộ dụng cụ nấu gợi ý');
    if (!profile.cheDoAn) defaults.push('Ăn bình thường');
    root.querySelector('#planning-default-values').textContent = defaults.join(' · ');
    const instantBtn = root.querySelector('#planning-instant-default');
    const instantBudget = root.querySelector('#planning-instant-budget');
    instantBtn.onclick = async () => {
      if (instantBudget && (!instantBudget.reportValidity() || !/^[0-9]+$/.test(instantBudget.value))) {
        root.querySelector('#planning-instant-err').textContent = 'Nhập ngân sách tuần bằng số nguyên lớn hơn 0.';
        return;
      }
      instantBtn.disabled = true;
      instantBtn.textContent = 'Đang chuẩn bị…';
      try {
        const toolsCat = await profileRequest('/catalog/tools');
        const basicIds = toolsCat.filter(t => /nồi|chảo|bếp/i.test(t.tenDungCu)).map(t => t.maDungCu);
        const toolIds = basicIds.length ? basicIds : toolsCat.slice(0, 3).map(t => t.maDungCu);
        if (profile.nganSachTuan == null) {
          await profileRequest('/profile/budget', { method: 'PUT', body: { nganSachTuan: instantBudget.value, soNguoiAn: profile.soNguoiAn || 1 }, csrf: session.csrfToken });
        }
        if (!profile.dungCu.length && toolIds.length) {
          await profileRequest('/profile/tools', { method: 'PUT', body: { dungCu: toolIds }, csrf: session.csrfToken });
        }
        if (!profile.cheDoAn) {
          await profileRequest('/profile/diet', { method: 'PUT', body: { cheDoAn: 'AN_MAN', ngayAnChay: [], ngayKhongAnChay: [] }, csrf: session.csrfToken });
        }
        return mountPlanning(root, { session, start, onSaved, onCancel });
      } catch (err) {
        root.querySelector('#planning-instant-err').textContent = err.message || 'Chưa thể áp dụng cấu hình nhanh.';
        instantBtn.disabled = false;
        instantBtn.textContent = 'Lưu cấu hình gợi ý';
      }
    };
    return;
  }
  function renderConfig() {
    if (!root.isConnected) return;
    root.innerHTML = `<section class="card planner planner-quick"><header class="planning-top-bar"><div class="planning-title-area"><h2 id="planning-title">Tạo thực đơn</h2><label class="planning-week-picker"><span>Chọn tuần</span><input id="planning-week" type="date"></label></div></header>
      <div id="planning-profile" class="planning-profile-badges" aria-label="Ngân sách và chế độ ăn"></div>
      <details class="planning-budget-help">
        <summary>Cách tính dự toán</summary>
        <p>Chỉ tính nguyên liệu cần mua thêm. Nguyên liệu trong tủ lạnh được xem là đã đủ.</p>
        <p>Tiền tự nấu và ăn ngoài cùng tính vào mức tối đa mỗi ngày. Bạn có thể chi ít hơn mức này.</p>
      </details>
      <div class="planning-mode-switch" role="group" aria-label="Chế độ lập thực đơn">
        <button type="button" class="planning-mode-btn" data-plan-mode="quick" aria-pressed="true">Lập nhanh</button>
        <button type="button" class="planning-mode-btn" data-plan-mode="custom" aria-pressed="false">Lập theo từng bữa</button>
      </div>
      <div id="planning-quick-panel" class="planning-quick-panel">
        <div class="quick-panel-head">
          <strong>Lịch tự nấu</strong>
          <span class="quick-selected-badge" id="planning-quick-count">0 bữa đã chọn</span>
        </div>
        <div class="quick-preset-row">
          <button type="button" class="quick-chip" data-quick-preset="all">Sáng, trưa và tối</button>
          <button type="button" class="quick-chip" data-quick-preset="lunch-dinner">Trưa và tối</button>
        </div>
      </div>
      <div class="planning-day-picker" aria-label="Chọn ngày" hidden></div>
      <div id="planning-days" hidden></div>
      <div id="planning-custom-types" hidden>
      </div>
      <section aria-labelledby="planning-priority-title">
        <h3 id="planning-priority-title">Thứ tự ưu tiên gợi ý</h3>
      <details class="planning-extra-opts">
        <summary><span>Chọn tiêu chí ưu tiên</span><span class="planning-details-chevron" aria-hidden="true"></span></summary>
        <p class="auth-copy" id="planning-priority-help">Chọn tiêu chí quan trọng nhất trước.</p>
        <div class="planning-priority-toggles">
          <label class="planning-ricecooker-toggle"><input type="checkbox" data-priority="OWN" aria-describedby="planning-priority-help"><span>Món mình đề xuất</span><output class="planning-priority-rank" aria-live="polite"></output></label>
          <label class="planning-ricecooker-toggle"><input type="checkbox" data-priority="FAVORITES" aria-describedby="planning-priority-help"><span>Món yêu thích</span><output class="planning-priority-rank" aria-live="polite"></output></label>
          <label class="planning-ricecooker-toggle"><input type="checkbox" data-priority="PANTRY" aria-describedby="planning-priority-help"><span>Món dùng nguyên liệu có sẵn</span><output class="planning-priority-rank" aria-live="polite"></output></label>
        </div>
      </details>
      </section>
      <p id="planning-feedback" role="alert" aria-live="polite"></p>
      <div class="editor-actions"><button type="button" class="auth-secondary" id="planning-cancel">Hủy</button><button type="button" class="auth-primary" id="planning-generate">Xem gợi ý</button></div>
    </section>`;
    const priorityInputs = root.querySelectorAll('[data-priority]');
    const renderRanks = () => {
      const order = [...priorityOrder];
      for (const input of priorityInputs) {
        const rank = order.indexOf(input.dataset.priority) + 1;
        input.checked = rank > 0;
        input.closest('label').querySelector('output').textContent = rank || '';
      }
    };
    for (const input of priorityInputs) {
      input.addEventListener('change', () => {
        if (input.checked) priorityOrder.add(input.dataset.priority);
        else priorityOrder.delete(input.dataset.priority);
        renderRanks();
      });
    }
    renderRanks();
    const refreshTypeOptions = new Set();
    const rcToggle = root.querySelector('#planning-ricecooker-only');
    if (rcToggle) {
      rcToggle.checked = sessionStorage.getItem('comi-ricecooker-mode') === '1';
      rcToggle.onchange = () => {
        sessionStorage.setItem('comi-ricecooker-mode', rcToggle.checked ? '1' : '');
        if (rcToggle.checked) {
          const rcTypes = ['KHO', 'LUOC_HAP', 'CANH', 'MON_TINH_BOT'];
          let idx = 0;
          for (const [k, cnt] of chosen.entries()) {
            const existing = requestedTypes.get(k);
            if (!existing || existing.every(v => !v)) {
              const n = Number(cnt) || 1;
              requestedTypes.set(k, Array.from({ length: n }, () => rcTypes[idx++ % rcTypes.length]));
            }
          }
          for (const refreshTypes of refreshTypeOptions) refreshTypes();
        }
      };
    }
    root.querySelector('#planning-title').textContent = `Tạo thực đơn cho ${profile.soNguoiAn || 1} người`;
    const dietText = profile.cheDoAn === 'AN_MAN' ? 'Ăn bình thường' : profile.cheDoAn === 'CHAY_TRUONG' ? 'Ăn chay trường' : 'Ăn chay linh hoạt';
    const weeklyRaw = BigInt(profile.nganSachTuan.split('.')[0]);
    const calcWeekEatout = () => {
      let sum = 0n;
      for (const d of calendar.days) {
        for (const k of ['SANG', 'TRUA', 'TOI']) {
          if (eatOutDraft.get(`${d.date}:${k}`)?.active) {
            const val = eatOutDraft.get(`${d.date}:${k}`)?.cost || '0';
            if (/^\d+$/.test(val)) sum += BigInt(val);
          }
        }
      }
      return sum;
    };
    const updateHybridBadges = () => {
      const eatout = calcWeekEatout();
      const remaining = weeklyRaw > eatout ? weeklyRaw - eatout : 0n;
      const dailyMax = money((weeklyRaw / 7n).toString());
      const badgeEl = root.querySelector('#planning-profile');
      if (!badgeEl) return;
      badgeEl.innerHTML = `
        <span class="profile-badge badge-budget">Ngân sách tuần: <strong>${money(profile.nganSachTuan)}</strong></span>
        ${eatout > 0n ? `<span class="profile-badge badge-eatout">Ăn ngoài của bạn: <strong>−${money(eatout.toString())}</strong></span>
        <span class="profile-badge badge-remaining ${weeklyRaw < eatout ? 'is-over' : ''}">Còn đi chợ: <strong>${weeklyRaw >= eatout ? money(remaining.toString()) : '0 VNĐ (Vượt)'}</strong></span>` : ''}
        <span class="profile-badge badge-daily">Mức tối đa mỗi ngày: <strong>${dailyMax}</strong></span>
        <span class="profile-badge badge-diet ${profile.cheDoAn !== 'AN_MAN' ? 'is-veg' : ''}">${dietText}</span>
      `;
    };
    updateHybridBadges();
    const picker = root.querySelector('#planning-week'); picker.value = calendar.start;
    picker.onchange = async () => {
      const version = ++sequence; const button = root.querySelector('#planning-generate'); button.disabled = true;
      try { const next = await profileRequest(`/calendar/week?start=${encodeURIComponent(picker.value)}`); if (!root.isConnected || version !== sequence) return; if (next.start !== calendar.start) { customInitialized = false; chosen.clear(); counts.clear(); requestedTypes.clear(); riceChoices.clear(); mealMinutes.clear(); eatOutDraft.clear(); batchDraft.clear(); batchTargets.clear(); activeDate = null; } calendar = next; renderConfig(); }
      catch (error) {
        if (root.isConnected && version === sequence) {
          picker.value = calendar.start;
          showError(root.querySelector('#planning-feedback'), 'Chưa tải được tuần mới. Bạn vẫn đang ở tuần trước đó. Hãy chọn lại ngày để thử lại.');
          button.disabled = false;
        }
      }
    };
    enhanceDatePicker(picker);
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    const validToday = calendar.days.find(d => d.date >= today)?.date || calendar.start;
    if (!activeDate || activeDate < today || !calendar.days.some(day => day.date === activeDate)) {
      activeDate = validToday;
    }
    function showDay(date) {
      activeDate = date;
      root.querySelectorAll('#planning-days > section').forEach(el=>{el.hidden=el.dataset.date!==date;});
      root.querySelectorAll('[data-config-day]').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.configDay===date)));
    }
    for (const day of calendar.days) {
      const isPast = day.date < today;
      const dayButton = document.createElement('button');
      dayButton.type = 'button';
      dayButton.dataset.configDay = day.date;
      dayButton.setAttribute('aria-label', `${dayName(day.date)}${isPast ? ' (Đã qua)' : ''}`);
      if (isPast) {
        dayButton.classList.add('is-past-day');
        dayButton.dataset.past = 'true';
      }
      const parsed = new Date(`${day.date}T00:00:00Z`);
      const weekday = document.createElement('span');
      weekday.className = 'day-name';
      weekday.textContent = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'][parsed.getUTCDay()];
      const dayDate = document.createElement('strong');
      dayDate.className = 'day-number';
      dayDate.textContent = day.date.slice(8, 10);
      dayButton.append(weekday, dayDate);
      if (isPast) {
        const pastBadge = document.createElement('span');
        pastBadge.className = 'day-past-badge';
        pastBadge.textContent = 'Đã qua';
        dayButton.append(pastBadge);
      }
      dayButton.onclick = () => showDay(day.date);
      root.querySelector('.planning-day-picker').append(dayButton);
      const group = document.createElement('section'); group.className = `planning-day${isPast ? ' is-past-day' : ''}`; group.dataset.date = day.date; group.hidden = day.date !== activeDate;
      const dayHeader = document.createElement('div'); dayHeader.className = 'planning-day-header';
      const dayInfo = document.createElement('div'); dayInfo.className = 'planning-day-info';
      const heading = document.createElement('h3'); heading.textContent = dayName(day.date); dayInfo.append(heading);
      const lunar = document.createElement('small'); lunar.className = 'auth-copy'; lunar.textContent = day.lunar ? `Âm ${day.lunar.day}/${day.lunar.month}${day.lunar.leap ? ' nhuận' : ''}` : 'Ngoài miền lịch âm'; dayInfo.append(lunar);
      if (isPast) {
        const pastTag = document.createElement('span');
        pastTag.className = 'planning-day-past-tag';
        pastTag.textContent = 'Đã qua';
        dayInfo.append(pastTag);
      }
      if (profile.cheDoAn === 'CHAY_TRUONG' || (profile.cheDoAn === 'CHAY_LINH_HOAT' && !(profile.ngayKhongAnChay || []).includes(day.date) && (profile.ngayAnChay.includes(day.date) || Boolean(day.lunar && [1, 15].includes(day.lunar.day))))) { const badge = document.createElement('span'); badge.className = 'planning-vegetarian'; badge.textContent = 'Chay'; badge.title = 'Ngày ăn chay'; dayInfo.append(badge); }
      dayHeader.append(dayInfo);
      group.append(dayHeader);
      if (isPast) {
        const pastBanner = document.createElement('div');
        pastBanner.className = 'planning-past-banner';
        pastBanner.innerHTML = '<span>⏱ Ngày này đã trôi qua. Bạn hãy chọn nấu các bữa từ hôm nay trở đi.</span>';
        group.append(pastBanner);
      }
      for (const [kind, name] of Object.entries(mealNames)) {
        const key = `${day.date}:${kind}`;
        const eatOutData = eatOutDraft.get(key);
        const accountEatsOut = Boolean(eatOutData?.active);
        if (accountEatsOut) {
          chosen.delete(key);
        }
        if (isPast) chosen.delete(key);
        const row = document.createElement('div');
        row.className = `planning-meal meal-${kind.toLowerCase()}${isPast ? ' is-past-meal' : ''}${!isPast && chosen.has(key) ? ' is-cooked' : ''}`;
        row.dataset.kind = kind;

        const head = document.createElement('div');
        head.className = 'planning-meal-head';

        const label = document.createElement('label');
        label.className = 'meal-toggle-label';
        const check = document.createElement('input');
        check.type = 'checkbox';
        check.className = 'sr-only-input';
        check.dataset.meal = key;
        check.checked = !isPast && chosen.has(key);
        if (isPast) check.disabled = true;

        const mealTitle = document.createElement('span');
        mealTitle.className = 'meal-title';
        mealTitle.textContent = name;

        label.append(check, mealTitle);

        const modeBar = document.createElement('div');
        modeBar.className = 'planning-meal-modes';
        modeBar.setAttribute('role', 'group');
        modeBar.setAttribute('aria-label', `Chế độ ${name} ${dayName(day.date)}`);
        const modeCookBtn = document.createElement('button');
        modeCookBtn.type = 'button';
        modeCookBtn.className = 'planning-mode-btn';
        modeCookBtn.dataset.mode = 'cook';
        modeCookBtn.textContent = 'Tự nấu';
        const modeEatBtn = document.createElement('button');
        modeEatBtn.type = 'button';
        modeEatBtn.className = 'planning-mode-btn';
        modeEatBtn.dataset.mode = 'eatout';
        modeEatBtn.textContent = 'Ăn ngoài';
        const modeSkipBtn = document.createElement('button');
        modeSkipBtn.type = 'button';
        modeSkipBtn.className = 'planning-mode-btn';
        modeSkipBtn.dataset.mode = 'skip';
        modeSkipBtn.textContent = 'Bỏ bữa';
        if (isPast) {
          modeCookBtn.disabled = true;
          modeEatBtn.disabled = true;
          modeSkipBtn.disabled = true;
        }
        modeBar.append(modeCookBtn, modeEatBtn, modeSkipBtn);

        const countWrapper = document.createElement('div');
        countWrapper.className = 'meal-count-stepper';
        const countMinus = document.createElement('button');
        countMinus.type = 'button';
        countMinus.className = 'meal-count-btn';
        countMinus.textContent = '−';
        countMinus.setAttribute('aria-label', `Giảm số món ${name}`);
        if (isPast) countMinus.disabled = true;

        const countLabel = document.createElement('label');
        countLabel.className = 'planning-count-label';
        const count = document.createElement('input');
        count.type = 'number';
        count.min = '1';
        count.step = '1';
        count.inputMode = 'numeric';
        count.value = counts.get(key) ?? chosen.get(key) ?? '1';
        count.dataset.count = key;
        count.setAttribute('aria-label', `Số món ${name} ${dayName(day.date)}`);
        if (isPast) count.disabled = true;
        countLabel.append(count);

        const countUnit = document.createElement('span');
        countUnit.className = 'meal-count-unit';
        countUnit.textContent = 'món';

        const countPlus = document.createElement('button');
        countPlus.type = 'button';
        countPlus.className = 'meal-count-btn';
        countPlus.textContent = '+';
        countPlus.setAttribute('aria-label', `Tăng số món ${name}`);
        if (isPast) countPlus.disabled = true;

        countMinus.onclick = () => {
          const val = parseInt(count.value, 10);
          if (val > 1) {
            count.value = String(val - 1);
            count.dispatchEvent(new Event('input'));
          }
        };
        countPlus.onclick = () => {
          const val = parseInt(count.value, 10) || 1;
          if (val < 8) {
            count.value = String(val + 1);
            count.dispatchEvent(new Event('input'));
          }
        };

        countWrapper.append(countMinus, countLabel, countUnit, countPlus);
        head.append(label);

        const typeOptions = document.createElement('div');
        typeOptions.className = 'planning-type-options';
        typeOptions.hidden = isPast;
        const typeHeading = document.createElement('p');
        typeHeading.className = 'planning-type-heading';
        typeHeading.textContent = 'Tùy chọn loại món';
        const typeSlots = document.createElement('div');
        typeSlots.className = 'planning-type-slots';
        typeOptions.append(typeHeading, typeSlots);
        function renderTypes() {
          typeSlots.replaceChildren();
          if (!/^[0-9]+$/.test(count.value) || BigInt(count.value)<1n || BigInt(count.value)>BigInt(Object.keys(dishTypes).length)) {
            typeSlots.textContent='Hệ thống hiện có 8 nhóm món để phối hợp. Hãy điều chỉnh số món để chọn loại riêng.'; return;
          }
          const values = requestedTypes.get(key) || [];
          for (let i=0;i<Number(count.value);i++) {
            const wrapper=document.createElement('label');wrapper.textContent=`Món ${i+1}`;
            const select=document.createElement('select');select.setAttribute('aria-label',`Loại món ${name} ${dayName(day.date)} ${i+1}`);select.add(new Option('Để hệ thống chọn',''));
            for(const [code,text] of Object.entries(dishTypes))select.add(new Option(text,code));select.value=values[i] || '';
            select.onchange=()=>{const next=requestedTypes.get(key)||[];next[i]=select.value||null;requestedTypes.set(key,next);if(!check.checked){check.checked=true;chosen.set(key,count.value);syncDay();}};
            wrapper.append(select);typeSlots.append(wrapper);
          }
        }
        refreshTypeOptions.add(renderTypes);
        renderTypes();
        count.addEventListener('input',renderTypes);

        const rice = document.createElement('div'); rice.className = 'planning-rice';
        const riceLabel = document.createElement('label'); const riceCheck = document.createElement('input');riceCheck.type='checkbox';riceCheck.dataset.rice=key;
        const riceState=riceChoices.get(key)||{enabled:true,tins:'1'};riceCheck.checked=!isPast && riceState.enabled;
        if (isPast) riceCheck.disabled = true;
        const riceCopy=document.createElement('span');riceCopy.className='rice-option-copy';
        const riceTitle=document.createElement('span');riceTitle.textContent='Cơm kèm';riceCopy.append(riceTitle);riceLabel.append(riceCheck,riceCopy);
        const riceAmount=document.createElement('input');riceAmount.type='text';riceAmount.inputMode='decimal';riceAmount.placeholder='0,5';riceAmount.value=riceState.tins;riceAmount.dataset.riceAmount=key;riceAmount.setAttribute('aria-label',`Số lon gạo ${name} ${dayName(day.date)} cho cả nhóm`);
        if (isPast) riceAmount.disabled = true;
        const amountLabel=document.createElement('div');amountLabel.className='rice-amount-control';amountLabel.setAttribute('role','group');amountLabel.setAttribute('aria-label',`Lượng gạo ${name} ${dayName(day.date)}`);
        const riceUnit=document.createElement('span');riceUnit.textContent='lon';
        const minus=document.createElement('button'),plus=document.createElement('button');
        for(const [button,text,action] of [[minus,'−','Giảm'],[plus,'+','Tăng']]){button.type='button';button.className='rice-step';button.textContent=text;button.setAttribute('aria-label',`${action} 0,5 lon gạo ${name} ${dayName(day.date)}`);}
        if (isPast) { minus.disabled = true; plus.disabled = true; }
        amountLabel.append(minus,riceAmount,riceUnit,plus);
        const parsedRice=()=>{const value=riceAmount.value.trim().replace(',','.');if(!/^\d+(\.\d+)?$/.test(value))return null;const [whole,fraction='']=value.split('.');const scale=Math.max(1,fraction.length),factor=10n**BigInt(scale);return {value:BigInt(whole)*factor+BigInt(fraction.padEnd(scale,'0')),factor,scale};};
        const updateRice=()=>{riceChoices.set(key,{enabled:riceCheck.checked,tins:riceAmount.value});amountLabel.hidden=!riceCheck.checked;const parsed=parsedRice();minus.disabled=!parsed||parsed.value<=parsed.factor/2n;};
        const stepRice=(direction)=>{const parsed=parsedRice();if(!parsed||parsed.value<=0n){riceAmount.value='1';updateRice();return;}const next=parsed.value+BigInt(direction)*(parsed.factor/2n);if(next<=0n)return;const digits=next.toString().padStart(parsed.scale+1,'0');riceAmount.value=(digits.slice(0,-parsed.scale)+'.'+digits.slice(-parsed.scale)).replace(/\.?0+$/,'');updateRice();};
        minus.onclick=()=>stepRice(-1);plus.onclick=()=>stepRice(1);
        riceCheck.onchange=()=>{if(riceCheck.checked&&!check.checked){check.checked=true;check.dispatchEvent(new Event('change'));}updateRice();};riceAmount.oninput=updateRice;
        rice.append(riceLabel,amountLabel);updateRice();

        row.append(head, modeBar);
        const options = document.createElement('details');
        options.className = 'planning-meal-options';
        options.hidden = !check.checked;
        const optionsTitle = document.createElement('summary');
        optionsTitle.innerHTML = '<span>Tùy chỉnh bữa</span><span class="planning-details-chevron" aria-hidden="true"></span>';
        const dishCount = document.createElement('div');
        dishCount.className = 'planning-meal-setting';
        const dishCountText = document.createElement('span');
        dishCountText.textContent = 'Số món';
        dishCount.append(dishCountText, countWrapper);
        options.append(optionsTitle, dishCount, typeOptions, rice);
        row.append(options);
        if (!isPast) {
          const timeLabel = document.createElement('label');
          timeLabel.className = 'planning-meal-setting planning-meal-time';
          const timeText = document.createElement('span');
          timeText.textContent = 'Số phút nấu tối đa';
          const timeInput = document.createElement('input');
          timeInput.type = 'number';
          timeInput.min = '1';
          timeInput.step = '1';
          timeInput.inputMode = 'numeric';
          timeInput.placeholder = 'VD: 30';
          timeInput.setAttribute('aria-label', 'Thời gian nấu tối đa (phút, tùy chọn)');
          timeInput.value = mealMinutes.get(key) || '';
          timeInput.oninput = () => mealMinutes.set(key, timeInput.value);
          timeLabel.append(timeText, timeInput);
          options.append(timeLabel);
          const timeHint = document.createElement('small');
          timeHint.id = `meal-time-hint-${day.date}-${kind}`;
          timeHint.className = 'planning-meal-time-hint';
          timeHint.textContent = 'Có thể để trống nếu không giới hạn.';
          timeInput.setAttribute('aria-describedby', timeHint.id);
          options.append(timeHint);
        }

        if (!isPast) {
          // Đột phá 2: Tùy chọn Ăn ngoài (trừ thẳng vào ngân sách đi chợ)
          const isEatout = accountEatsOut;
          const eatOutBar = document.createElement('div');
          eatOutBar.className = 'planning-eatout-bar' + (isEatout ? ' is-active' : '');
          const eatOutLabel = document.createElement('label');
          eatOutLabel.className = 'planning-eatout-label';
          const eatOutCheck = document.createElement('input');
          eatOutCheck.type = 'checkbox';
          eatOutCheck.className = 'planning-eatout-check';
          eatOutCheck.checked = isEatout;
          const eatOutSpan = document.createElement('span');
          eatOutSpan.innerHTML = `${icon('store')} Bạn ăn ngoài`;
          const eatOutHint = document.createElement('small');
          eatOutHint.className = 'planning-eatout-hint';
          eatOutHint.textContent = 'Chỉ ghi nhận chi phí ăn ngoài của bạn; chi phí của người khác tính riêng.';
          eatOutHint.hidden = !isEatout;
          const eatOutNote = document.createElement('input');
          eatOutNote.type = 'text';
          eatOutNote.maxLength = 120;
          eatOutNote.className = 'planning-eatout-note';
          eatOutNote.placeholder = 'Tên món (vd: Mỳ Quảng)';
          eatOutNote.value = eatOutData?.note || '';
          eatOutNote.setAttribute('aria-label', `Tên món ăn ngoài ${name}`);
          eatOutNote.hidden = !isEatout;
          const eatOutInput = document.createElement('input');
          eatOutInput.type = 'number';
          eatOutInput.min = '0';
          eatOutInput.step = '1000';
          eatOutInput.className = 'planning-eatout-input';
          eatOutInput.placeholder = 'Nhập tiền (đ)';
          eatOutInput.value = eatOutData?.cost || '';
          eatOutInput.setAttribute('aria-label', `Chi phí ăn ngoài của bạn ${name}`);
          eatOutInput.hidden = !isEatout;
          eatOutLabel.append(eatOutCheck, eatOutSpan);
          eatOutBar.append(eatOutLabel, eatOutHint, eatOutNote, eatOutInput);
          let batchBar = null;
          let batchSel = null;

          const updateEatOutDraft = () => {
            eatOutDraft.set(key, {active: eatOutCheck.checked, note: eatOutNote.value, cost: eatOutInput.value});
            updateHybridBadges();
            syncDay();
          };
          const setEatout = (active) => {
            eatOutCheck.checked = active;
            const reusedFrom = batchTargets.get(key);
            if (active && reusedFrom) {
              const sourceKey = `${reusedFrom.date}:${reusedFrom.kind}`;
              const sourceSelect = root.querySelector(`input[data-meal="${sourceKey}"]`)
                ?.closest('.planning-meal')
                ?.querySelector('.planning-batch-select');
              if (sourceSelect) {
                sourceSelect.value = '1';
                sourceSelect.dispatchEvent(new Event('change'));
              }
            }
            if (active && (batchDraft.get(key) || 1) > 1) {
              batchDraft.set(key, 1);
              if (batchSel) batchSel.value = '1';
              batchBar?.classList.remove('is-active');
              for (const [target, source] of batchTargets) {
                if (source.date !== day.date || source.kind !== kind) continue;
                batchTargets.delete(target);
                root.querySelector(`input[data-meal="${target}"]`)?.closest('.planning-meal')
                  ?.querySelector('.planning-batch-reused-note')?.remove();
              }
            }
            eatOutNote.hidden = !active;
            eatOutInput.hidden = !active;
            eatOutHint.hidden = !active;
            eatOutBar.classList.toggle('is-active', active);
            if (active) {
              check.checked = false;
              chosen.delete(key);
            }
            syncModeButtons();
            updateEatOutDraft();
            syncDay();
          };

          const syncModeButtons = () => {
            const mode = check.checked ? 'cook' : eatOutCheck.checked ? 'eatout' : 'skip';
            modeCookBtn.classList.toggle('is-active', mode === 'cook');
            modeEatBtn.classList.toggle('is-active', mode === 'eatout');
            modeSkipBtn.classList.toggle('is-active', mode === 'skip');
            row.classList.toggle('is-cooked', mode === 'cook');
            row.classList.toggle('is-eatout', mode === 'eatout');
          };
          modeCookBtn.onclick = () => {
            check.checked = true;
            chosen.set(key, count.value);
            if (eatOutCheck.checked) setEatout(false);
            syncDay();
            syncModeButtons();
          };
          modeEatBtn.onclick = () => {
            setEatout(true);
            syncDay();
            syncModeButtons();
          };
          modeSkipBtn.onclick = () => {
            if (check.checked) {
              check.checked = false;
              chosen.delete(key);
            }
            if (eatOutCheck.checked) setEatout(false);
            syncDay();
            syncModeButtons();
          };
          syncModeButtons();

          eatOutCheck.onchange = () => setEatout(eatOutCheck.checked);
          eatOutNote.oninput = updateEatOutDraft;
          eatOutInput.oninput = updateEatOutDraft;

          check.onchange = () => {
            if (check.checked) {
              chosen.set(key, count.value);
              if (eatOutCheck.checked) setEatout(false);
            } else {
              chosen.delete(key);
            }
            syncDay();
            syncModeButtons();
          };
          count.oninput = () => { counts.set(key, count.value); if (check.checked) chosen.set(key, count.value); };

          row.append(eatOutBar);

          // Đột phá 1: Nấu 1 bữa ăn nhiều bữa (Sáng -> Trưa/Tối trong ngày, hoặc Trưa/Tối -> các bữa tiếp theo)
          if (kind === 'SANG' || kind === 'TRUA' || kind === 'TOI') {
            const curMult = batchDraft.get(key) || 1;
            batchBar = document.createElement('div');
            batchBar.className = 'planning-batch-bar' + (curMult > 1 ? ' is-active' : '');
            const batchLabel = document.createElement('label');
            batchLabel.className = 'planning-batch-label';
            const batchIcon = document.createElement('span');
            batchIcon.textContent = 'Ghép bữa';
            batchSel = document.createElement('select');
            batchSel.className = 'planning-batch-select';
            batchSel.setAttribute('aria-label', `Nấu nhiều bữa ${name} ${dayName(day.date)}`);
            const opts = kind === 'SANG'
              ? [['1', 'Chỉ nấu bữa này'], ['2', 'Ăn luôn Trưa nay (×2)'], ['3', 'Ăn đến Tối nay (×3)']]
              : kind === 'TRUA'
                ? [['1', 'Chỉ nấu bữa này'], ['2', 'Ăn luôn Tối nay (×2)'], ['3', 'Ăn đến Trưa mai (×3)'], ['4', 'Ăn 2 ngày (×4)']]
                : [['1', 'Chỉ nấu bữa này'], ['2', 'Để dành Trưa mai (×2)'], ['3', 'Để dành cả ngày mai (×3)'], ['4', 'Ăn 2 ngày (×4)']];
            for (const [val, txt] of opts) batchSel.add(new Option(txt, val));
            const maxMult = kind === 'SANG' ? 3 : 4;
            batchSel.value = String(curMult >= 1 && curMult <= maxMult ? curMult : 1);
            batchLabel.append(batchIcon, batchSel);
            batchBar.append(batchLabel);

            const nextSlotsFor = (sDate, sKind, m) => {
              const res = [];
              let dtObj = new Date(`${sDate}T00:00:00Z`);
              let k = sKind;
              for (let i = 1; i < m; i++) {
                if (k === 'SANG') k = 'TRUA';
                else if (k === 'TRUA') k = 'TOI';
                else { dtObj.setUTCDate(dtObj.getUTCDate() + 1); k = 'TRUA'; }
                res.push({ date: dtObj.toISOString().slice(0, 10), kind: k });
              }
              return res;
            };

            batchSel.onchange = () => {
              const newMult = Number(batchSel.value);
              for (const [target, source] of batchTargets) {
                if (source.date !== day.date || source.kind !== kind) continue;
                batchTargets.delete(target);
                root.querySelector(`input[data-meal="${target}"]`)?.closest('.planning-meal')
                  ?.querySelector('.planning-batch-reused-note')?.remove();
              }
              batchDraft.set(key, newMult);
              batchBar.classList.toggle('is-active', newMult > 1);
              if (newMult > 1) {
                if (eatOutCheck.checked) setEatout(false);
                if (!check.checked) {
                  check.checked = true;
                  chosen.set(key, count.value);
                  row.classList.add('is-cooked');
                  if (eatOutCheck.checked) setEatout(false);
                }
                const types = requestedTypes.get(key) || [];
                if (!types[0]) {
                  types[0] = 'KHO';
                  requestedTypes.set(key, types);
                  renderTypes();
                }
                const targets = nextSlotsFor(day.date, kind, newMult);
                for (const tSlot of targets) {
                  batchTargets.set(`${tSlot.date}:${tSlot.kind}`, {date: day.date, kind});
                  const tRow = root.querySelector(`#planning-days > section[data-date="${tSlot.date}"] .meal-${tSlot.kind.toLowerCase()}`);
                  if (tRow) {
                    const tCheck = tRow.querySelector('input[data-meal]');
                    const tEatout = tRow.querySelector('.planning-eatout-check');
                    if (tEatout && tEatout.checked) { tEatout.checked = false; tEatout.dispatchEvent(new Event('change')); }
                    if (tCheck && tCheck.checked) { tCheck.checked = false; tCheck.dispatchEvent(new Event('change')); }
                    let note = tRow.querySelector('.planning-batch-reused-note');
                    if (!note) {
                      note = document.createElement('p');
                      note.className = 'planning-batch-reused-note';
                      tRow.append(note);
                    }
                    note.textContent = `Dùng lại món từ bữa ${mealNames[kind]} ${day.date.slice(8, 10)}/${day.date.slice(5, 7)} (đã ghép bữa)`;
                  }
                }
              }
              syncDay();
            };
            options.append(batchBar);
          }

          const source = batchTargets.get(key);
          if (source) {
            check.checked = false;
            chosen.delete(key);
            const note = document.createElement('p');
            note.className = 'planning-batch-reused-note';
            note.textContent = `Dùng lại món từ bữa ${mealNames[source.kind]} ${dayName(source.date)}`;
            row.append(note);
          }
        } else {
          check.onchange = () => { if (check.checked) chosen.set(key, count.value); else chosen.delete(key); syncDay(); };
          count.oninput = () => { counts.set(key, count.value); if (check.checked) chosen.set(key, count.value); };
        }

        group.append(row);
      }
      const syncDay = () => {
        for (const [source, multiplier] of batchDraft) {
          if (multiplier <= 1 || chosen.has(source)) continue;
          batchDraft.delete(source);
          const sourceRow = root.querySelector(`input[data-meal="${source}"]`)?.closest('.planning-meal');
          const select = sourceRow?.querySelector('.planning-batch-select');
          if (select) {
            select.value = '1';
          }
          sourceRow?.querySelector('.planning-batch-bar')?.classList.remove('is-active');
        }
        for (const [target, source] of batchTargets) {
          if (batchDraft.has(`${source.date}:${source.kind}`)) continue;
          batchTargets.delete(target);
          root.querySelector(`input[data-meal="${target}"]`)?.closest('.planning-meal')
            ?.querySelector('.planning-batch-reused-note')?.remove();
        }
        const boxes = [...group.querySelectorAll('input[data-meal]')];
        for (const box of boxes) {
          const mealEl = box.closest('.planning-meal');
          if (!mealEl) continue;
          mealEl.classList.toggle('is-cooked', box.checked);
          const options = mealEl.querySelector('.planning-meal-options');
          options.hidden = !box.checked;
          const eatChk = mealEl.querySelector('.planning-eatout-check');
          const mode = box.checked ? 'cook' : eatChk?.checked ? 'eatout' : 'skip';
          mealEl.classList.toggle('is-eatout', mode === 'eatout');
          mealEl.querySelectorAll('.planning-mode-btn').forEach(b => b.classList.toggle('is-active', b.dataset.mode === mode));
        }
      };
      syncDay();
      root.querySelector('#planning-days').append(group);
    }
    showDay(activeDate);

    const quickPanel = root.querySelector('#planning-quick-panel');
    const dayPickerEl = root.querySelector('.planning-day-picker');
    const daysEl = root.querySelector('#planning-days');
    const quickCountEl = root.querySelector('#planning-quick-count');
    const updateQuickCount = () => {
      if (quickCountEl) quickCountEl.textContent = `${chosen.size} bữa đã chọn`;
    };
    updateQuickCount();

    const setPlanMode = (mode) => {
      const isQuick = mode === 'quick';
      if (!isQuick && !customInitialized) {
        customInitialized = true;
        if (!Array.isArray(presetDays)) root.querySelector('[data-quick-preset="all"]')?.click();
      }
      planMode = isQuick ? 'quick' : 'custom';
      root.querySelectorAll('[data-plan-mode]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.planMode === mode)));
      if (quickPanel) quickPanel.hidden = !isQuick;
      if (dayPickerEl) dayPickerEl.hidden = isQuick;
      if (daysEl) daysEl.hidden = isQuick;
      root.querySelector('#planning-custom-types').hidden = isQuick;
      updateQuickCount();
    };
    root.querySelectorAll('[data-plan-mode]').forEach(b => {
      b.onclick = () => setPlanMode(b.dataset.planMode);
    });
    const enabledSections = [...root.querySelectorAll('#planning-days > section:not(.is-past-day)')];
    root.querySelectorAll('[data-quick-preset]').forEach(btn => {
      btn.onclick = () => {
        const preset = btn.dataset.quickPreset;
        root.querySelectorAll('[data-quick-preset]').forEach(x => x.classList.toggle('is-selected', x === btn));
        const allowedMeals = preset === 'lunch-dinner' ? new Set(['TRUA', 'TOI']) : new Set(['SANG', 'TRUA', 'TOI']);
        for (const sec of enabledSections) {
          sec.querySelectorAll('input[data-meal]').forEach(cb => {
            const kind = cb.dataset.meal.split(':')[1];
            const shouldCheck = allowedMeals.has(kind);
            if (cb.checked !== shouldCheck) {
              cb.checked = shouldCheck;
              cb.dispatchEvent(new Event('change'));
            }
          });
        }
        updateQuickCount();
      };
    });
    if (chosen.size === 0 && !hasSavedSelection && !Array.isArray(presetDays)) {
      root.querySelector('[data-quick-preset="all"]')?.click();
    }
    setPlanMode(planMode);
    root.querySelector('.planner-quick').addEventListener('change', updateQuickCount);

    root.scrollIntoView({ block: 'start' });
    root.querySelector('#planning-cancel').onclick = cancel;
    root.querySelector('#planning-generate').onclick = async (event) => {
      const feedback = root.querySelector('#planning-feedback');
      const meals = [];
      for (const [key, value] of chosen) {
        const [date, kind] = key.split(':');
        if (date < today) {
          chosen.delete(key);
          continue;
        }
        if (!/^[0-9]+$/.test(value) || BigInt(value) < 1n) { showError(feedback,'Số món của mỗi bữa phải là số nguyên từ 1 trở lên.'); return; }
        // Emit a validated integer literal instead of converting through a lossy JS Number.
        const types = requestedTypes.get(key);
        const typePart = types ? `,"types":${JSON.stringify(Array.from({length:Number(value)<=8?Number(value):0},(_,i)=>types[i]||null))}` : '';
        if(types && BigInt(value)>8n){showError(feedback,`Bữa ${mealNames[kind]} ${dayName(date)} có số món lớn hơn số loại món hiện có. Hãy giảm số món của bữa này.`);return;}
        const rice=riceChoices.get(key);let ricePart='';
        if(rice?.enabled){const tins=rice.tins.trim().replace(',','.');if(!/^\d+(\.\d+)?$/.test(tins)||!/[1-9]/.test(tins)){showError(feedback,`Vui lòng nhập số lon gạo lớn hơn 0 cho bữa ${mealNames[kind]} ${dayName(date)}.`);return;}ricePart=`,"riceTins":${JSON.stringify(tins)}`;}
        const mult = batchDraft.get(key) || 1;
        const minutes = mealMinutes.get(key) || '';
        if (minutes && (!/^[0-9]+$/.test(minutes) || !Number.isSafeInteger(Number(minutes)) || Number(minutes) < 1)) {
          showError(feedback, `Thời gian tối đa của bữa ${mealNames[kind]} ${dayName(date)} phải là số nguyên dương.`);
          return;
        }
        const timePart = minutes ? `,"maxMinutes":${Number(minutes)}` : '';
        const multPart = mult > 1 ? `,"multiplier":${mult}` : '';
        meals.push(`{"date":${JSON.stringify(date)},"loaiBua":${JSON.stringify(kind)},"count":${BigInt(value).toString()}${multPart}${typePart}${ricePart}${timePart}}`);
      }
      if (!meals.length) { showError(feedback,'Bạn chưa chọn bữa nào. Hãy tích ít nhất một bữa muốn tự nấu (từ hôm nay trở đi).'); return; }
      const eatOutMeals = [];
      for (const [key, entry] of eatOutDraft) {
        if (!entry.active) continue;
        const [date, kind] = key.split(':');
        const cost = entry.cost || '0';
        if (!/^[0-9]+$/.test(cost) || !Number.isSafeInteger(Number(cost))) {
          showError(feedback, `Chi phí ăn ngoài của bữa ${mealNames[kind]} ${dayName(date)} phải là số nguyên không âm.`);
          return;
        }
        eatOutMeals.push({ngayAn:date, loaiBua:kind, chiPhi:Number(cost), ghiChu:entry.note.trim() || null});
      }
      const eatOutPart = `,"eatOutMeals":${JSON.stringify(eatOutMeals)}`;
      const payload = `{"start":${JSON.stringify(calendar.start)},"meals":[${meals.join(',')}]${eatOutPart},"priorityOrder":${JSON.stringify([...priorityOrder])}}`;
      const button = event.currentTarget; button.disabled = true; picker.disabled = true; feedback.classList.remove('planning-error'); feedback.textContent = 'Đang tạo thực đơn…';
      try { model = await profileRequest('/planning/preview', { method: 'POST', body: payload, csrf: session.csrfToken }); renderPreview(); }
      catch (error) { if (root.isConnected) { showError(feedback,error.message); button.disabled = false; picker.disabled = false; } }
    };
    persist();
  }
  let previewMode = 'day';
  function renderPreview() {
    if (!root.isConnected) return;
    root.innerHTML = '<div class="planner-preview"><section class="card preview-header-card"><header class="preview-heading"><h2>Xem trước thực đơn</h2><p class="workflow-note"></p></header><div class="menu-tabs preview-tabs" role="group" aria-label="Chế độ xem trước"><button type="button" class="auth-secondary" data-preview-mode="day" aria-pressed="true">Theo ngày</button><button type="button" class="auth-secondary" data-preview-mode="week" aria-pressed="false">Theo tuần</button></div><div class="preview-day-picker" aria-label="Chọn ngày xem trước"></div></section><section class="planner preview-body-card"><div class="preview-day-heading"><h3 id="preview-day-title"></h3><p id="preview-day-total" role="status"></p></div><div id="preview-meals"></div></section><section class="card preview-footer-card"><dl class="preview-budget"></dl><p id="planning-feedback" role="alert" aria-live="polite"></p><div class="editor-actions preview-actions"><button type="button" class="auth-secondary" id="preview-cancel">Hủy</button><button type="button" class="auth-secondary" id="preview-edit"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>Điều chỉnh</button><button type="button" class="auth-primary" id="preview-save">Lưu thực đơn</button></div></section></div>';
    root.querySelector('.preview-heading p').textContent = `Thực đơn dành cho ${model.soNguoiAn || 1} người. Chọn từng ngày để xem và đổi món trước khi lưu.`;
    const days = Array.from({length:7},(_,i)=>{const date = new Date(`${model.start}T00:00:00Z`);date.setUTCDate(date.getUTCDate()+i);return date.toISOString().slice(0,10);});
    const eatoutSum = BigInt(String(model.eatOutTotal || '0').split('.')[0]);
    const metrics = eatoutSum > 0n
      ? [['Còn lại để tự nấu', model.nganSach], ['Mức tối đa mỗi ngày', model.nganSachNgay], ['Ước tính tự nấu', model.tongDuToan]]
      : [['Ngân sách tuần', model.nganSach], ['Mức tối đa mỗi ngày', model.nganSachNgay], ['Ước tính cả tuần', model.tongDuToan]];
    for (const [index,[label,value]] of metrics.entries()) { const group = document.createElement('div'); if(index===2)group.className='preview-budget-main'; const title = document.createElement('dt'); title.textContent = label; const amount = document.createElement('dd'); amount.textContent = money(value); group.append(title,amount); root.querySelector('.preview-budget').append(group); }
    if (!days.includes(previewDay)) previewDay = model.meals[0]?.date || model.start;
    for (const date of days) {
      const button = document.createElement('button'); button.type = 'button'; button.dataset.previewDate = date; button.setAttribute('aria-label',dayName(date));
      const weekday = document.createElement('span'); weekday.className = 'day-name';
      const number = document.createElement('strong'); number.className = 'day-number';
      weekday.textContent = ['CN','T2','T3','T4','T5','T6','T7'][new Date(`${date}T00:00:00Z`).getUTCDay()];
      number.textContent = date.slice(8);
      button.append(weekday, number);
      button.onclick = () => { previewDay = date; previewMode = 'day'; renderDay(); };
      root.querySelector('.preview-day-picker').append(button);
    }
    root.querySelectorAll('[data-preview-mode]').forEach(btn => {
      btn.onclick = () => { previewMode = btn.dataset.previewMode; renderDay(); };
    });
    function calcDayTotal(targetDate) {
      const total = model.meals.filter(meal=>meal.date===targetDate).reduce((sum,meal)=>sum+meal.dishes.reduce((cost,dish)=>cost+BigInt(dish.chiPhi.split('.')[0]),0n)+BigInt(meal.rice?.chiPhi?.split('.')[0]||'0'),0n);
      const eatOut = (model.eatOutMeals || []).filter(meal => meal.ngayAn === targetDate)
        .reduce((sum, meal) => sum + BigInt(String(meal.chiPhi).split('.')[0]), 0n);
      return total + eatOut;
    }
    function renderMealsForDate(targetDate, container) {
      for (const [kind,label] of Object.entries(mealNames)) {
        const mealIndex = model.meals.findIndex(meal=>meal.date===targetDate&&meal.loaiBua===kind), meal = model.meals[mealIndex];
        const card = document.createElement('section'); card.className = 'meal-card preview-meal'; if(!meal)card.classList.add('preview-meal-empty');
        const head = document.createElement('div'); head.className = 'preview-meal-heading'; const title = document.createElement('h3'); title.textContent = label; head.append(title);
        if (meal) { const count = document.createElement('span'); count.textContent = `${meal.count} món${meal.rice?' + cơm':''}`; head.append(count); }
        card.append(head);
        const accountEatOut = model.eatOutMeals?.find(e => e.ngayAn === targetDate && e.loaiBua === kind);
        if (meal?.maxMinutes != null) {
          const time = document.createElement('p');
          time.textContent = `Thời gian ước tính: ${meal.estimatedMinutes} / ${meal.maxMinutes} phút`;
          card.append(time);
        }
        if (!meal) {
          const srcRef = batchTargets.get(`${targetDate}:${kind}`);
          const srcMeal = srcRef ? model.meals.find(m => m.date === srcRef.date && m.loaiBua === srcRef.kind) : null;
          if (srcMeal?.dishes?.length) {
            card.classList.remove('preview-meal-empty');
            const reuseTag = document.createElement('span');
            reuseTag.textContent = `Ăn lại món bữa ${mealNames[srcRef.kind]} ${srcRef.date.slice(8, 10)}/${srcRef.date.slice(5, 7)}`;
            head.append(reuseTag);
            for (const dish of srcMeal.dishes) {
              const row = document.createElement('div'); row.className = 'menu-dish preview-dish';
              const main = document.createElement('div'); main.className = 'preview-dish-main';
              const img = document.createElement('img'); img.className = 'menu-dish-photo';
              img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
              img.alt = dish.tenMon; img.loading = 'lazy';
              const body = document.createElement('div'); body.className = 'preview-dish-body';
              const name = document.createElement('strong'); name.textContent = dish.tenMon;
              const diet = document.createElement('span'); diet.className = 'preview-diet';
              diet.textContent = `Ghép bữa từ bữa ${mealNames[srcRef.kind]}`;
              body.append(name, diet); main.append(img, body);
              row.append(main); card.append(row);
            }
          } else {
            const empty = document.createElement('p'); empty.className = 'auth-copy';
            if (accountEatOut) {
              empty.textContent = `Bạn ăn ngoài (${money(String(accountEatOut.chiPhi))})`;
            } else {
              empty.textContent = 'Không tự nấu';
            }
            card.append(empty);
          }
        }
        else {meal.dishes.forEach((dish,slotIndex)=>{
          const row = document.createElement('div'); row.className = 'menu-dish preview-dish';
          const main = document.createElement('div'); main.className = 'preview-dish-main';
          const img = document.createElement('img');
          img.className = 'menu-dish-photo';
          img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
          img.alt = dish.tenMon;
          img.loading = 'lazy';
          const body = document.createElement('div'); body.className = 'preview-dish-body';
          const name = document.createElement('strong'); name.textContent = dish.tenMon;
          const heading = document.createElement('div');
          heading.className = 'preview-dish-heading';
          const cost = document.createElement('span');
          cost.className = 'preview-dish-cost';
          cost.textContent = money(dish.chiPhi);
          heading.append(name, cost);

          const actions = document.createElement('div');
          actions.className = 'preview-dish-actions';
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'auth-secondary preview-swap-action';
          button.title = 'Đổi món';
          button.innerHTML = icon('repeat');
          button.dataset.swap = `${mealIndex}:${slotIndex}`;
          button.setAttribute('aria-label', `Đổi món ${dish.tenMon}`);
          button.onclick = () => chooseReplacement(mealIndex, slotIndex);
          actions.append(button);
          body.append(heading, actions);
          main.append(img, body);
          row.append(main);
          card.append(row);
        });
        if(meal.rice){
          const row=document.createElement('div');row.className='preview-rice';
          const top=document.createElement('div');top.className='preview-rice-top';
          const name=document.createElement('strong');name.textContent='Cơm trắng';
          const cost=document.createElement('span');cost.className='preview-rice-cost';cost.textContent=money(meal.rice.chiPhi);
          top.append(name,cost);
          row.append(top);card.append(row);
        }}
        container.append(card);
      }
    }
    function renderDay() {
      root.querySelectorAll('[data-preview-mode]').forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.previewMode === previewMode)));
      root.querySelectorAll('[data-preview-date]').forEach(button => button.setAttribute('aria-pressed', String(previewMode === 'day' && button.dataset.previewDate === previewDay)));
      root.querySelector('.preview-day-picker').hidden = previewMode === 'week';
      const dayHeading = root.querySelector('.preview-day-heading');
      const bodyCard = root.querySelector('.preview-body-card');
      const list = root.querySelector('#preview-meals');
      bodyCard.classList.toggle('is-week-mode', previewMode === 'week');
      list.classList.toggle('is-week-mode', previewMode === 'week');
      list.replaceChildren();
      if (previewMode === 'week') {
        dayHeading.hidden = true;
        for (const d of days) {
          const dayWrap = document.createElement('section');
          dayWrap.className = 'preview-week-day';
          const dh = document.createElement('div');
          dh.className = 'preview-day-heading';
          const h3 = document.createElement('h3');
          h3.textContent = dayName(d);
          const tot = document.createElement('p');
          tot.textContent = `Ước tính ${money(String(calcDayTotal(d)))} / ${money(model.nganSachNgay)}`;
          dh.append(h3, tot);
          const mealsGrid = document.createElement('div');
          mealsGrid.className = 'preview-week-meals';
          renderMealsForDate(d, mealsGrid);
          dayWrap.append(dh, mealsGrid);
          list.append(dayWrap);
        }
      } else {
        dayHeading.hidden = false;
        const previewTitle = root.querySelector('#preview-day-title');
        previewTitle.textContent = dayName(previewDay);
        previewTitle.hidden = true;
        root.querySelector('#preview-day-total').textContent = `Ước tính ${money(String(calcDayTotal(previewDay)))} / ${money(model.nganSachNgay)}`;
        renderMealsForDate(previewDay, list);
      }
    }
    renderDay();
    root.scrollIntoView({ block: 'start' });
    root.querySelector('#preview-cancel').onclick = cancel;
    root.querySelector('#preview-edit').onclick = () => { model = null; previewDay = null; renderConfig(); };
    root.querySelector('#preview-save').onclick = confirmDialog;
    persist();
  }
  function chooseReplacement(mealIndex, slotIndex) {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog replacement-dialog'; dialog.innerHTML = '<h2>Chọn món thay thế</h2><div class="replacement-choices" role="status">Đang tải…</div><p role="alert" class="replace-error"></p><button type="button" class="auth-secondary">Đóng</button>';
    dialog.setAttribute('aria-label', 'Chọn món thay thế'); root.append(dialog); dialog.querySelector('button').onclick = () => dialog.close(); dialog.onclose = () => dialog.remove(); let swapping = false; dialog.oncancel = event => { if (swapping) event.preventDefault(); }; arrangeDialog(dialog); dialog.showModal();
    async function fetchOptions() {
      const panel = dialog.querySelector('.replacement-choices');
      try {
        const data = await profileRequest('/planning/alternatives', { method: 'POST', body: { proof: model.proof, mealIndex, slotIndex }, csrf: session.csrfToken }); if (!dialog.isConnected) return; panel.replaceChildren();
        if (!data.choices.length) panel.textContent = 'Chưa có món thay thế đáp ứng các điều kiện của kế hoạch.';
        for (const dish of data.choices) {
          const button = document.createElement('button'); button.type = 'button'; button.className = 'auth-secondary'; const name = document.createElement('span'); name.textContent = dish.tenMon; const cost = document.createElement('span'); cost.className = 'replacement-cost'; cost.textContent = money(dish.chiPhi); button.append(name, cost);
          button.onclick = async () => {
            swapping = true; const buttons = dialog.querySelectorAll('button'); buttons.forEach(x => { x.disabled = true; });
            try { model = await profileRequest('/planning/swap', { method: 'POST', body: { proof: model.proof, mealIndex, slotIndex, maPhienBan: dish.maPhienBan }, csrf: session.csrfToken }); dialog.close(); renderPreview(); }
            catch (error) { showError(dialog.querySelector('.replace-error'),error.message); buttons.forEach(x => { x.disabled = false; }); }
            finally { swapping = false; }
          }; panel.append(button);
        }
      } catch (error) {
        showError(panel,error.message); const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại'; retry.onclick = fetchOptions; panel.append(retry);
      }
    }
    fetchOptions();
  }
  function confirmDialog() {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog confirm-save-dialog'; dialog.setAttribute('aria-label', 'Xác nhận lưu thực đơn');
    dialog.innerHTML = '<h2>Xác nhận lưu thực đơn</h2><p>Lưu thực đơn để dùng các bữa đã chọn khi lập danh sách đi chợ.</p><p class="confirm-error" role="alert"></p><div class="editor-actions"><button type="button" class="auth-secondary" id="confirm-back">Quay lại</button><button type="button" class="auth-primary" id="confirm-save">Lưu thực đơn</button></div>';
    root.append(dialog); dialog.onclose = () => dialog.remove(); dialog.querySelector('#confirm-back').onclick = () => dialog.close(); arrangeDialog(dialog, { size: 'compact' }); dialog.showModal();
    let saving = false; dialog.oncancel = (event) => { if (saving) event.preventDefault(); };
    dialog.querySelector('#confirm-save').onclick = async () => {
      if (saving) return; saving = true; const buttons = dialog.querySelectorAll('button'); buttons.forEach(x => { x.disabled = true; }); dialog.querySelector('.confirm-error').textContent = 'Đang lưu…';
      try {
        const saved = await profileRequest('/planning/confirm', { method: 'POST', body: { proof: model.proof }, csrf: session.csrfToken });
        store.clear(); dialog.close();
        showNextStepPrompt({
          title: 'Đã lưu thực đơn tuần',
          body: 'Chọn các bữa cần mua để Comi gom nguyên liệu thành một danh sách.',
          actions: [{ label: 'Lập danh sách đi chợ', href: `#/shopping?start=${encodeURIComponent(saved.start)}`, primary: true }],
        });
        if (root.isConnected) onSaved(saved.start);
      }
      catch (error) { showError(dialog.querySelector('.confirm-error'),error.status === 0 || error.status >= 500 ? 'Chưa thể lưu thực đơn. Nội dung đang chọn vẫn được giữ. Vui lòng thử lại.' : error.message); buttons.forEach(x => { x.disabled = false; }); saving = false; }
    };
  }
  if(model)renderPreview();else renderConfig();
  persist();
}
