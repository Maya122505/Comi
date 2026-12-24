import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
function hoi_xac_nhan_vuot_ngan_sach(vung_chua, thong_bao) {
  return new Promise((resolve) => {
    document.querySelector('#eatout-budget-dialog')?.remove();
    const hop_thoai = document.createElement('dialog');
    hop_thoai.id = 'eatout-budget-dialog';
    hop_thoai.className = 'profile-dialog eatout-confirm-dialog';
    hop_thoai.innerHTML = `
      <h2>Vượt ngân sách dự kiến</h2>
      <p class="eatout-confirm-msg"></p>
      <div class="editor-actions">
        <button type="button" class="auth-secondary" data-action="cancel">Hủy</button>
        <button type="button" class="auth-primary" data-action="confirm">Vẫn lưu</button>
      </div>
    `;
    hop_thoai.querySelector('.eatout-confirm-msg').textContent =
      `${thong_bao} Bạn vẫn muốn lưu khoản ăn ngoài này chứ?`;
    const finish = (ok) => {
      hop_thoai.close();
      hop_thoai.remove();
      resolve(ok);
    };
    hop_thoai.querySelector('[data-action="cancel"]').onclick = () => finish(false);
    hop_thoai.querySelector('[data-action="confirm"]').onclick = () => finish(true);
    hop_thoai.addEventListener('cancel', (e) => {
      e.preventDefault();
      finish(false);
    });
    hop_thoai.addEventListener('click', (e) => {
      if (e.target === hop_thoai) finish(false);
    });
    (vung_chua?.closest?.('main') || document.body).append(hop_thoai);
    sap_xep_hop_thoai(hop_thoai, { size: 'compact' });
    hop_thoai.showModal();
  });
}
async function luu_an_ngoai_co_xac_nhan(vung_chua, noi_dung, ma_csrf) {
  try {
    const phan_hoi = await yeu_cau_du_lieu('/eat-out', {
      method: 'PUT',
      body: {
        ...noi_dung,
        xacNhanVuotNganSach: false,
      },
      csrf: ma_csrf,
    });
    return {
      saved: true,
      data: phan_hoi,
    };
  } catch (loi) {
    if (loi.status === 409) {
      const ok = await hoi_xac_nhan_vuot_ngan_sach(vung_chua, loi.message);
      if (!ok)
        return {
          saved: false,
          cancelled: true,
        };
      const phan_hoi = await yeu_cau_du_lieu('/eat-out', {
        method: 'PUT',
        body: {
          ...noi_dung,
          xacNhanVuotNganSach: true,
        },
        csrf: ma_csrf,
      });
      return {
        saved: true,
        data: phan_hoi,
      };
    }
    throw loi;
  }
}
export { luu_an_ngoai_co_xac_nhan };
