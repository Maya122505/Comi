import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
class TrangDanhGia extends TrangCoSo {
  constructor(bieu_mau, phien) {
    super(bieu_mau, phien);
    this.bieu_mau = bieu_mau;
    this.phien = phien;
  }
  khoi_tao() {
    const trang = this;
    trang.cac_truong = trang.bieu_mau.querySelector('fieldset');
    trang.ghi_chu = trang.bieu_mau.elements.noiDung;
    trang.trang_thai = trang.bieu_mau.querySelector('[role="status"]');
    trang.bieu_mau.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      if (trang.cac_truong.disabled || !trang.bieu_mau.reportValidity()) return;
      const noi_dung = {
        soSao: Number(trang.bieu_mau.elements.soSao.value),
        noiDung: trang.ghi_chu.value.trim() || null,
      };
      trang.cac_truong.disabled = true;
      trang.trang_thai.textContent = 'Đang gửi…';
      try {
        await yeu_cau_du_lieu('/feedback', {
          method: 'PUT',
          body: noi_dung,
          csrf: trang.phien.csrfToken,
        });
        trang.trang_thai.textContent = 'Đã lưu đánh giá. Cảm ơn bạn đã góp ý!';
      } catch (loi) {
        trang.trang_thai.textContent = loi.message || 'Chưa thể lưu đánh giá. Vui lòng thử lại.';
      } finally {
        trang.cac_truong.disabled = false;
      }
    };
    trang.chi_tiet = trang.bieu_mau.closest('details');
    if (trang.chi_tiet) {
      trang.chi_tiet.addEventListener('toggle', function khoi_tao() {
        if (!this.open) return;
        this.removeEventListener('toggle', khoi_tao);
        trang.tai();
      });
    } else {
      trang.tai();
    }
  }
  tai = async () => {
    const trang = this;
    trang.cac_truong.disabled = true;
    trang.trang_thai.textContent = 'Đang tải đánh giá…';
    try {
      const { review: danh_gia } = await yeu_cau_du_lieu('/feedback');
      if (!trang.bieu_mau.isConnected) return;
      if (danh_gia) {
        trang.bieu_mau.elements.soSao.value = String(danh_gia.soSao);
        trang.ghi_chu.value = danh_gia.noiDung ?? '';
      }
      trang.cac_truong.disabled = false;
      trang.trang_thai.textContent = '';
    } catch {
      trang.trang_thai.textContent = 'Chưa thể tải đánh giá.';
      const thu_lai = document.createElement('button');
      thu_lai.type = 'button';
      thu_lai.className = 'auth-secondary';
      thu_lai.textContent = 'Thử lại';
      thu_lai.onclick = trang.tai;
      trang.trang_thai.append(' ', thu_lai);
    }
  };
}
function khoi_tao_danh_gia(...tham_so) {
  return new TrangDanhGia(...tham_so).khoi_tao();
}
export { TrangDanhGia, khoi_tao_danh_gia };
