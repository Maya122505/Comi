import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
function hien_thi_sao(so_luong) {
  const khung = document.createElement('span');
  khung.className = 'feedback-stars';
  khung.setAttribute('aria-label', `${so_luong}/5 sao`);
  const starPath =
    '<path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9z"/>';
  for (let i = 1; i <= 5; i += 1) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', `feedback-star${i <= so_luong ? ' is-filled' : ''}`);
    svg.innerHTML = starPath;
    khung.append(svg);
  }
  const nhan = document.createElement('span');
  nhan.className = 'feedback-rating-text';
  nhan.textContent = `${so_luong}/5`;
  khung.append(nhan);
  return khung;
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
class TrangDanhGiaQuanTri extends TrangCoSo {
  constructor(vung_chua) {
    super(vung_chua);
  }
  khoi_tao() {
    const trang = this;
    trang.trang_thai = trang.vung_chua.querySelector('[role="status"]');
    trang.danh_sach = trang.vung_chua.querySelector('.feedback-list');
    trang.pagination = trang.vung_chua.querySelector('.feedback-pagination');
    trang.truoc_do = trang.vung_chua.querySelector('[data-feedback-prev]');
    trang.tiep_theo = trang.vung_chua.querySelector('[data-feedback-next]');
    trang.offset = 0;
    trang.truoc_do.onclick = () => trang.tai(Math.max(0, trang.offset - 25));
    trang.tai(0);
  }
  tai = async (dich) => {
    const trang = this;
    trang.truoc_do.disabled = trang.tiep_theo.disabled = true;
    trang.trang_thai.textContent = 'Đang tải đánh giá…';
    try {
      const du_lieu = await yeu_cau_du_lieu(`/admin/feedback?offset=${dich}`);
      if (!trang.vung_chua.isConnected) return;
      trang.offset = dich;
      trang.danh_sach.replaceChildren();
      for (const danh_gia of du_lieu.items) {
        const dong = document.createElement('li');
        dong.className = 'feedback-item';
        const dau = document.createElement('div');
        dau.className = 'feedback-item-head';
        const so_sao = hien_thi_sao(Number(danh_gia.soSao || 0));
        const ngay = document.createElement('time');
        ngay.className = 'feedback-item-date';
        const dt = new Date(danh_gia.ngayCapNhat);
        ngay.dateTime = dt.toISOString();
        ngay.textContent = dt.toLocaleString('vi-VN', {
          day: '2-digit',
          month: '2-digit',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        });
        dau.append(so_sao, ngay);
        dong.append(dau);
        if (danh_gia.noiDung) {
          const ghi_chu = document.createElement('p');
          ghi_chu.className = 'feedback-item-note';
          ghi_chu.textContent = danh_gia.noiDung;
          dong.append(ghi_chu);
        }
        trang.danh_sach.append(dong);
      }
      trang.trang_thai.textContent = du_lieu.items.length ? '' : 'Chưa có đánh giá ở trang này.';
      trang.tiep_theo.disabled = du_lieu.nextOffset === null;
      trang.tiep_theo.onclick = () => trang.tai(du_lieu.nextOffset);
      if (trang.pagination)
        trang.pagination.hidden = trang.offset === 0 && du_lieu.nextOffset === null;
    } catch {
      trang.trang_thai.textContent = 'Chưa thể tải đánh giá.';
      const thu_lai = document.createElement('button');
      thu_lai.type = 'button';
      thu_lai.className = 'auth-secondary';
      thu_lai.textContent = 'Thử lại';
      thu_lai.onclick = () => trang.tai(dich);
      trang.trang_thai.append(' ', thu_lai);
      if (trang.pagination) trang.pagination.hidden = trang.offset === 0;
    } finally {
      trang.truoc_do.disabled = trang.offset === 0;
    }
  };
}
function khoi_tao_danh_gia_quan_tri(...tham_so) {
  return new TrangDanhGiaQuanTri(...tham_so).khoi_tao();
}
export { hien_thi_sao, TrangDanhGiaQuanTri, khoi_tao_danh_gia_quan_tri };
