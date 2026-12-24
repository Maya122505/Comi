import { dat_chu_so_huu_nhap, xoa_cac_ban_nhap } from '../bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
let thong_bao_xac_thuc_cho = '';
function lay_thong_bao_xac_thuc() {
  const thong_bao = thong_bao_xac_thuc_cho;
  thong_bao_xac_thuc_cho = '';
  return thong_bao;
}
export { lay_thong_bao_xac_thuc };
class LoiApi extends Error {
  constructor(thong_bao, trang_thai = 0) {
    super(thong_bao);
    this.name = 'ApiError';
    this.status = trang_thai;
  }
}
export { LoiApi };
function thay_duong_dan(hash) {
  const trang_thai = window.history.state;
  const trang = trang_thai?.comiPage;
  const tiep_theo_trang_thai = trang
    ? {
        ...trang_thai,
        comiPage: {
          ...trang,
          hash,
        },
      }
    : trang_thai;
  window.history.replaceState(tiep_theo_trang_thai, '', hash);
}
export { thay_duong_dan };
async function kiem_tra_may_chu({ timeout: thoi_gian_cho = 5000 } = {}) {
  const controller = new AbortController();
  const bo_hen_gio = setTimeout(() => controller.abort(), thoi_gian_cho);
  try {
    const phan_hoi = await fetch('/api/health', {
      headers: {
        Accept: 'application/json',
      },
      credentials: 'same-origin',
      cache: 'no-store',
      signal: controller.signal,
    });
    if (!phan_hoi.ok) throw new LoiApi('Chưa thể kết nối. Vui lòng thử lại.', phan_hoi.status);
    const noi_dung = await phan_hoi.json();
    if (noi_dung.status !== 'ok' || noi_dung.database !== 'not_checked') {
      throw new LoiApi('Phản hồi không hợp lệ. Vui lòng thử lại.');
    }
    return noi_dung;
  } catch (loi) {
    if (loi instanceof LoiApi) throw loi;
    throw new LoiApi('Chưa thể kết nối. Vui lòng thử lại.');
  } finally {
    clearTimeout(bo_hen_gio);
  }
}

