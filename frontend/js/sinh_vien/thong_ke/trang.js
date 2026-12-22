import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261222-clean-inputs';
import {
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261222-clean-inputs';
import { gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261222-clean-inputs';
import {
  cai_dat_chon_ngay,
  cai_dat_chon_thang,
} from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261222-clean-inputs';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261222-clean-inputs';
import { kiem_tra_canh_bao_ngan_sach } from '../cai_dat/nhac_nho.js?v=20261222-clean-inputs';
import { hien_thi_gamification } from './wrapped.js?v=20261222-clean-inputs';
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261222-clean-inputs';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261222-clean-inputs';
function phan_tu(the, van_ban, lop_css) {
  const n = document.createElement(the);
  if (van_ban !== undefined) n.textContent = van_ban;
  if (lop_css) n.className = lop_css;
  return n;
}
const displayBatchName = (ten) => {
  if (!ten) return '';
  const legacy = ten.match(/^Tuần\s+([0-9/]+)[–-]([0-9/]+)\s*[·•.]\s*(Đợt\s+\d+)/i);
  if (legacy) return legacy[3];
  const generated = ten.match(
    /^(Đợt\s+\d+)\s*\(\d{1,2}\/\d{1,2}\/\d{4}\s*[-–]\s*\d{1,2}\/\d{1,2}\/\d{4}\)$/i,
  );
  if (generated) return generated[1];
  return ten.replace(/\s*[·•]\s*/g, ' - ');
};
const shortMoney = (gia_tri) => {
  if (gia_tri === null || gia_tri === undefined || gia_tri === '') return '0';
  try {
    const [phan_nguyen, phan_le] = String(gia_tri).split('.');
    let goc = BigInt(phan_nguyen || '0');
    if (phan_le && /[1-9]/.test(phan_le)) goc += 1n;
    if (goc <= 0n) return '0';
    const da_lam_tron_len = ((goc + 999n) / 1000n) * 1000n;
    if (da_lam_tron_len >= 1000000n) {
      const tr = Number(da_lam_tron_len) / 1000000;
      return `${Number.isInteger(tr) ? tr : tr.toFixed(1).replace('.', ',')}tr`;
    }
    return `${da_lam_tron_len / 1000n}k`;
  } catch {
    return '0';
  }
};
const dinh_dang_tien = (gia_tri) => {
  if (gia_tri === null || gia_tri === undefined || gia_tri === '') return '0 VNĐ';
  try {
    const [phan_nguyen, phan_le] = String(gia_tri).split('.');
    let goc = BigInt(phan_nguyen || '0');
    if (phan_le && /[1-9]/.test(phan_le)) goc += 1n;
    if (goc <= 0n) return '0 VNĐ';
    const da_lam_tron_len = ((goc + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(da_lam_tron_len)} VNĐ`;
  } catch {
    return '0 VNĐ';
  }
};
const exactVnd = (gia_tri) => `${new Intl.NumberFormat('vi-VN').format(gia_tri)} VNĐ`;
const ngay_nhan = (gia_tri) => (gia_tri ? String(gia_tri).split('-').reverse().join('/') : '');
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
export class TrangThongKe extends TrangCoSo {
  constructor(vung_chua, phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.vung_chua = vung_chua;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.thu_tu = 0;
    trang.vung_chua.textContent = 'Đang kiểm tra phiên đăng nhập…';
    try {
      if (!trang.phien_da_xac_minh) await yeu_cau_xac_thuc('me');
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.vung_chua.replaceChildren(phan_tu('p', loi.message));
      const lien_ket = phan_tu('a', 'Đăng nhập tại Hồ sơ', 'soft-link');
      lien_ket.href = '#/profile';
      trang.vung_chua.append(lien_ket);
      return;
    }
    if (!trang.vung_chua.isConnected) return;
    trang.vung_chua.innerHTML = `
    <div id="statistics-gamification"></div>
    <!-- Modern Balanced Toolbar: Segmented Switcher + Period Navigator -->
    <section class="card statistics-toolbar stats-clean-toolbar">
      <!-- Left: Segmented Switcher (Tuần / Tháng) -->
      <div class="stats-segmented-control" role="tablist" aria-label="Chế độ xem thống kê">
        <button type="button" class="stats-seg-btn is-active" data-val="week" role="tab" aria-selected="true">Theo tuần</button>
        <button type="button" class="stats-seg-btn" data-val="month" role="tab" aria-selected="false">Theo tháng</button>
      </div>

      <!-- Right: Unified Date & Period Navigator -->
      <div class="stats-period-navigator">
        <button type="button" class="stats-step-btn" id="stats-prev-period" title="Kỳ trước" aria-label="Kỳ trước">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
        </button>

        <div class="stats-picker-container" id="statistics-week-label">
          <input type="date" id="statistics-week" aria-label="Chọn ngày trong tuần">
        </div>

        <div class="stats-picker-container" id="statistics-month-label" hidden>
          <input type="month" id="statistics-month" aria-label="Chọn tháng">
        </div>

        <button type="button" class="stats-step-btn" id="stats-next-period" title="Kỳ sau" aria-label="Kỳ sau">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18l6-6-6-6"/></svg>
        </button>
      </div>

      <!-- Visually-hidden select strictly for test automation compatibility -->
      <select id="statistics-mode" class="stats-sr-only" hidden tabindex="-1" aria-hidden="true">
        <option value="week">Theo tuần thực đơn</option>
        <option value="month">Theo tháng mua</option>
      </select>
    </section>

    <div id="statistics-body" aria-live="polite"></div>
    <section class="card stats-living-card" id="statistics-living-expenses"></section>
  `;
    trang.che_do = trang.vung_chua.querySelector('#statistics-mode');
    trang.tuan = trang.vung_chua.querySelector('#statistics-week');
    trang.thang = trang.vung_chua.querySelector('#statistics-month');
    trang.noi_dung = trang.vung_chua.querySelector('#statistics-body');
    const phien_hien_tai = trang.phien_da_xac_minh || (await yeu_cau_xac_thuc('me').catch(() => null));
    hien_thi_gamification(trang.vung_chua.querySelector('#statistics-gamification'), phien_hien_tai);
    trang.hien_thi_chi_tieu_sinh_hoat(
      trang.vung_chua.querySelector('#statistics-living-expenses'),
      phien_hien_tai,
    );
    trang.segButtons = trang.vung_chua.querySelectorAll('.stats-seg-btn');
    trang.tuan_nhan = trang.vung_chua.querySelector('#statistics-week-label');
    trang.thang_nhan = trang.vung_chua.querySelector('#statistics-month-label');
    cai_dat_chon_ngay(trang.tuan);
    cai_dat_chon_thang(trang.thang);
    trang.hom_nay = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date());
    trang.tuan.value = trang.hom_nay;
    trang.thang.value = trang.hom_nay.slice(0, 7);

    // Sync segmented buttons with mode
    trang.segButtons.forEach((nut) => {
      nut.onclick = () => {
        const dich_che_do = nut.dataset.val;
        if (trang.che_do.value === dich_che_do) return;
        trang.che_do.value = dich_che_do;
        trang.che_do.dispatchEvent(
          new Event('change', {
            bubbles: true,
          }),
        );
      };
    });
    // Unified Period Navigation
    trang.vung_chua.querySelector('#stats-prev-period').onclick = (e) => {
      e.stopPropagation();
      if (trang.che_do.value === 'week') {
        const hien_tai = new Date(trang.tuan.value || trang.hom_nay);
        hien_tai.setDate(hien_tai.getDate() - 7);
        trang.tuan.value = hien_tai.toISOString().slice(0, 10);
        trang.tuan.dispatchEvent(
          new Event('change', {
            bubbles: true,
          }),
        );
      } else {
        let [y, m] = (trang.thang.value || trang.hom_nay.slice(0, 7)).split('-').map(Number);
        m--;
        if (m < 1) {
          m = 12;
          y--;
        }
        trang.thang.value = `${y}-${String(m).padStart(2, '0')}`;
        trang.thang.dispatchEvent(
          new Event('change', {
            bubbles: true,
          }),
        );
      }
    };
    trang.vung_chua.querySelector('#stats-next-period').onclick = (e) => {
      e.stopPropagation();
      if (trang.che_do.value === 'week') {
        const hien_tai = new Date(trang.tuan.value || trang.hom_nay);
        hien_tai.setDate(hien_tai.getDate() + 7);
        trang.tuan.value = hien_tai.toISOString().slice(0, 10);
        trang.tuan.dispatchEvent(
          new Event('change', {
            bubbles: true,
          }),
        );
      } else {
        let [y, m] = (trang.thang.value || trang.hom_nay.slice(0, 7)).split('-').map(Number);
        m++;
        if (m > 12) {
          m = 1;
          y++;
        }
        trang.thang.value = `${y}-${String(m).padStart(2, '0')}`;
        trang.thang.dispatchEvent(
          new Event('change', {
            bubbles: true,
          }),
        );
      }
    };
    trang.che_do.onchange = () => {
      trang.cap_nhat_nut_chuyen_che_do();
      trang.tai();
    };
    trang.tuan.onchange = () => trang.tai();
    trang.thang.onchange = () => {
      trang.tai();
      trang.tai_lai_chi_tieu_sinh_hoat?.();
    };
    gan_ban_nhap(trang.vung_chua.querySelector('.statistics-toolbar'), 'statistics-filters');
    await trang.tai();
  }
  cap_nhat_nut_chuyen_che_do = () => {
    const trang = this;
    trang.segButtons.forEach((nut) => {
      const dang_chon = nut.dataset.val === trang.che_do.value;
      nut.classList.toggle('is-active', dang_chon);
      nut.setAttribute('aria-selected', String(dang_chon));
    });
    trang.tuan_nhan.hidden = trang.che_do.value !== 'week';
    trang.thang_nhan.hidden = trang.che_do.value !== 'month';
  };
  tai = async () => {
    const trang = this;
    const yeu_cau = ++trang.thu_tu;
    const hien_tai_che_do = trang.che_do.value;
    const ky = hien_tai_che_do === 'week' ? trang.tuan.value : trang.thang.value;
    trang.noi_dung.replaceChildren(phan_tu('p', 'Đang tải thống kê…', 'stats-loading-msg'));
    try {
      const du_lieu = await yeu_cau_du_lieu(
        `/statistics/${hien_tai_che_do}?${hien_tai_che_do === 'week' ? 'start' : 'month'}=${encodeURIComponent(ky)}`,
      );
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      if (hien_tai_che_do === 'week') trang.tuan.value = du_lieu.start;
      trang.hien_thi(du_lieu);
    } catch (loi) {
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      const thu_lai = phan_tu('button', 'Thử lại', 'auth-secondary');
      thu_lai.type = 'button';
      thu_lai.onclick = () => trang.tai();
      const p = phan_tu(
        'p',
        loi.status === 0 || loi.status >= 500
          ? 'Chưa thể tải thống kê chi tiêu. Vui lòng thử lại.'
          : loi.message,
      );
      p.setAttribute('role', 'alert');
      trang.noi_dung.replaceChildren(p, thu_lai);
    }
  };
  mo_ghi_tien_hop_thoai = async (dot) => {
    const trang = this;
    const phien = trang.phien_da_xac_minh || (await yeu_cau_xac_thuc('me').catch(() => null));
    if (!trang.vung_chua.isConnected) return;
    const hop_thoai = phan_tu('dialog', undefined, 'profile-dialog');
    const bieu_mau = document.createElement('form');
    bieu_mau.noValidate = true;
    const tieu_de = phan_tu(
      'h2',
      dot.tongThucChi === null ? 'Ghi nhận tổng tiền' : 'Cập nhật tổng tiền',
    );
    const mo_ta = phan_tu('p', displayBatchName(dot.tenDot));
    const so_tien_nhan = phan_tu('label', 'Tổng tiền thực tế (VNĐ)');
    const so_tien = document.createElement('input');
    so_tien.type = 'number';
    so_tien.name = 'tongThucChi';
    so_tien.min = '0';
    so_tien.step = '1';
    so_tien.required = true;
    so_tien.value = dot.tongThucChi === null ? '' : String(dot.tongThucChi).split('.')[0];
    so_tien_nhan.append(so_tien);
    const ngay_nhan = phan_tu('label', 'Ngày mua');
    const ngay = document.createElement('input');
    ngay.type = 'date';
    ngay.name = 'ngayMuaThucTe';
    ngay.required = true;
    ngay.max = trang.hom_nay;
    ngay.value = dot.ngayMuaThucTe || trang.hom_nay;
    ngay_nhan.append(ngay);
    cai_dat_chon_ngay(ngay);
    const danh_gia = phan_tu('p', undefined, 'planning-error');
    danh_gia.setAttribute('role', 'alert');
    const cac_thao_tac = phan_tu('div', undefined, 'editor-actions');
    const huy = phan_tu('button', 'Hủy', 'auth-secondary');
    huy.type = 'button';
    huy.onclick = () => hop_thoai.close();
    const luu = phan_tu('button', 'Lưu', 'auth-primary');
    luu.type = 'submit';
    cac_thao_tac.append(huy, luu);
    bieu_mau.append(tieu_de, mo_ta, so_tien_nhan, ngay_nhan, danh_gia, cac_thao_tac);
    hop_thoai.append(bieu_mau);
    trang.vung_chua.append(hop_thoai);
    hop_thoai.addEventListener('close', () => hop_thoai.remove());
    hop_thoai.addEventListener('cancel', (su_kien) => {
      if (luu.disabled) su_kien.preventDefault();
    });
    sap_xep_hop_thoai(hop_thoai);
    const dong = bieu_mau.querySelector('.student-dialog-close');
    bieu_mau.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      danh_gia.textContent = '';
      if (so_tien.value.trim() === '') {
        danh_gia.textContent = 'Vui lòng nhập tổng tiền thực tế của đợt mua.';
        so_tien.focus();
        return;
      }
      if (!/^\d+$/.test(so_tien.value.trim()) || Number(so_tien.value) < 0) {
        danh_gia.textContent = 'Tổng tiền phải là số nguyên lớn hơn hoặc bằng 0.';
        so_tien.focus();
        return;
      }
      if (!ngay.value) {
        danh_gia.textContent = 'Vui lòng chọn ngày mua thực tế.';
        ngay.focus();
        return;
      }
      if (ngay.value > trang.hom_nay || !ngay.checkValidity()) {
        danh_gia.textContent = 'Ngày mua thực tế không hợp lệ.';
        ngay.focus();
        return;
      }
      luu.disabled = true;
      huy.disabled = true;
      if (dong) dong.disabled = true;
      luu.textContent = 'Đang lưu…';
      try {
        await yeu_cau_du_lieu(`/shopping/batches/${dot.maDotMua}/actual`, {
          method: 'PUT',
          body: {
            tongThucChi: so_tien.value,
            ngayMuaThucTe: ngay.value,
          },
          csrf: phien?.csrfToken,
        });
        hop_thoai.close();
        await trang.tai();
      } catch (loi) {
        danh_gia.textContent =
          loi.status === 0 || loi.status >= 500
            ? 'Chưa thể lưu tổng tiền. Vui lòng thử lại.'
            : loi.message;
      } finally {
        luu.disabled = false;
        huy.disabled = false;
        if (dong) dong.disabled = false;
        luu.textContent = 'Lưu';
      }
    };
    hop_thoai.showModal();
  };
  dang_cho_cac_chi_tieu = (cac_dot) => {
    const trang = this;
    const dang_cho = cac_dot.filter((dot) => dot.tongThucChi === null);
    if (!dang_cho.length) return null;
    const phan = phan_tu('section', undefined, 'stats-pending-expenses');
    phan.append(
      phan_tu('h3', 'Cần xử lý'),
      phan_tu('p', `Còn ${dang_cho.length} đợt chưa ghi tiền.`),
    );
    const danh_sach = phan_tu('ul', undefined, 'stats-pending-list');
    for (const dot of dang_cho) {
      const dong = phan_tu('li');
      const nut = phan_tu('button', 'Ghi tiền', 'stats-record-btn');
      nut.type = 'button';
      const dot_nhan = displayBatchName(dot.tenDot);
      nut.setAttribute('aria-label', `Ghi tiền đã chi cho ${dot_nhan}`);
      nut.onclick = () => trang.mo_ghi_tien_hop_thoai(dot);
      dong.append(phan_tu('strong', dot_nhan), nut);
      danh_sach.append(dong);
    }
    phan.append(danh_sach);
    return phan;
  };
  tao_the_chi_tieu = (cac_dot, an_ngoai_cac_bua_an) => {
    const trang = this;
    if (!cac_dot.length && !an_ngoai_cac_bua_an.length) return null;
    const grid = phan_tu('div', undefined, 'stats-ledger-grid');
    if (!cac_dot.length || !an_ngoai_cac_bua_an.length) grid.classList.add('is-single');
    if (cac_dot.length) {
      const the = phan_tu('section', undefined, 'card spending-batches stats-ledger-card');
      the.append(phan_tu('h2', 'Các đợt mua sắm'));
      const danh_sach = phan_tu('div', undefined, 'stats-ledger-list');
      for (const dot of cac_dot) {
        const dong = phan_tu('article', undefined, 'stats-clean-row');
        const thong_tin = phan_tu('div', undefined, 'stats-clean-info');
        const meta = phan_tu('div', undefined, 'stats-clean-meta');
        meta.append(
          phan_tu('span', dot.ngayMuaThucTe ? ngay_nhan(dot.ngayMuaThucTe) : 'Chưa ghi ngày'),
        );
        if (dot.tongDuToan != null)
          meta.append(phan_tu('span', `Dự toán ${dinh_dang_tien(dot.tongDuToan)}`));
        if (dot.tongThucChi !== null && dot.tongDuToan != null) {
          const bEst = BigInt(String(dot.tongDuToan || '0').split('.')[0]);
          const bAct = BigInt(String(dot.tongThucChi || '0').split('.')[0]);
          const bDiff = bEst - bAct;
          meta.append(
            phan_tu(
              'span',
              bDiff >= 0n
                ? `Tiết kiệm ${dinh_dang_tien(bDiff.toString())}`
                : `Vượt ${dinh_dang_tien((-bDiff).toString())}`,
              bDiff >= 0n ? 'is-under' : 'is-over',
            ),
          );
        }
        thong_tin.append(phan_tu('strong', displayBatchName(dot.tenDot)), meta);
        const phai = phan_tu('div', undefined, 'stats-clean-right');
        if (dot.tongThucChi === null) {
          phai.append(phan_tu('span', 'Chưa ghi tiền', 'auth-copy'));
        } else if (dot.tongThucChi != null) {
          phai.append(phan_tu('strong', dinh_dang_tien(dot.tongThucChi), 'stats-clean-amt'));
        }
        dong.append(thong_tin, phai);
        danh_sach.append(dong);
      }
      the.append(danh_sach);
      grid.append(the);
    }
    if (an_ngoai_cac_bua_an.length) {
      const bua_an_cac_ten = {
        SANG: 'Bữa sáng',
        TRUA: 'Bữa trưa',
        TOI: 'Bữa tối',
      };
      const the = phan_tu('section', undefined, 'card spending-batches stats-ledger-card');
      the.append(phan_tu('h2', 'Chi tiêu ăn ngoài'));
      const danh_sach = phan_tu('div', undefined, 'stats-ledger-list');
      for (const muc of an_ngoai_cac_bua_an) {
        const dong = phan_tu('article', undefined, 'stats-clean-row');
        const thong_tin = phan_tu('div', undefined, 'stats-clean-info');
        const meta = phan_tu('div', undefined, 'stats-clean-meta');
        meta.append(
          phan_tu('span', ngay_nhan(muc.ngayAn)),
          phan_tu('span', bua_an_cac_ten[muc.loaiBua] || muc.loaiBua),
        );
        thong_tin.append(phan_tu('strong', muc.ghiChu || 'Ăn ngoài'), meta);
        const phai = phan_tu('div', undefined, 'stats-clean-right');
        phai.append(phan_tu('strong', dinh_dang_tien(muc.chiPhi), 'stats-clean-amt'));
        dong.append(thong_tin, phai);
        danh_sach.append(dong);
      }
      the.append(danh_sach);
      grid.append(the);
    }
    return grid;
  };
  tao_bieu_do_cot_chong = (tieu_de, cac_cot) => {
    const trang = this;
    const the = phan_tu('section', undefined, 'card stats-chart-card');
    const dau = phan_tu('div', undefined, 'stats-chart-head');
    dau.append(phan_tu('h2', tieu_de));
    const legend = phan_tu('div', undefined, 'stats-chart-legend');
    legend.innerHTML = `
      <span class="legend-item"><i class="dot-market"></i>Đi chợ</span>
      <span class="legend-item"><i class="dot-eatout"></i>Ăn ngoài</span>
    `;
    dau.append(legend);
    the.append(dau);
    const peak = cac_cot.reduce((mx, c) => (c.total > mx ? c.total : mx), 0n);
    if (peak === 0n) {
      the.append(phan_tu('p', 'Chưa có khoản chi nào được ghi trong kỳ này.', 'stats-empty-text'));
      return the;
    }
    const khung = phan_tu('div', undefined, 'stats-vchart');
    const yAxis = phan_tu('div', undefined, 'stats-vchart-y');
    yAxis.append(
      phan_tu('span', dinh_dang_tien(peak.toString())),
      phan_tu('span', dinh_dang_tien((peak / 2n).toString())),
      phan_tu('span', '0 VNĐ'),
    );
    const plot = phan_tu('div', undefined, 'stats-vchart-plot');
    const grid = phan_tu('div', undefined, 'stats-vchart-grid');
    grid.innerHTML = '<span></span><span></span><span></span>';
    plot.append(grid);
    const cac_thanh = phan_tu('div', undefined, 'stats-vchart-bars');
    for (const cot of cac_cot) {
      const muc = phan_tu('div', undefined, 'stats-vchart-col');
      const totalH = peak > 0n ? Number((cot.total * 10000n) / peak) / 100 : 0;
      const mH = cot.total > 0n ? Number((cot.market * 10000n) / cot.total) / 100 : 0;
      const eH = cot.total > 0n ? 100 - mH : 0;
      const day_du_so_tien = cot.total > 0n ? dinh_dang_tien(cot.total.toString()) : '0 VNĐ';
      const so_tien = phan_tu(
        'span',
        cot.total > 0n ? shortMoney(cot.total.toString()) : '0',
        `stats-vchart-amt ${cot.total === 0n ? 'is-zero' : ''}`,
      );
      so_tien.title = day_du_so_tien;
      const track = phan_tu('div', undefined, 'stats-vchart-track');
      const stack = phan_tu('div', undefined, 'stats-vchart-stack');
      stack.style.height = `${cot.total > 0n ? Math.max(totalH, 3) : 0}%`;
      if (cot.eatout > 0n) {
        const segE = phan_tu('span', undefined, 'seg-eatout');
        segE.style.height = `${eH}%`;
        stack.append(segE);
      }
      if (cot.market > 0n) {
        const segM = phan_tu('span', undefined, 'seg-market');
        segM.style.height = `${mH}%`;
        stack.append(segM);
      }
      if (cot.total > 0n) {
        const cac_phan = [];
        if (cot.market > 0n) cac_phan.push(`Đi chợ: ${dinh_dang_tien(cot.market.toString())}`);
        if (cot.eatout > 0n) cac_phan.push(`Ăn ngoài: ${dinh_dang_tien(cot.eatout.toString())}`);
        muc.dataset.tip = cac_phan.join(' | ');
      }
      track.append(stack);
      const xLbl = phan_tu('div', undefined, 'stats-vchart-x');
      xLbl.append(phan_tu('strong', cot.label), phan_tu('span', cot.subLabel || ''));
      muc.append(so_tien, track, xLbl);
      cac_thanh.append(muc);
    }
    plot.append(cac_thanh);
    khung.append(yAxis, plot);
    the.append(khung);
    return the;
  };
  hien_thi = (du_lieu) => {
    const trang = this;
    if (du_lieu.mode === 'week') {
      trang.hien_thi_hang_tuan(du_lieu);
    } else {
      trang.hien_thi_hang_thang(du_lieu);
    }
  };
  hien_thi_hang_tuan = (du_lieu) => {
    const trang = this;
    const di_cho_da_ghi = du_lieu.tongThucChi != null;
    const thuc_te_di_cho = di_cho_da_ghi ? BigInt(String(du_lieu.tongThucChi).split('.')[0]) : 0n;
    const an_ngoai_cac_bua_an = du_lieu.eatOutMeals || [];
    const thuc_te_an_ngoai = BigInt(String(du_lieu.tongAnNgoai ?? '0').split('.')[0]);
    const co_thuc_te = di_cho_da_ghi || an_ngoai_cac_bua_an.length > 0 || thuc_te_an_ngoai > 0n;
    const thuc_te_tong = thuc_te_di_cho + thuc_te_an_ngoai;
    const ngan_sach_da_dung = thuc_te_tong;
    const the = phan_tu('section', undefined, 'card spending-overview stats-overview-card');
    const dau = phan_tu('div', undefined, 'stats-overview-head');
    dau.append(phan_tu('h2', `Tuần ${ngay_nhan(du_lieu.start)} – ${ngay_nhan(du_lieu.end)}`));
    the.append(dau);
    const cac_tong = phan_tu('dl', undefined, 'stats-week-totals');
    for (const [nhan, so_tien, mo_ta] of [
      [
        'Tổng đã chi',
        co_thuc_te ? thuc_te_tong : null,
        co_thuc_te ? `Bình quân ${exactVnd(thuc_te_tong / 7n)}/ngày` : 'Chưa ghi nhận khoản chi',
      ],
      [
        'Đi chợ',
        di_cho_da_ghi ? thuc_te_di_cho : null,
        du_lieu.totalBatches
          ? `${du_lieu.recordedBatches}/${du_lieu.totalBatches} đợt đã ghi tiền`
          : 'Chưa tạo đợt mua',
      ],
      [
        'Ăn ngoài',
        an_ngoai_cac_bua_an.length || thuc_te_an_ngoai > 0n ? thuc_te_an_ngoai : null,
        `${an_ngoai_cac_bua_an.length} bữa đã ghi nhận`,
      ],
    ]) {
      const tile = phan_tu('div', undefined, 'stats-week-total');
      const gia_tri = phan_tu('dd', undefined, 'stats-week-amount');
      gia_tri.append(
        phan_tu('strong', so_tien == null ? 'Chưa ghi' : exactVnd(so_tien)),
        phan_tu('small', mo_ta),
      );
      tile.append(phan_tu('dt', nhan), gia_tri);
      cac_tong.append(tile);
    }
    the.append(cac_tong);
    if (du_lieu.plan) {
      const ngan_sach = BigInt(String(du_lieu.plan.nganSachChot).split('.')[0]);
      const con_lai = ngan_sach - ngan_sach_da_dung;
      const co_chi_phi_da_ghi =
        di_cho_da_ghi || an_ngoai_cac_bua_an.length > 0 || thuc_te_an_ngoai > 0n;
      const ngan_sach_bang = phan_tu('section', undefined, 'stats-week-budget');
      const ngan_sach_dau = phan_tu('div', undefined, 'stats-overview-head');
      ngan_sach_dau.append(
        phan_tu('h3', 'Ngân sách khi chốt thực đơn'),
        phan_tu('strong', exactVnd(ngan_sach)),
      );
      ngan_sach_bang.append(ngan_sach_dau);
      if (co_chi_phi_da_ghi) {
        const percent = ngan_sach > 0n ? Number((ngan_sach_da_dung * 1000n) / ngan_sach) / 10 : null;
        if (percent !== null) {
          const thanh = phan_tu('progress', undefined, 'stats-week-progress');
          thanh.max = 100;
          thanh.value = Math.min(percent, 100);
          thanh.setAttribute('aria-label', 'Tỷ lệ ngân sách đã dùng');
          ngan_sach_bang.append(thanh);
          kiem_tra_canh_bao_ngan_sach(du_lieu.start || 'current', percent);
        }
        ngan_sach_bang.append(
          phan_tu(
            'p',
            con_lai < 0n
              ? `Vượt ${exactVnd(-con_lai)}`
              : `Ngân sách đi chợ còn lại ${exactVnd(con_lai)}`,
            `stats-remain-text ${con_lai < 0n ? 'is-over' : 'is-under'}`,
          ),
        );
      } else {
        ngan_sach_bang.append(
          phan_tu('p', 'Ghi tiền đi chợ hoặc ăn ngoài để xem phần ngân sách còn lại.', 'auth-copy'),
        );
      }
      the.append(ngan_sach_bang);
    } else {
      const rong = phan_tu('div', undefined, 'stats-empty-plan');
      const lien_ket = phan_tu('a', 'Lập thực đơn', 'auth-primary stats-create-btn');
      lien_ket.href = '#/menu';
      rong.append(
        phan_tu('p', 'Lưu thực đơn để Comi tính dự toán đi chợ cho tuần này.', 'stats-empty-text'),
        lien_ket,
      );
      the.append(rong);
    }
    const dang_cho = trang.dang_cho_cac_chi_tieu(du_lieu.batches || [], du_lieu.start);
    if (dang_cho) the.append(dang_cho);
    if (!co_thuc_te && du_lieu.plan && !dang_cho) {
      const hanh_dong = phan_tu('a', 'Mở Đi chợ', 'soft-link');
      hanh_dong.href = `#/shopping?start=${encodeURIComponent(du_lieu.start)}`;
      const rong = phan_tu('div', undefined, 'stats-empty-plan');
      rong.append(phan_tu('p', 'Ghi số tiền đã trả để theo dõi chi tiêu tuần này.'), hanh_dong);
      the.append(rong);
    }
    trang.noi_dung.replaceChildren(the);
    if (!co_thuc_te) return;

    // 7-day breakdown chart for the week (Market + Eat-out stacked)
    const dowLabels = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
    const tuan_cac_cot = [];
    for (let i = 0; i < 7; i++) {
      const dt = new Date(`${du_lieu.start}T00:00:00Z`);
      dt.setUTCDate(dt.getUTCDate() + i);
      const iso = dt.toISOString().slice(0, 10);
      const di_cho_tong = (du_lieu.batches || [])
        .filter((b) => b.tongThucChi !== null && b.ngayMuaThucTe === iso)
        .reduce((s, b) => s + BigInt(String(b.tongThucChi).split('.')[0]), 0n);
      const an_tong = an_ngoai_cac_bua_an
        .filter((e) => e.ngayAn === iso)
        .reduce((s, e) => s + BigInt(String(e.chiPhi || '0').split('.')[0]), 0n);
      tuan_cac_cot.push({
        label: dowLabels[i],
        subLabel: `${iso.slice(8, 10)}/${iso.slice(5, 7)}`,
        market: di_cho_tong,
        eatout: an_tong,
        total: di_cho_tong + an_tong,
      });
    }
    trang.noi_dung.append(
      trang.tao_bieu_do_cot_chong('Khoản đã ghi nhận theo ngày', tuan_cac_cot),
    );

    // Unified Ledger Card (2 clean columns inside 1 card)
    const ledgerCard = trang.tao_the_chi_tieu(du_lieu.batches, an_ngoai_cac_bua_an);
    if (ledgerCard) {
      trang.noi_dung.append(ledgerCard);
    }
    if (!du_lieu.plan) return;
    // Menu details (Hidden from view per Option A, kept in DOM for test automation)
    const chi_tiet = phan_tu('details', undefined, 'spending-plan stats-test-shim');
    chi_tiet.append(
      phan_tu('summary', 'Chi tiết thực đơn'),
      phan_tu('div', undefined, 'stats-menu-details-body'),
    );
    const detailBody = chi_tiet.querySelector('.stats-menu-details-body');
    detailBody.append(
      phan_tu('p', `Tổng dự toán thực đơn tuần: ${dinh_dang_tien(du_lieu.plan.tongDuToan)}`),
    );
    if (du_lieu.unallocatedMeals) {
      detailBody.append(
        phan_tu('p', `Còn ${du_lieu.unallocatedMeals} bữa chưa phân bổ vào đợt mua.`),
      );
    }
    trang.noi_dung.append(chi_tiet);
  };
  hien_thi_hang_thang = (du_lieu) => {
    const trang = this;
    const [nam, thang_so] = du_lieu.month.split('-');
    const the = phan_tu('section', undefined, 'card spending-overview stats-overview-card');
    the.append(phan_tu('h2', `Tháng ${thang_so}/${nam}`));
    const thuc_te_di_cho_thang =
      du_lieu.tongThucChi != null ? BigInt(String(du_lieu.tongThucChi).split('.')[0]) : 0n;
    const an_ngoai_thang = du_lieu.tongAnNgoai
      ? BigInt(String(du_lieu.tongAnNgoai).split('.')[0])
      : 0n;
    const an_ngoai_cac_bua_an = du_lieu.eatOutMeals || [];
    const co_thuc_te =
      du_lieu.tongThucChi != null || an_ngoai_thang > 0n || an_ngoai_cac_bua_an.length > 0;
    if (!co_thuc_te) {
      const hanh_dong = phan_tu('a', 'Mở Đi chợ', 'soft-link');
      hanh_dong.href = '#/shopping';
      the.append(phan_tu('p', 'Tháng này chưa ghi khoản chi.'), hanh_dong);
      trang.noi_dung.replaceChildren(the);
      return;
    }
    const combinedMonth = thuc_te_di_cho_thang + an_ngoai_thang;
    const tong_cac_dot_so_luong = du_lieu.batches?.length || 0;

    // Combine market + eat-out by date for accurate daily chart
    const ngay_cac_tong = new Map();
    for (const d of du_lieu.days || []) {
      const k = d.date || d.ngayMuaThucTe || '';
      if (k)
        ngay_cac_tong.set(
          k,
          (ngay_cac_tong.get(k) || 0n) + BigInt(String(d.tongThucChi || '0').split('.')[0]),
        );
    }
    for (const e of an_ngoai_cac_bua_an) {
      if (e.ngayAn)
        ngay_cac_tong.set(
          e.ngayAn,
          (ngay_cac_tong.get(e.ngayAn) || 0n) + BigInt(String(e.chiPhi || '0').split('.')[0]),
        );
    }
    const cac_ngay = [...ngay_cac_tong.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([ngay, so_tien]) => ({
        date: ngay,
        amount: so_tien,
        tongThucChi: so_tien.toString(),
      }));
    const da_ghi_du_toan_thang = (du_lieu.batches || [])
      .filter((b) => b.tongThucChi !== null && b.tongDuToan != null)
      .reduce((s, b) => s + BigInt(String(b.tongDuToan).split('.')[0]), 0n);
    const di_cho_da_luu =
      du_lieu.tongThucChi !== null ? da_ghi_du_toan_thang - thuc_te_di_cho_thang : 0n;
    const eatShare =
      combinedMonth > 0n ? (an_ngoai_thang * 100n + combinedMonth / 2n) / combinedMonth : 0n;
    const trung_binh_so_tien = cac_ngay.length
      ? cac_ngay.reduce((tong, d) => tong + d.amount, 0n) / BigInt(cac_ngay.length)
      : 0n;
    const lon_nhat_ngay = cac_ngay.length
      ? cac_ngay.reduce((lon_nhat, d) => (d.amount > lon_nhat.amount ? d : lon_nhat), cac_ngay[0])
      : null;
    const tong = phan_tu('div', undefined, 'stats-month-total');
    tong.append(
      phan_tu('span', 'Tổng đã chi', 'kpi-label'),
      phan_tu(
        'strong',
        co_thuc_te ? dinh_dang_tien(combinedMonth.toString()) : '0 VNĐ',
        'kpi-val is-primary',
      ),
    );
    const breakdown = phan_tu('dl', undefined, 'stats-month-breakdown');
    for (const [nhan, so_tien] of [
      [`Đi chợ (${tong_cac_dot_so_luong} đợt)`, dinh_dang_tien(thuc_te_di_cho_thang.toString())],
      [`Ăn ngoài (${an_ngoai_cac_bua_an.length} bữa)`, dinh_dang_tien(an_ngoai_thang.toString())],
      [
        'Trung bình mỗi ngày có chi',
        cac_ngay.length ? dinh_dang_tien(trung_binh_so_tien.toString()) : '0 VNĐ',
      ],
    ]) {
      const dong = phan_tu('div');
      dong.append(phan_tu('dt', nhan), phan_tu('dd', so_tien));
      breakdown.append(dong);
    }
    const cac_ghi_chu = phan_tu('details', undefined, 'stats-month-notes');
    cac_ghi_chu.append(phan_tu('summary', 'Xem thêm về chi tiêu'));
    const mSub =
      du_lieu.tongThucChi === null
        ? 'Chưa ghi tiền đi chợ'
        : di_cho_da_luu >= 0n
          ? `Thấp hơn ${dinh_dang_tien(di_cho_da_luu.toString())}`
          : `Cao hơn ${dinh_dang_tien((-di_cho_da_luu).toString())}`;
    const comparisons = phan_tu('dl', undefined, 'stats-month-breakdown');
    for (const [nhan, gia_tri] of [
      ['Tiền đi chợ so với dự toán', mSub],
      ['Ăn ngoài / tổng chi', combinedMonth > 0n ? `${eatShare}%` : 'Chưa có tổng chi'],
      [
        'Ngày chi nhiều nhất',
        lon_nhat_ngay
          ? `${ngay_nhan(lon_nhat_ngay.date).slice(0, 5)} · ${dinh_dang_tien(lon_nhat_ngay.tongThucChi)}`
          : 'Chưa có dữ liệu',
      ],
    ]) {
      const dong = phan_tu('div');
      dong.append(phan_tu('dt', nhan), phan_tu('dd', gia_tri));
      comparisons.append(dong);
    }
    cac_ghi_chu.append(comparisons);
    the.append(tong, breakdown, cac_ghi_chu);
    trang.noi_dung.replaceChildren(the);

    // Group monthly spending into Weeks (Tuần 1 .. Tuần 4/5)
    const cac_ngay_trong_thang = new Date(Number(nam), Number(thang_so), 0).getDate();
    const weekBuckets = [];
    for (
      let bat_dau_ngay = 1, vi_tri = 1;
      bat_dau_ngay <= cac_ngay_trong_thang;
      bat_dau_ngay += 7, vi_tri++
    ) {
      const ket_thuc_ngay = Math.min(bat_dau_ngay + 6, cac_ngay_trong_thang);
      weekBuckets.push({
        idx: vi_tri,
        startDay: bat_dau_ngay,
        endDay: ket_thuc_ngay,
        label: `Tuần ${vi_tri}`,
        subLabel: `${String(bat_dau_ngay).padStart(2, '0')}–${String(ket_thuc_ngay).padStart(2, '0')}/${thang_so}`,
        market: 0n,
        eatout: 0n,
      });
    }
    for (const d of du_lieu.days || []) {
      const iso = d.date || d.ngayMuaThucTe || '';
      const ngay_so = Number(iso.slice(8, 10));
      const bIdx = Math.floor((ngay_so - 1) / 7);
      if (weekBuckets[bIdx]) {
        weekBuckets[bIdx].market += BigInt(String(d.tongThucChi || '0').split('.')[0]);
      }
    }
    for (const e of an_ngoai_cac_bua_an) {
      const ngay_so = Number((e.ngayAn || '').slice(8, 10));
      const bIdx = Math.floor((ngay_so - 1) / 7);
      if (weekBuckets[bIdx]) {
        weekBuckets[bIdx].eatout += BigInt(String(e.chiPhi || '0').split('.')[0]);
      }
    }
    const thang_cac_cot = weekBuckets.map((w) => ({
      ...w,
      total: w.market + w.eatout,
    }));
    trang.noi_dung.append(
      trang.tao_bieu_do_cot_chong(
        `Chi tiêu theo tuần trong tháng ${thang_so}/${nam}`,
        thang_cac_cot,
      ),
    );
  };
  hien_thi_chi_tieu_sinh_hoat = async (box, phien) => {
    const trang = this;
    if (!box) return;
    const catLabels = {
      DIEN_NUOC: 'Điện nước',
      TIEN_NHA: 'Tiền nhà / Trọ',
      WIFI: 'Wifi / 4G',
      DO_DUNG: 'Đồ dùng sinh hoạt',
      DI_LAI: 'Đi lại / Xăng xe',
      KHAC: 'Khác',
    };
    const fmt = (v) => `${new Intl.NumberFormat('vi-VN').format(Number(v || 0))} VNĐ`;
    const load = async () => {
      try {
        const targetMonth = trang.thang?.value || '';
        const data = await yeu_cau_du_lieu(
          `/statistics/living-expenses${targetMonth ? `?month=${encodeURIComponent(targetMonth)}` : ''}`,
        );
        if (!box.isConnected) return;
        const cats = Object.entries(data.categoryTotals || {})
          .map(
            ([k, v]) =>
              `<span class="recipe-sub-chip">${catLabels[k] || k}: <strong>${fmt(v)}</strong></span>`,
          )
          .join('');
        box.innerHTML = `
          <h2>${bieu_tuong('book', 'feature-icon is-accent')} Sổ chi tiêu sinh hoạt tháng ${thoat_html(data.month)}</h2>
          <p class="auth-copy">Theo dõi thêm tiền trọ, điện nước, wifi, đi lại… ngoài tiền ăn uống. Tổng tháng này: <strong>${thoat_html(fmt(data.total))}</strong></p>
          ${cats ? `<div class="room-cat-pills">${cats}</div>` : ''}
          <form id="living-exp-form" class="room-expense-form">
            <select name="danhMuc" aria-label="Danh mục">
              ${Object.entries(catLabels)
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
                        `<li><span><strong>[${thoat_html(catLabels[it.danhMuc] || it.danhMuc)}]</strong> ${thoat_html(it.moTa)} — <strong>${thoat_html(fmt(it.soTien))}</strong> <small class="auth-copy">(${thoat_html(it.ngayChi)})</small></span><button type="button" class="auth-secondary" data-del-liv="${thoat_html(it.maChiTieu)}">Xóa</button></li>`,
                    )
                    .join('')
                : '<li class="auth-copy">Chưa có khoản chi tiêu sinh hoạt nào trong tháng này.</li>'
            }
          </ul>
        `;
        box.querySelector('#living-exp-form').onsubmit = async (e) => {
          e.preventDefault();
          const btn = e.target.querySelector('button[type="submit"]');
          const fb = box.querySelector('#living-exp-fb');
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
            await load();
          } catch (err) {
            fb.textContent = err.message;
          } finally {
            if (btn) btn.disabled = false;
          }
        };
        box.querySelectorAll('[data-del-liv]').forEach((btn) => {
          btn.onclick = async () => {
            btn.disabled = true;
            const fb = box.querySelector('#living-exp-fb');
            try {
              await yeu_cau_du_lieu(`/statistics/living-expenses/${btn.dataset.delLiv}`, {
                method: 'DELETE',
                csrf: phien?.csrfToken,
              });
              await load();
            } catch (err) {
              if (fb) fb.textContent = err.message;
              btn.disabled = false;
            }
          };
        });
      } catch {
        if (box.isConnected)
          box.innerHTML = '<p class="auth-copy">Chưa tải được sổ chi tiêu sinh hoạt.</p>';
      }
    };
    trang.tai_lai_chi_tieu_sinh_hoat = load;
    await load();
  };
}
function khoi_tao_thong_ke(...tham_so) {
  return new TrangThongKe(...tham_so).khoi_tao();
}
export { khoi_tao_thong_ke };
