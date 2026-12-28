import { giao_dien_xac_thuc } from './khach/xac_thuc/giao_dien.js?v=20261224-hero-contrast-fix';
import {
  kiem_tra_may_chu,
  yeu_cau_xac_thuc,
  thay_duong_dan,
} from './dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { khoi_tao_trang_chu } from './sinh_vien/trang_chu/trang.js?v=20261228-home-clean-v2';
import { khoi_tao_bao_cao } from './quan_tri_vien/bao_cao/trang.js?v=20261224-hero-contrast-fix';
import { khoi_tao_quan_ly_mon_an } from './quan_tri_vien/quan_ly_mon_an/trang.js?v=20261228-duolingo-all-flows-v1';
import { khoi_tao_quan_ly_nguyen_lieu } from './quan_tri_vien/quan_ly_nguyen_lieu/trang.js?v=20261224-hero-contrast-fix';
import { khoi_tao_xac_thuc } from './khach/xac_thuc/trang.js?v=20261224-hero-contrast-fix';
import { khoi_tao_thuc_don } from './sinh_vien/thuc_don/trang.js?v=20261228-duolingo-flows-v1';
import { khoi_tao_di_cho } from './sinh_vien/di_cho/trang.js?v=20261228-duolingo-all-flows-v1';
import { khoi_tao_thong_ke } from './sinh_vien/thong_ke/trang.js?v=20261228-living-moved-v1';
import { khoi_tao_chi_tieu_sinh_hoat } from './sinh_vien/chi_tieu_sinh_hoat/trang.js?v=20261228-eye-audit-v2';
import { khoi_tao_kho_mon_an } from './sinh_vien/kho_mon_an/trang.js?v=20261228-duolingo-flows-v1';
import { khoi_tao_duyet_de_xuat } from './quan_tri_vien/duyet_de_xuat/trang.js?v=20261224-hero-contrast-fix';
import { khoi_tao_thong_bao } from './dung_chung/thong_bao/danh_sach.js?v=20261224-hero-contrast-fix';
import { hien_thi_ho_so } from './sinh_vien/ho_so/trang.js?v=20261228-duolingo-7steps-v1';
import { bieu_tuong } from './dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { khoi_tao_danh_gia_quan_tri } from './quan_tri_vien/danh_gia/trang.js?v=20261224-hero-contrast-fix';
import { khoi_tao_danh_gia } from './sinh_vien/danh_gia/trang.js?v=20261224-hero-contrast-fix';
import {
  danh_muc_dieu_huong,
  cac_giao_dien,
} from './dung_chung/khung_trang/giao_dien.js?v=20261228-living-moved-v1';
import { khoi_tao_kho_nguyen_lieu } from './sinh_vien/kho_nguyen_lieu/trang.js?v=20261228-pantry-merged-v1';
import { cai_dat_lua_chon } from './dung_chung/bieu_mau/o_lua_chon.js?v=20261224-hero-contrast-fix';
import { cai_dat_chon_ngay } from './dung_chung/bieu_mau/o_chon_ngay.js?v=20261224-hero-contrast-fix';
import {
  mo_hop_thoai_doi_mat_khau,
  mo_hop_thoai_cap_lai_mat_khau,
} from './dung_chung/xac_thuc/doi_mat_khau.js?v=20261224-hero-contrast-fix';
import { khoi_tao_phong_tro } from './sinh_vien/phong_tro/trang.js?v=20261224-hero-contrast-fix';
import { khoi_tao_cam_nang } from './sinh_vien/cam_nang/trang.js?v=20261224-hero-contrast-fix';
import {
  dung_nhac_nho,
  khoi_dong_nhac_nho,
  mo_hop_thoai_nhac_nho,
} from './sinh_vien/cai_dat/nhac_nho.js?v=20261224-hero-contrast-fix';
import { khoi_tao_tro_ly_ai } from './sinh_vien/tro_ly_ai/hop_thoai.js?v=20261224-hero-contrast-fix';
if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {});
}
let da_khoi_dong_nhac_nho = false;
let huy_sheet_listeners = null;
window.addEventListener('hashchange', () => {
  document.querySelectorAll('body > dialog[open]').forEach((d) => {
    try {
      d.close();
    } catch {
      /* ignore */
    }
  });
});
function cai_dat_o_nhap(vung_chua = document.body) {
  if (!vung_chua) return;
  vung_chua
    .querySelectorAll?.('select:not(.admin-visually-hidden-select):not(.custom-select-native)')
    .forEach(cai_dat_lua_chon);
  vung_chua
    .querySelectorAll?.('input[type="date"]:not(.custom-datepicker-native)')
    .forEach(cai_dat_chon_ngay);
}
export { cai_dat_o_nhap };
if (typeof MutationObserver !== 'undefined') {
  let bo_hen_gio;
  const domObserver = new MutationObserver(() => {
    clearTimeout(bo_hen_gio);
    bo_hen_gio = setTimeout(() => cai_dat_o_nhap(document.body), 50);
  });
  domObserver.observe(document.body, {
    childList: true,
    subtree: true,
  });
}
const dieu_huong = document.querySelector('.main-nav');
const noi_dung = document.querySelector('#page-content');
const canh_bao = document.querySelector('#connection-alert');
const thu_lai = document.querySelector('#retry-connection');
let ban_dau_hien_thi = true;
let checking = false;
let dau_cac_thong_bao = null;
let hop_thoai_tro_ly_ai = null;
let shellSession = null;
let hien_thi_thu_tu = 0;
let renderedPage = null;
const vi_tri_cuon_theo_trang = new Map();
let cho_khoi_phuc_cuon = false;
let huy_theo_doi_cuon = null;
function luu_vi_tri_trang_hien_tai(clickedHref = '') {
  const hash = window.location.hash || '#/home';
  vi_tri_cuon_theo_trang.set(hash, {
    y: window.scrollY || 0,
    href: clickedHref || '',
    time: Date.now(),
  });
}
function khoi_phuc_vi_tri_trang(hash) {
  if (huy_theo_doi_cuon) {
    huy_theo_doi_cuon();
    huy_theo_doi_cuon = null;
  }
  const da_luu = vi_tri_cuon_theo_trang.get(hash);
  if (!da_luu) return false;
  let da_tim_thay = false;
  let nguoi_dung_cuon = false;
  const danh_dau_nguoi_dung = () => {
    nguoi_dung_cuon = true;
    don_dep();
  };
  const ap_dung = () => {
    if (nguoi_dung_cuon || da_tim_thay) return;
    if (da_luu.href) {
      const muc_tieu = [...noi_dung.querySelectorAll('a[href]')].find(
        (el) => el.getAttribute('href') === da_luu.href,
      );
      if (muc_tieu) {
        da_tim_thay = true;
        muc_tieu.scrollIntoView({ block: 'center', behavior: 'instant' });
        muc_tieu.focus?.({ preventScroll: true });
        don_dep();
        return;
      }
    }
    if (
      da_luu.y > 0 &&
      document.documentElement.scrollHeight >= da_luu.y + window.innerHeight * 0.5
    ) {
      window.scrollTo({ top: da_luu.y, left: 0, behavior: 'instant' });
    }
  };
  const observer = new MutationObserver(() => requestAnimationFrame(ap_dung));
  observer.observe(noi_dung, { childList: true, subtree: true });
  window.addEventListener('wheel', danh_dau_nguoi_dung, { passive: true, once: true });
  window.addEventListener('touchstart', danh_dau_nguoi_dung, { passive: true, once: true });
  const bo_hen_gio = setTimeout(() => {
    if (!da_tim_thay && !nguoi_dung_cuon && da_luu.y > 0) {
      window.scrollTo({ top: da_luu.y, left: 0, behavior: 'instant' });
    }
    don_dep();
  }, 3000);
  function don_dep() {
    observer.disconnect();
    clearTimeout(bo_hen_gio);
    window.removeEventListener('wheel', danh_dau_nguoi_dung);
    window.removeEventListener('touchstart', danh_dau_nguoi_dung);
    if (huy_theo_doi_cuon === don_dep) huy_theo_doi_cuon = null;
  }
  huy_theo_doi_cuon = don_dep;
  requestAnimationFrame(ap_dung);
  return true;
}
document.addEventListener(
  'click',
  (su_kien) => {
    const lien_ket = su_kien.target?.closest?.('a[href^="#/"]');
    if (!lien_ket) return;
    if (lien_ket.matches('.app-page-back, .admin-back-btn, .stats-back-btn')) return;
    luu_vi_tri_trang_hien_tai(lien_ket.getAttribute('href') || '');
  },
  true,
);
function dat_bo_giao_dien_theo_vai_tro(vai_tro) {
  const studentStyle = document.querySelector('#student-role-style');
  const adminStyle = document.querySelector('#admin-role-style');
  if (studentStyle) studentStyle.media = vai_tro === 'student' ? 'all' : 'not all';
  if (adminStyle) adminStyle.media = vai_tro === 'admin' ? 'all' : 'not all';
}
const quan_tri_dieu_huong = [
  {
    id: 'admin',
    label: 'Báo cáo',
    symbol: 'home',
  },
  {
    id: 'admin/proposals',
    label: 'Duyệt đề xuất',
    symbol: 'book',
  },
  {
    id: 'admin/dishes',
    label: 'Món ăn',
    symbol: 'dishes',
  },
  {
    id: 'admin/ingredients',
    label: 'Nguyên liệu',
    symbol: 'leaf',
  },
  {
    id: 'admin/feedback',
    label: 'Đánh giá',
    symbol: 'star',
  },
];
const sinh_vien_cac_tuyen = new Set([
  ...danh_muc_dieu_huong.map((x) => x.id),
  'settings',
  'feedback',
  'about',
  'room',
  'guide',
  'living-expenses',
]);
function cap_nhat_khung_ung_dung(phien, dang_cho = false) {
  const truoc_do = shellSession;
  shellSession = phien;
  const vai_tro = dang_cho
    ? 'pending'
    : phien?.account.vaiTro === 'QUAN_TRI_VIEN'
      ? 'admin'
      : phien
        ? 'student'
        : 'guest';
  dat_bo_giao_dien_theo_vai_tro(vai_tro);
  if (
    phien &&
    truoc_do &&
    truoc_do.csrfToken === phien.csrfToken &&
    ['maTaiKhoan', 'vaiTro', 'hoTen', 'email'].every(
      (khoa) => truoc_do.account[khoa] === phien.account[khoa],
    )
  ) {
    document.querySelector('#account-popover').hidden = true;
    document.querySelector('#account-menu-toggle').setAttribute('aria-expanded', 'false');
    dau_cac_thong_bao.onNavigate();
    return;
  }
  const quan_tri = phien?.account.vaiTro === 'QUAN_TRI_VIEN';
  document.body.dataset.role = dang_cho
    ? 'pending'
    : !phien
      ? 'guest'
      : quan_tri
        ? 'admin'
        : 'student';
  dieu_huong.hidden = dang_cho || !phien;
  document.querySelector('.brand').href = quan_tri ? '#/admin' : '#/home';
  document
    .querySelector('.brand')
    .setAttribute('aria-label', quan_tri ? 'Comi - Báo cáo quản trị' : 'Comi - Trang chủ');
  const brandSub = document.querySelector('.brand small');
  if (brandSub)
    brandSub.textContent = dang_cho
      ? 'ĐANG KIỂM TRA PHIÊN'
      : !phien
        ? 'BỮA CƠM SINH VIÊN'
        : quan_tri
          ? 'QUẢN TRỊ VIÊN'
          : 'DÀNH CHO SINH VIÊN';
  document.querySelector('.preview-badge').textContent = quan_tri
    ? 'Khu vực quản trị'
    : 'Bản xem trước';
  document.querySelector('.preview-note').hidden = Boolean(phien) || dang_cho;
  document.querySelector('#admin-account-link')?.remove();
  if (dau_cac_thong_bao) {
    dau_cac_thong_bao.dispose();
    dau_cac_thong_bao = null;
  }
  if (hop_thoai_tro_ly_ai) {
    hop_thoai_tro_ly_ai.dispose();
    hop_thoai_tro_ly_ai = null;
  }
  if (!phien || quan_tri) {
    dung_nhac_nho();
    da_khoi_dong_nhac_nho = false;
  }
  const sinh_vien_cac_dung_cu = document.querySelector('#student-account-tools');
  sinh_vien_cac_dung_cu.replaceChildren();
  if (!phien && !dang_cho) sinh_vien_cac_dung_cu.replaceChildren();
  if (phien) {
    dau_cac_thong_bao = khoi_tao_thong_bao(document.querySelector('#header-notifications'), phien);
    if (!quan_tri && !dang_cho) {
      hop_thoai_tro_ly_ai = khoi_tao_tro_ly_ai(phien);
    }
    const tai_khoan = document.createElement('div');
    tai_khoan.className = 'header-account-menu';
    const trigger = document.createElement('button');
    trigger.id = 'account-menu-toggle';
    trigger.className = 'account-avatar';
    trigger.type = 'button';
    trigger.setAttribute('aria-label', 'Thông tin cá nhân');
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-controls', 'account-popover');
    trigger.innerHTML = bieu_tuong('profile');
    const hop_noi = document.createElement('section');
    hop_noi.id = 'account-popover';
    hop_noi.className = 'account-popover';
    hop_noi.hidden = true;
    hop_noi.setAttribute('aria-labelledby', 'account-popover-title');
    const tieu_de = document.createElement('h2');
    tieu_de.id = 'account-popover-title';
    tieu_de.textContent = 'Tài khoản của bạn';
    const ten = document.createElement('p');
    ten.id = 'account-name';
    const ten_nhan = document.createElement('span');
    ten_nhan.className = 'account-detail-label';
    ten_nhan.textContent = 'Họ và tên: ';
    ten.append(ten_nhan, phien.account.hoTen);
    const email = document.createElement('p');
    email.id = 'account-email';
    const emailLabel = document.createElement('span');
    emailLabel.className = 'account-detail-label';
    emailLabel.textContent = 'Email: ';
    email.append(emailLabel, phien.account.email);
    const ho_so_lien_ket = document.createElement('a');
    ho_so_lien_ket.href = quan_tri ? '#/admin' : '#/settings';
    ho_so_lien_ket.innerHTML = `${bieu_tuong(quan_tri ? 'profile' : 'settings')}<span>${quan_tri ? 'Khu vực quản trị' : 'Cài đặt'}</span>`;
    const chi_tiet = document.createElement('div');
    chi_tiet.className = 'account-popover-details';
    chi_tiet.append(tieu_de, ten, email);
    hop_noi.append(chi_tiet, ho_so_lien_ket);
    if (!quan_tri) {
      const cac_mon_an_lien_ket = document.createElement('a');
      cac_mon_an_lien_ket.href = '#/dishes';
      cac_mon_an_lien_ket.innerHTML = `${bieu_tuong('dishes')}<span>Món ăn &amp; Yêu thích</span>`;
      cac_mon_an_lien_ket.addEventListener('click', () => {
        hop_noi.hidden = true;
        trigger.setAttribute('aria-expanded', 'false');
      });
      hop_noi.append(cac_mon_an_lien_ket);
    }
    const doi_mk_nut = document.createElement('button');
    doi_mk_nut.type = 'button';
    doi_mk_nut.className = 'account-popover-action';
    doi_mk_nut.innerHTML = `${bieu_tuong('settings')}<span>Đổi mật khẩu</span>`;
    doi_mk_nut.addEventListener('click', () => {
      hop_noi.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
      mo_hop_thoai_doi_mat_khau(phien);
    });
    hop_noi.append(doi_mk_nut);
    if (quan_tri) {
      const cap_lai_mk_nut = document.createElement('button');
      cap_lai_mk_nut.type = 'button';
      cap_lai_mk_nut.className = 'account-popover-action';
      cap_lai_mk_nut.innerHTML = `${bieu_tuong('profile')}<span>Cấp lại mật khẩu SV</span>`;
      cap_lai_mk_nut.addEventListener('click', () => {
        hop_noi.hidden = true;
        trigger.setAttribute('aria-expanded', 'false');
        mo_hop_thoai_cap_lai_mat_khau(phien);
      });
      hop_noi.append(cap_lai_mk_nut);
    }
    const dang_xuat = document.createElement('button');
    dang_xuat.id = 'logout-button';
    dang_xuat.className = 'auth-secondary header-logout';
    dang_xuat.type = 'button';
    dang_xuat.innerHTML = bieu_tuong('logout');
    dang_xuat.setAttribute('aria-label', 'Đăng xuất');
    dang_xuat.title = 'Đăng xuất';
    tai_khoan.append(trigger, hop_noi);
    sinh_vien_cac_dung_cu.append(tai_khoan, dang_xuat);
    trigger.addEventListener('click', () => {
      hop_noi.hidden = !hop_noi.hidden;
      trigger.setAttribute('aria-expanded', String(!hop_noi.hidden));
    });
    ho_so_lien_ket.addEventListener('click', () => {
      hop_noi.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
    });
    dang_xuat.addEventListener('click', async () => {
      dang_xuat.disabled = true;
      try {
        await yeu_cau_xac_thuc('logout', {
          method: 'POST',
          csrf: phien.csrfToken,
        });
        window.dispatchEvent(
          new CustomEvent('mamplan-auth-changed', {
            detail: {
              session: null,
              action: 'logout',
            },
          }),
        );
      } catch (loi) {
        document.querySelector('#shell-message').textContent = loi.message;
      } finally {
        dang_xuat.disabled = false;
      }
    });
  }
  const cac_muc = quan_tri ? quan_tri_dieu_huong : danh_muc_dieu_huong;
  dieu_huong.setAttribute('aria-label', quan_tri ? 'Điều hướng quản trị' : 'Điều hướng chính');
  dieu_huong.innerHTML = cac_muc
    .map(
      ({ id: ma, label: nhan, symbol: ky_hieu }) =>
        `<a href="#/${!quan_tri && ma === 'dishes' ? 'dishes?propose=1' : ma}" data-route="${ma}">${bieu_tuong(ky_hieu)}<span>${nhan}</span></a>`,
    )
    .join('');
  document.querySelector('#mobile-more-sheet')?.remove();
  if (!quan_tri && phien) {
    const them_nut = document.createElement('button');
    them_nut.type = 'button';
    them_nut.className = 'nav-more-btn';
    them_nut.setAttribute('aria-expanded', 'false');
    them_nut.setAttribute('aria-controls', 'mobile-more-sheet');
    them_nut.innerHTML = `${bieu_tuong('grid')}<span>Thêm</span>`;
    dieu_huong.append(them_nut);
    const sheet = document.createElement('div');
    sheet.id = 'mobile-more-sheet';
    sheet.className = 'mobile-more-sheet';
    sheet.hidden = true;
    sheet.setAttribute('role', 'dialog');
    sheet.setAttribute('aria-label', 'Tùy chọn thêm');
    const them_cac_muc = [
      {
        id: 'statistics',
        label: 'Thống kê',
        symbol: 'chart',
      },
      {
        id: 'dishes?propose=1',
        label: 'Đề xuất món',
        symbol: 'dishes',
      },
      {
        id: 'dishes?fav=1',
        label: 'Yêu thích',
        symbol: 'heart',
      },
      {
        id: 'profile',
        label: 'Hồ sơ',
        symbol: 'profile',
      },
      {
        id: 'settings',
        label: 'Cài đặt',
        symbol: 'settings',
      },
      {
        id: 'feedback',
        label: 'Đánh giá',
        symbol: 'star',
      },
    ];
    sheet.innerHTML = `<div class="mobile-more-grid">${them_cac_muc
      .map(
        ({ id: ma, label: nhan, symbol: ky_hieu }) =>
          `<a href="#/${ma}" data-more-route="${ma}">${bieu_tuong(ky_hieu)}<span>${nhan}</span></a>`,
      )
      .join('')}</div>`;
    document.body.append(sheet);
    const closeSheet = () => {
      sheet.hidden = true;
      them_nut.setAttribute('aria-expanded', 'false');
      dieu_huong.classList.remove('is-more-open');
    };
    them_nut.addEventListener('click', (e) => {
      e.stopPropagation();
      const tiep_theo_mo = sheet.hidden;
      sheet.hidden = !tiep_theo_mo;
      them_nut.setAttribute('aria-expanded', String(tiep_theo_mo));
      dieu_huong.classList.toggle('is-more-open', tiep_theo_mo);
    });
    sheet.querySelectorAll('a').forEach((a) => a.addEventListener('click', closeSheet));
    if (huy_sheet_listeners) {
      huy_sheet_listeners();
      huy_sheet_listeners = null;
    }
    const onDocClick = (e) => {
      if (!sheet.hidden && !sheet.contains(e.target) && !them_nut.contains(e.target)) closeSheet();
    };
    document.addEventListener('click', onDocClick);
    window.addEventListener('hashchange', closeSheet);
    huy_sheet_listeners = () => {
      document.removeEventListener('click', onDocClick);
      window.removeEventListener('hashchange', closeSheet);
    };
    if (!da_khoi_dong_nhac_nho) {
      da_khoi_dong_nhac_nho = true;
      khoi_dong_nhac_nho();
    }
  }
  const syncMoreSheetActive = () => {
    const day_du = (window.location.hash || '').slice(2);
    const [goc] = day_du.split('?');
    const them_nut = dieu_huong.querySelector('.nav-more-btn');
    if (them_nut) {
      const trong_them = new Set([
        'statistics',
        'dishes',
        'profile',
        'settings',
        'living-expenses',
        'room',
        'guide',
        'feedback',
        'about',
      ]).has(goc);
      if (trong_them) them_nut.setAttribute('aria-current', 'page');
      else them_nut.removeAttribute('aria-current');
    }
    document.querySelectorAll('#mobile-more-sheet a').forEach((a) => {
      const tuyen_khoa = a.dataset.moreRoute;
      const la_khop = day_du === tuyen_khoa || (tuyen_khoa === goc && !day_du.includes('fav=1'));
      if (la_khop) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
  };
  const dong_bo_dang_chon_dieu_huong = () => {
    const goc = (window.location.hash || '').slice(2).split('?')[0];
    const dich = goc === 'admin/reports' ? 'admin' : goc;
    dieu_huong.querySelectorAll('a').forEach((lien_ket) => {
      if (lien_ket.dataset.route === dich) lien_ket.setAttribute('aria-current', 'page');
      else lien_ket.removeAttribute('aria-current');
    });
    syncMoreSheetActive();
  };
  dong_bo_dang_chon_dieu_huong();
  if (!dieu_huong.dataset.moreHashBound) {
    dieu_huong.dataset.moreHashBound = '1';
    window.addEventListener('hashchange', syncMoreSheetActive);
  }
}
function dat_con_tro_trang() {
  if (!ban_dau_hien_thi) {
    document.querySelector('#main-content').focus({
      preventScroll: true,
    });
    const hash = window.location.hash || '#/home';
    if (cho_khoi_phuc_cuon) {
      cho_khoi_phuc_cuon = false;
      if (khoi_phuc_vi_tri_trang(hash)) {
        ban_dau_hien_thi = false;
        return;
      }
    }
    window.scrollTo({
      top: 0,
      behavior: 'instant',
    });
  }
  ban_dau_hien_thi = false;
}
function ghi_nho_trang(phien) {
  const hash = window.location.hash || '#/home';
  const tai_khoan = phien.account.maTaiKhoan;
  const muc = history.state?.comiPage;
  if (muc?.hash !== hash || muc.account !== tai_khoan) {
    const tu =
      renderedPage?.account === tai_khoan && renderedPage.hash !== hash ? renderedPage.hash : null;
    history.replaceState(
      {
        ...history.state,
        comiPage: {
          hash,
          account: tai_khoan,
          from: tu,
        },
      },
      '',
    );
  }
  renderedPage = {
    hash,
    account: tai_khoan,
  };
}
function tuyen_la_san_co(hash, quan_tri) {
  if (typeof hash !== 'string' || !hash.startsWith('#/')) return false;
  const tuyen = hash.slice(2).split('?')[0];
  return quan_tri
    ? tuyen === 'admin/reports' || quan_tri_dieu_huong.some((muc) => muc.id === tuyen)
    : sinh_vien_cac_tuyen.has(tuyen);
}
function cai_dat_nut_quay_lai(phien, tuyen) {
  const quan_tri = phien.account.vaiTro === 'QUAN_TRI_VIEN';
  const currentHash = window.location.hash || `#/${tuyen}`;
  const trang = history.state?.comiPage;
  const tu =
    trang?.account === phien.account.maTaiKhoan &&
    trang.hash === currentHash &&
    trang.from !== currentHash &&
    tuyen_la_san_co(trang.from, quan_tri)
      ? trang.from
      : null;
  const vung_chua_tuyen = quan_tri ? 'admin' : 'home';
  const la_vung_chua = tuyen === vung_chua_tuyen || (quan_tri && tuyen === 'admin/reports');
  if (la_vung_chua) return;
  const fallback = quan_tri
    ? '#/admin'
    : tuyen === 'settings'
      ? '#/profile'
      : tuyen === 'feedback' || tuyen === 'about'
        ? '#/settings'
        : '#/home';
  let lien_ket = noi_dung.querySelector('.stats-back-btn, .admin-back-btn, .app-page-back');
  if (!lien_ket) {
    lien_ket = document.createElement('a');
    const tieu_de_muc = noi_dung.querySelector('h1');
    const tieu_de_dong = tieu_de_muc?.closest(
      '.heading-title-group, .admin-title-row, .admin-moderation-header',
    );
    if (tieu_de_dong) {
      tieu_de_dong.insertBefore(lien_ket, tieu_de_muc);
    } else if (tieu_de_muc) {
      const dong = document.createElement('div');
      dong.className = 'app-title-row';
      tieu_de_muc.replaceWith(dong);
      dong.append(lien_ket, tieu_de_muc);
    } else {
      noi_dung.prepend(lien_ket);
    }
  }
  const dich = tu || fallback;
  lien_ket.className = 'app-page-back';
  lien_ket.innerHTML = bieu_tuong('back');
  lien_ket.href = dich;
  lien_ket.setAttribute('aria-label', 'Quay lại');
  lien_ket.removeAttribute('title');
  lien_ket.onclick = (su_kien) => {
    if (
      su_kien.button !== 0 ||
      su_kien.metaKey ||
      su_kien.ctrlKey ||
      su_kien.shiftKey ||
      su_kien.altKey
    )
      return;
    su_kien.preventDefault();
    cho_khoi_phuc_cuon = true;
    if (tu) {
      history.back();
      return;
    }
    history.replaceState(null, '', dich);
    renderedPage = null;
    hien_thi();
  };
}
window.addEventListener('comi-back-nav', (su_kien) => {
  const fallback = su_kien.detail?.fallback || '#/admin';
  const currentHash = window.location.hash || fallback;
  const trang = history.state?.comiPage;
  const tu =
    trang?.hash === currentHash && trang.from && trang.from !== currentHash ? trang.from : null;
  cho_khoi_phuc_cuon = true;
  if (tu) {
    history.back();
    return;
  }
  history.replaceState(null, '', fallback);
  renderedPage = null;
  hien_thi();
});
window.addEventListener('popstate', () => {
  cho_khoi_phuc_cuon = true;
});
function thay_tuyen_ung_dung(hash) {
  history.replaceState(null, '', hash);
  renderedPage = null;
  hien_thi();
}
function hien_thi_trang(location, phien) {
  let [tuyen, truy_van] = location.split('?', 2);
  const quan_tri = phien?.account.vaiTro === 'QUAN_TRI_VIEN';
  if (phien && tuyen === 'register') {
    history.replaceState(null, '', '#/profile');
    tuyen = 'profile';
  }
  if (quan_tri && sinh_vien_cac_tuyen.has(tuyen)) {
    history.replaceState(null, '', '#/admin');
    tuyen = 'admin';
  }
  if (phien && tuyen.startsWith('admin') && !quan_tri) {
    ghi_nho_trang(phien);
    noi_dung.innerHTML =
      '<section class="card not-found" id="role-denied"><h1>Không thể truy cập khu vực quản trị</h1><p>Chức năng này dành cho Quản trị viên.</p><a class="soft-link" href="#/profile">Đến Hồ sơ để đăng nhập</a></section>';
    cai_dat_nut_quay_lai(phien, tuyen);
    document.title = 'Comi - Không có quyền truy cập';
    dat_con_tro_trang();
    return;
  }
  if (!phien) {
    renderedPage = null;
    noi_dung.innerHTML = giao_dien_xac_thuc();
    khoi_tao_xac_thuc(noi_dung.querySelector('#authentication'), {
      verifiedSession: phien,
      initialMode: tuyen === 'register' ? 'register' : 'login',
    });
    document.title = tuyen === 'register' ? 'Comi - Đăng ký' : 'Comi - Đăng nhập';
    dat_con_tro_trang();
    return;
  }
  const quan_tri_tuyen =
    quan_tri_dieu_huong.find((x) => x.id === tuyen) ||
    (tuyen === 'admin/reports'
      ? {
          id: 'admin',
          label: 'Báo cáo',
        }
      : null);
  const dang_chon = quan_tri
    ? quan_tri_tuyen
    : (danh_muc_dieu_huong.find((x) => x.id === tuyen) ??
      (tuyen === 'settings'
        ? {
            id: 'settings',
            label: 'Cài đặt',
          }
        : null) ??
      (tuyen === 'feedback'
        ? {
            id: 'feedback',
            label: 'Góp ý & Đánh giá',
          }
        : null) ??
      (tuyen === 'about'
        ? {
            id: 'about',
            label: 'Về Comi',
          }
        : null) ??
      (tuyen === 'room'
        ? {
            id: 'room',
            label: 'Phòng trọ dùng chung',
          }
        : null) ??
      (tuyen === 'guide'
        ? {
            id: 'guide',
            label: 'Cẩm nang đi chợ & Mẹo bếp',
          }
        : null) ??
      (tuyen === 'living-expenses'
        ? {
            id: 'living-expenses',
            label: 'Sổ chi tiêu sinh hoạt',
          }
        : null));
  if (!dang_chon) {
    ghi_nho_trang(phien);
    noi_dung.innerHTML = `<section class="card not-found"><h1>Không tìm thấy trang</h1><a class="soft-link" href="#/${quan_tri ? 'admin' : 'home'}">Về Trang chủ</a></section>`;
    document.title = 'Comi - Không tìm thấy trang';
  } else {
    ghi_nho_trang(phien);
    if (tuyen === 'admin' || tuyen === 'admin/reports') {
      noi_dung.innerHTML = '<div id="admin-dashboard"><div id="system-reports"></div></div>';
      khoi_tao_bao_cao(noi_dung.querySelector('#system-reports'), phien);
      document.title = 'Comi - Báo cáo';
    } else if (tuyen === 'admin/dishes') {
      noi_dung.innerHTML = '<div id="dish-catalog"></div>';
      khoi_tao_quan_ly_mon_an(noi_dung.querySelector('#dish-catalog'), phien);
    } else if (tuyen === 'admin/ingredients') {
      noi_dung.innerHTML = '<div id="ingredients"></div>';
      khoi_tao_quan_ly_nguyen_lieu(noi_dung.querySelector('#ingredients'), phien);
    } else if (tuyen === 'admin/feedback') {
      noi_dung.innerHTML = `<div class="page-heading"><h1>Góp ý &amp; Đánh giá</h1></div>
        <section class="card feedback-admin">
          <p role="status"></p><ul class="feedback-list"></ul>
          <div class="feedback-pagination">
            <button type="button" class="auth-secondary" data-feedback-prev>Trang trước</button>
            <button type="button" class="auth-secondary" data-feedback-next>Trang sau</button>
          </div>
        </section>`;
      khoi_tao_danh_gia_quan_tri(noi_dung.querySelector('.feedback-admin'));
    } else if (tuyen === 'admin/proposals') {
      noi_dung.innerHTML = `<header class="admin-moderation-header"><a class="soft-link admin-back-btn" href="#/admin" aria-label="Quay lại">${bieu_tuong('back')}</a><h1>Duyệt đề xuất món ăn</h1></header><div id="moderation"></div>`;
      khoi_tao_duyet_de_xuat(noi_dung.querySelector('#moderation'), phien);
    } else if (tuyen === 'room') {
      noi_dung.innerHTML = '<div id="room-page"></div>';
      khoi_tao_phong_tro(noi_dung.querySelector('#room-page'), phien);
      document.title = 'Comi - Phòng trọ dùng chung';
    } else if (tuyen === 'guide') {
      noi_dung.innerHTML = '<div id="guide-page"></div>';
      khoi_tao_cam_nang(noi_dung.querySelector('#guide-page'));
      document.title = 'Comi - Cẩm nang đi chợ & Mẹo bếp';
    } else if (tuyen === 'living-expenses') {
      noi_dung.innerHTML = '<div id="living-expenses-page"></div>';
      khoi_tao_chi_tieu_sinh_hoat(noi_dung.querySelector('#living-expenses-page'), phien);
      document.title = 'Comi - Sổ chi tiêu sinh hoạt';
    } else {
      noi_dung.innerHTML =
        tuyen === 'statistics'
          ? `
        <div class="page-heading statistics-page-heading">
          <div class="heading-title-group">
            <a class="stats-back-btn" href="#/home" aria-label="Quay lại" title="Quay lại">
              ${bieu_tuong('back')}
            </a>
            <h1>Thống kê chi tiêu</h1>
          </div>
        </div>
        <div id="statistics"></div>
      `
          : cac_giao_dien[tuyen]();
      if (tuyen === 'home') {
        khoi_tao_trang_chu(noi_dung, phien);
        khoi_tao_kho_nguyen_lieu(noi_dung, phien);
      }
      if (tuyen === 'pantry') {
        khoi_tao_kho_nguyen_lieu(noi_dung, phien, new URLSearchParams(truy_van));
      }
      if (tuyen === 'feedback') {
        khoi_tao_danh_gia(noi_dung.querySelector('#app-feedback-form'), phien);
      }
      if (tuyen === 'settings') {
        noi_dung
          .querySelector('#settings-change-password')
          ?.addEventListener('click', () => mo_hop_thoai_doi_mat_khau(phien));
        noi_dung
          .querySelector('#settings-reminders')
          ?.addEventListener('click', () => mo_hop_thoai_nhac_nho());
      }
      if (tuyen === 'statistics') {
        khoi_tao_thong_ke(noi_dung.querySelector('#statistics'), phien);
      }
      if (tuyen === 'menu' || tuyen === 'dishes' || tuyen === 'shopping') {
        const vung_chua = document.createElement('div');
        vung_chua.id = {
          menu: 'menus',
          dishes: 'proposals',
          shopping: 'shopping',
        }[tuyen];
        noi_dung.querySelector('.large-card').replaceWith(vung_chua);
        if (tuyen === 'shopping') khoi_tao_di_cho(vung_chua, new URLSearchParams(truy_van), phien);
        else if (tuyen === 'dishes')
          khoi_tao_kho_mon_an(vung_chua, new URLSearchParams(truy_van), phien);
        else khoi_tao_thuc_don(vung_chua, '', '', new URLSearchParams(truy_van), phien);
      }
      if (tuyen === 'profile') {
        const xac_thuc = document.createElement('div');
        xac_thuc.id = 'authentication';
        noi_dung.querySelector('.page-heading').after(xac_thuc);
        const bo_soan_thao = noi_dung.querySelector('.profile-grid');
        bo_soan_thao.className = '';
        bo_soan_thao.id = 'profile-editor';
        bo_soan_thao.textContent = 'Đang kiểm tra phiên đăng nhập…';
        xac_thuc.addEventListener('mamplan-session', (su_kien) =>
          hien_thi_ho_so(bo_soan_thao, su_kien.detail),
        );
        khoi_tao_xac_thuc(xac_thuc, {
          verifiedSession: phien,
        });
      }
    }
    document.title = `Comi - ${dang_chon.label}`;
  }
  cai_dat_nut_quay_lai(phien, tuyen);
  const dang_chon_dieu_huong_tuyen = tuyen === 'admin/reports' ? 'admin' : tuyen;
  dieu_huong.querySelectorAll('a').forEach((lien_ket) => {
    if (lien_ket.dataset.route === dang_chon_dieu_huong_tuyen)
      lien_ket.setAttribute('aria-current', 'page');
    else lien_ket.removeAttribute('aria-current');
  });
  cai_dat_o_nhap(noi_dung);
  dat_con_tro_trang();
}
async function hien_thi() {
  const yeu_cau = ++hien_thi_thu_tu;
  noi_dung.innerHTML = '<p role="status">Đang kiểm tra phiên đăng nhập…</p>';
  try {
    let phien = null;
    try {
      phien = await yeu_cau_xac_thuc('me');
    } catch (loi) {
      if (loi.status !== 401) throw loi;
    }
    if (yeu_cau !== hien_thi_thu_tu) return;
    cap_nhat_khung_ung_dung(phien);
    hien_thi_trang(
      window.location.hash.slice(2) || phien?.destination || (phien ? 'profile' : 'home'),
      phien,
    );
  } catch (loi) {
    if (yeu_cau !== hien_thi_thu_tu) return;
    cap_nhat_khung_ung_dung(null, true);
    noi_dung.innerHTML =
      '<section class="card"><p role="alert"></p><button type="button" class="auth-secondary" id="retry-session">Thử lại</button></section>';
    noi_dung.querySelector('p').textContent = loi.message;
    noi_dung.querySelector('button').onclick = hien_thi;
  }
}
window.addEventListener('mamplan-auth-changed', (su_kien) => {
  ++hien_thi_thu_tu;
  const { session: phien, action: hanh_dong } = su_kien.detail;
  cap_nhat_khung_ung_dung(phien);
  if (hanh_dong === 'login' && phien) {
    const dich = ['admin', 'home', 'profile'].includes(phien.destination)
      ? phien.destination
      : 'profile';
    history.replaceState(null, '', '#/' + dich);
    renderedPage = null;
    hien_thi_trang(dich, phien);
  } else if (hanh_dong === 'login' && !document.querySelector('#account-email')) {
    hien_thi();
  } else if (hanh_dong === 'logout') {
    history.replaceState(null, '', '#/profile');
    renderedPage = null;
    hien_thi_trang('profile', null);
  }
});
document.querySelector('#shell-logout').onclick = async (su_kien) => {
  const dich = su_kien.currentTarget;
  dich.disabled = true;
  try {
    await yeu_cau_xac_thuc('logout', {
      method: 'POST',
      csrf: shellSession?.csrfToken,
    });
    cap_nhat_khung_ung_dung(null);
    thay_tuyen_ung_dung('#/profile');
  } catch (loi) {
    document.querySelector('#shell-message').textContent = loi.message;
  } finally {
    dich.disabled = false;
  }
};
cap_nhat_khung_ung_dung(null, true);
async function kiem_tra_ket_noi() {
  if (checking) return;
  checking = true;
  thu_lai.disabled = true;
  thu_lai.textContent = 'Đang thử…';
  try {
    await kiem_tra_may_chu();
    canh_bao.hidden = true;
  } catch {
    canh_bao.hidden = false;
  } finally {
    checking = false;
    thu_lai.disabled = false;
    thu_lai.textContent = 'Thử lại';
  }
}
window.addEventListener('comi-session-invalidated', hien_thi);
window.addEventListener('hashchange', hien_thi);
document.addEventListener('click', (su_kien) => {
  const tai_khoan = document.querySelector('.header-account-menu');
  if (!tai_khoan || tai_khoan.contains(su_kien.target)) return;
  const hop_noi = tai_khoan.querySelector('#account-popover');
  const trigger = tai_khoan.querySelector('#account-menu-toggle');
  hop_noi.hidden = true;
  trigger.setAttribute('aria-expanded', 'false');
});
document.addEventListener('keydown', (su_kien) => {
  if (su_kien.key !== 'Escape') return;
  const tai_khoan = document.querySelector('.header-account-menu');
  if (!tai_khoan) return;
  const hop_noi = tai_khoan.querySelector('#account-popover');
  const trigger = tai_khoan.querySelector('#account-menu-toggle');
  if (hop_noi.hidden) return;
  hop_noi.hidden = true;
  trigger.setAttribute('aria-expanded', 'false');
  trigger.focus();
});
document.querySelector('.skip-link').addEventListener('click', (su_kien) => {
  su_kien.preventDefault();
  document.querySelector('#main-content').focus();
});
thu_lai.addEventListener('click', kiem_tra_ket_noi);
window.addEventListener('online', kiem_tra_ket_noi);
hien_thi();
kiem_tra_ket_noi();
