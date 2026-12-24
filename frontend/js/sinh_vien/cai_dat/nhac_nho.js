import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { hien_goi_y } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';

const STORAGE_KEY = 'comi_reminders_v1';

function doc_cau_hinh() {
  try {
    return (
      JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null') || {
        enabled: false,
        cookTime: '17:00',
        shopTime: '08:00',
        budgetAlert: true,
      }
    );
  } catch {
    return { enabled: false, cookTime: '17:00', shopTime: '08:00', budgetAlert: true };
  }
}

function tai_lich_ics(cfg) {
  const pad = (n) => String(n).padStart(2, '0');
  const now = new Date();
  const ymd = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}`;
  const [ch, cm] = (cfg.cookTime || '17:00').split(':');
  const [sh, sm] = (cfg.shopTime || '08:00').split(':');
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Comi//Meal Reminder//VI',
    'BEGIN:VEVENT',
    `UID:comi-cook-${ymd}@comi.local`,
    `DTSTART:${ymd}T${pad(ch)}${pad(cm)}00`,
    'RRULE:FREQ=DAILY',
    'SUMMARY:Comi — Chuẩn bị nấu bữa ăn',
    'DESCRIPTION:Mở Comi để xem thực đơn và công thức hôm nay.',
    'END:VEVENT',
    'BEGIN:VEVENT',
    `UID:comi-shop-${ymd}@comi.local`,
    `DTSTART:${ymd}T${pad(sh)}${pad(sm)}00`,
    'RRULE:FREQ=WEEKLY;BYDAY=MO,TH',
    'SUMMARY:Comi — Đi chợ theo danh sách tuần',
    'DESCRIPTION:Mở danh sách đi chợ Comi để mua nguyên liệu tiết kiệm.',
    'END:VEVENT',
    'END:VCALENDAR',
  ].join('\r\n');
  const blob = new Blob([lines], { type: 'text/calendar;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'comi-nhac-nho.ics';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

let reminderTimer = null;
let lastNotifiedKey = '';

export function dung_nhac_nho() {
  if (reminderTimer) {
    clearInterval(reminderTimer);
    reminderTimer = null;
  }
}

export function khoi_dong_nhac_nho() {
  if (reminderTimer) return;
  reminderTimer = setInterval(() => {
    const cfg = doc_cau_hinh();
    if (!cfg.enabled) return;
    const now = new Date();
    const hhmm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
    const key = `${now.toDateString()}-${hhmm}`;
    if (key === lastNotifiedKey) return;
    let msg = '';
    if (hhmm === cfg.cookTime) msg = 'Đến giờ chuẩn bị nấu ăn rồi! Mở Comi để xem công thức hôm nay.';
    else if (hhmm === cfg.shopTime) msg = 'Nhắc đi chợ: Kiểm tra danh sách cần mua trên Comi nhé!';
    if (!msg) return;
    lastNotifiedKey = key;
    if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
      new Notification('Comi — Nhắc nhở bữa ăn', { body: msg });
    } else {
      hien_goi_y({ title: 'Nhắc nhở Comi', body: msg });
    }
  }, 30000);
}

export function kiem_tra_canh_bao_ngan_sach(weekKey, percent) {
  const cfg = doc_cau_hinh();
  if (cfg.budgetAlert === false || percent == null || percent < 80) return;
  const alertedKey = `comi_budget_alert_${weekKey}`;
  try {
    if (sessionStorage.getItem(alertedKey)) return;
    sessionStorage.setItem(alertedKey, '1');
  } catch {}
  const msg =
    percent >= 100
      ? `Chi tiêu tuần này đã đạt ${percent.toFixed(0)}% (vượt ngân sách chốt).`
      : `Chi tiêu tuần này đã đạt ${percent.toFixed(0)}% ngân sách chốt — hãy cân đối các bữa còn lại.`;
  if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
    new Notification('Comi — Cảnh báo ngân sách', { body: msg });
  } else {
    hien_goi_y({ title: 'Cảnh báo ngân sách tuần', body: msg });
  }
}

export function mo_hop_thoai_nhac_nho() {
  const cfg = doc_cau_hinh();
  const dlg = document.createElement('dialog');
  dlg.className = 'profile-dialog';
  dlg.setAttribute('aria-label', 'Nhắc nhở tự động & Lịch');
  dlg.innerHTML = `<form class="reminder-form">
    <h2>Nhắc nhở tự động &amp; Lịch</h2>
    <p>Hoàn toàn miễn phí bằng thông báo trình duyệt (Web Notification) và tệp lịch <code>.ics</code> (nhập được vào Google Calendar / Apple Calendar).</p>
    <label class="auth-checkbox"><input type="checkbox" name="enabled"${cfg.enabled ? ' checked' : ''}> Bật nhắc nhở trên trình duyệt</label>
    <label>Giờ nhắc nấu ăn hằng ngày<input type="time" name="cookTime" value="${cfg.cookTime || '17:00'}"></label>
    <label>Giờ nhắc đi chợ<input type="time" name="shopTime" value="${cfg.shopTime || '08:00'}"></label>
    <label class="auth-checkbox"><input type="checkbox" name="budgetAlert"${cfg.budgetAlert !== false ? ' checked' : ''}> Cảnh báo khi chi tiêu đạt từ 80% ngân sách tuần</label>
    <div class="editor-actions">
      <button type="button" class="auth-secondary" data-close>Đóng</button>
      <button type="button" class="auth-secondary" data-ics>Tải lịch (.ics)</button>
      <button type="submit" class="auth-primary">Lưu cài đặt</button>
    </div>
  </form>`;
  const form = dlg.querySelector('form');
  form.querySelector('[data-close]').onclick = () => dlg.close();
  form.querySelector('[data-ics]').onclick = () => {
    tai_lich_ics({
      cookTime: form.cookTime.value,
      shopTime: form.shopTime.value,
    });
    hien_goi_y({
      title: 'Đã tải tệp lịch .ics',
      body: 'Mở tệp comi-nhac-nho.ics để thêm lịch nhắc đi chợ & nấu ăn vào điện thoại hoặc Google Calendar.',
    });
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    const next = {
      enabled: form.enabled.checked,
      cookTime: form.cookTime.value || '17:00',
      shopTime: form.shopTime.value || '08:00',
      budgetAlert: form.budgetAlert.checked,
    };
    if (next.enabled && typeof Notification !== 'undefined' && Notification.permission === 'default') {
      await Notification.requestPermission().catch(() => {});
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    khoi_dong_nhac_nho();
    dlg.close();
    hien_goi_y({ title: 'Đã lưu cài đặt nhắc nhở', body: 'Các nhắc nhở sẽ hoạt động miễn phí ngay trên trình duyệt.' });
  };
  document.body.append(dlg);
  dlg.onclose = () => dlg.remove();
  sap_xep_hop_thoai(dlg, { size: 'compact' });
  dlg.showModal();
}
