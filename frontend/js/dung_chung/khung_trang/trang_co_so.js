import { tao_phan_tu } from './thanh_phan.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';

/**
 * Lớp cơ sở hướng đối tượng cho các màn hình (Trang*) trên Frontend.
 * Cung cấp sẵn vùng chứa, phiên đăng nhập và các thao tác DOM/hộp thoại dùng chung.
 */
export class TrangCoSo {
  constructor(vung_chua, phien = null) {
    this.vung_chua = vung_chua;
    this.phien = phien;
  }

  con_ket_noi() {
    return Boolean(this.vung_chua?.isConnected);
  }

  chon(bo_chon) {
    return this.vung_chua?.querySelector(bo_chon) || null;
  }

  chon_tat_ca(bo_chon) {
    return [...(this.vung_chua?.querySelectorAll(bo_chon) || [])];
  }

  tao_phan_tu(the, van_ban, lop_css) {
    return tao_phan_tu(the, van_ban, lop_css);
  }

  mo_hop_thoai(hop_thoai, tuy_chon = {}) {
    (this.vung_chua?.closest?.('main') || this.vung_chua || document.body).append(hop_thoai);
    sap_xep_hop_thoai(hop_thoai, tuy_chon);
    hop_thoai.showModal();
    return hop_thoai;
  }
}
