import {
  sap_xep_hop_thoai,
  hien_noi_dung_cong_thuc,
  xac_nhan_hop_thoai,
} from '../../dung_chung/hop_thoai/noi_dung.js?v=20261229-inapp-dialogs-v1';
import {
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
  thay_duong_dan,
  hien_goi_y,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261228-audit-fix-v1';
import { gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import {
  khoi_tao_de_xuat,
  mo_lich_su_de_xuat,
  mo_sua_de_xuat,
} from '../de_xuat_mon/trang.js?v=20261229-inapp-dialogs-v1';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { luu_anh } from '../../dung_chung/hinh_anh/tai_anh.js?v=20261228-audit-fix-v1';
import { tao_phan_tu } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const cac_bua_an = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
function de_xuat_thao_tac_noi_dung(nhan, ky_hieu) {
  return `${bieu_tuong(ky_hieu, 'catalog-action-icon')}<span class="catalog-action-label">${nhan}</span>`;
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangKhoMonAn extends TrangCoSo {
  constructor(vung_chua, tham_so = new URLSearchParams(), phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.tham_so = tham_so;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    const co_loc_ban_dau =
      trang.tham_so?.get('fav') === '1' ||
      trang.tham_so?.get('type') === 'FAVORITE' ||
      Boolean(trang.tham_so?.get('dishType')) ||
      Boolean(trang.tham_so?.get('goal'));
    trang.vung_chua.innerHTML = `<section class="card catalog-toolbar"><div class="catalog-heading"><h2>Kho món ăn</h2><div class="catalog-header-actions" aria-busy="true"><button type="button" class="auth-primary" aria-label="Đề xuất món ăn" disabled>${de_xuat_thao_tac_noi_dung('Đề xuất món', 'plus')}</button></div></div><form id="student-catalog-search"><label class="catalog-search-field"><div class="search-input-box"><input name="q" type="search" placeholder="Tìm tên món ăn…" aria-label="Tìm tên món"><button type="submit" class="catalog-search-btn"><span>Tìm</span></button></div></label></form><details class="catalog-filter-disclosure"${co_loc_ban_dau ? ' open' : ''}><summary class="catalog-filter-summary" id="catalog-filter-summary">Bộ lọc</summary><div class="catalog-filter-controls" role="group" aria-label="Lọc kho món">
    <select id="catalog-dish-type" aria-label="Loại món">
      <option value="">Tất cả loại món</option><option value="CANH">Canh</option><option value="KHO">Kho</option>
      <option value="XAO">Xào</option><option value="CHIEN_RAN">Chiên/rán</option><option value="LUOC_HAP">Luộc/hấp</option>
      <option value="MON_NUOC">Món nước</option><option value="MON_TINH_BOT">Cơm/bún/mì</option><option value="KHAC">Khác</option>
    </select>
    <select id="catalog-nutrition-goal" aria-label="Mục tiêu dinh dưỡng">
      <option value="">Tất cả mục tiêu</option>
      <option value="GIAM_CAN">Giảm cân</option>
      <option value="TANG_CAN">Tăng cân</option>
      <option value="CAN_BANG">Cân bằng</option>
      <option value="HEALTHY">Healthy</option>
    </select>
    <div class="catalog-filter-chips-row">
      <button type="button" class="catalog-filter-chip" id="catalog-favorite-filter" aria-pressed="false">${bieu_tuong('heart', 'feature-icon')}<span>Yêu thích</span></button>
      <button type="button" class="catalog-filter-chip" id="catalog-private-filter" aria-pressed="false"><span>Món riêng</span></button>
      <button type="button" class="catalog-filter-reset" id="catalog-filter-reset" hidden>Xóa lọc</button>
    </div>
  </div></details><p id="student-catalog-status" role="status"></p></section><div id="catalog-proposals" data-loading="true"></div><div id="student-catalog-list"></div><nav id="student-catalog-pagination" aria-label="Phân trang kho món"></nav>`;
    trang.trang_thai = trang.vung_chua.querySelector('#student-catalog-status');
    trang.danh_sach = trang.vung_chua.querySelector('#student-catalog-list');
    trang.pagination = trang.vung_chua.querySelector('#student-catalog-pagination');
    trang.thu_tu = 0;
    trang.trang = 1;
    trang.yeu_thich_tap = new Set();
    trang.chan_mon_tap = new Set();
    trang.csrf_ma_xac_thuc = null;
    trang.phien_yeu_cau = trang.phien_da_xac_minh
      ? Promise.resolve(trang.phien_da_xac_minh)
      : yeu_cau_xac_thuc('me');
    Promise.all([
      trang.phien_yeu_cau.catch(() => null),
      yeu_cau_du_lieu('/favorites').catch(() => ({
        favorites: [],
      })),
      yeu_cau_du_lieu('/blocked-dishes').catch(() => ({
        blocked: [],
      })),
    ]).then(([me, yeu_thich_phan_hoi, chan_phan_hoi]) => {
      if (me?.csrfToken) trang.csrf_ma_xac_thuc = me.csrfToken;
      if (Array.isArray(chan_phan_hoi?.blocked)) {
        trang.chan_mon_tap = new Set(chan_phan_hoi.blocked);
      }
      if (Array.isArray(yeu_thich_phan_hoi?.favorites)) {
        trang.yeu_thich_tap = new Set(yeu_thich_phan_hoi.favorites);
        if (trang.chi_yeu_thich) trang.tai();
        trang.vung_chua.querySelectorAll('.dish-fav-btn').forEach((nut) => {
          const la_yeu_thich = trang.yeu_thich_tap.has(Number(nut.dataset.dishId));
          nut.classList.toggle('is-fav', la_yeu_thich);
          nut.setAttribute('aria-pressed', String(la_yeu_thich));
        });
      }
    });
    trang.ban_dau_yeu_thich =
      trang.tham_so?.get('fav') === '1' || trang.tham_so?.get('type') === 'FAVORITE';
    trang.chi_yeu_thich = trang.ban_dau_yeu_thich;
    trang.chi_mon_rieng = false;
    trang.loai_loc = trang.vung_chua.querySelector('#catalog-dish-type');
    trang.muc_tieu_loc = trang.vung_chua.querySelector('#catalog-nutrition-goal');
    trang.yeu_thich_loc = trang.vung_chua.querySelector('#catalog-favorite-filter');
    trang.mon_rieng_loc = trang.vung_chua.querySelector('#catalog-private-filter');
    const dishTypeParam = trang.tham_so?.get('dishType') || '';
    const goalParam = trang.tham_so?.get('goal') || '';
    const validDishType = [...trang.loai_loc.options].some((o) => o.value === dishTypeParam)
      ? dishTypeParam
      : '';
    const validGoal = [...trang.muc_tieu_loc.options].some((o) => o.value === goalParam)
      ? goalParam
      : '';
    trang.dang_chon_loai = validDishType;
    trang.dang_chon_muc_tieu = validGoal;
    trang.loai_loc.value = validDishType;
    trang.muc_tieu_loc.value = validGoal;
    const summaryEl = trang.vung_chua.querySelector('#catalog-filter-summary');
    const resetEl = trang.vung_chua.querySelector('#catalog-filter-reset');
    const cap_nhat_dem_loc = () => {
      const so_loc =
        (trang.dang_chon_loai ? 1 : 0) +
        (trang.dang_chon_muc_tieu ? 1 : 0) +
        (trang.chi_yeu_thich ? 1 : 0) +
        (trang.chi_mon_rieng ? 1 : 0);
      if (summaryEl) summaryEl.textContent = so_loc > 0 ? `Bộ lọc (${so_loc})` : 'Bộ lọc';
      if (resetEl) resetEl.hidden = so_loc === 0;
    };
    if (trang.chi_yeu_thich) {
      trang.yeu_thich_loc.setAttribute('aria-pressed', 'true');
      trang.yeu_thich_loc.classList.add('is-active');
    }
    cap_nhat_dem_loc();
    trang.loai_loc.onchange = () => {
      trang.dang_chon_loai = trang.loai_loc.value;
      cap_nhat_dem_loc();
      trang.trang = 1;
      trang.tai();
    };
    trang.muc_tieu_loc.onchange = () => {
      trang.dang_chon_muc_tieu = trang.muc_tieu_loc.value;
      cap_nhat_dem_loc();
      trang.trang = 1;
      trang.tai();
    };
    trang.yeu_thich_loc.onclick = () => {
      trang.chi_yeu_thich = !trang.chi_yeu_thich;
      trang.yeu_thich_loc.setAttribute('aria-pressed', String(trang.chi_yeu_thich));
      trang.yeu_thich_loc.classList.toggle('is-active', trang.chi_yeu_thich);
      cap_nhat_dem_loc();
      trang.trang = 1;
      trang.tai();
    };
    trang.mon_rieng_loc.onclick = () => {
      trang.chi_mon_rieng = !trang.chi_mon_rieng;
      trang.mon_rieng_loc.setAttribute('aria-pressed', String(trang.chi_mon_rieng));
      trang.mon_rieng_loc.classList.toggle('is-active', trang.chi_mon_rieng);
      cap_nhat_dem_loc();
      trang.trang = 1;
      trang.tai();
    };
    if (resetEl) {
      resetEl.onclick = () => {
        trang.dang_chon_loai = '';
        trang.dang_chon_muc_tieu = '';
        trang.chi_yeu_thich = false;
        trang.chi_mon_rieng = false;
        trang.loai_loc.value = '';
        trang.muc_tieu_loc.value = '';
        trang.loai_loc._customSync?.();
        trang.muc_tieu_loc._customSync?.();
        trang.yeu_thich_loc.setAttribute('aria-pressed', 'false');
        trang.yeu_thich_loc.classList.remove('is-active');
        trang.mon_rieng_loc.setAttribute('aria-pressed', 'false');
        trang.mon_rieng_loc.classList.remove('is-active');
        cap_nhat_dem_loc();
        trang.trang = 1;
        trang.tai();
      };
    }
    trang.vung_chua.querySelector('#student-catalog-search').onsubmit = (su_kien) => {
      su_kien.preventDefault();
      trang.trang = 1;
      trang.tai();
    };
    try {
      const phien = await trang.phien_yeu_cau;
      if (!trang.vung_chua.isConnected) return;
      const cac_de_xuat_vung_chua = trang.vung_chua.querySelector('#catalog-proposals');
      const cac_thao_tac = trang.vung_chua.querySelector('.catalog-header-actions');
      const historyBtn = tao_phan_tu('button', 'Đề xuất của tôi', 'auth-secondary');
      historyBtn.type = 'button';
      historyBtn.setAttribute('aria-label', 'Đề xuất của tôi');
      historyBtn.title = 'Đề xuất của tôi';
      historyBtn.innerHTML = de_xuat_thao_tac_noi_dung('Đã gửi', 'book');
      historyBtn.onclick = () => mo_lich_su_de_xuat(trang.vung_chua);
      cac_thao_tac.prepend(historyBtn);
      const chuan_bi_cac_de_xuat = khoi_tao_de_xuat(
        cac_de_xuat_vung_chua,
        (mo, phan) => {
          if (!trang.vung_chua.isConnected) return;
          mo.setAttribute('aria-label', 'Đề xuất món ăn');
          mo.title = 'Đề xuất món ăn';
          mo.innerHTML = de_xuat_thao_tac_noi_dung('Đề xuất món', 'plus');
          cac_thao_tac.replaceChildren(historyBtn, mo);
          phan.className = 'catalog-feedback';
          phan.querySelector('h2').remove();
        },
        phien,
      ).finally(() => {
        if (!trang.vung_chua.isConnected) return;
        cac_thao_tac.setAttribute('aria-busy', 'false');
        cac_de_xuat_vung_chua.dataset.loading = 'false';
        if (!cac_thao_tac.querySelector('#proposal-open')) cac_thao_tac.replaceChildren(historyBtn);
      });
      gan_ban_nhap(
        trang.vung_chua.querySelector('#student-catalog-search'),
        'student-catalog-search',
      );
      const qParam = trang.tham_so?.get('q');
      if (qParam) {
        const qInput = trang.vung_chua.querySelector('#student-catalog-search [name=q]');
        if (qInput) qInput.value = qParam;
      }
      await Promise.allSettled([trang.tai(), chuan_bi_cac_de_xuat]);
      if (trang.tham_so?.get('propose') === '1' || location.hash.includes('propose=1')) {
        const mo_de_xuat = trang.vung_chua.querySelector('#proposal-open');
        if (mo_de_xuat && !mo_de_xuat.disabled) {
          mo_de_xuat.click();
        }
      } else if (trang.tham_so?.get('open_proposal') || location.hash.includes('open_proposal=')) {
        const dich_mon_an =
          trang.tham_so?.get('open_proposal') ||
          new URLSearchParams(location.hash.split('?')[1] || '').get('open_proposal') ||
          '';
        try {
          const du_lieu = await yeu_cau_du_lieu('/proposals');
          const clean = (dich_mon_an || '').trim().toLowerCase();
          const da_khop = du_lieu.items.find((it) =>
            (it.tenMon || '').toLowerCase().includes(clean),
          );
          if (da_khop) {
            mo_sua_de_xuat(da_khop, da_khop.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
          } else {
            mo_lich_su_de_xuat(trang.vung_chua, undefined, true, dich_mon_an);
          }
        } catch {
          mo_lich_su_de_xuat(trang.vung_chua, undefined, true, dich_mon_an);
        }
        thay_duong_dan('#/dishes');
      } else if (
        trang.tham_so?.get('history') === 'open' ||
        location.hash.includes('history=open')
      ) {
        const dich_mon_an =
          trang.tham_so?.get('dish') ||
          new URLSearchParams(location.hash.split('?')[1] || '').get('dish') ||
          '';
        mo_lich_su_de_xuat(trang.vung_chua, undefined, true, dich_mon_an);
        if (location.hash.includes('history=open')) {
          thay_duong_dan('#/dishes');
        }
      }
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.trang_thai.textContent = loi.message;
      const lien_ket = tao_phan_tu('a', 'Đăng nhập tại Hồ sơ', 'soft-link');
      lien_ket.href = '#/profile';
      trang.trang_thai.append(lien_ket);
    }
  }
  o_chon_loc = (loai) => {
    const trang = this;
    trang.dang_chon_loai = loai;
    const cac_mon_yeu_thich = loai === 'FAVORITE';
    trang.yeu_thich_loc.setAttribute('aria-pressed', String(cac_mon_yeu_thich));
    trang.yeu_thich_loc.classList.toggle('is-active', cac_mon_yeu_thich);
    trang.trang = 1;
    trang.tai();
  };
  chi_tiet = async (ma) => {
    const trang = this;
    const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog recipe-dialog');
    hop_thoai.setAttribute('aria-label', 'Công thức hiện hành');
    const bang_noi_dung = tao_phan_tu('div', 'Đang tải công thức…');
    bang_noi_dung.setAttribute('role', 'status');
    const dong = tao_phan_tu('button', 'Đóng', 'auth-secondary');
    dong.type = 'button';
    dong.onclick = () => hop_thoai.close();
    hop_thoai.append(tao_phan_tu('h2', 'Công thức hiện hành'), bang_noi_dung, dong);
    trang.vung_chua.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    sap_xep_hop_thoai(hop_thoai, {
      size: 'wide',
    });
    hop_thoai.showModal();
    async function tai_chi_tiet() {
      bang_noi_dung.textContent = 'Đang tải công thức…';
      try {
        const du_lieu = await yeu_cau_du_lieu('/catalog/dishes/' + ma);
        if (!hop_thoai.isConnected) return;
        hien_noi_dung_cong_thuc(bang_noi_dung, du_lieu);
        if (du_lieu.laMonRiengCuaToi) {
          const hop_rieng = tao_phan_tu('section', undefined, 'private-dish-manage-box');
          const tt = du_lieu.trangThaiDuyetNguon;
          const ghi_chu = tao_phan_tu(
            'p',
            tt === 'TU_CHOI'
              ? `Món riêng của bạn (đề xuất công khai bị từ chối: ${du_lieu.lyDoTuChoiNguon || 'không ghi rõ lý do'}).`
              : tt === 'CHO_DUYET'
                ? 'Món riêng của bạn — đang chờ Quản trị viên duyệt công khai.'
                : 'Món riêng của bạn.',
            'private-dish-status-note',
          );
          const phan_hoi_rieng = tao_phan_tu('p', '', 'private-dish-feedback');
          phan_hoi_rieng.setAttribute('role', 'status');
          const thanh_nut = tao_phan_tu('div', undefined, 'private-dish-actions');

          const sua_nut = tao_phan_tu('button', 'Sửa món riêng', 'auth-primary');
          sua_nut.type = 'button';
          sua_nut.onclick = () => {
            hop_thoai.close();
            mo_sua_de_xuat(du_lieu, 'private-edit', () => trang.tai());
          };
          thanh_nut.append(sua_nut);

          if (tt === 'TU_CHOI') {
            const gui_lai_nut = tao_phan_tu('button', 'Gửi duyệt lại công khai', 'auth-secondary');
            gui_lai_nut.type = 'button';
            gui_lai_nut.onclick = async () => {
              if (!trang.csrf_ma_xac_thuc) return;
              gui_lai_nut.disabled = true;
              phan_hoi_rieng.textContent = 'Đang gửi lại đề xuất công khai…';
              try {
                const kq = await yeu_cau_du_lieu(`/catalog/dishes/${ma}/private/resubmit`, {
                  method: 'POST',
                  csrf: trang.csrf_ma_xac_thuc,
                });
                hien_goi_y({
                  title: 'Đã gửi duyệt lại công khai',
                  body: kq.message || 'Đề xuất mới đã được gửi tới Quản trị viên.',
                });
                tai_chi_tiet();
              } catch (loi) {
                phan_hoi_rieng.textContent = loi.message;
                gui_lai_nut.disabled = false;
              }
            };
            thanh_nut.append(gui_lai_nut);
          }

          const an_nut = tao_phan_tu('button', 'Ẩn món này', 'auth-secondary is-danger-outline');
          an_nut.type = 'button';
          an_nut.onclick = async () => {
            if (!trang.csrf_ma_xac_thuc) return;
            const ok = await xac_nhan_hop_thoai({
              title: 'Ẩn món riêng?',
              message:
                'Ẩn món riêng này khỏi Kho món ăn và ngừng gợi ý cho thực đơn mới? Thực đơn đã lập trước đó vẫn được giữ nguyên.',
              confirmText: 'Ẩn món này',
              cancelText: 'Hủy',
            });
            if (!ok) return;
            an_nut.disabled = true;
            phan_hoi_rieng.textContent = 'Đang ẩn món riêng…';
            try {
              const kq = await yeu_cau_du_lieu(`/catalog/dishes/${ma}/private`, {
                method: 'DELETE',
                csrf: trang.csrf_ma_xac_thuc,
              });
              hop_thoai.close();
              hien_goi_y({
                title: 'Đã ẩn món riêng',
                body: kq.message || 'Món riêng đã được ẩn khỏi kho món ăn.',
              });
              trang.tai();
            } catch (loi) {
              phan_hoi_rieng.textContent = loi.message;
              an_nut.disabled = false;
            }
          };
          thanh_nut.append(an_nut);

          hop_rieng.append(ghi_chu, thanh_nut, phan_hoi_rieng);
          bang_noi_dung.append(hop_rieng);
        }

        // Chặn món (không gợi ý lại khi lập thực đơn)
        if (trang.csrf_ma_xac_thuc) {
          const hop_chan = tao_phan_tu('div', undefined, 'dish-block-bar');
          const dang_chan = trang.chan_mon_tap.has(ma);
          const chan_nut = tao_phan_tu(
            'button',
            dang_chan ? 'Đã chặn món này (bấm để bỏ chặn)' : 'Không gợi ý lại món này',
            'auth-secondary',
          );
          chan_nut.type = 'button';
          chan_nut.onclick = async () => {
            chan_nut.disabled = true;
            try {
              const kq = await yeu_cau_du_lieu(`/blocked-dishes/${ma}/toggle`, {
                method: 'POST',
                csrf: trang.csrf_ma_xac_thuc,
              });
              trang.chan_mon_tap = new Set(kq.blockedDishes || []);
              chan_nut.textContent = kq.blocked
                ? 'Đã chặn món này (bấm để bỏ chặn)'
                : 'Không gợi ý lại món này';
              hien_goi_y({ title: 'Cập nhật gợi ý món', body: kq.message });
            } finally {
              if (chan_nut.isConnected) chan_nut.disabled = false;
            }
          };
          hop_chan.append(chan_nut);
          bang_noi_dung.append(hop_chan);
        }

        // Đánh giá & Mẹo cộng đồng cho từng món
        const khu_dg = tao_phan_tu('section', undefined, 'dish-reviews-section');
        khu_dg.innerHTML = '<h4>Đánh giá &amp; Mẹo cộng đồng</h4><p role="status">Đang tải đánh giá…</p>';
        bang_noi_dung.append(khu_dg);
        const tai_danh_gia = async () => {
          try {
            const dg = await yeu_cau_du_lieu(`/dishes/${ma}/reviews`);
            if (!khu_dg.isConnected) return;
            khu_dg.replaceChildren();
            const tieu_de = tao_phan_tu(
              'h4',
              dg.totalReviews
                ? `Đánh giá & Mẹo cộng đồng (${dg.averageRating}★ / ${dg.totalReviews} lượt)`
                : 'Đánh giá & Mẹo cộng đồng',
            );
            khu_dg.append(tieu_de);
            if (trang.csrf_ma_xac_thuc) {
              const form = tao_phan_tu('form', undefined, 'dish-review-form');
              const curStar = dg.myReview?.soSao || 5;
              const curText = dg.myReview?.binhLuan || '';
              form.innerHTML = `
                <div class="dish-review-inputs">
                  <label>Số sao
                    <select name="soSao">
                      ${[5, 4, 3, 2, 1].map((s) => `<option value="${s}"${s === curStar ? ' selected' : ''}>${'★'.repeat(s)} (${s} sao)</option>`).join('')}
                    </select>
                  </label>
                  <label>Ảnh thành phẩm (tùy chọn)
                    <input type="file" name="anhThanhPham" accept="image/jpeg,image/png,image/webp">
                  </label>
                </div>
                <label>Bình luận / Mẹo biến tấu
                  <textarea name="binhLuan" rows="2" maxlength="1000" placeholder="Chia sẻ cảm nhận hoặc mẹo nấu ngon hơn…"></textarea>
                </label>
                <p class="dish-review-status" role="status"></p>
                <button type="submit" class="auth-primary">${dg.myReview ? 'Cập nhật đánh giá' : 'Gửi đánh giá'}</button>
              `;
              form.binhLuan.value = curText;
              const st = form.querySelector('.dish-review-status');
              const btn = form.querySelector('button[type="submit"]');
              form.onsubmit = async (e) => {
                e.preventDefault();
                btn.disabled = true;
                st.textContent = 'Đang lưu đánh giá…';
                try {
                  let photoUrl = dg.myReview?.duongDanAnh || null;
                  const file = form.anhThanhPham.files?.[0];
                  if (file) {
                    const dataUrl = await new Promise((resolve, reject) => {
                      const reader = new FileReader();
                      reader.onload = () => resolve(reader.result);
                      reader.onerror = () => reject(new Error('Không đọc được tệp ảnh.'));
                      reader.readAsDataURL(file);
                    });
                    photoUrl = await luu_anh(dataUrl, trang.csrf_ma_xac_thuc);
                  }
                  await yeu_cau_du_lieu(`/dishes/${ma}/reviews`, {
                    method: 'PUT',
                    csrf: trang.csrf_ma_xac_thuc,
                    body: {
                      soSao: Number(form.soSao.value),
                      binhLuan: form.binhLuan.value.trim() || null,
                      duongDanAnh: photoUrl,
                    },
                  });
                  await tai_danh_gia();
                } catch (err) {
                  st.textContent = err.message || 'Chưa lưu được đánh giá.';
                  btn.disabled = false;
                }
              };
              khu_dg.append(form);
            }
            if (dg.items?.length) {
              const ul = tao_phan_tu('ul', undefined, 'dish-review-list');
              for (const item of dg.items) {
                const li = tao_phan_tu('li', undefined, 'dish-review-item');
                li.append(
                  tao_phan_tu('strong', `${item.hoTen} · ${'★'.repeat(item.soSao)}`),
                );
                if (item.binhLuan) li.append(tao_phan_tu('p', item.binhLuan));
                if (item.duongDanAnh) {
                  const img = document.createElement('img');
                  img.src = item.duongDanAnh;
                  img.alt = `Ảnh thành phẩm từ ${item.hoTen}`;
                  img.className = 'dish-review-photo';
                  img.loading = 'lazy';
                  li.append(img);
                }
                ul.append(li);
              }
              khu_dg.append(ul);
            } else {
              khu_dg.append(tao_phan_tu('p', 'Chưa có đánh giá nào. Hãy là người đầu tiên chia sẻ!'));
            }
          } catch {
            if (khu_dg.isConnected)
              khu_dg.replaceChildren(tao_phan_tu('p', 'Chưa tải được đánh giá món ăn.'));
          }
        };
        tai_danh_gia();
      } catch (loi) {
        if (!hop_thoai.isConnected) return;
        bang_noi_dung.textContent = loi.message;
        const thu_lai = tao_phan_tu('button', 'Thử lại công thức', 'auth-secondary');
        thu_lai.type = 'button';
        thu_lai.onclick = tai_chi_tiet;
        bang_noi_dung.append(thu_lai);
      }
    }
    tai_chi_tiet();
  };
  tai = async () => {
    const trang = this;
    const yeu_cau = ++trang.thu_tu;
    trang.danh_sach.replaceChildren();
    trang.pagination.replaceChildren();
    trang.trang_thai.textContent = 'Đang tải kho món…';
    try {
      const q = trang.vung_chua.querySelector('[name=q]').value;
      let du_lieu;
      if (
        trang.chi_yeu_thich ||
        trang.chi_mon_rieng ||
        trang.dang_chon_loai ||
        trang.dang_chon_muc_tieu
      ) {
        const dau = await yeu_cau_du_lieu(`/catalog/dishes?q=${encodeURIComponent(q)}&page=1`);
        if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
        const lon_nhat_cac_trang = dau.totalPages || 1;
        const rest =
          lon_nhat_cac_trang > 1
            ? await Promise.all(
                Array.from(
                  {
                    length: lon_nhat_cac_trang - 1,
                  },
                  (_, i) =>
                    yeu_cau_du_lieu(`/catalog/dishes?q=${encodeURIComponent(q)}&page=${i + 2}`),
                ),
              )
            : [];
        if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
        const tat_ca_cac_muc = [...dau.items, ...rest.flatMap((r) => r.items)].filter(
          (dong) =>
            (!trang.chi_yeu_thich || trang.yeu_thich_tap.has(dong.maMon)) &&
            (!trang.chi_mon_rieng || dong.trangThai === 'RIENG_TU') &&
            (!trang.dang_chon_loai || dong.loaiMon === trang.dang_chon_loai) &&
            (!trang.dang_chon_muc_tieu || dong.mucTieuDinhDuong === trang.dang_chon_muc_tieu),
        );
        const trang_kich_thuoc = 21;
        const tong_cac_trang = Math.max(1, Math.ceil(tat_ca_cac_muc.length / trang_kich_thuoc));
        if (trang.trang > tong_cac_trang) trang.trang = tong_cac_trang;
        const slice = tat_ca_cac_muc.slice(
          (trang.trang - 1) * trang_kich_thuoc,
          trang.trang * trang_kich_thuoc,
        );
        du_lieu = {
          items: slice,
          total: tat_ca_cac_muc.length,
          totalPages: tong_cac_trang,
          pageSize: trang_kich_thuoc,
          hasMore: trang.trang < tong_cac_trang,
        };
      } else {
        du_lieu = await yeu_cau_du_lieu(
          `/catalog/dishes?q=${encodeURIComponent(q)}&page=${trang.trang}`,
        );
      }
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.danh_sach.replaceChildren();
      trang.pagination.replaceChildren();
      trang.trang_thai.textContent = du_lieu.items.length ? '' : 'Không tìm thấy món phù hợp.';
      for (const dong of du_lieu.items) {
        const the = tao_phan_tu('section', undefined, 'card catalog-dish');
        const anh_khung = tao_phan_tu('div', undefined, 'dish-photo-wrap');
        const anh = document.createElement('img');
        anh.className = 'dish-photo';
        anh.src = lay_anh_mon(
          dong.tenMon,
          dong.loaiChayMan,
          dong.loaiMon,
          dong.duongDanAnh || '',
        );
        anh.alt = dong.tenMon;
        anh.loading = 'lazy';
        const isChay = dong.loaiChayMan === 'CHAY';
        const la_rieng = dong.trangThai === 'RIENG_TU';
        const calo_nhan = dong.calo != null ? ` · ${dong.calo} kcal` : '';
        const nhan = (isChay ? 'Chay' : 'Mặn') + (la_rieng ? ' · Riêng' : '') + calo_nhan;
        const loai_nhan = tao_phan_tu(
          'span',
          nhan,
          'dish-type ' + (isChay ? 'is-chay' : 'is-man') + (la_rieng ? ' is-private' : ''),
        );
        anh_khung.append(anh);
        const noi_dung = tao_phan_tu('div', undefined, 'dish-card-body');
        const tieu_de_dong = tao_phan_tu('div', undefined, 'dish-title-row');
        const tieu_de_phan_tu = tao_phan_tu('h3', dong.tenMon);
        tieu_de_phan_tu.title = dong.tenMon;
        tieu_de_dong.append(tieu_de_phan_tu, loai_nhan);
        const giao_dien = tao_phan_tu('button', 'Công thức', 'auth-secondary catalog-view-btn');
        giao_dien.type = 'button';
        giao_dien.onclick = () => trang.chi_tiet(dong.maMon);
        const yeu_thich_nut = tao_phan_tu(
          'button',
          undefined,
          'dish-fav-btn' + (trang.yeu_thich_tap.has(dong.maMon) ? ' is-fav' : ''),
        );
        yeu_thich_nut.innerHTML =
          '<svg class="dish-fav-heart" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21 2.9 12a5.3 5.3 0 0 1 7.5-7.5L12 6.1l1.6-1.6a5.3 5.3 0 0 1 7.5 7.5z"/></svg>';
        yeu_thich_nut.type = 'button';
        yeu_thich_nut.dataset.dishId = String(dong.maMon);
        yeu_thich_nut.setAttribute('aria-pressed', String(trang.yeu_thich_tap.has(dong.maMon)));
        yeu_thich_nut.setAttribute('aria-label', `Yêu thích ${dong.tenMon}`);
        yeu_thich_nut.title = 'Yêu thích';
        yeu_thich_nut.onclick = async () => {
          if (!trang.csrf_ma_xac_thuc) return;
          yeu_thich_nut.disabled = true;
          try {
            const phan_hoi = await yeu_cau_du_lieu(`/favorites/${dong.maMon}/toggle`, {
              method: 'POST',
              csrf: trang.csrf_ma_xac_thuc,
            });
            trang.yeu_thich_tap = new Set(phan_hoi.favorites || []);
            const hien_tai_yeu_thich = trang.yeu_thich_tap.has(dong.maMon);
            yeu_thich_nut.classList.toggle('is-fav', hien_tai_yeu_thich);
            yeu_thich_nut.setAttribute('aria-pressed', String(hien_tai_yeu_thich));
            if (trang.dang_chon_loai === 'FAVORITE' && !hien_tai_yeu_thich) trang.tai();
          } finally {
            yeu_thich_nut.disabled = false;
          }
        };
        const cac_thao_tac_dong = tao_phan_tu('div', undefined, 'dish-card-actions');
        cac_thao_tac_dong.append(giao_dien, yeu_thich_nut);
        noi_dung.append(tieu_de_dong, cac_thao_tac_dong);
        the.append(anh_khung, noi_dung);
        trang.danh_sach.append(the);
      }
      const tong_cac_trang =
        du_lieu.totalPages ||
        (du_lieu.total
          ? Math.ceil(du_lieu.total / (du_lieu.pageSize || 21))
          : du_lieu.hasMore
            ? trang.trang + 1
            : trang.trang);
      const truoc_do = tao_phan_tu('button', '‹', 'catalog-page-arrow');
      truoc_do.setAttribute('aria-label', 'Trang trước');
      truoc_do.type = 'button';
      truoc_do.disabled = trang.trang === 1;
      truoc_do.onclick = () => {
        if (trang.trang > 1) {
          trang.trang -= 1;
          trang.tai();
        }
      };
      trang.pagination.append(truoc_do);
      function them_trang_nut(p) {
        if (p === trang.trang) {
          const hien_tai = tao_phan_tu('span', String(p), 'catalog-page-current');
          hien_tai.setAttribute('aria-label', `Trang ${p}`);
          hien_tai.setAttribute('aria-current', 'page');
          trang.pagination.append(hien_tai);
        } else {
          const so_nut = tao_phan_tu('button', String(p), 'catalog-page-num');
          so_nut.type = 'button';
          so_nut.setAttribute('aria-label', `Đến trang ${p}`);
          so_nut.onclick = () => {
            trang.trang = p;
            trang.tai();
          };
          trang.pagination.append(so_nut);
        }
      }
      function them_dau_ba_cham() {
        const phan_tu = tao_phan_tu('span', '…', 'catalog-page-ellipsis');
        phan_tu.setAttribute('aria-hidden', 'true');
        trang.pagination.append(phan_tu);
      }
      if (tong_cac_trang <= 7) {
        for (let p = 1; p <= tong_cac_trang; p++) them_trang_nut(p);
      } else {
        them_trang_nut(1);
        if (trang.trang > 3) them_dau_ba_cham();
        const ngay_bat_dau = Math.max(2, trang.trang - 1);
        const ket_thuc = Math.min(tong_cac_trang - 1, trang.trang + 1);
        for (let p = ngay_bat_dau; p <= ket_thuc; p++) them_trang_nut(p);
        if (trang.trang < tong_cac_trang - 2) them_dau_ba_cham();
        them_trang_nut(tong_cac_trang);
      }
      const tiep_theo = tao_phan_tu('button', '›', 'catalog-page-arrow');
      tiep_theo.setAttribute('aria-label', 'Trang sau');
      tiep_theo.type = 'button';
      tiep_theo.disabled = trang.trang >= tong_cac_trang || !du_lieu.hasMore;
      tiep_theo.onclick = () => {
        if (trang.trang < tong_cac_trang && du_lieu.hasMore) {
          trang.trang += 1;
          trang.tai();
        }
      };
      trang.pagination.append(tiep_theo);
    } catch (loi) {
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.trang_thai.textContent = 'Chưa thể tải kho món. ' + loi.message;
      const thu_lai = tao_phan_tu('button', 'Thử lại kho món', 'auth-secondary');
      thu_lai.type = 'button';
      thu_lai.onclick = trang.tai;
      trang.trang_thai.append(thu_lai);
    }
  };
}
function khoi_tao_kho_mon_an(...tham_so) {
  return new TrangKhoMonAn(...tham_so).khoi_tao();
}
export { khoi_tao_kho_mon_an };