// undefined means this document has not checked the cookie; null means signed out.
export { kiem_tra_may_chu };
let phien_trong_tab;
let lan_kiem_tra_phien;
let phien_ban_phien = 0;
let bo_hen_het_han;
const khoa_doi_xac_thuc = 'comi:auth-change';
const du_lieu_sinh_vien = new Map();
function ghi_nho_phien(phien) {
  du_lieu_sinh_vien.clear();
  phien_ban_phien++;
  lan_kiem_tra_phien = undefined;
  clearTimeout(bo_hen_het_han);
  phien_trong_tab = phien;
  dat_chu_so_huu_nhap(phien?.account ?? null);
  if (phien) {
    const con_lai = Date.parse(phien.expiresAt) - Date.now();
    if (Number.isFinite(con_lai)) bo_hen_het_han = setTimeout(het_han_phien, Math.max(0, con_lai));
  }
}
function het_han_phien() {
  if (phien_trong_tab === null) return;
  thong_bao_xac_thuc_cho = 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại';
  xoa_du_lieu_phien_cuc_bo();
  ghi_nho_phien(null);
  window.dispatchEvent(new Event('comi-session-invalidated'));
}
function kiem_tra_lai_cookie() {
  xoa_du_lieu_phien_cuc_bo();
  ghi_nho_phien(undefined);
  window.dispatchEvent(new Event('comi-session-invalidated'));
}
window.addEventListener('storage', (su_kien) => {
  if (su_kien.key === khoa_doi_xac_thuc) kiem_tra_lai_cookie();
});
window.addEventListener('pageshow', (su_kien) => {
  if (su_kien.persisted) kiem_tra_lai_cookie();
});
function lay_phien_hien_tai() {
  if (phien_trong_tab && Date.parse(phien_trong_tab.expiresAt) <= Date.now()) het_han_phien();
  if (phien_trong_tab === null) throw new LoiApi('Vui lòng đăng nhập lại.', 401);
  if (phien_trong_tab && Number.isFinite(Date.parse(phien_trong_tab.expiresAt)))
    return phien_trong_tab;
  if (!lan_kiem_tra_phien) {
    const phien_ban = phien_ban_phien;
    lan_kiem_tra_phien = gui_yeu_cau_xac_thuc('me').then(
      (phien) => {
        if (phien_ban !== phien_ban_phien) return lay_phien_hien_tai();
        ghi_nho_phien(phien);
        return phien;
      },
      (loi) => {
        if (phien_ban !== phien_ban_phien) return lay_phien_hien_tai();
        lan_kiem_tra_phien = undefined;
        if (loi.status === 401) ghi_nho_phien(null);
        throw loi;
      },
    );
  }
  return lan_kiem_tra_phien;
}
function xoa_du_lieu_phien_cuc_bo() {
  xoa_cac_ban_nhap();
  try {
    for (let i = sessionStorage.length - 1; i >= 0; i -= 1) {
      const k = sessionStorage.key(i);
      if (
        k &&
        (k.startsWith('comi:ai-chat:') ||
          k.startsWith('comi_budget_alert_') ||
          k === 'comi-ricecooker-mode')
      ) {
        sessionStorage.removeItem(k);
      }
    }
  } catch {
    /* Storage unavailable. */
  }
  try {
    if (typeof caches !== 'undefined') {
      caches.delete('comi-api-offline-v1').catch(() => {});
    }
    navigator.serviceWorker?.controller?.postMessage?.({ type: 'CLEAR_API_CACHE' });
  } catch {
    /* Cache API unavailable. */
  }
}
async function yeu_cau_xac_thuc(duong_dan, tuy_chon = {}) {
  if (duong_dan === 'me') return lay_phien_hien_tai();
  const ket_qua = await gui_yeu_cau_xac_thuc(duong_dan, tuy_chon);
  if (duong_dan === 'login' || duong_dan === 'logout') {
    xoa_du_lieu_phien_cuc_bo();
    ghi_nho_phien(duong_dan === 'login' ? ket_qua : null);
    // Only a change marker crosses tabs. Each tab reads its own current cookie.
    try {
      localStorage.setItem(khoa_doi_xac_thuc, `${Date.now()}-${Math.random()}`);
    } catch {
      /* Storage unavailable. */
    }
  }
  return ket_qua;
}
export { yeu_cau_xac_thuc };
async function gui_kem_phien(dia_chi, tuy_chon) {
  const phien_ban = phien_ban_phien;
  const phan_hoi = await fetch(dia_chi, tuy_chon);
  if (phan_hoi.status === 401 && phien_ban === phien_ban_phien) het_han_phien();
  return phan_hoi;
}
export { gui_kem_phien };
async function gui_yeu_cau_xac_thuc(
  duong_dan,
  { method: phuong_thuc = 'GET', body: noi_dung, csrf: ma_csrf } = {},
) {
  const controller = new AbortController();
  const bo_hen_gio = setTimeout(() => controller.abort(), 15000);
  try {
    const headers = {
      Accept: 'application/json',
    };
    if (noi_dung) headers['Content-Type'] = 'application/json';
    if (ma_csrf) headers['X-CSRF-Token'] = ma_csrf;
    const phan_hoi = await fetch(`/api/auth/${duong_dan}`, {
      method: phuong_thuc,
      headers,
      credentials: 'same-origin',
      cache: 'no-store',
      body: noi_dung ? JSON.stringify(noi_dung) : undefined,
      signal: controller.signal,
    });
    const du_lieu = phan_hoi.status === 204 ? null : await phan_hoi.json();
    if (!phan_hoi.ok)
      throw new LoiApi(
        du_lieu?.error?.message || 'Chưa thể xử lý. Vui lòng thử lại.',
        phan_hoi.status,
      );
    return du_lieu;
  } catch (loi) {
    if (loi instanceof LoiApi) throw loi;
    throw new LoiApi('Chưa thể kết nối. Vui lòng thử lại.');
  } finally {
    clearTimeout(bo_hen_gio);
  }
}

