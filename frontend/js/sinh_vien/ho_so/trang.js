import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import {
  yeu_cau_du_lieu,
  hien_goi_y,
  thay_duong_dan,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { ban_nhap, gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { cai_dat_chon_ngay } from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const loads = new WeakMap();
const che_do_an_cac_ten = {
  AN_MAN: 'Ăn bình thường',
  CHAY_TRUONG: 'Ăn chay trường',
  CHAY_LINH_HOAT: 'Ăn chay linh hoạt',
};
const editorTitles = {
  budget: 'Cấu hình ngân sách mua thực phẩm',
  tools: 'Cấu hình dụng cụ nấu nướng',
  diet: 'Cấu hình chế độ ăn',
  avoid: 'Cấu hình nguyên liệu cần tránh',
};
const savedMessages = {
  budget: 'Cấu hình ngân sách thành công!',
  tools: 'Cấu hình dụng cụ nấu nướng thành công!',
  diet: 'Cấu hình chế độ ăn thành công!',
  avoid: 'Cấu hình nguyên liệu cần tránh thành công!',
};
const saveErrors = {
  budget: 'Chưa thể lưu ngân sách. Vui lòng thử lại.',
  tools: 'Chưa thể lưu cấu hình dụng cụ nấu nướng. Vui lòng thử lại',
  diet: 'Chưa thể lưu cấu hình chế độ ăn. Vui lòng thử lại.',
  avoid: 'Chưa thể lưu cấu hình nguyên liệu cần tránh. Vui lòng thử lại.',
};
const dinh_dang_tien_ngay = (gia_tri) => {
  if (gia_tri == null) return 'Chưa thiết lập';
  try {
    const goc = BigInt(String(gia_tri).split('.')[0]) / 7n;
    if (goc <= 0n) return '0 VNĐ / ngày';
    const da_lam_tron_len = ((goc + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(da_lam_tron_len)} VNĐ / ngày`;
  } catch {
    return 'Chưa thiết lập';
  }
};
const dinh_dang_tien = (gia_tri) => {
  if (gia_tri == null) return 'Chưa thiết lập';
  try {
    const goc = BigInt(String(gia_tri).split('.')[0]);
    if (goc <= 0n) return '0 VNĐ / tuần';
    const da_lam_tron_len = ((goc + 999n) / 1000n) * 1000n;
    return `${new Intl.NumberFormat('vi-VN').format(da_lam_tron_len)} VNĐ / tuần`;
  } catch {
    return 'Chưa thiết lập';
  }
};
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangHoSo extends TrangCoSo {
  constructor(vung_chua, phien, ho_so_san = null) {
    super(vung_chua, phien);
    this.vung_chua = vung_chua;
    this.phien = phien;
    this.ho_so_san = ho_so_san;
  }
  async khoi_tao() {
    const trang = this;
    trang.tai = (loads.get(trang.vung_chua) || 0) + 1;
    loads.set(trang.vung_chua, trang.tai);
    trang.vung_chua.innerHTML = '';
    if (!trang.phien) {
      trang.vung_chua.innerHTML = '<p class="auth-copy">Đăng nhập để cấu hình hồ sơ ăn uống.</p>';
      return;
    }
    if (trang.phien.account.vaiTro === 'QUAN_TRI_VIEN') {
      trang.vung_chua.innerHTML =
        '<section class="card shopping-card"><h2>Quản trị viên</h2><a class="soft-link" href="#/admin/proposals">Mở quản trị đề xuất</a></section>';
      return;
    }
    trang.ho_so = trang.ho_so_san || undefined;
    if (!trang.ho_so) {
      trang.vung_chua.innerHTML = '<p role="status">Đang tải hồ sơ ăn uống…</p>';
      try {
        trang.ho_so = await yeu_cau_du_lieu('/profile');
      } catch (loi) {
        if (!trang.vung_chua.isConnected || loads.get(trang.vung_chua) !== trang.tai) return;
        trang.vung_chua.innerHTML =
          '<section class="card"><p role="alert"></p><button type="button" class="auth-secondary">Thử lại</button></section>';
        trang.vung_chua.querySelector('p').textContent = loi.message;
        trang.vung_chua.querySelector('button').onclick = () =>
          hien_thi_ho_so(trang.vung_chua, trang.phien);
        return;
      }
    }
    if (!trang.vung_chua.isConnected || loads.get(trang.vung_chua) !== trang.tai) return;
    trang.vung_chua.innerHTML = `<div id="profile-feedback" class="profile-toast" role="status" aria-live="polite"></div>
    <section class="card profile-quick-bar ${!trang.ho_so.complete ? 'is-highlight' : ''}">
      <div class="profile-quick-text">
        <h2>Thiết lập nhanh hồ sơ</h2>
        <p>Ngân sách, dụng cụ và chế độ ăn.</p>
      </div>
      <button type="button" class="${!trang.ho_so.complete ? 'auth-primary' : 'auth-secondary'}" id="profile-quick-setup">${trang.ho_so.complete ? 'Chỉnh sửa' : 'Bắt đầu'}</button>
    </section>
    <div class="profile-section-tabs" role="tablist" aria-label="Nhóm cấu hình hồ sơ">
      <button type="button" role="tab" aria-selected="true" class="profile-tab-btn is-active" data-profile-tab="core">Ăn uống</button>
      <button type="button" role="tab" aria-selected="false" class="profile-tab-btn" data-profile-tab="extra">Sức khỏe &amp; Giá</button>
    </div>
    <div class="profile-grid" data-active-tab="core"></div>`;
    trang.vung_chua.querySelectorAll('.profile-tab-btn').forEach((tabBtn) => {
      tabBtn.onclick = () => {
        const nextTab = tabBtn.dataset.profileTab;
        const gridEl = trang.vung_chua.querySelector('.profile-grid');
        if (gridEl) gridEl.dataset.activeTab = nextTab;
        trang.vung_chua.querySelectorAll('.profile-tab-btn').forEach((b) => {
          const on = b === tabBtn;
          b.classList.toggle('is-active', on);
          b.setAttribute('aria-selected', String(on));
        });
      };
    });
    trang.vung_chua.querySelector('#profile-quick-setup').onclick = () =>
      trang.mo_nhanh_thiet_lap();
    const autoWizardKey = `comi:auto-quick-setup:${trang.phien.account.maTaiKhoan}`;
    if (window.location.hash.includes('quick=1')) {
      const [tuyen, truy_van] = window.location.hash.split('?', 2);
      const tham_so = new URLSearchParams(truy_van);
      tham_so.delete('quick');
      thay_duong_dan(tuyen + (tham_so.size ? '?' + tham_so : ''));
      try {
        sessionStorage.setItem(autoWizardKey, '1');
      } catch {
        /* ignore */
      }
      trang.mo_nhanh_thiet_lap();
    } else if (!trang.ho_so.complete) {
      let da_tu_mo = false;
      try {
        da_tu_mo = sessionStorage.getItem(autoWizardKey) === '1';
      } catch {
        da_tu_mo = false;
      }
      if (!da_tu_mo) {
        try {
          sessionStorage.setItem(autoWizardKey, '1');
        } catch {
          /* ignore */
        }
        trang.mo_nhanh_thiet_lap();
      }
    }
    trang.grid = trang.vung_chua.querySelector('.profile-grid');
    trang.cac_phan = [
      ['budget', 'Ngân sách mỗi tuần', dinh_dang_tien(trang.ho_so.nganSachTuan)],
      [
        'tools',
        'Dụng cụ nấu nướng',
        trang.ho_so.dungCu.map((x) => x.tenDungCu).join(', ') || 'Chưa khai báo dụng cụ',
      ],
      ['diet', 'Chế độ ăn', che_do_an_cac_ten[trang.ho_so.cheDoAn] || 'Chưa thiết lập'],
      ['avoid', 'Nguyên liệu cần tránh', `Dị ứng: ${trang.ho_so.diUng.length}`],
    ];
    for (const [kind, tieu_de, tom_tat] of trang.cac_phan) {
      const the = document.createElement('section');
      the.className = 'card profile-card';
      the.dataset.kind = kind;
      the.dataset.profileGroup = 'core';
      the.innerHTML = `<div class="profile-card-header"><h2></h2><button type="button" class="auth-secondary">Cấu hình</button></div><p class="profile-card-body"></p>`;
      the.querySelector('h2').textContent = tieu_de;
      const p = the.querySelector('p');
      if (kind === 'budget') {
        if (trang.ho_so.nganSachTuan != null) {
          const valSpan = document.createElement('div');
          valSpan.className = 'profile-stat-main';
          const goc_ngan_sach = BigInt(String(trang.ho_so.nganSachTuan).split('.')[0]);
          const da_lam_tron_len_ngan_sach =
            goc_ngan_sach <= 0n ? 0n : ((goc_ngan_sach + 999n) / 1000n) * 1000n;
          valSpan.innerHTML = `<span class="profile-stat-number">${new Intl.NumberFormat('vi-VN').format(da_lam_tron_len_ngan_sach)}</span> <span class="profile-stat-unit">VNĐ / tuần</span>`;
          p.append(valSpan);
        } else {
          p.innerHTML = `<div class="profile-stat-empty">Chưa thiết lập ngân sách tuần</div>`;
        }
      } else if (kind === 'tools') {
        if (trang.ho_so.dungCu && trang.ho_so.dungCu.length > 0) {
          const textDiv = document.createElement('div');
          textDiv.className = 'profile-stat-text';
          textDiv.textContent = trang.ho_so.dungCu.map((x) => x.tenDungCu).join(', ');
          p.append(textDiv);
        } else {
          p.innerHTML = `<div class="profile-stat-empty">Chưa khai báo dụng cụ nấu nướng</div>`;
        }
      } else if (kind === 'diet') {
        if (trang.ho_so.cheDoAn) {
          const textDiv = document.createElement('div');
          textDiv.className = 'profile-stat-text profile-stat-diet';
          textDiv.textContent = che_do_an_cac_ten[trang.ho_so.cheDoAn] || tom_tat;
          p.append(textDiv);
        } else {
          p.innerHTML = `<div class="profile-stat-empty">Chưa thiết lập chế độ ăn</div>`;
        }
      } else if (kind === 'avoid') {
        const textDiv = document.createElement('div');
        textDiv.className = 'profile-stat-text profile-stat-avoid';
        textDiv.innerHTML = `<span>Dị ứng: <strong>${trang.ho_so.diUng.length}</strong>,</span> <span class="profile-summary-line">Không muốn ăn: <strong>${trang.ho_so.khongMuonAn.length}</strong></span>`;
        p.append(textDiv);
      }
      const thieu =
        (kind === 'budget' && trang.ho_so.nganSachTuan == null) ||
        (kind === 'tools' && !trang.ho_so.dungCu.length) ||
        (kind === 'diet' && !trang.ho_so.cheDoAn);
      if (thieu) {
        the.classList.add('profile-needs-setup');
        the.querySelector('button').classList.replace('auth-secondary', 'auth-primary');
      }
      the.querySelector('button').dataset.edit = kind;
      the.querySelector('button').onclick = () => trang.mo_bo_soan_thao(kind, tieu_de);
      trang.grid.append(the);
    }
    // Thẻ 5: Mục tiêu Calo & BMI/TDEE (miễn phí 100%, tính ngay trên trình duyệt)
    const goalLabels = {
      GIAM_CAN: 'Giảm cân',
      TANG_CAN: 'Tăng cân',
      CAN_BANG: 'Cân bằng',
      HEALTHY: 'Healthy',
    };
    const audienceLabels = {
      SINH_VIEN: 'Sinh viên ở trọ',
      VAN_PHONG: 'Nhân viên văn phòng',
      GIA_DINH: 'Gia đình',
      TAP_GYM: 'Người tập gym',
    };
    const healthLabels = {
      BINH_THUONG: 'Bình thường',
      IT_TINH_BOT: 'Ít tinh bột / Tiểu đường',
      GIAU_DAM: 'Giàu đạm / Tăng cơ',
      IT_BEO: 'Ít béo / Tim mạch',
    };
    const the_dd = document.createElement('section');
    the_dd.className = 'card profile-card';
    the_dd.dataset.profileGroup = 'extra';
    const dd_goal = trang.ho_so.mucTieuDinhDuong
      ? goalLabels[trang.ho_so.mucTieuDinhDuong] || trang.ho_so.mucTieuDinhDuong
      : 'Chưa đặt mục tiêu';
    const dd_calo = trang.ho_so.mucTieuCaloNgay
      ? `${trang.ho_so.mucTieuCaloNgay.toLocaleString('vi-VN')} kcal/ngày`
      : 'Tự do';
    const dd_aud = audienceLabels[trang.ho_so.doiTuongSuDung] || 'Sinh viên ở trọ';
    const dd_hlth = healthLabels[trang.ho_so.cheDoSucKhoe] || 'Bình thường';
    the_dd.innerHTML = `
      <div class="profile-card-header">
        <h2>Dinh dưỡng, BMI</h2>
        <button type="button" class="auth-secondary" id="profile-nutrition-edit">Cấu hình</button>
      </div>
      <div class="profile-card-body profile-kv-grid">
        <div class="profile-kv-item"><span>Đối tượng</span><strong>${dd_aud}</strong></div>
        <div class="profile-kv-item"><span>Sức khỏe</span><strong>${dd_hlth}</strong></div>
        <div class="profile-kv-item"><span>Mục tiêu</span><strong>${dd_goal}</strong></div>
        <div class="profile-kv-item"><span>Calo/ngày</span><strong>${dd_calo}</strong></div>
      </div>
    `;
    the_dd.querySelector('#profile-nutrition-edit').onclick = () => trang.mo_tinh_tdee();
    trang.grid.append(the_dd);

    // Thẻ 6: Giá nguyên liệu cá nhân & Mặt bằng giá khu vực
    const factorNum = Number(trang.ho_so.heSoGiaKhuVuc || 1);
    const regionLabel =
      factorNum <= 0.9
        ? `Chợ bình dân (${Math.round((factorNum - 1) * 100)}%)`
        : factorNum >= 1.1
          ? `Siêu thị / TP lớn (+${Math.round((factorNum - 1) * 100)}%)`
          : factorNum === 1
            ? 'Tiêu chuẩn (0%)'
            : `Tùy chỉnh (${factorNum.toFixed(2)}x)`;
    const the_gia = document.createElement('section');
    the_gia.className = 'card profile-card';
    the_gia.dataset.profileGroup = 'extra';
    the_gia.innerHTML = `
      <div class="profile-card-header">
        <h2>Giá khu vực</h2>
        <button type="button" class="auth-secondary" id="profile-personal-prices-edit">Tùy chỉnh</button>
      </div>
      <div class="profile-card-body profile-kv-grid">
        <div class="profile-kv-item"><span>Mặt bằng giá</span><strong id="profile-region-label">${regionLabel}</strong></div>
      </div>
    `;
    the_gia.querySelector('#profile-personal-prices-edit').onclick = () => trang.mo_gia_ca_nhan();
    trang.grid.append(the_gia);

    // Thẻ 7: Theo dõi Cân nặng & Uống nước (khép kín vòng lặp sức khỏe)
    const the_sk = document.createElement('section');
    the_sk.className = 'card profile-card profile-card-wide';
    the_sk.dataset.profileGroup = 'extra';
    the_sk.innerHTML = `
      <div class="profile-card-header">
        <h2>${bieu_tuong('droplet', 'feature-icon is-accent')} Nước uống, cân nặng</h2>
        <button type="button" class="auth-primary" id="health-add-water">+1 ly nước</button>
      </div>
      <div id="health-tracker-body" class="profile-card-body auth-copy">Đang tải nhật ký sức khỏe…</div>
    `;
    trang.grid.append(the_sk);
    const loadHealth = async () => {
      const bodyEl = the_sk.querySelector('#health-tracker-body');
      const addWaterBtn = the_sk.querySelector('#health-add-water');
      try {
        const h = await yeu_cau_du_lieu('/statistics/health-tracker');
        if (!the_sk.isConnected) return;
        const pts = (h.history || []).filter((x) => x.canNang != null);
        let spark = '';
        if (pts.length >= 2) {
          const vals = pts.map((p) => p.canNang);
          const mn = Math.min(...vals) - 0.5;
          const mx = Math.max(...vals) + 0.5;
          const coords = vals
            .map((v, idx) => {
              const x = Math.round((idx / (vals.length - 1)) * 180) + 10;
              const y = Math.round(36 - ((v - mn) / Math.max(0.1, mx - mn)) * 28) + 4;
              return `${x},${y}`;
            })
            .join(' ');
          spark = `<svg class="health-sparkline" viewBox="0 0 200 44" width="200" height="44" aria-label="Biểu đồ xu hướng cân nặng"><polyline fill="none" stroke="currentColor" stroke-width="2.5" points="${coords}"/></svg>`;
        }
        const deltaTxt =
          h.weightDelta != null
            ? ` (${h.weightDelta > 0 ? '+' : ''}${h.weightDelta} kg)`
            : '';
        bodyEl.innerHTML = `
          <p class="profile-summary-line">Hôm nay: <strong>${bieu_tuong('droplet', 'feature-icon is-accent')} ${h.todayWater}/${h.waterTarget} ly</strong> · Cân nặng: <strong>${h.latestWeight != null ? `${h.latestWeight} kg${deltaTxt}` : 'Chưa ghi'}</strong></p>
          ${spark}
          <form id="health-weight-form" class="health-inline-form">
            <input type="number" step="0.1" min="25" max="250" name="canNang" placeholder="Ghi cân nặng (kg)" value="${h.latestWeight ?? ''}" aria-label="Cân nặng hôm nay (kg)">
            <button type="submit" class="auth-secondary">Lưu cân nặng</button>
          </form>
        `;
        addWaterBtn.onclick = async () => {
          addWaterBtn.disabled = true;
          try {
            await yeu_cau_du_lieu('/statistics/health-tracker/today', {
              method: 'PUT',
              csrf: trang.phien.csrfToken,
              body: { soLyNuoc: Math.min(30, (h.todayWater || 0) + 1) },
            });
            await loadHealth();
          } finally {
            addWaterBtn.disabled = false;
          }
        };
        bodyEl.querySelector('#health-weight-form').onsubmit = async (e) => {
          e.preventDefault();
          const w = e.target.canNang.value.trim();
          if (!w) return;
          await yeu_cau_du_lieu('/statistics/health-tracker/today', {
            method: 'PUT',
            csrf: trang.phien.csrfToken,
            body: { canNang: Number(w) },
          });
          await loadHealth();
        };
      } catch {
        if (the_sk.isConnected) bodyEl.textContent = 'Chưa tải được nhật ký sức khỏe.';
      }
    };
    loadHealth();

    trang.dang_cho = ban_nhap('profile-editor').read();
    if (trang.dang_cho?.meta?.kind in editorTitles)
      trang.mo_bo_soan_thao(trang.dang_cho.meta.kind, '');
  }
  mo_gia_ca_nhan = async () => {
    const trang = this;
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog personal-prices-dialog';
    dlg.setAttribute('aria-label', 'Giá nguyên liệu cá nhân & Khu vực');
    dlg.innerHTML = `
      <h2>Giá chợ &amp; Nguyên liệu cá nhân</h2>
      <div class="personal-price-region-box">
        <p class="auth-copy">Chọn nhanh mặt bằng giá khu vực (áp dụng cho nguyên liệu chưa đặt giá riêng):</p>
        <div class="personal-price-presets" id="pp-presets"></div>
      </div>
      <div class="personal-price-toolbar">
        <input type="search" id="pp-search" placeholder="Tìm tên nguyên liệu (vd: thịt ba chỉ, trứng gà…)">
        <button type="button" class="auth-secondary" id="pp-reset-all">Khôi phục mặc định</button>
      </div>
      <p id="pp-status" class="auth-copy" role="status" aria-live="polite">Đang tải bảng giá…</p>
      <div id="pp-list" class="personal-price-list"></div>
      <div class="profile-dialog-actions">
        <button type="button" class="auth-secondary" id="pp-close">Đóng</button>
      </div>
    `;
    trang.vung_chua.append(dlg);
    dlg.onclose = () => dlg.remove();
    sap_xep_hop_thoai(dlg, { size: 'wide' });
    dlg.showModal();
    dlg.querySelector('#pp-close').onclick = () => dlg.close();

    const presetsEl = dlg.querySelector('#pp-presets');
    const searchEl = dlg.querySelector('#pp-search');
    const statusEl = dlg.querySelector('#pp-status');
    const listEl = dlg.querySelector('#pp-list');
    const resetBtn = dlg.querySelector('#pp-reset-all');

    let data = null;
    const fmt = (v) => new Intl.NumberFormat('vi-VN').format(Number(v || 0));

    const renderList = () => {
      if (!data) return;
      presetsEl.replaceChildren();
      for (const p of data.presets || []) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className =
          Number(data.heSoGiaKhuVuc) === Number(p.heSo) ? 'auth-primary' : 'auth-secondary';
        btn.textContent = p.label;
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            await yeu_cau_du_lieu('/personal-prices/region', {
              method: 'PUT',
              body: { heSoGiaKhuVuc: p.heSo },
              csrf: trang.phien.csrfToken,
            });
            trang.ho_so.heSoGiaKhuVuc = p.heSo;
            const lbl = trang.vung_chua.querySelector('#profile-region-label');
            if (lbl) lbl.textContent = p.label;
            await loadData(searchEl.value);
            statusEl.textContent = `Đã áp dụng mặt bằng: ${p.label}`;
          } catch (err) {
            statusEl.textContent = err.message;
          } finally {
            btn.disabled = false;
          }
        };
        presetsEl.append(btn);
      }

      const q = (searchEl.value || '').trim().toLowerCase();
      const filtered = (data.items || []).filter(
        (it) => !q || it.tenNguyenLieu.toLowerCase().includes(q) || it.tenNhom.toLowerCase().includes(q),
      );
      statusEl.textContent = `Đang hiện ${filtered.length} nguyên liệu · Đã tùy chỉnh riêng: ${data.soLuongDaTuyChinh || 0}`;
      listEl.replaceChildren();
      for (const item of filtered.slice(0, 60)) {
        const row = document.createElement('div');
        row.className = `personal-price-row${item.daTuyChinh ? ' is-custom' : ''}`;
        row.innerHTML = `
          <div class="pp-info">
            <strong>${thoat_html(item.tenNguyenLieu)}</strong>
            <span class="auth-copy">Giá hệ thống: ${thoat_html(fmt(item.giaThamChieu))}đ/${thoat_html(item.donViTinhGia)} · Đang dùng: <strong>${thoat_html(fmt(item.giaHieuLuc))}đ/${thoat_html(item.donViTinhGia)}</strong></span>
          </div>
          <div class="pp-controls">
            <input type="number" min="0" step="1000" class="pp-input" value="${thoat_html(item.giaCaNhan ?? '')}" placeholder="${thoat_html(item.giaHieuLuc)}" aria-label="Giá cá nhân cho ${thoat_html(item.tenNguyenLieu)} (đ/${thoat_html(item.donViTinhGia)})">
            <button type="button" class="auth-primary pp-save">Lưu</button>
            <button type="button" class="auth-secondary pp-report" title="Gửi báo giá thị trường cho QTV">Báo giá</button>
            ${item.daTuyChinh ? `<button type="button" class="auth-secondary pp-clear" title="Khôi phục giá hệ thống" aria-label="Khôi phục giá hệ thống">${bieu_tuong('close', 'feature-icon')}</button>` : ''}
          </div>
        `;
        const inp = row.querySelector('.pp-input');
        const saveBtn = row.querySelector('.pp-save');
        const reportBtn = row.querySelector('.pp-report');
        reportBtn.onclick = async () => {
          const val = (inp.value.trim() || String(item.giaHieuLuc || '')).trim();
          const khuVuc = window.prompt(
            `Báo giá thực tế ${fmt(val)}đ/${item.donViTinhGia} cho "${item.tenNguyenLieu}".\nNhập khu vực / tên chợ (tùy chọn):`,
            '',
          );
          if (khuVuc === null) return;
          reportBtn.disabled = true;
          try {
            const res = await yeu_cau_du_lieu('/personal-prices/report', {
              method: 'POST',
              body: { maNguyenLieu: item.maNguyenLieu, giaDeXuat: val, khuVuc: khuVuc.trim() || null },
              csrf: trang.phien.csrfToken,
            });
            statusEl.textContent = res.message;
          } catch (err) {
            statusEl.textContent = err.message;
          } finally {
            reportBtn.disabled = false;
          }
        };
        saveBtn.onclick = async () => {
          const val = inp.value.trim();
          saveBtn.disabled = true;
          try {
            await yeu_cau_du_lieu(`/personal-prices/${encodeURIComponent(item.maNguyenLieu)}`, {
              method: 'PUT',
              body: { giaCaNhan: val === '' ? null : val },
              csrf: trang.phien.csrfToken,
            });
            await loadData(searchEl.value);
            statusEl.textContent = `Đã lưu giá cá nhân cho ${item.tenNguyenLieu}.`;
          } catch (err) {
            statusEl.textContent = err.message;
          } finally {
            saveBtn.disabled = false;
          }
        };
        const clearBtn = row.querySelector('.pp-clear');
        if (clearBtn) {
          clearBtn.onclick = async () => {
            clearBtn.disabled = true;
            try {
              await yeu_cau_du_lieu(`/personal-prices/${encodeURIComponent(item.maNguyenLieu)}`, {
                method: 'PUT',
                body: { giaCaNhan: null },
                csrf: trang.phien.csrfToken,
              });
              await loadData(searchEl.value);
              statusEl.textContent = `Đã khôi phục giá mặc định cho ${item.tenNguyenLieu}.`;
            } catch (err) {
              statusEl.textContent = err.message;
            }
          };
        }
        listEl.append(row);
      }
      if (filtered.length > 60) {
        const more = document.createElement('p');
        more.className = 'auth-copy';
        more.textContent = `Còn ${filtered.length - 60} nguyên liệu khác — hãy gõ tên vào ô tìm kiếm để lọc nhanh.`;
        listEl.append(more);
      }
    };

    const loadData = async (q = '') => {
      try {
        data = await yeu_cau_du_lieu(`/personal-prices${q ? `?q=${encodeURIComponent(q)}` : ''}`);
        if (!dlg.isConnected) return;
        renderList();
      } catch (err) {
        statusEl.textContent = err.message || 'Chưa tải được bảng giá.';
      }
    };

    searchEl.oninput = () => renderList();
    resetBtn.onclick = async () => {
      resetBtn.disabled = true;
      try {
        await yeu_cau_du_lieu('/personal-prices', {
          method: 'DELETE',
          csrf: trang.phien.csrfToken,
        });
        await loadData(searchEl.value);
        statusEl.textContent = 'Đã khôi phục toàn bộ nguyên liệu về giá tham chiếu hệ thống.';
      } catch (err) {
        statusEl.textContent = err.message;
      } finally {
        resetBtn.disabled = false;
      }
    };

    await loadData();
  };
  mo_tinh_tdee = () => {
    const trang = this;
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog';
    dlg.setAttribute('aria-label', 'Tính BMI/TDEE & Mục tiêu Calo');
    const curGoal = trang.ho_so.mucTieuDinhDuong || '';
    const curCal = trang.ho_so.mucTieuCaloNgay || '';
    const curAud = trang.ho_so.doiTuongSuDung || 'SINH_VIEN';
    const curHlth = trang.ho_so.cheDoSucKhoe || 'BINH_THUONG';
    dlg.innerHTML = `<form class="tdee-form">
      <h2>Đối tượng, Dinh dưỡng &amp; BMI / TDEE</h2>
      <p class="auth-copy">Chọn đối tượng sử dụng, chế độ sức khỏe chuyên sâu và tính nhu cầu năng lượng TDEE (công thức Mifflin-St Jeor).</p>
      <div class="tdee-calc-grid">
        <label>Đối tượng sử dụng<select name="doiTuongSuDung">
          <option value="SINH_VIEN"${curAud === 'SINH_VIEN' ? ' selected' : ''}>Sinh viên ở trọ</option>
          <option value="VAN_PHONG"${curAud === 'VAN_PHONG' ? ' selected' : ''}>Nhân viên văn phòng</option>
          <option value="GIA_DINH"${curAud === 'GIA_DINH' ? ' selected' : ''}>Gia đình</option>
          <option value="TAP_GYM"${curAud === 'TAP_GYM' ? ' selected' : ''}>Người tập gym / thể thao</option>
        </select></label>
        <label>Chế độ sức khỏe<select name="cheDoSucKhoe">
          <option value="BINH_THUONG"${curHlth === 'BINH_THUONG' ? ' selected' : ''}>Bình thường</option>
          <option value="IT_TINH_BOT"${curHlth === 'IT_TINH_BOT' ? ' selected' : ''}>Ít tinh bột / Tiểu đường</option>
          <option value="GIAU_DAM"${curHlth === 'GIAU_DAM' ? ' selected' : ''}>Giàu đạm / Tăng cơ</option>
          <option value="IT_BEO"${curHlth === 'IT_BEO' ? ' selected' : ''}>Ít béo / Tim mạch</option>
        </select></label>
        <label>Giới tính<select name="gender"><option value="NAM">Nam</option><option value="NU">Nữ</option></select></label>
        <label>Tuổi<input type="number" name="age" min="15" max="80" value="20"></label>
        <label>Chiều cao (cm)<input type="number" name="height" min="120" max="220" value="165"></label>
        <label>Cân nặng (kg)<input type="number" name="weight" min="30" max="180" value="55"></label>
        <label>Vận động<select name="activity">
          <option value="1.2">Ít vận động (ngồi học nhiều)</option>
          <option value="1.375" selected>Nhẹ (tập 1–3 buổi/tuần)</option>
          <option value="1.55">Vừa (tập 3–5 buổi/tuần)</option>
          <option value="1.725">Nhiều (tập hằng ngày)</option>
        </select></label>
        <label>Mục tiêu dinh dưỡng<select name="mucTieuDinhDuong">
          <option value=""${curGoal === '' ? ' selected' : ''}>Không giới hạn</option>
          <option value="GIAM_CAN"${curGoal === 'GIAM_CAN' ? ' selected' : ''}>Giảm cân (−400 kcal)</option>
          <option value="CAN_BANG"${curGoal === 'CAN_BANG' ? ' selected' : ''}>Cân bằng (giữ cân)</option>
          <option value="HEALTHY"${curGoal === 'HEALTHY' ? ' selected' : ''}>Healthy (giàu đạm/rau)</option>
          <option value="TANG_CAN"${curGoal === 'TANG_CAN' ? ' selected' : ''}>Tăng cân (+350 kcal)</option>
        </select></label>
      </div>
      <div class="tdee-preview-box" data-tdee-preview></div>
      <label>Mục tiêu Calo / ngày (kcal, để trống nếu không đặt)
        <input type="number" name="mucTieuCaloNgay" min="800" max="6000" step="10" value="${curCal}">
      </label>
      <p class="editor-error" role="alert"></p>
      <div class="editor-actions">
        <button type="button" class="auth-secondary" data-close>Đóng</button>
        <button type="button" class="auth-secondary" data-apply-tdee>Áp dụng calo gợi ý</button>
        <button type="submit" class="auth-primary">Lưu mục tiêu</button>
      </div>
    </form>`;
    const form = dlg.querySelector('form');
    const preview = form.querySelector('[data-tdee-preview]');
    const errEl = form.querySelector('.editor-error');
    let suggestedCal = 2000;
    const recalc = () => {
      const h = Number(form.height.value) || 165;
      const w = Number(form.weight.value) || 55;
      const age = Number(form.age.value) || 20;
      const act = Number(form.activity.value) || 1.375;
      const bmi = w / ((h / 100) * (h / 100));
      const bmr =
        10 * w + 6.25 * h - 5 * age + (form.gender.value === 'NAM' ? 5 : -161);
      const tdee = Math.round(bmr * act);
      const goal = form.mucTieuDinhDuong.value;
      const adj = goal === 'GIAM_CAN' ? -400 : goal === 'TANG_CAN' ? 350 : 0;
      suggestedCal = Math.max(1100, Math.min(4500, Math.round((tdee + adj) / 10) * 10));
      const bmiLabel =
        bmi < 18.5 ? 'Thiếu cân' : bmi < 23 ? 'Bình thường' : bmi < 25 ? 'Thừa cân nhẹ' : 'Thừa cân';
      preview.textContent = `BMI: ${bmi.toFixed(1)} (${bmiLabel}) · TDEE: ~${tdee.toLocaleString('vi-VN')} kcal/ngày · Gợi ý: ${suggestedCal.toLocaleString('vi-VN')} kcal/ngày`;
    };
    ['gender', 'age', 'height', 'weight', 'activity', 'mucTieuDinhDuong'].forEach((k) => {
      form[k].addEventListener('input', recalc);
      form[k].addEventListener('change', recalc);
    });
    recalc();
    form.querySelector('[data-apply-tdee]').onclick = () => {
      form.mucTieuCaloNgay.value = String(suggestedCal);
    };
    form.querySelector('[data-close]').onclick = () => dlg.close();
    form.onsubmit = async (e) => {
      e.preventDefault();
      errEl.textContent = '';
      const rawCal = form.mucTieuCaloNgay.value.trim();
      const body = {
        mucTieuDinhDuong: form.mucTieuDinhDuong.value || null,
        mucTieuCaloNgay: rawCal === '' ? null : Number(rawCal),
        doiTuongSuDung: form.doiTuongSuDung.value || 'SINH_VIEN',
        cheDoSucKhoe: form.cheDoSucKhoe.value || 'BINH_THUONG',
      };
      try {
        trang.ho_so = await yeu_cau_du_lieu('/profile/nutrition', {
          method: 'PUT',
          csrf: trang.phien.csrfToken,
          body,
        });
        dlg.close();
        hien_thi_ho_so(trang.vung_chua, { ...trang.phien, profile: trang.ho_so });
      } catch (err) {
        errEl.textContent = err.message || 'Chưa lưu được mục tiêu dinh dưỡng.';
      }
    };
    document.body.append(dlg);
    dlg.onclose = () => dlg.remove();
    sap_xep_hop_thoai(dlg, { size: 'compact' });
    dlg.showModal();
  };
  mo_nhanh_thiet_lap = async () => {
    const trang = this;
    const dau_thiet_lap = !trang.ho_so.complete;
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog quick-setup-dialog wizard-dialog';
    hop_thoai.setAttribute('aria-labelledby', 'quick-setup-title');
    const dietSubtitles = {
      AN_MAN: 'Đầy đủ món mặn và món rau quen thuộc hằng ngày',
      CHAY_TRUONG: '100% món chay thanh đạm cho tất cả các bữa',
      CHAY_LINH_HOAT: 'Ăn chay vào mùng 1, ngày rằm hoặc ngày bạn chọn',
    };
    const goalChoices = [
      ['CAN_BANG', 'Cân bằng & tiết kiệm', 'Đủ đạm, rau và tinh bột tối ưu cho ngân sách sinh viên'],
      ['GIAM_CAN', 'Giảm cân', 'Ưu tiên món thanh đạm, ít dầu mỡ và kiểm soát calo'],
      ['TANG_CAN', 'Tăng cân', 'Ưu tiên món giàu năng lượng và đạm để tăng cân lành mạnh'],
      ['HEALTHY', 'Healthy / Ăn sạch', 'Ưu tiên món hấp, luộc, nhiều rau củ tươi'],
    ];
    const regionChoices = [
      ['0.9', 'Chợ bình dân (-10%)', 'Mua ở chợ sinh viên, chợ đầu mối giá mềm'],
      ['1', 'Mức tiêu chuẩn (0%)', 'Mặt bằng giá chợ truyền thống phổ biến'],
      ['1.1', 'Siêu thị / TP lớn (+10%)', 'Mua tại siêu thị, cửa hàng tiện lợi hoặc khu trung tâm'],
    ];
    const currentGoal = trang.ho_so.mucTieuDinhDuong || '';
    const currentRegion = String(Number(trang.ho_so.heSoGiaKhuVuc || 1));
    const totalSteps = 7;
    const skippedSteps = new Set();
    const buildSegments = (n, active) =>
      Array.from({ length: n }, (_, i) => `<span class="wizard-seg${i < active ? ' is-filled' : ''}"></span>`).join('');
    hop_thoai.innerHTML = `<form novalidate class="wizard-form">
      <div class="wizard-topbar">
        <button type="button" class="wizard-icon-btn wizard-back-icon" id="quick-setup-back" aria-label="Quay lại bước trước" hidden>${bieu_tuong('back', 'feature-icon')}</button>
        <div class="wizard-segments" role="progressbar" aria-valuemin="1" aria-valuemax="${totalSteps}" aria-valuenow="1">${buildSegments(totalSteps, 1)}</div>
        <span class="wizard-step-label" id="wizard-step-counter">Bước 1 / ${totalSteps}</span>
        <button type="button" class="wizard-skip-btn" id="quick-setup-skip" hidden>Bỏ qua</button>
        <button type="button" class="wizard-icon-btn wizard-close-icon" id="quick-setup-close" aria-label="Đóng">${bieu_tuong('close', 'feature-icon')}</button>
      </div>
      <h2 id="quick-setup-title" class="sr-only">Thiết lập nhanh hồ sơ ăn uống</h2>
      <div class="wizard-stage">
        <section class="wizard-step is-active" data-step="1">
          <p class="wizard-eyebrow">Ngân sách &amp; khẩu phần</p>
          <h3 class="wizard-question">Ngân sách đi chợ mỗi tuần của bạn khoảng bao nhiêu?</h3>
          <div class="quick-preset-row wizard-presets" aria-label="Gợi ý ngân sách phổ biến">
            <button type="button" class="quick-chip wizard-choice-chip" data-budget="300000">300.000đ</button>
            <button type="button" class="quick-chip wizard-choice-chip" data-budget="500000">500.000đ</button>
            <button type="button" class="quick-chip wizard-choice-chip" data-budget="700000">700.000đ</button>
            <button type="button" class="quick-chip wizard-choice-chip" data-budget="1000000">1.000.000đ</button>
          </div>
          <div class="quick-setup-row wizard-budget-inputs">
            <label>Ngân sách tuần (VNĐ)<input name="nganSachTuan" type="text" inputmode="numeric" placeholder="Ví dụ: 500.000"></label>
            <div class="wizard-stepper-field">
              <span class="wizard-stepper-label">Số người ăn</span>
              <div class="wizard-stepper">
                <button type="button" class="wizard-step-dec" aria-label="Giảm số người">−</button>
                <input name="soNguoiAn" type="number" min="1" step="1" value="${trang.ho_so.soNguoiAn || 1}" aria-label="Số người ăn">
                <button type="button" class="wizard-step-inc" aria-label="Tăng số người">+</button>
              </div>
            </div>
          </div>
          <p class="wizard-live-hint" id="wizard-budget-hint"></p>
        </section>

        <section class="wizard-step" data-step="2" hidden>
          <p class="wizard-eyebrow">Dụng cụ nấu nướng</p>
          <h3 class="wizard-question">Phòng trọ bạn đang có những dụng cụ nấu nào?</h3>
          <div class="quick-preset-row wizard-presets">
            <button type="button" class="quick-chip wizard-choice-chip" data-tool-preset="ricecooker">Chỉ có Nồi cơm điện</button>
            <button type="button" class="quick-chip wizard-choice-chip" data-tool-preset="basic">Nồi + Chảo + Bếp</button>
          </div>
          <div class="quick-tools-list wizard-tools-grid">Đang tải dụng cụ…</div>
        </section>

        <section class="wizard-step" data-step="3" hidden>
          <p class="wizard-eyebrow">Chế độ ăn</p>
          <h3 class="wizard-question">Bạn đang theo chế độ ăn nào?</h3>
          <div class="wizard-diet-cards">
            ${Object.entries(che_do_an_cac_ten)
              .map(
                ([gia_tri, nhan]) =>
                  `<label class="wizard-diet-card"><input type="radio" name="cheDoAn" value="${gia_tri}" ${(trang.ho_so.cheDoAn || 'AN_MAN') === gia_tri ? 'checked' : ''}><span class="wizard-diet-card-body"><strong>${nhan}</strong><small>${dietSubtitles[gia_tri] || ''}</small></span><span class="wizard-diet-check" aria-hidden="true">✓</span></label>`,
              )
              .join('')}
          </div>
        </section>

        <section class="wizard-step" data-step="4" hidden>
          <p class="wizard-eyebrow">Tùy chọn · Có thể bỏ qua</p>
          <h3 class="wizard-question">Có nguyên liệu nào bạn bị dị ứng hoặc không ăn không?</h3>
          <div class="quick-avoid-groups"></div>
        </section>

        <section class="wizard-step" data-step="5" hidden>
          <p class="wizard-eyebrow">Tùy chọn · Có thể bỏ qua</p>
          <h3 class="wizard-question">Mục tiêu ăn uống của bạn là gì?</h3>
          <div class="wizard-diet-cards">
            ${goalChoices
              .map(
                ([val, label, sub]) =>
                  `<label class="wizard-diet-card"><input type="radio" name="mucTieuDinhDuong" value="${val}" ${currentGoal === val ? 'checked' : ''}><span class="wizard-diet-card-body"><strong>${label}</strong><small>${sub}</small></span><span class="wizard-diet-check" aria-hidden="true">✓</span></label>`,
              )
              .join('')}
          </div>
        </section>

        <section class="wizard-step" data-step="6" hidden>
          <p class="wizard-eyebrow">Tùy chọn · Có thể bỏ qua</p>
          <h3 class="wizard-question">Bạn thường đi chợ ở khu vực nào?</h3>
          <div class="wizard-diet-cards">
            ${regionChoices
              .map(
                ([val, label, sub]) =>
                  `<label class="wizard-diet-card"><input type="radio" name="heSoGiaKhuVuc" value="${val}" ${currentRegion === val ? 'checked' : ''}><span class="wizard-diet-card-body"><strong>${label}</strong><small>${sub}</small></span><span class="wizard-diet-check" aria-hidden="true">✓</span></label>`,
              )
              .join('')}
          </div>
        </section>

        <section class="wizard-step" data-step="7" hidden>
          <p class="wizard-eyebrow">Tùy chọn · Có thể bỏ qua</p>
          <h3 class="wizard-question">Phòng bạn đã có sẵn gia vị cơ bản chưa?</h3>
          <div class="wizard-diet-cards">
            <label class="wizard-diet-card">
              <input type="radio" name="seedBasicSpices" value="yes">
              <span class="wizard-diet-card-body"><strong>Có sẵn rồi — thêm vào Tủ lạnh</strong><small>Tự động đánh dấu sẵn dầu ăn, nước mắm, muối, đường, hành tỏi để đi chợ không bị mua trùng</small></span>
              <span class="wizard-diet-check" aria-hidden="true">✓</span>
            </label>
            <label class="wizard-diet-card">
              <input type="radio" name="seedBasicSpices" value="no" checked>
              <span class="wizard-diet-card-body"><strong>Chưa có, mình sẽ tự thêm sau</strong><small>Giữ nguyên tủ lạnh hiện tại, bạn có thể thêm bất cứ lúc nào</small></span>
              <span class="wizard-diet-check" aria-hidden="true">✓</span>
            </label>
          </div>
        </section>
      </div>
      <p class="editor-error" role="alert" aria-live="polite"></p>
      <div class="editor-actions wizard-footer is-single-cta">
        <button type="button" class="auth-primary" id="quick-setup-next">Tiếp tục</button>
        <button type="submit" class="auth-primary" id="quick-setup-save" hidden>Hoàn tất hồ sơ</button>
      </div>
    </form>`;
    const bieu_mau = hop_thoai.querySelector('form');
    const budgetInp = bieu_mau.querySelector('[name=nganSachTuan]');
    const peopleInp = bieu_mau.querySelector('[name=soNguoiAn]');
    const budgetHint = bieu_mau.querySelector('#wizard-budget-hint');
    const loi_phan_tu = bieu_mau.querySelector('.editor-error');
    const progressTrack = bieu_mau.querySelector('.wizard-segments');
    const stepCounter = bieu_mau.querySelector('#wizard-step-counter');
    const skipBtn = bieu_mau.querySelector('#quick-setup-skip');
    const backBtn = bieu_mau.querySelector('#quick-setup-back');
    const closeIconBtn = bieu_mau.querySelector('#quick-setup-close');
    const nextBtn = bieu_mau.querySelector('#quick-setup-next');
    const saveBtn = bieu_mau.querySelector('#quick-setup-save');
    closeIconBtn.onclick = () => hop_thoai.close();
    const steps = [...bieu_mau.querySelectorAll('.wizard-step')];
    let currentStep = 1;

    const updateBudgetHint = () => {
      const raw = budgetInp.value.trim().replaceAll('.', '');
      const people = Math.max(1, Number(peopleInp.value || 1));
      bieu_mau.querySelectorAll('[data-budget]').forEach((chip) => {
        chip.classList.toggle('is-selected', raw === chip.dataset.budget);
      });
      if (/^[0-9]+$/.test(raw) && BigInt(raw) > 0n) {
        const daily = Math.floor(Number(raw) / 7);
        budgetHint.textContent = `Tương đương tối đa ~${new Intl.NumberFormat('vi-VN').format(daily)} VNĐ / ngày cho ${people} người.`;
      } else {
        budgetHint.textContent = 'Chọn nhanh một mức phía trên hoặc tự nhập ngân sách tuần.';
      }
    };

    if (trang.ho_so.nganSachTuan != null) {
      budgetInp.value = new Intl.NumberFormat('vi-VN').format(
        BigInt(trang.ho_so.nganSachTuan.split('.')[0]),
      );
    }
    updateBudgetHint();
    budgetInp.addEventListener('input', updateBudgetHint);
    peopleInp.addEventListener('input', updateBudgetHint);
    bieu_mau.querySelector('.wizard-step-dec').onclick = () => {
      peopleInp.value = String(Math.max(1, Number(peopleInp.value || 1) - 1));
      updateBudgetHint();
    };
    bieu_mau.querySelector('.wizard-step-inc').onclick = () => {
      peopleInp.value = String(Math.min(20, Number(peopleInp.value || 1) + 1));
      updateBudgetHint();
    };
    bieu_mau.querySelectorAll('[data-budget]').forEach((nut) => {
      nut.onclick = () => {
        budgetInp.value = new Intl.NumberFormat('vi-VN').format(BigInt(nut.dataset.budget));
        updateBudgetHint();
      };
    });

    const goToStep = (nextIdx, dir = 'next') => {
      loi_phan_tu.textContent = '';
      currentStep = nextIdx;
      steps.forEach((sec) => {
        const idx = Number(sec.dataset.step);
        const active = idx === currentStep;
        sec.hidden = !active;
        sec.classList.remove('is-active', 'anim-next', 'anim-prev');
        if (active) {
          sec.classList.add('is-active', dir === 'prev' ? 'anim-prev' : 'anim-next');
        }
      });
      progressTrack.querySelectorAll('.wizard-seg').forEach((seg, i) => {
        seg.classList.toggle('is-filled', i < currentStep);
      });
      progressTrack.setAttribute('aria-valuenow', String(currentStep));
      stepCounter.textContent = `Bước ${currentStep} / ${steps.length}`;
      backBtn.hidden = currentStep === 1;
      skipBtn.hidden = currentStep < 4;
      skipBtn.textContent = currentStep === steps.length ? 'Bỏ qua & Lưu' : 'Bỏ qua';
      nextBtn.hidden = currentStep === steps.length;
      saveBtn.hidden = currentStep !== steps.length;
    };

    skipBtn.onclick = () => {
      skippedSteps.add(currentStep);
      if (currentStep === steps.length) {
        bieu_mau.requestSubmit();
      } else {
        goToStep(currentStep + 1, 'next');
      }
    };
    backBtn.onclick = () => {
      if (currentStep === 1) hop_thoai.close();
      else goToStep(currentStep - 1, 'prev');
    };
    nextBtn.onclick = () => {
      skippedSteps.delete(currentStep);
      if (currentStep === 1) {
        const goc_van_ban = budgetInp.value.trim();
        if (
          !goc_van_ban ||
          !/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(goc_van_ban) ||
          BigInt(goc_van_ban.replaceAll('.', '')) <= 0n
        ) {
          loi_phan_tu.textContent = 'Vui lòng nhập ngân sách tuần lớn hơn 0.';
          budgetInp.focus();
          return;
        }
        const nguoi = Number(peopleInp.value || 1);
        if (!Number.isInteger(nguoi) || nguoi < 1) {
          loi_phan_tu.textContent = 'Số người ăn phải là số nguyên từ 1 trở lên.';
          return;
        }
      } else if (currentStep === 2) {
        const checkedCount = bieu_mau.querySelectorAll('.quick-tools-list input:checked').length;
        if (!checkedCount) {
          loi_phan_tu.textContent = 'Vui lòng chọn ít nhất 1 dụng cụ nấu nướng.';
          return;
        }
      }
      goToStep(currentStep + 1, 'next');
    };

    hop_thoai.addEventListener('close', () => hop_thoai.remove());
    sap_xep_hop_thoai(hop_thoai, {
      size: 'wide',
    });
    trang.vung_chua.append(hop_thoai);
    hop_thoai.showModal();
    const cac_dung_cu_vung_chua = bieu_mau.querySelector('.quick-tools-list');
    const quickAvoidBox = bieu_mau.querySelector('.quick-avoid-groups');
    const quickAvoidMap = {
      diUng: new Map((trang.ho_so.diUng || []).map((x) => [x.maNguyenLieu, x])),
      khongMuonAn: new Map((trang.ho_so.khongMuonAn || []).map((x) => [x.maNguyenLieu, x])),
    };
    for (const [nhom, ten] of [
      ['diUng', 'Nguyên liệu gây dị ứng'],
      ['khongMuonAn', 'Nguyên liệu không muốn ăn'],
    ]) {
      const phan = document.createElement('section');
      phan.className = 'avoid-group';
      phan.innerHTML =
        '<h4></h4><div class="ingredient-chips"></div><label>Tìm nguyên liệu<input type="search" placeholder="Ví dụ: tôm, đậu phộng, hành…" autocomplete="off"></label><div class="ingredient-results"></div>';
      phan.querySelector('h4').textContent = ten;
      const cac_the_nho = phan.querySelector('.ingredient-chips');
      const cac_ket_qua = phan.querySelector('.ingredient-results');
      const o_tim = phan.querySelector('input');
      const ve_the = () => {
        cac_the_nho.replaceChildren();
        if (!quickAvoidMap[nhom].size) {
          cac_the_nho.textContent = 'Chưa khai báo.';
          return;
        }
        for (const [ma, muc] of quickAvoidMap[nhom]) {
          const the_nho = document.createElement('button');
          the_nho.type = 'button';
          the_nho.className = 'ingredient-chip';
          the_nho.textContent = `${muc.tenNguyenLieu} ×`;
          the_nho.setAttribute('aria-label', `Bỏ ${muc.tenNguyenLieu}`);
          the_nho.onclick = () => {
            quickAvoidMap[nhom].delete(ma);
            ve_the();
            cac_ket_qua.replaceChildren();
          };
          cac_the_nho.append(the_nho);
        }
      };
      ve_the();
      let thu_tu = 0;
      let bo_hen_gio;
      o_tim.oninput = () => {
        clearTimeout(bo_hen_gio);
        const truy_van = o_tim.value.trim();
        const version = ++thu_tu;
        if (!truy_van) {
          cac_ket_qua.replaceChildren();
          return;
        }
        bo_hen_gio = setTimeout(async () => {
          try {
            const cac_muc = await yeu_cau_du_lieu(
              `/catalog/ingredients?q=${encodeURIComponent(truy_van)}`,
            );
            if (!hop_thoai.isConnected || version !== thu_tu) return;
            cac_ket_qua.replaceChildren();
            if (!cac_muc.length) cac_ket_qua.textContent = 'Không tìm thấy nguyên liệu phù hợp.';
            for (const muc of cac_muc) {
              const tao_nut = document.createElement('button');
              tao_nut.type = 'button';
              tao_nut.className = 'auth-secondary';
              tao_nut.disabled = quickAvoidMap[nhom].has(muc.maNguyenLieu);
              tao_nut.textContent = muc.tenNguyenLieu + (tao_nut.disabled ? ' · Đã chọn' : '');
              tao_nut.onclick = () => {
                quickAvoidMap[nhom].set(muc.maNguyenLieu, muc);
                o_tim.value = '';
                cac_ket_qua.replaceChildren();
                ve_the();
              };
              cac_ket_qua.append(tao_nut);
            }
          } catch (loi) {
            if (hop_thoai.isConnected && version === thu_tu)
              cac_ket_qua.textContent = loi.message;
          }
        }, 180);
      };
      quickAvoidBox.append(phan);
    }
    let cac_dung_cu_danh_muc = [];
    try {
      cac_dung_cu_danh_muc = await yeu_cau_du_lieu('/catalog/tools');
      if (!hop_thoai.isConnected) return;
      cac_dung_cu_vung_chua.replaceChildren();
      for (const dung_cu of cac_dung_cu_danh_muc) {
        const nhan = document.createElement('label');
        nhan.className = 'auth-checkbox';
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.value = dung_cu.maDungCu;
        cb.dataset.toolName = dung_cu.tenDungCu.toLowerCase();
        cb.checked = trang.ho_so.dungCu.some((x) => x.maDungCu === dung_cu.maDungCu);
        nhan.append(cb, document.createTextNode(dung_cu.tenDungCu));
        cac_dung_cu_vung_chua.append(nhan);
      }
      bieu_mau.querySelectorAll('[data-tool-preset]').forEach((nut) => {
        nut.onclick = () => {
          const che_do = nut.dataset.toolPreset;
          cac_dung_cu_vung_chua.querySelectorAll('input[type=checkbox]').forEach((cb) => {
            const ten = cb.dataset.toolName || '';
            if (che_do === 'ricecooker') cb.checked = ten.includes('nồi cơm điện');
            else cb.checked = ten.includes('nồi') || ten.includes('chảo') || ten.includes('bếp');
          });
        };
      });
    } catch (loi) {
      cac_dung_cu_vung_chua.textContent = loi.message || 'Chưa tải được dụng cụ.';
    }
    bieu_mau.onsubmit = async (e) => {
      e.preventDefault();
      const loi_phan_tu = bieu_mau.querySelector('.editor-error');
      const goc_van_ban = budgetInp.value.trim();
      if (
        !goc_van_ban ||
        !/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(goc_van_ban) ||
        BigInt(goc_van_ban.replaceAll('.', '')) <= 0n
      ) {
        loi_phan_tu.textContent = 'Vui lòng nhập ngân sách tuần lớn hơn 0.';
        budgetInp.focus();
        return;
      }
      const nguoi = Number(bieu_mau.querySelector('[name=soNguoiAn]').value || 1);
      if (!Number.isInteger(nguoi) || nguoi < 1) {
        loi_phan_tu.textContent = 'Số người ăn phải là số nguyên từ 1 trở lên.';
        return;
      }
      const dungCu = [...cac_dung_cu_vung_chua.querySelectorAll('input:checked')].map((x) =>
        Number(x.value),
      );
      if (!dungCu.length) {
        const dt = cac_dung_cu_vung_chua.closest('details');
        if (dt) dt.open = true;
        goToStep(2, 'prev');
        loi_phan_tu.textContent = 'Vui lòng chọn ít nhất 1 dụng cụ nấu nướng.';
        return;
      }
      const cheDoAn = bieu_mau.querySelector('[name=cheDoAn]:checked')?.value || 'AN_MAN';
      const cac_nut = bieu_mau.querySelectorAll('button');
      cac_nut.forEach((b) => {
        b.disabled = true;
      });
      loi_phan_tu.textContent = 'Đang lưu cấu hình…';
      try {
        await yeu_cau_du_lieu('/profile/budget', {
          method: 'PUT',
          body: {
            nganSachTuan: goc_van_ban.replaceAll('.', ''),
            soNguoiAn: nguoi,
          },
          csrf: trang.phien.csrfToken,
        });
        const [kq_dung_cu, kq_che_do, kq_tranh] = await Promise.all([
          yeu_cau_du_lieu('/profile/tools', {
            method: 'PUT',
            body: {
              dungCu,
            },
            csrf: trang.phien.csrfToken,
          }),
          yeu_cau_du_lieu('/profile/diet', {
            method: 'PUT',
            body: {
              cheDoAn,
              ngayAnChay: trang.ho_so.ngayAnChay || [],
              ngayKhongAnChay: trang.ho_so.ngayKhongAnChay || [],
            },
            csrf: trang.phien.csrfToken,
          }),
          yeu_cau_du_lieu('/profile/avoid', {
            method: 'PUT',
            body: {
              diUng: [...quickAvoidMap.diUng.keys()],
              khongMuonAn: [...quickAvoidMap.khongMuonAn.keys()],
            },
            csrf: trang.phien.csrfToken,
          }),
        ]);
        const optionalTasks = [];
        let updatedGoal = trang.ho_so.mucTieuDinhDuong ?? null;
        let updatedRegion = trang.ho_so.heSoGiaKhuVuc ?? 1;
        const chosenGoal = bieu_mau.querySelector('[name=mucTieuDinhDuong]:checked')?.value || '';
        if (!skippedSteps.has(5) && chosenGoal) {
          updatedGoal = chosenGoal;
          optionalTasks.push(
            yeu_cau_du_lieu('/profile/nutrition', {
              method: 'PUT',
              body: {
                mucTieuDinhDuong: chosenGoal,
                mucTieuCaloNgay: trang.ho_so.mucTieuCaloNgay ?? null,
                doiTuongSuDung: trang.ho_so.doiTuongSuDung || 'SINH_VIEN',
                cheDoSucKhoe: trang.ho_so.cheDoSucKhoe || 'BINH_THUONG',
              },
              csrf: trang.phien.csrfToken,
            }).catch(() => null),
          );
        }
        const chosenRegion = bieu_mau.querySelector('[name=heSoGiaKhuVuc]:checked')?.value;
        if (!skippedSteps.has(6) && chosenRegion) {
          updatedRegion = Number(chosenRegion);
          optionalTasks.push(
            yeu_cau_du_lieu('/personal-prices/region', {
              method: 'PUT',
              body: { heSoGiaKhuVuc: updatedRegion },
              csrf: trang.phien.csrfToken,
            }).catch(() => null),
          );
        }
        const wantSeedBasics =
          !skippedSteps.has(7) &&
          bieu_mau.querySelector('[name=seedBasicSpices]:checked')?.value === 'yes';
        if (wantSeedBasics) {
          optionalTasks.push(
            yeu_cau_du_lieu('/pantry/seed-basics', {
              method: 'POST',
              csrf: trang.phien.csrfToken,
            }).catch(() => null),
          );
        }
        if (optionalTasks.length) await Promise.all(optionalTasks);
        const ho_so_moi = {
          ...kq_che_do,
          dungCu: kq_dung_cu.dungCu,
          diUng: kq_tranh.diUng,
          khongMuonAn: kq_tranh.khongMuonAn,
          mucTieuDinhDuong: updatedGoal,
          heSoGiaKhuVuc: updatedRegion,
          complete: Boolean(kq_che_do.nganSachTuan && kq_che_do.cheDoAn && kq_dung_cu.dungCu?.length),
        };
        hop_thoai.close();
        if (!trang.vung_chua.isConnected) return;
        await hien_thi_ho_so(trang.vung_chua, trang.phien, ho_so_moi);
        if (!trang.vung_chua.isConnected) return;
        if (dau_thiet_lap) {
          const tiep_theo = document.createElement('dialog');
          tiep_theo.className = 'profile-dialog pantry-setup-question';
          const tieu_de_tl = wantSeedBasics
            ? 'Đã thêm gia vị cơ bản! Nhà bạn còn sẵn đồ tươi nào không?'
            : 'Nhà bạn đang có sẵn thực phẩm nào không?';
          const mo_ta_tl = wantSeedBasics
            ? 'Ngoài gia vị vừa lưu, nếu phòng trọ có sẵn gạo, trứng, thịt, rau củ… hãy thêm vào Tủ lạnh để Comi tận dụng nấu trước.'
            : 'Nếu phòng trọ đã có sẵn gạo, trứng, thịt, rau củ… hãy thêm vào Tủ lạnh để Comi tận dụng nấu trước và chỉ tính tiền những thứ cần mua thêm.';
          tiep_theo.innerHTML = `<h2>${tieu_de_tl}</h2>
            <p>${mo_ta_tl}</p>
            <div class="editor-actions">
              <button type="button" class="auth-secondary" data-setup-no>Chưa có, lập thực đơn ngay</button>
              <button type="button" class="auth-primary" data-setup-yes>Có, thêm vào Tủ lạnh</button>
            </div>`;
          tiep_theo.querySelector('[data-setup-no]').onclick = () => {
            tiep_theo.close();
            window.location.hash = '#/menu?open=plan';
          };
          tiep_theo.querySelector('[data-setup-yes]').onclick = () => {
            tiep_theo.close();
            window.location.hash = '#/pantry?setup=1';
          };
          tiep_theo.addEventListener('close', () => tiep_theo.remove());
          sap_xep_hop_thoai(tiep_theo);
          trang.vung_chua.append(tiep_theo);
          tiep_theo.showModal();
          return;
        }
        hien_goi_y({
          title: 'Hồ sơ đã sẵn sàng!',
          body: 'Cấu hình đã được lưu. Bạn có thể cập nhật Tủ lạnh hoặc lập thực đơn ngay.',
          actions: [
            {
              label: 'Cập nhật Tủ lạnh',
              href: '#/pantry?setup=1',
            },
            {
              label: 'Lập thực đơn ngay',
              href: '#/menu?open=plan',
              primary: true,
            },
          ],
        });
      } catch (loi) {
        loi_phan_tu.textContent = loi.message || 'Chưa thể lưu hồ sơ. Vui lòng thử lại.';
        cac_nut.forEach((b) => {
          b.disabled = false;
        });
      }
    };
  };
  mo_bo_soan_thao = async (kind, tieu_de) => {
    const trang = this;
    const prior = ban_nhap('profile-editor').read(),
      dang_cho = prior?.meta?.kind === kind ? prior : null;
    let captureExtra = () => null,
      restoreExtra = () => {};
    if (!dang_cho) ban_nhap('profile-editor').clear();
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog';
    hop_thoai.innerHTML =
      '<form novalidate><h2 id="editor-title"></h2><div class="editor-fields"></div><p class="editor-error" role="alert" aria-live="polite"></p><div class="editor-actions"><button class="auth-secondary" type="button">Hủy</button><button class="auth-primary" type="submit">Lưu</button></div></form>';
    hop_thoai.setAttribute('aria-labelledby', 'editor-title');
    hop_thoai.querySelector('h2').textContent = editorTitles[kind];
    const bieu_mau = hop_thoai.querySelector('form');
    const cac_truong = hop_thoai.querySelector('.editor-fields');
    const danh_gia = hop_thoai.querySelector('.editor-error');
    let noi_dung_gui = () => ({});
    let ready = true;
    bieu_mau.querySelector('[type=button]').onclick = () => hop_thoai.close();
    hop_thoai.addEventListener('close', () => hop_thoai.remove());
    cac_truong.dataset.kind = kind;
    sap_xep_hop_thoai(hop_thoai, {
      size:
        kind === 'budget' ? 'compact' : kind === 'diet' || kind === 'avoid' ? 'wide' : 'regular',
    });
    trang.vung_chua.append(hop_thoai);
    hop_thoai.showModal();
    if (kind === 'budget') {
      cac_truong.innerHTML =
        '<label>Tổng ngân sách mỗi tuần (VNĐ)<input name="nganSachTuan" type="text" inputmode="numeric" autocomplete="off" placeholder="Nhập tổng số tiền"></label><label>Số người ăn<input name="soNguoiAn" type="number" min="1" step="1" inputmode="numeric"></label>';
      cac_truong.querySelector('[name=soNguoiAn]').value = trang.ho_so.soNguoiAn || 1;
      cac_truong.querySelector('input').value =
        trang.ho_so.nganSachTuan == null
          ? ''
          : new Intl.NumberFormat('vi-VN').format(BigInt(trang.ho_so.nganSachTuan.split('.')[0]));
      const hang_ngay_goi_y = document.createElement('p');
      hang_ngay_goi_y.className = 'auth-copy budget-daily-note';
      hang_ngay_goi_y.setAttribute('role', 'status');
      cac_truong.append(hang_ngay_goi_y);
      const hien_hang_ngay = () => {
        const van_ban = cac_truong.querySelector('input').value.trim();
        const hop_le = /^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(van_ban);
        const nguoi = cac_truong.querySelector('[name=soNguoiAn]').value;
        const hop_le_nguoi =
          /^[0-9]+$/.test(nguoi) && BigInt(nguoi) >= 1n && BigInt(nguoi) <= 2147483647n;
        if (hop_le && BigInt(van_ban.replaceAll('.', '')) > 0n && hop_le_nguoi) {
          const gioi_han = document.createElement('strong');
          gioi_han.textContent = `Mỗi ngày tối đa ${dinh_dang_tien_ngay(van_ban.replaceAll('.', ''))}`;
          const chi_tiet = document.createElement('span');
          chi_tiet.textContent =
            BigInt(nguoi) === 1n
              ? 'Mỗi món được tính cho 1 khẩu phần.'
              : `Mức này áp dụng cho cả ${nguoi} người. Mỗi món được tính đủ ${nguoi} khẩu phần.`;
          hang_ngay_goi_y.replaceChildren(gioi_han, chi_tiet);
        } else {
          hang_ngay_goi_y.textContent = 'Nhập tổng ngân sách và số người ăn (ít nhất 1).';
        }
      };
      cac_truong
        .querySelectorAll('input')
        .forEach((o_nhap) => o_nhap.addEventListener('input', hien_hang_ngay));
      hien_hang_ngay();
      noi_dung_gui = () => {
        const van_ban = cac_truong.querySelector('input').value.trim();
        if (!van_ban) {
          cac_truong.querySelector('input').focus();
          throw new Error('Vui lòng nhập ngân sách mua thực phẩm.');
        }
        if (
          !/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(van_ban) ||
          BigInt(van_ban.replaceAll('.', '')) <= 0n
        )
          throw new Error('Ngân sách phải là số lớn hơn 0');
        const nguoi = cac_truong.querySelector('[name=soNguoiAn]').value;
        if (!/^[0-9]+$/.test(nguoi) || BigInt(nguoi) < 1n || BigInt(nguoi) > 2147483647n)
          throw new Error('Số người ăn phải là số nguyên từ 1 đến 2.147.483.647.');
        return {
          nganSachTuan: van_ban.replaceAll('.', ''),
          soNguoiAn: Number(nguoi),
        };
      };
    } else if (kind === 'tools') {
      ready = false;
      cac_truong.textContent = 'Đang tải danh mục dụng cụ…';
      bieu_mau.querySelector('[type=submit]').disabled = true;
      try {
        const danh_muc = await yeu_cau_du_lieu('/catalog/tools');
        if (!hop_thoai.isConnected) return;
        cac_truong.innerHTML = '<p>Chọn ít nhất một dụng cụ bạn hiện có.</p>';
        if (!danh_muc.length) {
          cac_truong.append('Chưa có danh mục dụng cụ.');
        }
        for (const dung_cu of danh_muc) {
          const nhan = document.createElement('label');
          nhan.className = 'auth-checkbox';
          const o_danh_dau = document.createElement('input');
          o_danh_dau.type = 'checkbox';
          o_danh_dau.value = dung_cu.maDungCu;
          o_danh_dau.checked = trang.ho_so.dungCu.some((x) => x.maDungCu === dung_cu.maDungCu);
          nhan.append(o_danh_dau, document.createTextNode(dung_cu.tenDungCu));
          cac_truong.append(nhan);
        }
        ready = danh_muc.length > 0;
        bieu_mau.querySelector('[type=submit]').disabled = !ready;
      } catch (loi) {
        danh_gia.textContent =
          loi.status === 401 ? loi.message : 'Chưa thể tải danh sách dụng cụ. Vui lòng thử lại';
        const thu_lai = document.createElement('button');
        thu_lai.type = 'button';
        thu_lai.className = 'auth-secondary';
        thu_lai.textContent = 'Thử lại';
        thu_lai.onclick = () => {
          hop_thoai.close();
          trang.mo_bo_soan_thao(kind, tieu_de);
        };
        cac_truong.replaceChildren(thu_lai);
      }
      noi_dung_gui = () => {
        const dungCu = [...cac_truong.querySelectorAll('input:checked')].map((x) =>
          Number(x.value),
        );
        if (!dungCu.length) throw new Error('Vui lòng chọn ít nhất một dụng cụ nấu nướng.');
        return {
          dungCu,
        };
      };
    } else if (kind === 'diet') {
      cac_truong.innerHTML =
        '<div class="diet-intro"><h3 class="diet-section-title">Chế độ ăn của bạn</h3><p>Chọn cách ăn để Comi gợi ý món phù hợp với bạn.</p></div>';
      const chosenDates = new Set(trang.ho_so.ngayAnChay);
      const excludedDates = new Set(trang.ho_so.ngayKhongAnChay || []);
      captureExtra = () => ({
        days: [...chosenDates],
        excluded: [...excludedDates],
      });
      if (dang_cho?.extra) {
        chosenDates.clear();
        excludedDates.clear();
        for (const d of dang_cho.extra.days || []) chosenDates.add(d);
        for (const d of dang_cho.extra.excluded || []) excludedDates.add(d);
      }
      const lich = document.createElement('section');
      lich.className = 'diet-calendar';
      lich.innerHTML =
        '<h3 class="diet-section-title">Lịch ăn chay</h3><label>Chọn ngày trong tuần<input type="date" class="week-picker"></label><p class="calendar-status" role="status"></p><p class="calendar-guide">Tích chọn những ngày bạn muốn ăn chay. Mùng 1 và 15 âm lịch được chọn sẵn; bạn có thể bỏ chọn.</p><div class="calendar-days"></div>';
      let lich_thu_tu = 0;
      async function tai_tuan(ngay_bat_dau = '') {
        const version = ++lich_thu_tu;
        const trang_thai = lich.querySelector('.calendar-status');
        trang_thai.textContent = 'Đang tải lịch…';
        lich.querySelector('.calendar-days').replaceChildren();
        try {
          const du_lieu = await yeu_cau_du_lieu(
            `/calendar/week${ngay_bat_dau ? `?start=${encodeURIComponent(ngay_bat_dau)}` : ''}`,
          );
          if (!hop_thoai.isConnected || version !== lich_thu_tu) return;
          lich.querySelector('.week-picker').value = du_lieu.start;
          trang_thai.textContent = `Tuần từ ${du_lieu.start.split('-').reverse().join('/')} — Lịch Việt Nam (UTC+7)`;
          for (const ngay of du_lieu.days) {
            const nhan = document.createElement('label');
            nhan.className = 'calendar-day';
            const o_danh_dau = document.createElement('input');
            o_danh_dau.type = 'checkbox';
            o_danh_dau.value = ngay.date;
            o_danh_dau.checked = excludedDates.has(ngay.date)
              ? false
              : chosenDates.has(ngay.date) ||
                Boolean(ngay.lunar && [1, 15].includes(ngay.lunar.day));
            const duong_lich = document.createElement('span');
            duong_lich.textContent = new Intl.DateTimeFormat('vi-VN', {
              weekday: 'short',
              day: '2-digit',
              month: '2-digit',
              timeZone: 'UTC',
            }).format(new Date(`${ngay.date}T00:00:00Z`));
            const am_lich = document.createElement('small');
            am_lich.textContent = ngay.lunar
              ? `Âm: ${ngay.lunar.day}/${ngay.lunar.month}${ngay.lunar.leap ? ' nhuận' : ''}`
              : 'Âm lịch ngoài miền hỗ trợ';
            o_danh_dau.onchange = () => {
              if (o_danh_dau.checked) {
                chosenDates.add(ngay.date);
                excludedDates.delete(ngay.date);
              } else {
                chosenDates.delete(ngay.date);
                excludedDates.add(ngay.date);
              }
            };
            nhan.append(o_danh_dau, duong_lich, am_lich);
            lich.querySelector('.calendar-days').append(nhan);
          }
        } catch (loi) {
          if (version === lich_thu_tu) trang_thai.textContent = loi.message;
        }
      }
      lich.querySelector('.week-picker').onchange = (su_kien) => {
        if (su_kien.target.value) tai_tuan(su_kien.target.value);
      };
      cai_dat_chon_ngay(lich.querySelector('.week-picker'));
      const che_do_an_cac_lua_chon = document.createElement('div');
      che_do_an_cac_lua_chon.className = 'diet-options';
      for (const [code, ten] of Object.entries(che_do_an_cac_ten)) {
        const nhan = document.createElement('label');
        nhan.className = 'auth-checkbox';
        const radio = document.createElement('input');
        radio.type = 'radio';
        radio.name = 'cheDoAn';
        radio.value = code;
        radio.checked = trang.ho_so.cheDoAn === code;
        radio.onchange = () => {
          lich.hidden = code !== 'CHAY_LINH_HOAT';
          if (!lich.hidden) tai_tuan(lich.querySelector('.week-picker').value);
        };
        nhan.append(radio, document.createTextNode(ten));
        che_do_an_cac_lua_chon.append(nhan);
      }
      cac_truong.append(che_do_an_cac_lua_chon, lich);
      lich.hidden = trang.ho_so.cheDoAn !== 'CHAY_LINH_HOAT';
      if (!lich.hidden) tai_tuan(trang.ho_so.ngayAnChay[0] || '');
      noi_dung_gui = () => {
        const da_chon = cac_truong.querySelector('input[name="cheDoAn"]:checked');
        if (!da_chon) throw new Error('Vui lòng chọn chế độ ăn.');
        return {
          cheDoAn: da_chon.value,
          ngayAnChay: da_chon.value === 'CHAY_LINH_HOAT' ? [...chosenDates].sort() : [],
          ngayKhongAnChay: da_chon.value === 'CHAY_LINH_HOAT' ? [...excludedDates].sort() : [],
        };
      };
    } else {
      const da_chon = {
        diUng: new Map(trang.ho_so.diUng.map((x) => [x.maNguyenLieu, x])),
        khongMuonAn: new Map(trang.ho_so.khongMuonAn.map((x) => [x.maNguyenLieu, x])),
      };
      if (dang_cho?.extra)
        for (const nhom of ['diUng', 'khongMuonAn'])
          da_chon[nhom] = new Map(dang_cho.extra[nhom] || []);
      captureExtra = () => ({
        diUng: [...da_chon.diUng],
        khongMuonAn: [...da_chon.khongMuonAn],
      });
      for (const [nhom, ten] of [
        ['diUng', 'Nguyên liệu gây dị ứng'],
        ['khongMuonAn', 'Nguyên liệu không muốn ăn'],
      ]) {
        const phan = document.createElement('section');
        phan.className = 'avoid-group';
        phan.innerHTML =
          '<h3></h3><div class="ingredient-chips"></div><label>Tìm nguyên liệu<input type="search" placeholder="Nhập tên nguyên liệu" autocomplete="off"></label><div class="ingredient-results"></div>';
        phan.querySelector('h3').textContent = ten;
        phan.dataset.group = nhom;
        const cac_the_nho = phan.querySelector('.ingredient-chips');
        const cac_ket_qua = phan.querySelector('.ingredient-results');
        function hien_thi_cac_the_nho() {
          cac_the_nho.replaceChildren();
          if (!da_chon[nhom].size) cac_the_nho.textContent = 'Chưa khai báo nguyên liệu cần tránh.';
          for (const [ma, muc] of da_chon[nhom]) {
            const the_nho = document.createElement('button');
            the_nho.type = 'button';
            the_nho.className = 'ingredient-chip';
            the_nho.textContent = `${muc.tenNguyenLieu} ×`;
            the_nho.setAttribute('aria-label', `Bỏ ${muc.tenNguyenLieu}`);
            the_nho.onclick = () => {
              da_chon[nhom].delete(ma);
              hien_thi_cac_the_nho();
              cac_ket_qua.replaceChildren();
            };
            cac_the_nho.append(the_nho);
          }
        }
        hien_thi_cac_the_nho();
        let thu_tu = 0;
        let bo_hen_gio;
        phan.querySelector('input').oninput = () => {
          clearTimeout(bo_hen_gio);
          const truy_van = phan.querySelector('input').value.trim();
          const version = ++thu_tu;
          if (!truy_van) {
            cac_ket_qua.replaceChildren();
            return;
          }
          bo_hen_gio = setTimeout(async () => {
            try {
              const cac_muc = await yeu_cau_du_lieu(
                `/catalog/ingredients?q=${encodeURIComponent(truy_van)}`,
              );
              if (!hop_thoai.isConnected || version !== thu_tu) return;
              cac_ket_qua.replaceChildren();
              if (!cac_muc.length) cac_ket_qua.textContent = 'Không tìm thấy nguyên liệu phù hợp.';
              for (const muc of cac_muc) {
                const tao_nut = document.createElement('button');
                tao_nut.type = 'button';
                tao_nut.className = 'auth-secondary';
                tao_nut.disabled = da_chon[nhom].has(muc.maNguyenLieu);
                tao_nut.textContent = muc.tenNguyenLieu + (tao_nut.disabled ? ' · Đã chọn' : '');
                tao_nut.onclick = () => {
                  da_chon[nhom].set(muc.maNguyenLieu, muc);
                  phan.querySelector('input').value = '';
                  cac_ket_qua.replaceChildren();
                  hien_thi_cac_the_nho();
                };
                cac_ket_qua.append(tao_nut);
              }
            } catch (loi) {
              if (version === thu_tu) cac_ket_qua.textContent = loi.message;
            }
          }, 200);
        };
        cac_truong.append(phan);
      }
      noi_dung_gui = () => ({
        diUng: [...da_chon.diUng.keys()],
        khongMuonAn: [...da_chon.khongMuonAn.keys()],
      });
    }
    const da_luu_ban_nhap = gan_ban_nhap(bieu_mau, 'profile-editor', {
      meta: {
        kind,
      },
      extra: captureExtra,
      restoreExtra,
    });
    hop_thoai.addEventListener('close', () => da_luu_ban_nhap.clear());
    bieu_mau.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      if (!ready) return;
      let du_lieu;
      try {
        du_lieu = noi_dung_gui();
      } catch (loi) {
        danh_gia.textContent = loi.message;
        return;
      }
      const cac_nut = bieu_mau.querySelectorAll('.editor-actions button, .student-dialog-close');
      cac_nut.forEach((x) => {
        x.disabled = true;
      });
      bieu_mau.querySelector('[type=submit]').textContent = 'Đang lưu…';
      danh_gia.textContent = 'Đang lưu…';
      const closing = (su_kien) => su_kien.preventDefault();
      hop_thoai.addEventListener('cancel', closing);
      try {
        await yeu_cau_du_lieu(`/profile/${kind}`, {
          method: 'PUT',
          body: du_lieu,
          csrf: trang.phien.csrfToken,
        });
        da_luu_ban_nhap.clear();
        hop_thoai.close();
        await hien_thi_ho_so(trang.vung_chua, trang.phien);
        const da_luu_danh_gia = trang.vung_chua.querySelector('#profile-feedback');
        if (trang.vung_chua.isConnected && da_luu_danh_gia) {
          const thong_bao = document.createElement('span');
          thong_bao.textContent = savedMessages[kind];
          const dong = document.createElement('button');
          dong.type = 'button';
          dong.className = 'profile-toast-close';
          dong.setAttribute('aria-label', 'Đóng thông báo');
          dong.textContent = '×';
          dong.onclick = () => da_luu_danh_gia.replaceChildren();
          da_luu_danh_gia.replaceChildren(thong_bao, dong);
          setTimeout(() => {
            if (da_luu_danh_gia.firstElementChild === thong_bao) da_luu_danh_gia.replaceChildren();
          }, 6000);
        }
      } catch (loi) {
        danh_gia.textContent =
          loi.status === 0 || loi.status >= 500 ? saveErrors[kind] : loi.message;
        if (loi.status === 422 && kind === 'tools')
          danh_gia.textContent =
            'Danh sách dụng cụ đã thay đổi. Vui lòng tải lại và kiểm tra lựa chọn';
        if (loi.status === 422 && kind === 'avoid')
          danh_gia.textContent = 'Danh sách nguyên liệu không hợp lệ. Vui lòng kiểm tra lại.';
        bieu_mau.querySelector('[type=submit]').textContent = 'Lưu';
        cac_nut.forEach((x) => {
          x.disabled = false;
        });
      } finally {
        hop_thoai.removeEventListener('cancel', closing);
      }
    };
  };
}
function hien_thi_ho_so(...tham_so) {
  return new TrangHoSo(...tham_so).khoi_tao();
}
export { hien_thi_ho_so };
