import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import {
  sap_xep_hop_thoai,
  hien_noi_dung_cong_thuc,
} from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
function che_do_an_bua(bua_an) {
  const kinds = new Set(bua_an.dishes.filter((d) => !d.isRice).map((d) => d.loaiChayMan));
  return kinds.size > 1 ? 'Chay và mặn' : kinds.has('CHAY') ? 'Chay' : 'Mặn';
}
export { che_do_an_bua };
function suy_ra_che_do_an_ngay(ngay_cac_bua_an, dateStr, ho_so) {
  const cac_mon_an = (ngay_cac_bua_an || [])
    .flatMap((m) => m.dishes || [])
    .filter((d) => !d.isRice);
  if (cac_mon_an.length) {
    const kinds = new Set(cac_mon_an.map((d) => d.loaiChayMan));
    return kinds.size > 1 ? 'Chay và mặn' : kinds.has('CHAY') ? 'Chay' : 'Mặn';
  }
  if (!ho_so?.cheDoAn) return null;
  if (ho_so.cheDoAn === 'CHAY_TRUONG') return 'Chay';
  if (ho_so.cheDoAn === 'CHAY_LINH_HOAT') {
    return (ho_so.ngayAnChay || []).includes(dateStr) ? 'Chay' : 'Mặn';
  }
  return 'Mặn';
}
export { suy_ra_che_do_an_ngay };
function xem_cong_thuc_bua(vung_chua, bua_an, mon_an) {
  const hop_thoai = document.createElement('dialog');
  hop_thoai.className = 'profile-dialog recipe-dialog';
  hop_thoai.innerHTML =
    '<h2>Chi tiết công thức</h2><div class="recipe-body" role="status"></div><button type="button" class="auth-secondary">Đóng</button>';
  hop_thoai.setAttribute('aria-label', 'Chi tiết công thức');
  vung_chua.append(hop_thoai);
  hop_thoai.querySelector('button').onclick = () => hop_thoai.close();
  hop_thoai.onclose = () => hop_thoai.remove();
  sap_xep_hop_thoai(hop_thoai, {
    size: 'wide',
  });
  hop_thoai.showModal();
  const noi_dung = hop_thoai.querySelector('.recipe-body');
  for (const mot of [mon_an]) {
    const phan = document.createElement('section');
    phan.className = 'meal-recipe-part';
    noi_dung.append(phan);
    async function tai_cong_thuc() {
      phan.textContent = `Đang tải công thức ${mot.tenMon}…`;
      try {
        const cong_thuc = await yeu_cau_du_lieu(
          `/meals/${bua_an.maBuaAn}/recipes/${mot.maPhienBan}`,
        );
        if (!hop_thoai.isConnected) return;
        hien_noi_dung_cong_thuc(phan, cong_thuc);
      } catch {
        if (!hop_thoai.isConnected) return;
        const thong_bao = document.createElement('p');
        thong_bao.setAttribute('role', 'alert');
        thong_bao.textContent = `Chưa thể tải công thức ${mot.tenMon}. Vui lòng thử lại.`;
        const thu_lai = document.createElement('button');
        thu_lai.type = 'button';
        thu_lai.className = 'auth-secondary';
        thu_lai.textContent = 'Thử lại';
        thu_lai.onclick = tai_cong_thuc;
        phan.replaceChildren(thong_bao, thu_lai);
      }
    }
    tai_cong_thuc();
  }
}
export { xem_cong_thuc_bua };