// Week endpoints accept any day in the week and default to today in Vietnam.
function khoa_du_lieu_sinh_vien(duong_dan) {
  const khop = /^\/(menus|shopping|calendar)\/week(?:\?start=(\d{4}-\d{2}-\d{2}))?$/.exec(
    duong_dan,
  );
  if (!khop) return duong_dan;
  const ngay = khop[2] ?? new Date(Date.now() + 7 * 3600000).toISOString().slice(0, 10);
  const monday = new Date(ngay + 'T00:00:00Z');
  if (!Number.isFinite(monday.getTime()) || monday.toISOString().slice(0, 10) !== ngay)
    return duong_dan;
  monday.setUTCDate(monday.getUTCDate() - ((monday.getUTCDay() + 6) % 7));
  return '/' + khop[1] + '/week?start=' + monday.toISOString().slice(0, 10);
}
const nhom_du_lieu_bua_an = ['menus', 'meals', 'plans', 'shopping', 'statistics'];
const nhom_can_lam_moi = {
  favorites: ['favorites'],
  feedback: ['feedback'],
  notifications: ['notifications'],
  profile: ['profile', 'catalog', ...nhom_du_lieu_bua_an],
  pantry: ['pantry', ...nhom_du_lieu_bua_an],
  'personal-prices': ['personal-prices', 'profile', 'catalog', ...nhom_du_lieu_bua_an],
  'blocked-dishes': ['blocked-dishes', 'pantry', 'catalog'],
  room: ['room', 'shopping', 'menus'],
  proposals: ['proposals', 'catalog', 'meals', 'plans'],
  shopping: ['pantry', 'room', ...nhom_du_lieu_bua_an],
  meals: ['pantry', ...nhom_du_lieu_bua_an],
  plans: nhom_du_lieu_bua_an,
  planning: nhom_du_lieu_bua_an,
  'eat-out': nhom_du_lieu_bua_an,
  'ai-chat': ['ai-chat'],
};
function xoa_du_lieu_lien_quan(duong_dan) {
  if (
    [
      '/planning/preview',
      '/planning/swap',
      '/planning/alternatives',
      '/planning/restore',
      '/proposals/quote',
      '/ai-chat',
    ].includes(duong_dan)
  )
    return;
  const affected = nhom_can_lam_moi[duong_dan.split(/[/?]/)[1]];
  for (const khoa of du_lieu_sinh_vien.keys()) {
    if (!affected || affected.includes(khoa.split(/[/?]/)[1])) du_lieu_sinh_vien.delete(khoa);
  }
}
async function yeu_cau_du_lieu(duong_dan, tuy_chon = {}) {
  const phuong_thuc = tuy_chon.method ?? 'GET';
  if (phien_trong_tab?.account?.vaiTro !== 'SINH_VIEN' || duong_dan.startsWith('/admin/')) {
    return yeu_cau_json(duong_dan, tuy_chon);
  }
  if (Date.parse(phien_trong_tab.expiresAt) <= Date.now()) {
    het_han_phien();
    throw new LoiApi('Vui lòng đăng nhập lại.', 401);
  }
  if (phuong_thuc !== 'GET') {
    const phien_ban = phien_ban_phien;
    try {
      const ket_qua = await yeu_cau_json(duong_dan, tuy_chon);
      if (phien_ban === phien_ban_phien) xoa_du_lieu_lien_quan(duong_dan);
      return ket_qua;
    } catch (loi) {
      // Conflicts and ambiguous transport failures may require fetching committed state.
      if (phien_ban === phien_ban_phien && (loi.status === 409 || !loi.status || loi.status >= 500))
        xoa_du_lieu_lien_quan(duong_dan);
      throw loi;
    }
  }
  if (tuy_chon.noCache || duong_dan.startsWith('/room/shopping')) {
    return yeu_cau_json(duong_dan, tuy_chon);
  }
  const khoa = khoa_du_lieu_sinh_vien(duong_dan);
  let yeu_cau = du_lieu_sinh_vien.get(khoa);
  if (!yeu_cau) {
    yeu_cau = yeu_cau_json(duong_dan, tuy_chon);
    du_lieu_sinh_vien.set(khoa, yeu_cau);
  }
  try {
    // Callers edit display models locally. Keep the cached JSON independent.
    const ket_qua = await yeu_cau;
    return typeof structuredClone === 'function'
      ? structuredClone(ket_qua)
      : JSON.parse(JSON.stringify(ket_qua));
  } catch (loi) {
    if (du_lieu_sinh_vien.get(khoa) === yeu_cau) du_lieu_sinh_vien.delete(khoa);
    throw loi;
  }
}
export { yeu_cau_du_lieu };
async function yeu_cau_json(
  duong_dan,
  { method: phuong_thuc = 'GET', body: noi_dung, csrf: ma_csrf, timeoutMs: thoi_gian_cho } = {},
) {
  const controller = new AbortController();
  const han_cho =
    thoi_gian_cho ??
    (duong_dan.includes('/bulk-import') || duong_dan.includes('/excel') ? 120000 : 15000);
  const bo_hen_gio = setTimeout(() => controller.abort(), han_cho);
  try {
    const headers = {
      Accept: 'application/json',
    };
    if (noi_dung) headers['Content-Type'] = 'application/json';
    if (ma_csrf) headers['X-CSRF-Token'] = ma_csrf;
    const phan_hoi = await gui_kem_phien(`/api${duong_dan}`, {
      method: phuong_thuc,
      headers,
      credentials: 'same-origin',
      cache: 'no-store',
      signal: controller.signal,
      body: noi_dung
        ? typeof noi_dung === 'string'
          ? noi_dung
          : JSON.stringify(noi_dung)
        : undefined,
    });
    const du_lieu = await phan_hoi.json().catch(() => null);
    if (!phan_hoi.ok)
      throw new LoiApi(
        du_lieu?.error?.message || `Chưa thể xử lý (HTTP ${phan_hoi.status}). Vui lòng thử lại.`,
        phan_hoi.status,
      );
    return du_lieu;
  } catch (loi) {
    if (loi instanceof LoiApi) throw loi;
    throw new LoiApi('Chưa thể kết nối. Vui lòng thử lại.');
  } finally {
    clearTimeout(bo_hen_gio);
  }
}
function dong_goi_y() {
  document.getElementById('floating-next-guide')?.remove();
}
export { dong_goi_y };
function hien_goi_y({
  title: tieu_de,
  body: noi_dung,
  actions: cac_thao_tac = [],
  durationMs,
} = {}) {
  const effectiveDuration = durationMs ?? (cac_thao_tac.length ? 10000 : 3500);
  dong_goi_y();
  const khung = document.createElement('aside');
  khung.id = 'floating-next-guide';
  khung.className = 'floating-next-guide';
  khung.setAttribute('role', 'status');
  khung.setAttribute('aria-live', 'polite');
  const tren = document.createElement('div');
  tren.className = 'floating-next-head';
  const h = document.createElement('strong');
  h.textContent = tieu_de || 'Gợi ý bước tiếp theo';
  const dong = document.createElement('button');
  dong.type = 'button';
  dong.className = 'floating-next-close';
  dong.setAttribute('aria-label', 'Đóng gợi ý');
  dong.textContent = '×';
  dong.onclick = () => khung.remove();
  tren.append(h, dong);
  const mo_ta = document.createElement('p');
  mo_ta.className = 'floating-next-body';
  mo_ta.textContent = noi_dung || '';
  const row = document.createElement('div');
  row.className = 'floating-next-actions';
  for (const act of cac_thao_tac) {
    const nut = document.createElement(act.href ? 'a' : 'button');
    if (act.href) {
      nut.href = act.href;
    } else {
      nut.type = 'button';
    }
    nut.className = act.primary
      ? 'auth-primary floating-next-btn'
      : 'auth-secondary floating-next-btn';
    nut.textContent = act.label;
    nut.onclick = () => {
      if (typeof act.onClick === 'function') act.onClick();
      khung.remove();
    };
    row.append(nut);
  }
  khung.append(tren, mo_ta);
  if (cac_thao_tac.length) khung.append(row);
  const vung_chua = document.querySelector('dialog[open]') || document.body;
  vung_chua.appendChild(khung);
  if (effectiveDuration > 0) {
    setTimeout(() => {
      if (khung.isConnected) khung.remove();
    }, effectiveDuration);
  }
}
export { hien_goi_y };
