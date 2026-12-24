import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { cai_dat_lua_chon } from '../../dung_chung/bieu_mau/o_lua_chon.js?v=20261224-hero-contrast-fix';
import { cai_dat_chon_ngay } from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261224-hero-contrast-fix';
export { cai_dat_lua_chon, cai_dat_chon_ngay };
function cai_dat_o_nhap_quan_tri(vung_chua) {
  if (!vung_chua) return;
  vung_chua
    .querySelectorAll('select:not(.admin-visually-hidden-select):not(.custom-select-native)')
    .forEach(cai_dat_lua_chon);
  vung_chua
    .querySelectorAll('input[type="date"]:not(.custom-datepicker-native)')
    .forEach(cai_dat_chon_ngay);
}
export { cai_dat_o_nhap_quan_tri };
function xac_nhan_quan_tri(
  thong_bao,
  { title: tieu_de = 'Xác nhận thao tác', accept = 'Xác nhận' } = {},
) {
  return new Promise((resolve) => {
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog admin-confirm';
    const tieu_de_muc = document.createElement('h2');
    tieu_de_muc.textContent = tieu_de;
    const copy = document.createElement('p');
    copy.textContent = thong_bao;
    copy.style.whiteSpace = 'pre-line';
    const cac_thao_tac = document.createElement('div');
    cac_thao_tac.className = 'editor-actions';
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'auth-secondary';
    cancel.textContent = 'Quay lại';
    const gui = document.createElement('button');
    gui.type = 'button';
    gui.className = 'auth-primary';
    gui.textContent = accept;
    let accepted = false;
    cancel.onclick = () => hop_thoai.close();
    gui.onclick = () => {
      accepted = true;
      hop_thoai.close();
    };
    cac_thao_tac.append(cancel, gui);
    hop_thoai.append(tieu_de_muc, copy, cac_thao_tac);
    document.body.append(hop_thoai);
    const routeChanged = () => hop_thoai.close();
    window.addEventListener('hashchange', routeChanged);
    sap_xep_hop_thoai(hop_thoai, {
      size: 'compact',
    });
    hop_thoai.addEventListener(
      'close',
      () => {
        window.removeEventListener('hashchange', routeChanged);
        hop_thoai.remove();
        resolve(accepted);
      },
      {
        once: true,
      },
    );
    hop_thoai.showModal();
  });
}
export { xac_nhan_quan_tri };
export { sap_xep_hop_thoai };
function bieu_mau_quan_tri(bieu_mau) {
  bieu_mau.classList.add('admin-editor-form');
  let cac_thao_tac = bieu_mau.querySelector(
    ':scope > .editor-actions, :scope > .admin-form-actions',
  );
  if (!cac_thao_tac) {
    cac_thao_tac = document.createElement('div');
    cac_thao_tac.className = 'editor-actions';
    for (const phan_tu of [...bieu_mau.children])
      if (
        phan_tu.tagName === 'BUTTON' &&
        (phan_tu.type === 'submit' || /^(Hủy|Lưu)/.test(phan_tu.textContent))
      )
        cac_thao_tac.append(phan_tu);
    if (cac_thao_tac.children.length) bieu_mau.append(cac_thao_tac);
  }
  if (cac_thao_tac) cac_thao_tac.classList.add('admin-form-actions');
  cai_dat_o_nhap_quan_tri(bieu_mau);
}
export { bieu_mau_quan_tri };
function phan_trang_quan_tri(danh_sach, cac_dong, hien_thi, trang_kich_thuoc = 21) {
  danh_sach.nextElementSibling?.classList.contains('admin-pagination') &&
    danh_sach.nextElementSibling.remove();
  const pager = document.createElement('nav');
  pager.className = 'admin-pagination';
  pager.setAttribute('aria-label', 'Phân trang danh sách');
  let trang = 1;
  const kich_thuoc = trang_kich_thuoc;
  const cac_trang = Math.max(1, Math.ceil(cac_dong.length / kich_thuoc));
  function chuyen_den(p) {
    trang = p;
    ve();
    danh_sach.scrollIntoView({
      block: 'start',
    });
  }
  function ve() {
    danh_sach.replaceChildren();
    cac_dong.slice((trang - 1) * kich_thuoc, trang * kich_thuoc).forEach(hien_thi);
    pager.replaceChildren();
    if (cac_trang < 2) return;
    const truoc = document.createElement('button');
    truoc.type = 'button';
    truoc.className = 'catalog-page-arrow';
    truoc.textContent = '‹';
    truoc.setAttribute('aria-label', 'Trang trước');
    truoc.disabled = trang === 1;
    truoc.onclick = () => chuyen_den(trang - 1);
    pager.append(truoc);
    function them_trang_nut(p) {
      if (p === trang) {
        const hien_tai = document.createElement('span');
        hien_tai.className = 'catalog-page-current';
        hien_tai.textContent = String(p);
        hien_tai.setAttribute('aria-label', `Trang ${p}`);
        hien_tai.setAttribute('aria-current', 'page');
        hien_tai.setAttribute('aria-live', 'polite');
        pager.append(hien_tai);
      } else {
        const so_nut = document.createElement('button');
        so_nut.type = 'button';
        so_nut.className = 'catalog-page-num';
        so_nut.textContent = String(p);
        so_nut.setAttribute('aria-label', `Đến trang ${p}`);
        so_nut.onclick = () => chuyen_den(p);
        pager.append(so_nut);
      }
    }
    function them_dau_ba_cham() {
      const phan_tu = document.createElement('span');
      phan_tu.className = 'catalog-page-ellipsis';
      phan_tu.textContent = '…';
      phan_tu.setAttribute('aria-hidden', 'true');
      pager.append(phan_tu);
    }
    if (cac_trang <= 7) {
      for (let p = 1; p <= cac_trang; p++) them_trang_nut(p);
    } else {
      them_trang_nut(1);
      if (trang > 3) them_dau_ba_cham();
      const ngay_bat_dau = Math.max(2, trang - 1);
      const ket_thuc = Math.min(cac_trang - 1, trang + 1);
      for (let p = ngay_bat_dau; p <= ket_thuc; p++) them_trang_nut(p);
      if (trang < cac_trang - 2) them_dau_ba_cham();
      them_trang_nut(cac_trang);
    }
    const tiep_theo = document.createElement('button');
    tiep_theo.type = 'button';
    tiep_theo.className = 'catalog-page-arrow';
    tiep_theo.textContent = '›';
    tiep_theo.setAttribute('aria-label', 'Trang sau');
    tiep_theo.disabled = trang === cac_trang;
    tiep_theo.onclick = () => chuyen_den(trang + 1);
    pager.append(tiep_theo);
  }
  danh_sach.after(pager);
  ve();
}
export { phan_trang_quan_tri };
function tieu_de_quan_tri(tieu_de, hanh_dong, mo_ta = '', backHref = '') {
  const dau = document.createElement('header');
  dau.className = 'admin-page-header';
  const copy = document.createElement('div');
  tieu_de.before(dau);
  if (backHref) {
    const tieu_de_dong = document.createElement('div');
    tieu_de_dong.className = 'admin-title-row';
    const back = document.createElement('a');
    back.className = 'soft-link admin-back-btn';
    back.href = backHref;
    back.setAttribute('aria-label', 'Quay về');
    back.title = 'Quay về';
    back.innerHTML =
      '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg>';
    back.onclick = (e) => {
      e.preventDefault();
      window.dispatchEvent(
        new CustomEvent('comi-back-nav', {
          detail: { fallback: backHref },
        }),
      );
    };
    tieu_de_dong.append(back, tieu_de);
    copy.append(tieu_de_dong);
  } else {
    copy.append(tieu_de);
  }
  if (mo_ta) {
    const p = document.createElement('p');
    p.className = 'auth-copy';
    p.textContent = mo_ta;
    copy.append(p);
  }
  dau.append(copy);
  if (hanh_dong) dau.append(hanh_dong);
}
export { tieu_de_quan_tri };
function thong_bao_quan_tri(thong_bao) {
  document.querySelector('.admin-toast')?.remove();
  const thong_bao_noi = document.createElement('div');
  thong_bao_noi.className = 'admin-toast';
  thong_bao_noi.setAttribute('role', 'status');
  const van_ban = document.createElement('span');
  van_ban.textContent = thong_bao;
  const dong = document.createElement('button');
  dong.type = 'button';
  dong.textContent = '×';
  dong.setAttribute('aria-label', 'Đóng thông báo');
  dong.onclick = () => thong_bao_noi.remove();
  thong_bao_noi.append(van_ban, dong);
  document.body.append(thong_bao_noi);
  const bo_hen_gio = setTimeout(() => thong_bao_noi.remove(), 6000);
  const xoa = () => {
    clearTimeout(bo_hen_gio);
    thong_bao_noi.remove();
    window.removeEventListener('hashchange', xoa);
  };
  window.addEventListener('hashchange', xoa, {
    once: true,
  });
}
export { thong_bao_quan_tri };
