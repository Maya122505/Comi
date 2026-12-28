import { yeu_cau_du_lieu, yeu_cau_xac_thuc } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { cai_dat_chon_thang } from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261224-hero-contrast-fix';
import { cai_dat_lua_chon } from '../../dung_chung/bieu_mau/o_lua_chon.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';

const DANH_MUC_CHI_TIEU = {
  DIEN_NUOC: 'Điện nước',
  TIEN_NHA: 'Tiền nhà / Trọ',
  WIFI: 'Wifi / 4G',
  DO_DUNG: 'Đồ dùng sinh hoạt',
  DI_LAI: 'Đi lại / Xăng xe',
  KHAC: 'Khác',
};
const NHAN_DANH_MUC_HIENTHI = {
  ...DANH_MUC_CHI_TIEU,
  TIEN_PHONG: 'Tiền phòng',
};

class TrangChiTieuSinhHoat extends TrangCoSo {
  constructor(vung_chua, phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
  }

  async khoi_tao() {
    const trang = this;
    const hom_nay = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date());
    const thang_mac_dinh = hom_nay.slice(0, 7);

    trang.vung_chua.innerHTML = `
      ${backHeading('Sổ chi tiêu sinh hoạt', 'living-expenses-back', '#/settings')}
      <section class="card stats-living-card">
        <div class="room-shopping-head">
          <h2>${bieu_tuong('book', 'feature-icon is-accent')} Ghi chép chi tiêu tháng</h2>
          <label class="stats-month-picker-inline">
            <span class="sr-only">Chọn tháng</span>
            <input type="month" id="living-expenses-month" value="${thoat_html(thang_mac_dinh)}" aria-label="Chọn tháng">
          </label>
        </div>
        <div id="living-expenses-body" aria-live="polite">
          <p class="auth-copy">Đang tải sổ chi tiêu sinh hoạt…</p>
        </div>
      </section>
    `;

    const phien = trang.phien_da_xac_minh || (await yeu_cau_xac_thuc('me').catch(() => null));

    const monthInput = trang.vung_chua.querySelector('#living-expenses-month');
    const body = trang.vung_chua.querySelector('#living-expenses-body');
    cai_dat_chon_thang(monthInput);

    const fmt = (v) => `${new Intl.NumberFormat('vi-VN').format(Number(v || 0))} VNĐ`;

    const tai_du_lieu = async () => {
      if (!body.isConnected) return;
      try {
        const targetMonth = monthInput.value || thang_mac_dinh;
        const data = await yeu_cau_du_lieu(
          `/statistics/living-expenses?month=${encodeURIComponent(targetMonth)}`,
        );
        if (!body.isConnected) return;
        const cats = Object.entries(data.categoryTotals || {})
          .map(
            ([k, v]) =>
              `<span class="recipe-sub-chip">${NHAN_DANH_MUC_HIENTHI[k] || k}: <strong>${fmt(v)}</strong></span>`,
          )
          .join('');
        body.innerHTML = `
          <p class="auth-copy">Tổng chi sinh hoạt tháng ${thoat_html(data.month || targetMonth)}: <strong>${thoat_html(fmt(data.total))}</strong></p>
          ${cats ? `<div class="room-cat-pills">${cats}</div>` : ''}
          <form id="living-exp-form" class="room-expense-form">
            <select name="danhMuc" aria-label="Danh mục">
              ${Object.entries(DANH_MUC_CHI_TIEU)
                .map(([k, l]) => `<option value="${thoat_html(k)}">${thoat_html(l)}</option>`)
                .join('')}
            </select>
            <input name="moTa" required maxlength="200" placeholder="Nội dung (vd: Tiền điện)">
            <input name="soTien" type="number" min="1000" step="1000" required placeholder="Số tiền (VNĐ)">
            <button type="submit" class="auth-primary">+ Ghi chi tiêu</button>
          </form>
          <p id="living-exp-fb" role="alert"></p>
          <ul class="room-expense-list">
            ${
              (data.items || []).length
                ? data.items
                    .map(
                      (it) =>
                        `<li><span><strong>[${thoat_html(DANH_MUC_CHI_TIEU[it.danhMuc] || it.danhMuc)}]</strong> ${thoat_html(it.moTa)} — <strong>${thoat_html(fmt(it.soTien))}</strong> <small class="auth-copy">(${thoat_html(it.ngayChi)})</small></span><button type="button" class="auth-secondary" data-del-liv="${thoat_html(it.maChiTieu)}">Xóa</button></li>`,
                    )
                    .join('')
                : '<li class="auth-copy">Chưa có khoản chi tiêu sinh hoạt nào trong tháng này.</li>'
            }
          </ul>
        `;
        const catSel = body.querySelector('select[name="danhMuc"]');
        if (catSel) cai_dat_lua_chon(catSel);
        body.querySelector('#living-exp-form').onsubmit = async (e) => {
          e.preventDefault();
          const btn = e.target.querySelector('button[type="submit"]');
          const fb = body.querySelector('#living-exp-fb');
          fb.textContent = '';
          if (btn) btn.disabled = true;
          try {
            await yeu_cau_du_lieu('/statistics/living-expenses', {
              method: 'POST',
              csrf: phien?.csrfToken,
              body: {
                danhMuc: e.target.danhMuc.value,
                moTa: e.target.moTa.value.trim(),
                soTien: Number(e.target.soTien.value),
              },
            });
            await tai_du_lieu();
          } catch (err) {
            fb.textContent = err.message;
          } finally {
            if (btn) btn.disabled = false;
          }
        };
        body.querySelectorAll('[data-del-liv]').forEach((btn) => {
          btn.onclick = async () => {
            btn.disabled = true;
            const fb = body.querySelector('#living-exp-fb');
            try {
              await yeu_cau_du_lieu(`/statistics/living-expenses/${btn.dataset.delLiv}`, {
                method: 'DELETE',
                csrf: phien?.csrfToken,
              });
              await tai_du_lieu();
            } catch (err) {
              if (fb) fb.textContent = err.message;
              btn.disabled = false;
            }
          };
        });
      } catch {
        if (body.isConnected) {
          body.innerHTML = '<p class="auth-copy">Chưa tải được sổ chi tiêu sinh hoạt.</p>';
        }
      }
    };

    monthInput.onchange = () => void tai_du_lieu();
    await tai_du_lieu();
  }
}

function khoi_tao_chi_tieu_sinh_hoat(...tham_so) {
  return new TrangChiTieuSinhHoat(...tham_so).khoi_tao();
}

export { TrangChiTieuSinhHoat, khoi_tao_chi_tieu_sinh_hoat };
