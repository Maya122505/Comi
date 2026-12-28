import {
  sap_xep_hop_thoai,
  dinh_dang_so_luong,
} from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import {
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
  thay_duong_dan,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { ban_nhap, gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import { cai_dat_lua_chon } from '../../dung_chung/bieu_mau/o_lua_chon.js?v=20261224-hero-contrast-fix';
import { cai_dat_chon_ngay } from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { duong_dan_anh_an_toan } from '../../dung_chung/van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import { tao_phan_tu } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const cac_bua_an = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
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
function tao_nut(van_ban, hanh_dong, primary = false) {
  const phan_tu = tao_phan_tu('button', van_ban, primary ? 'auth-primary' : 'auth-secondary');
  phan_tu.type = 'button';
  phan_tu.onclick = hanh_dong;
  return phan_tu;
}
function o_nhap(nhan, loai, ten) {
  const khung = tao_phan_tu('label', nhan);
  const phan_tu = document.createElement('input');
  phan_tu.type = loai;
  phan_tu.name = ten;
  phan_tu.required = true;
  phan_tu.addEventListener('input', () => phan_tu.setCustomValidity(''));
  phan_tu.addEventListener('invalid', () => {
    phan_tu.setCustomValidity('');
    if (ten === 'tenDot' && !phan_tu.value.trim())
      phan_tu.setCustomValidity('Vui lòng nhập tên đợt mua.');
    else if (ten === 'tongThucChi')
      phan_tu.setCustomValidity(
        phan_tu.validity.badInput ||
          phan_tu.validity.rangeUnderflow ||
          phan_tu.validity.stepMismatch
          ? 'Tổng tiền phải là số nguyên lớn hơn hoặc bằng 0.'
          : 'Vui lòng nhập tổng tiền thực tế của đợt mua.',
      );
    else if (ten === 'ngayMuaThucTe')
      phan_tu.setCustomValidity(
        phan_tu.validity.valueMissing
          ? 'Vui lòng chọn ngày mua thực tế.'
          : 'Ngày mua thực tế không hợp lệ.',
      );
    else if (phan_tu.validity.valueMissing)
      phan_tu.setCustomValidity(`Vui lòng nhập ${nhan.toLocaleLowerCase('vi')}.`);
  });
  khung.append(phan_tu);
  if (loai === 'date') cai_dat_chon_ngay(phan_tu);
  return [khung, phan_tu];
}
const vietnamToday = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
const dau_tuan_viet_nam = () => {
  const ngay = new Date(`${vietnamToday()}T00:00:00Z`);
  ngay.setUTCDate(ngay.getUTCDate() - ((ngay.getUTCDay() + 6) % 7));
  return ngay.toISOString().slice(0, 10);
};
const tuan_da_khoa = (start) => Boolean(start && start < dau_tuan_viet_nam());
const chi_tieu_pham_vi = (dot_ma) => `shopping-actual-${dot_ma}`;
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
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangDiCho extends TrangCoSo {
  constructor(vung_chua, tham_so = new URLSearchParams(), phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.tham_so = tham_so;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.phien = undefined;
    trang.du_lieu = undefined;
    trang.thu_tu = 0;
    trang.remindedBatches = new Set();
    trang.tuan_da_khoa = false;
    trang.kho_nguyen_lieu_thong_bao_noi = undefined;
    trang.vung_chua.textContent = 'Đang tải danh sách đi chợ…';
    try {
      trang.phien = trang.phien_da_xac_minh ?? (await yeu_cau_xac_thuc('me'));
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.vung_chua.replaceChildren(tao_phan_tu('p', loi.message, 'auth-copy'));
      const lien_ket = tao_phan_tu('a', 'Đăng nhập tại Hồ sơ', 'soft-link');
      lien_ket.href = '#/profile';
      trang.vung_chua.append(lien_ket);
      return;
    }
    if (!trang.vung_chua.isConnected) return;
    trang.vung_chua.innerHTML =
      '<section class="card menu-toolbar shopping-topbar"><div class="shopping-week-controls"><label>Chọn tuần<input type="date" id="shopping-week" aria-label="Chọn ngày để xem các đợt đi chợ trong tuần"></label></div><button type="button" class="auth-primary" id="shopping-create">Tạo chuyến đi chợ</button></section><p id="shopping-message" class="workspace-notice" role="status" aria-live="polite"></p><div class="shopping-layout"><aside class="card shopping-batch-sidebar" aria-labelledby="shopping-batches-title" hidden><h2 id="shopping-batches-title">Các chuyến đi chợ</h2><p id="shopping-batch-count" class="auth-copy"></p><div class="shopping-batch-mobile"><span id="shopping-batch-label">Chọn chuyến đi chợ</span><select id="shopping-batch-select" aria-label="Chọn chuyến đi chợ"></select></div><div id="shopping-batches"></div></aside><div id="shopping-body"></div></div>';
    trang.bo_chon = trang.vung_chua.querySelector('#shopping-week');
    trang.noi_dung = trang.vung_chua.querySelector('#shopping-body');
    trang.thong_bao = trang.vung_chua.querySelector('#shopping-message');
    trang.tao = trang.vung_chua.querySelector('#shopping-create');
    trang.tuan_an_ngoai_ghi_chu = tao_phan_tu('p', undefined, 'shopping-week-eatout');
    trang.tuan_an_ngoai_ghi_chu.hidden = true;
    trang.vung_chua.querySelector('.shopping-week-controls').append(trang.tuan_an_ngoai_ghi_chu);
    trang.dot_bo_chon = trang.vung_chua.querySelector('.shopping-batch-sidebar');
    trang.dot_bo_chon.classList.remove('card');
    trang.mobileBatchPicker = trang.vung_chua.querySelector('.shopping-batch-mobile');
    trang.vung_chua.querySelector('.shopping-topbar').insertBefore(trang.dot_bo_chon, trang.tao);
    trang.batchChoices = trang.vung_chua.querySelector('#shopping-batch-select');
    trang.api = (duong_dan, phuong_thuc = 'GET', noi_dung_gui) =>
      yeu_cau_du_lieu(`/shopping${duong_dan}`, {
        method: phuong_thuc,
        body: noi_dung_gui,
        csrf: trang.phien.csrfToken,
      });
    trang.dong_bo_dot_bo_chon_nhan = () => {
      const trigger = trang.batchChoices
        .closest('.custom-select-wrapper')
        ?.querySelector('.custom-select-trigger');
      if (!trigger) return;
      const da_chon = trang.batchChoices.selectedOptions[0]?.textContent?.trim();
      trigger.setAttribute(
        'aria-label',
        da_chon ? `Chọn chuyến đi chợ: ${da_chon}` : 'Chọn chuyến đi chợ',
      );
    };
    trang.nguoi_so_luong = 1;
    yeu_cau_du_lieu('/profile')
      .then((p) => {
        if (p?.soNguoiAn) trang.nguoi_so_luong = Math.max(1, Number(p.soNguoiAn) || 1);
      })
      .catch(() => {});
    trang.bo_chon.onchange = () => trang.tai(trang.bo_chon.value);
    trang.tao.onclick = trang.tao_hop_thoai;
    trang.batchChoices.onchange = (su_kien) =>
      trang.chi_tiet(su_kien.target.value === 'ALL' ? 'ALL' : Number(su_kien.target.value));
    trang.batchChoices.addEventListener('change', trang.dong_bo_dot_bo_chon_nhan);
    cai_dat_lua_chon(trang.batchChoices);
    cai_dat_chon_ngay(trang.bo_chon);
    trang.truoc_do = ban_nhap('shopping-view').read();
    trang.ngay_bat_dau = trang.tham_so.get('start');
    trang.dot = Number(trang.tham_so.get('batch'));
    if (
      /^\d{4}-\d{2}-\d{2}$/.test(trang.ngay_bat_dau ?? '') &&
      Number.isSafeInteger(trang.dot) &&
      trang.dot > 0
    )
      await trang.tai(trang.ngay_bat_dau, trang.dot, true);
    else await trang.tai(trang.truoc_do?.start || '', trang.truoc_do?.batchId || null);
  }
  nhac_kho_nguyen_lieu = (dot) => {
    const trang = this;
    if (
      dot.maDotMua === 'ALL' ||
      dot.tongThucChi != null ||
      trang.remindedBatches.has(dot.maDotMua)
    )
      return;
    if (!dot.ingredients.some((muc) => muc.trongTuLanh && !muc.daCoSan && !muc.daMua)) return;
    trang.remindedBatches.add(dot.maDotMua);
    trang.kho_nguyen_lieu_thong_bao_noi?.remove();
    const thong_bao_noi = tao_phan_tu(
      'div',
      'Nếu nguyên liệu trong Tủ lạnh đã đủ cho chuyến này, chọn “Đã có đủ”.',
      'comi-toast shopping-pantry-toast',
    );
    thong_bao_noi.setAttribute('role', 'status');
    trang.vung_chua.append(thong_bao_noi);
    trang.kho_nguyen_lieu_thong_bao_noi = thong_bao_noi;
    setTimeout(() => thong_bao_noi.remove(), 6000);
  };
  tai = async (ngay_bat_dau = '', da_chon_ma = null, recordExpense = false) => {
    const trang = this;
    trang.kho_nguyen_lieu_thong_bao_noi?.remove();
    trang.tuan_an_ngoai_ghi_chu.hidden = true;
    trang.tuan_an_ngoai_ghi_chu.replaceChildren();
    const yeu_cau = ++trang.thu_tu;
    trang.du_lieu = null;
    trang.tao.disabled = true;
    trang.noi_dung.textContent = 'Đang tải…';
    trang.thong_bao.textContent = '';
    trang.vung_chua.querySelector('#shopping-batches').replaceChildren();
    trang.vung_chua.querySelector('.shopping-batch-sidebar').hidden = true;
    trang.vung_chua.querySelector('.shopping-layout').classList.remove('has-batches');
    try {
      const tiep_theo = await trang.api(
        `/week${ngay_bat_dau ? `?start=${encodeURIComponent(ngay_bat_dau)}` : ''}`,
      );
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.du_lieu = tiep_theo;
      trang.tuan_da_khoa = tuan_da_khoa(trang.du_lieu.start);
      trang.bo_chon.value = trang.du_lieu.start;
      if (trang.tuan_da_khoa)
        trang.thong_bao.textContent = 'Tuần đã kết thúc và đang ở chế độ chỉ xem.';
      const tuan_an_ngoai = BigInt(String(trang.du_lieu.eatOutTotal || '0').split('.')[0]);
      if (tuan_an_ngoai > 0n) {
        const lien_ket = tao_phan_tu('a', 'Xem');
        lien_ket.href = '#/menu';
        lien_ket.setAttribute('aria-label', 'Xem khoản ăn ngoài trong Thực đơn');
        trang.tuan_an_ngoai_ghi_chu.append(
          tao_phan_tu('span', `Ăn ngoài tuần này: ${dinh_dang_tien(tuan_an_ngoai.toString())}`),
          lien_ket,
        );
        trang.tuan_an_ngoai_ghi_chu.hidden = false;
      }
      ban_nhap('shopping-view').write({
        start: trang.du_lieu.start,
        batchId: da_chon_ma,
      });
      trang.hien_thi_danh_sach();
      if (da_chon_ma === 'ALL' && trang.du_lieu.batches.length >= 2) {
        await trang.chi_tiet('ALL', false);
      } else {
        const da_chon = trang.du_lieu.batches.find((b) => b.maDotMua === da_chon_ma);
        if (trang.du_lieu.batches.length)
          await trang.chi_tiet(
            da_chon?.maDotMua ?? trang.du_lieu.batches[0].maDotMua,
            Boolean(da_chon && recordExpense),
          );
        if (recordExpense && !da_chon)
          trang.thong_bao.textContent = 'Không tìm thấy đợt mua trong tuần đã chọn.';
      }
      const dang_cho = ban_nhap('shopping-create').read();
      if (
        trang.du_lieu.plan &&
        !trang.tuan_da_khoa &&
        dang_cho?.meta &&
        dang_cho.meta.plan === trang.du_lieu.plan.maThucDon &&
        dang_cho.meta.start === trang.du_lieu.start &&
        !trang.vung_chua.querySelector('dialog[open]')
      )
        trang.tao_hop_thoai();
    } catch (loi) {
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.noi_dung.replaceChildren(tao_phan_tu('p', loi.message));
      trang.noi_dung.append(
        tao_nut('Thử lại', () => trang.tai(ngay_bat_dau, da_chon_ma, recordExpense)),
      );
    }
  };
  hien_thi_danh_sach = () => {
    const trang = this;
    const danh_sach = trang.vung_chua.querySelector('#shopping-batches');
    trang.dot_bo_chon.insertBefore(trang.mobileBatchPicker, danh_sach);
    trang.noi_dung.replaceChildren();
    trang.tao.disabled =
      trang.tuan_da_khoa || !trang.du_lieu.plan || !trang.du_lieu.unallocatedMeals.length;
    danh_sach.replaceChildren();
    const tao_lua_chon = trang.vung_chua.querySelector('#shopping-batch-select');
    tao_lua_chon.replaceChildren();
    const co_cac_dot = trang.du_lieu.batches.length > 0;
    trang.vung_chua.querySelector('.shopping-batch-sidebar').hidden = !co_cac_dot;
    trang.vung_chua.querySelector('.shopping-layout').classList.toggle('has-batches', co_cac_dot);
    trang.vung_chua.querySelector('#shopping-batch-count').textContent =
      `${trang.du_lieu.batches.length} đợt trong tuần`;
    if (!trang.du_lieu.plan) {
      const the = tao_phan_tu('section', undefined, 'card shopping-empty');
      the.append(
        tao_phan_tu('h2', 'Chưa có thực đơn cho tuần này'),
        tao_phan_tu('p', 'Lưu thực đơn trước để Comi biết các bữa cần mua nguyên liệu.'),
      );
      const lien_ket = tao_phan_tu('a', 'Mở Thực đơn', 'soft-link');
      lien_ket.href = '#/menu';
      the.append(lien_ket);
      trang.noi_dung.append(the);
      return;
    }
    if (!co_cac_dot) {
      const rong = tao_phan_tu('section', undefined, 'card shopping-empty');
      const goi_y = trang.tao.disabled
        ? 'Tuần này chưa có bữa tự nấu cần mua nguyên liệu.'
        : 'Tạo chuyến đi chợ để gom nguyên liệu theo bữa.';
      rong.append(tao_phan_tu('h2', 'Chưa có chuyến đi chợ'), tao_phan_tu('p', goi_y));
      trang.noi_dung.append(rong);
    }
    if (trang.du_lieu.batches.length >= 2) {
      const tat_ca_lua_chon = tao_phan_tu('option', 'Tất cả các đợt');
      tat_ca_lua_chon.value = 'ALL';
      tao_lua_chon.append(tat_ca_lua_chon);
      const tat_ca_the = tao_phan_tu('article', undefined, 'shopping-batch-option');
      tat_ca_the.dataset.batchId = 'ALL';
      const tat_ca_nut = tao_nut('Tất cả các đợt', () => trang.chi_tiet('ALL'));
      tat_ca_nut.setAttribute('aria-pressed', 'false');
      tat_ca_nut.classList.add('shopping-batch-select-row');
      tat_ca_the.append(tat_ca_nut);
      danh_sach.append(tat_ca_the);
    }
    for (const dot of trang.du_lieu.batches) {
      const lua_chon = tao_phan_tu('option', displayBatchName(dot.tenDot));
      lua_chon.value = dot.maDotMua;
      tao_lua_chon.append(lua_chon);
      const the = tao_phan_tu('article', undefined, 'shopping-batch-option');
      the.dataset.batchId = dot.maDotMua;
      const o_chon = tao_nut(displayBatchName(dot.tenDot), () => trang.chi_tiet(dot.maDotMua));
      o_chon.setAttribute('aria-pressed', 'false');
      o_chon.classList.add('shopping-batch-select-row');
      the.append(o_chon);
      danh_sach.append(the);
    }
    tao_lua_chon._customSync?.();
    trang.dong_bo_dot_bo_chon_nhan();
  };
  hop_thoai = (tieu_de) => {
    const trang = this;
    const phan_tu = tao_phan_tu('dialog', undefined, 'profile-dialog');
    const bieu_mau = document.createElement('form');
    bieu_mau.noValidate = true;
    const danh_gia = tao_phan_tu('p', undefined, 'planning-error');
    danh_gia.setAttribute('role', 'alert');
    bieu_mau.append(tao_phan_tu('h2', tieu_de));
    phan_tu.append(bieu_mau);
    trang.vung_chua.append(phan_tu);
    phan_tu.addEventListener('close', () => phan_tu.remove());
    const cac_thao_tac = tao_phan_tu('div', undefined, 'editor-actions');
    const cancel = tao_nut('Hủy', () => phan_tu.close());
    const luu = tao_phan_tu('button', 'Lưu', 'auth-primary');
    luu.type = 'submit';
    cac_thao_tac.append(cancel, luu);
    phan_tu.addEventListener('cancel', (su_kien) => {
      if (luu.disabled) su_kien.preventDefault();
    });
    bieu_mau.append(danh_gia, cac_thao_tac);
    const noi_dung = sap_xep_hop_thoai(phan_tu);
    const dong = bieu_mau.querySelector('.student-dialog-close');
    return {
      el: phan_tu,
      form: bieu_mau,
      content: noi_dung,
      feedback: danh_gia,
      actions: cac_thao_tac,
      save: luu,
      cancel,
      close: dong,
    };
  };
  tao_hop_thoai = () => {
    const trang = this;
    if (!trang.du_lieu?.plan || !trang.du_lieu.unallocatedMeals.length) return;
    const d = trang.hop_thoai('Tạo chuyến đi chợ');
    d.el.classList.add('flow-wizard');
    const [ten_khung, ten] = o_nhap('Tên chuyến đi chợ', 'text', 'tenDot');
    ten.maxLength = 200;
    ten.readOnly = true;
    ten.value = `Đợt ${trang.du_lieu.batches.length + 1}`;
    const danh_sach = tao_phan_tu('fieldset');
    danh_sach.append(tao_phan_tu('legend', 'Chọn các bữa cần mua nguyên liệu'));
    const topbar = tao_phan_tu('div', undefined, 'flow-wizard-topbar');
    topbar.innerHTML = `<button type="button" class="wizard-icon-btn flow-back-icon" aria-label="Quay lại bước trước" hidden>←</button><div class="flow-wizard-track" role="progressbar" aria-valuemin="1" aria-valuemax="2" aria-valuenow="1" style="flex:1;height:12px;border-radius:999px;background:#e2e8f0;overflow:hidden;"><span class="flow-wizard-fill" style="display:block;width:50%;height:12px;border-radius:999px;background:linear-gradient(90deg,#e11d48,#cc010a);">&nbsp;</span></div><span class="flow-wizard-counter">Bước 1 / 2</span><button type="button" class="wizard-icon-btn flow-close-icon" aria-label="Đóng">×</button>`;
    const step1 = tao_phan_tu('div', undefined, 'flow-step is-active');
    const selectAllBtn = tao_phan_tu('button', 'Chọn tất cả các bữa', 'auth-secondary');
    selectAllBtn.type = 'button';
    selectAllBtn.style.marginBottom = '10px';
    selectAllBtn.onclick = () => {
      const cbs = [...danh_sach.querySelectorAll('input[type=checkbox]')];
      const allOn = cbs.length > 0 && cbs.every((c) => c.checked);
      cbs.forEach((c) => {
        c.checked = !allOn;
      });
      selectAllBtn.textContent = allOn ? 'Chọn tất cả các bữa' : 'Bỏ chọn tất cả';
    };
    step1.append(
      tao_phan_tu('p', 'Chọn bữa gom đi chợ', 'flow-wizard-eyebrow'),
      tao_phan_tu('h3', 'Chuyến này bạn mua đồ cho những bữa nào?', 'flow-wizard-question'),
      selectAllBtn,
      danh_sach,
    );
    const step2 = tao_phan_tu('div', undefined, 'flow-step');
    step2.hidden = true;
    const summaryText = tao_phan_tu('p', '', 'auth-copy');
    step2.append(
      tao_phan_tu('p', 'Xác nhận chuyến đi chợ', 'flow-wizard-eyebrow'),
      tao_phan_tu('h3', 'Kiểm tra lại tên đợt mua trước khi tạo', 'flow-wizard-question'),
      ten_khung,
      summaryText,
    );
    d.content.prepend(topbar, step1, step2);
    d.save.textContent = 'Tạo chuyến đi chợ';
    d.save.hidden = true;
    d.cancel.hidden = true;
    const backStepBtn = topbar.querySelector('.flow-back-icon');
    const closeTopBtn = topbar.querySelector('.flow-close-icon');
    closeTopBtn.onclick = () => d.cancel.click();
    const nextStepBtn = tao_phan_tu('button', 'Tiếp tục', 'auth-primary');
    nextStepBtn.type = 'button';
    d.cancel.after(nextStepBtn);
    const fillEl = topbar.querySelector('.flow-wizard-fill');
    const trackEl = topbar.querySelector('.flow-wizard-track');
    const counterEl = topbar.querySelector('.flow-wizard-counter');
    let curStep = 1;
    const setStep = (idx, dir = 'next') => {
      curStep = idx;
      d.feedback.textContent = '';
      [step1, step2].forEach((s, i) => {
        const on = i + 1 === curStep;
        s.hidden = !on;
        s.classList.remove('is-active', 'anim-next', 'anim-prev');
        if (on) s.classList.add('is-active', dir === 'prev' ? 'anim-prev' : 'anim-next');
      });
      fillEl.style.width = curStep === 1 ? '50%' : '100%';
      trackEl.setAttribute('aria-valuenow', String(curStep));
      counterEl.textContent = `Bước ${curStep} / 2`;
      backStepBtn.hidden = curStep === 1;
      nextStepBtn.hidden = curStep === 2;
      d.save.hidden = curStep !== 2;
      if (curStep === 2) {
        const cnt = danh_sach.querySelectorAll('input:checked').length;
        summaryText.textContent = `Đã chọn ${cnt} bữa ăn cho ${ten.value}. Hệ thống sẽ tự động gom nguyên liệu theo nhóm và đối chiếu tủ lạnh.`;
      }
    };
    backStepBtn.onclick = () => setStep(1, 'prev');
    nextStepBtn.onclick = () => {
      const cnt = danh_sach.querySelectorAll('input:checked').length;
      if (!cnt) {
        d.feedback.textContent = 'Vui lòng chọn ít nhất một bữa để tạo đợt mua.';
        return;
      }
      setStep(2, 'next');
    };
    const ve = (da_chon) => {
      danh_sach.querySelectorAll('label').forEach((phan_tu) => phan_tu.remove());
      for (const bua_an of trang.du_lieu.unallocatedMeals) {
        const nhan = tao_phan_tu('label', undefined, 'shopping-meal');
        const khung = document.createElement('input');
        khung.type = 'checkbox';
        khung.value = bua_an.maBuaAn;
        khung.checked = da_chon?.has(String(bua_an.maBuaAn)) || false;
        nhan.append(
          khung,
          tao_phan_tu(
            'span',
            `${bua_an.date} · ${cac_bua_an[bua_an.loaiBua]} · ${bua_an.dishes.join(', ')}`,
          ),
        );
        danh_sach.append(nhan);
      }
    };
    ve();
    d.form.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      const da_chon = [...danh_sach.querySelectorAll('input:checked')].map((phan_tu) =>
        Number(phan_tu.value),
      );
      if (!ten.value.trim()) {
        d.feedback.textContent = 'Vui lòng nhập tên đợt mua.';
        ten.focus();
        return;
      }
      if (!da_chon.length) {
        d.feedback.textContent = 'Vui lòng chọn ít nhất một bữa để tạo đợt mua.';
        return;
      }
      d.save.disabled = true;
      d.cancel.disabled = true;
      d.close.disabled = true;
      d.save.textContent = 'Đang tạo…';
      d.feedback.textContent = '';
      try {
        const ket_qua = await trang.api('/batches', 'POST', {
          maThucDon: trang.du_lieu.plan.maThucDon,
          meals: da_chon,
        });
        da_luu_ban_nhap.clear();
        d.el.close();
        await trang.tai(trang.bo_chon.value, ket_qua.maDotMua);
        trang.thong_bao.textContent = ket_qua.message;
      } catch (loi) {
        d.feedback.textContent =
          loi.status === 0 || loi.status >= 500
            ? 'Chưa thể tạo đợt mua. Vui lòng thử lại.'
            : loi.message;
        if (loi.status === 409) {
          try {
            trang.du_lieu = await trang.api(`/week?start=${trang.du_lieu.start}`);
            ve(new Set(da_chon.map(String)));
          } catch {
            /* Keep entered name/date and existing meal selection for retry. */
          }
        }
      } finally {
        d.save.disabled = false;
        d.cancel.disabled = false;
        d.close.disabled = false;
        d.save.textContent = 'Tạo chuyến đi chợ';
      }
    };
    const da_luu_ban_nhap = gan_ban_nhap(d.form, 'shopping-create', {
      meta: {
        start: trang.du_lieu.start,
        plan: trang.du_lieu.plan.maThucDon,
      },
    });
    d.el.addEventListener('close', da_luu_ban_nhap.clear);
    d.el.showModal();
  };
  gop_cac_dot = (cac_dot) => {
    const trang = this;
    const byIng = new Map();
    const tat_ca_cac_bua_an = [];
    for (const b of cac_dot) {
      tat_ca_cac_bua_an.push(...(b.meals || []));
      for (const muc of b.ingredients || []) {
        const khoa = muc.maNguyenLieu;
        if (!byIng.has(khoa)) {
          byIng.set(khoa, {
            ...muc,
            sources: [...(muc.sources || [])],
            _batchEntries: [
              {
                batchId: b.maDotMua,
                item: {
                  ...muc,
                },
              },
            ],
          });
        } else {
          const acc = byIng.get(khoa);
          acc._batchEntries.push({
            batchId: b.maDotMua,
            item: {
              ...muc,
            },
          });
          acc.sources.push(...(muc.sources || []));
          const costA = BigInt(String(acc.thanhTienDuKien || '0').split('.')[0]);
          const costB = BigInt(String(muc.thanhTienDuKien || '0').split('.')[0]);
          acc.thanhTienDuKien = (costA + costB).toString();
          if (
            acc.quantitySummary &&
            muc.quantitySummary &&
            acc.quantitySummary.donVi === muc.quantitySummary.donVi
          ) {
            const tong_so_luong =
              (parseFloat(acc.quantitySummary.soLuong) || 0) +
              (parseFloat(muc.quantitySummary.soLuong) || 0);
            acc.quantitySummary = {
              soLuong: String(Math.round(tong_so_luong * 1000) / 1000),
              donVi: acc.quantitySummary.donVi,
            };
          } else {
            acc.quantitySummary = null;
          }
          acc.daCoSan = acc._batchEntries.every((e) => e.item.daCoSan);
          acc.daMua = !acc.daCoSan && acc._batchEntries.every((e) => e.item.daMua);
        }
      }
    }
    const cac_nguyen_lieu = [...byIng.values()];
    const tongDuToan = cac_nguyen_lieu
      .flatMap((i) => i._batchEntries)
      .reduce((tong, e) => tong + BigInt(String(e.item.thanhTienDuKien || '0').split('.')[0]), 0n)
      .toString();
    const tongCanChiDuKien = cac_nguyen_lieu
      .flatMap((i) => i._batchEntries)
      .filter((e) => !e.item.daCoSan)
      .reduce((tong, e) => tong + BigInt(String(e.item.thanhTienDuKien || '0').split('.')[0]), 0n)
      .toString();
    return {
      maDotMua: 'ALL',
      tenDot: 'Tất cả các đợt',
      ngayMuaThucTe: null,
      tongThucChi: null,
      tongDuToan,
      tongCanChiDuKien,
      meals: tat_ca_cac_bua_an,
      ingredients: cac_nguyen_lieu,
      total: cac_nguyen_lieu.length,
      done: cac_nguyen_lieu.filter((i) => i.daMua).length,
      available: cac_nguyen_lieu.filter((i) => i.daCoSan).length,
      needed: cac_nguyen_lieu.filter((i) => !i.daMua && !i.daCoSan).length,
    };
  };
  chi_tiet = async (ma, recordExpense = false) => {
    const trang = this;
    trang.kho_nguyen_lieu_thong_bao_noi?.remove();
    trang.dot_bo_chon.insertBefore(
      trang.mobileBatchPicker,
      trang.vung_chua.querySelector('#shopping-batches'),
    );
    const yeu_cau = ++trang.thu_tu;
    trang.noi_dung.textContent = 'Đang tải đợt mua…';
    trang.tao.disabled =
      trang.tuan_da_khoa || !trang.du_lieu?.plan || !trang.du_lieu.unallocatedMeals.length;
    const la_tat_ca = ma === 'ALL';
    try {
      const dot = la_tat_ca
        ? trang.gop_cac_dot(
            await Promise.all(
              trang.du_lieu.batches.map((b) => trang.api(`/batches/${b.maDotMua}`)),
            ),
          )
        : await trang.api(`/batches/${ma}`);
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      ban_nhap('shopping-view').write({
        start: trang.du_lieu.start,
        batchId: ma,
      });
      trang.noi_dung.replaceChildren();
      trang.vung_chua.querySelector('#shopping-batch-select').value = String(ma);
      trang.vung_chua.querySelector('#shopping-batch-select')._customSync?.();
      trang.dong_bo_dot_bo_chon_nhan();
      for (const lua_chon of trang.vung_chua.querySelectorAll('[data-batch-id]')) {
        const da_chon = String(lua_chon.dataset.batchId) === String(ma);
        lua_chon.dataset.selected = String(da_chon);
        lua_chon.querySelector('button').setAttribute('aria-pressed', String(da_chon));
      }
      const tom_tat = tao_phan_tu('section', undefined, 'card shopping-detail-summary');
      tom_tat.append(trang.mobileBatchPicker);
      if (!la_tat_ca) {
        const tieu_de_muc = tao_phan_tu('div', undefined, 'shopping-detail-heading');
        const chi_tieu_thao_tac = tao_nut(
          dot.tongThucChi === null ? 'Ghi thực chi' : 'Sửa thực chi',
          () => trang.thuc_te_hop_thoai(dot),
        );
        chi_tieu_thao_tac.classList.add('shopping-actual-btn');
        if (trang.tuan_da_khoa) {
          chi_tieu_thao_tac.disabled = true;
          chi_tieu_thao_tac.title = 'Tuần đã kết thúc và đang ở chế độ chỉ xem.';
        }
        tieu_de_muc.append(chi_tieu_thao_tac);
        tom_tat.append(tieu_de_muc);
      }
      const cac_tong = tao_phan_tu('dl', undefined, 'shopping-detail-amounts');
      const mua_ngay = tao_phan_tu('div', undefined, 'shopping-purchase-date');
      if (la_tat_ca) {
        mua_ngay.append(
          tao_phan_tu('dt', 'Phạm vi:'),
          tao_phan_tu('dd', `Gộp ${trang.du_lieu.batches.length} đợt trong tuần`),
        );
      } else {
        mua_ngay.append(
          tao_phan_tu('dt', 'Ngày mua:'),
          tao_phan_tu(
            'dd',
            dot.ngayMuaThucTe ? dot.ngayMuaThucTe.split('-').reverse().join('/') : 'Chưa ghi nhận',
          ),
        );
      }
      cac_tong.append(mua_ngay);
      const allocation = tao_phan_tu('ul');
      allocation.id = 'shopping-allocated-meals';
      for (const bua_an of [...dot.meals].sort(
        (a, b) =>
          a.date.localeCompare(b.date) ||
          Object.keys(cac_bua_an).indexOf(a.loaiBua) - Object.keys(cac_bua_an).indexOf(b.loaiBua),
      ))
        allocation.append(
          tao_phan_tu(
            'li',
            `${bua_an.date.split('-').reverse().join('/')} · ${cac_bua_an[bua_an.loaiBua]}`,
          ),
        );
      const allocated = tao_nut(`${dot.meals.length} bữa`, () => {
        const hop_thoai_panel = tao_phan_tu(
          'dialog',
          undefined,
          'profile-dialog shopping-meals-dialog',
        );
        hop_thoai_panel.append(tao_phan_tu('h2', 'Các bữa đã phân bổ'), allocation);
        const dong = tao_nut('Đóng', () => hop_thoai_panel.close());
        hop_thoai_panel.append(dong);
        trang.vung_chua.append(hop_thoai_panel);
        hop_thoai_panel.onclose = () => hop_thoai_panel.remove();
        sap_xep_hop_thoai(hop_thoai_panel, {
          size: 'compact',
        });
        hop_thoai_panel.showModal();
      });
      allocated.classList.add('shopping-allocation');
      allocated.dataset.mobileLabel = `Xem bữa (${dot.meals.length})`;
      allocated.setAttribute('aria-label', `Xem các bữa (${dot.meals.length})`);
      const du_toan = tao_phan_tu('div', undefined, 'shopping-extra-estimate');
      const du_toan_gia_tri = tao_phan_tu('strong', dinh_dang_tien(dot.tongCanChiDuKien));
      du_toan_gia_tri.id = 'shopping-extra-amount';
      du_toan_gia_tri.setAttribute('role', 'status');
      const estimateMain = tao_phan_tu('div', undefined, 'shopping-estimate-main');
      estimateMain.append(tao_phan_tu('span', 'Cần mua thêm:'), du_toan_gia_tri);
      const estimateSub = tao_phan_tu('p', undefined, 'auth-copy shopping-estimate-sub');
      const tiet_kiem_nhan_tron = tao_phan_tu('div', undefined, 'shopping-savings-pill');
      const chia_khung = tao_phan_tu('div', undefined, 'shopping-split-box');
      const syncEstimateSub = () => {
        const tong_du_toan = BigInt(
          String(dot.tongDuToan || dot.tongCanChiDuKien || '0').split('.')[0],
        );
        const needEst = BigInt(String(dot.tongCanChiDuKien || '0').split('.')[0]);
        const san_co_da_luu = tong_du_toan > needEst ? tong_du_toan - needEst : 0n;
        const san_co_so_luong = (dot.ingredients || []).filter((i) => i.daCoSan).length;
        estimateSub.replaceChildren(
          tao_phan_tu('span', `Tổng ${dot.meals.length} bữa:`),
          tao_phan_tu('strong', dinh_dang_tien(tong_du_toan.toString())),
        );
        tiet_kiem_nhan_tron.hidden = san_co_da_luu <= 0n && san_co_so_luong === 0;
        if (!tiet_kiem_nhan_tron.hidden) {
          tiet_kiem_nhan_tron.replaceChildren(
            tao_phan_tu('span', 'Tiết kiệm đồ sẵn:'),
            tao_phan_tu('strong', dinh_dang_tien(san_co_da_luu.toString())),
          );
        }
        chia_khung.replaceChildren();
        const hasActualSpend = dot.tongThucChi !== null && dot.tongThucChi !== undefined;
        const baseForSplit = hasActualSpend
          ? BigInt(String(dot.tongThucChi).split('.')[0])
          : needEst;
        if (trang.nguoi_so_luong >= 2 && baseForSplit > 0n) {
          const moi_nguoi = (baseForSplit / BigInt(trang.nguoi_so_luong)).toString();
          const splitKind = hasActualSpend ? 'thực chi' : 'dự kiến';
          const chia_van_ban = tao_phan_tu(
            'span',
            `Chia ${trang.nguoi_so_luong} người: ~${dinh_dang_tien(moi_nguoi)}/người`,
            'shopping-split-text',
          );
          const copyBtn = tao_nut('Copy', async () => {
            const mua_ngay = dot.ngayMuaThucTe
              ? ` (${dot.ngayMuaThucTe.split('-').reverse().join('/')})`
              : '';
            const mua_cac_muc = (dot.ingredients || [])
              .filter((i) => !i.daCoSan)
              .map((i) => i.displayLabel || i.tenNguyenLieu);
            const bua_an_cac_ten = [...dot.meals]
              .sort((a, b) => a.date.localeCompare(b.date))
              .map(
                (m) =>
                  `${cac_bua_an[m.loaiBua] || m.loaiBua} ${m.date.slice(8, 10)}/${m.date.slice(5, 7)}`,
              );
            const thong_bao = [
              `Đi chợ ${la_tat_ca ? dot.tenDot : displayBatchName(dot.tenDot)}${mua_ngay}`,
              bua_an_cac_ten.length ? `- Các bữa: ${bua_an_cac_ten.join(', ')}` : '',
              mua_cac_muc.length
                ? `- Cần mua (${mua_cac_muc.length}): ${mua_cac_muc.slice(0, 8).join(', ')}${mua_cac_muc.length > 8 ? `… (+${mua_cac_muc.length - 8})` : ''}`
                : '- Đã có sẵn nguyên liệu trong tủ lạnh',
              `- Tổng ${splitKind}: ${dinh_dang_tien(baseForSplit.toString())}`,
              `- Chia ${trang.nguoi_so_luong} người: ~${dinh_dang_tien(moi_nguoi)}/người`,
            ]
              .filter(Boolean)
              .join('\n');
            let copied = false;
            if (navigator.clipboard?.writeText) {
              try {
                await navigator.clipboard.writeText(thong_bao);
                copied = true;
              } catch {
                /* fall back to execCommand */
              }
            }
            if (!copied) {
              const ta = document.createElement('textarea');
              ta.value = thong_bao;
              ta.setAttribute('readonly', '');
              ta.style.position = 'fixed';
              ta.style.opacity = '0';
              document.body.append(ta);
              ta.select();
              try {
                copied = document.execCommand('copy');
              } catch {
                copied = false;
              }
              ta.remove();
            }
            copyBtn.textContent = copied ? 'Đã copy' : 'Không copy được';
          });
          copyBtn.classList.add('shopping-copy-split-btn');
          chia_khung.append(chia_van_ban, copyBtn);
        }
        chia_khung.hidden = chia_khung.childElementCount === 0;
      };
      syncEstimateSub();
      du_toan.append(estimateMain, estimateSub, tiet_kiem_nhan_tron, chia_khung);
      const context = tao_phan_tu('div', undefined, 'shopping-batch-context');
      context.append(cac_tong, allocated);
      tom_tat.append(du_toan, context);
      trang.noi_dung.append(tom_tat);
      const checklist = tao_phan_tu('section', undefined, 'card shopping-checklist');
      const checklistHeading = tao_phan_tu('div', undefined, 'shopping-checklist-heading');
      checklistHeading.append(tao_phan_tu('h2', 'Danh sách nguyên liệu'));
      checklist.append(checklistHeading);
      const nhom_danh_sach = tao_phan_tu('div', undefined, 'shopping-groups-grid');
      checklist.append(nhom_danh_sach);
      trang.noi_dung.append(checklist);
      const filters = tao_phan_tu('div', undefined, 'shopping-state-filters');
      filters.setAttribute('role', 'group');
      filters.setAttribute('aria-label', 'Lọc trạng thái nguyên liệu');
      checklist.insertBefore(filters, nhom_danh_sach);
      const rong_loc = tao_phan_tu('p', undefined, 'auth-copy');
      rong_loc.setAttribute('role', 'status');
      rong_loc.hidden = true;
      checklist.insertBefore(rong_loc, nhom_danh_sach);
      const loc_cac_lua_chon = [
        ['NEEDED', 'Cần mua'],
        ['AVAILABLE', 'Đã có đủ'],
        ['PURCHASED', 'Đã mua'],
        ['ALL', 'Tất cả'],
      ];
      let dang_chon_loc = 'NEEDED';
      const loc_cac_nut = new Map(),
        loc_cac_dong = [];
      function ap_dung_loc() {
        for (const [khoa, nhan] of loc_cac_lua_chon) {
          const so_luong = loc_cac_dong.filter(
            (dong) => khoa === 'ALL' || dong.state() === khoa,
          ).length;
          const b = loc_cac_nut.get(khoa);
          b.textContent = `${nhan} (${so_luong})`;
          b.setAttribute('aria-pressed', String(khoa === dang_chon_loc));
        }
        for (const dong of loc_cac_dong)
          dong.card.hidden = dang_chon_loc !== 'ALL' && dong.state() !== dang_chon_loc;
        for (const cac_muc of cac_phan.values())
          cac_muc.parentElement.hidden = ![...cac_muc.children].some((the) => !the.hidden);
        const visible = loc_cac_dong.some((dong) => !dong.card.hidden);
        rong_loc.hidden = visible;
        rong_loc.textContent =
          dang_chon_loc === 'NEEDED'
            ? 'Không còn nguyên liệu nào ở trạng thái Cần mua.'
            : 'Không có nguyên liệu trong mục này.';
      }
      for (const [khoa, nhan] of loc_cac_lua_chon) {
        const b = tao_nut(nhan, () => {
          dang_chon_loc = khoa;
          ap_dung_loc();
        });
        loc_cac_nut.set(khoa, b);
        filters.append(b);
      }
      const autoPantryLabel = tao_phan_tu('label', undefined, 'shopping-auto-pantry-toggle');
      const autoPantryChk = document.createElement('input');
      autoPantryChk.type = 'checkbox';
      autoPantryChk.checked = true;
      autoPantryLabel.append(autoPantryChk, document.createTextNode(' Tự cộng Tủ lạnh khi Đã mua'));
      filters.append(autoPantryLabel);
      const cac_phan = new Map();
      for (const nguyen_lieu of [...dot.ingredients].sort(
        (a, b) =>
          (a.group?.name || '').localeCompare(b.group?.name || '', 'vi') ||
          a.displayLabel.localeCompare(b.displayLabel, 'vi'),
      )) {
        const nhom_khoa = nguyen_lieu.group?.id ?? 'other';
        if (!cac_phan.has(nhom_khoa)) {
          const phan = tao_phan_tu('details', undefined, 'shopping-ingredient-group');
          phan.open = true;
          const bat_tat = tao_phan_tu('summary');
          bat_tat.append(tao_phan_tu('h3', nguyen_lieu.group?.name || 'Nguyên liệu khác'));
          const cac_muc = tao_phan_tu('div', undefined, 'shopping-group-items');
          phan.append(bat_tat, cac_muc);
          cac_phan.set(nhom_khoa, cac_muc);
          nhom_danh_sach.append(phan);
        }
        const the = tao_phan_tu('article', undefined, 'shopping-ingredient');
        const dong = tao_phan_tu('div', undefined, 'shopping-item-row');
        const nhan = tao_phan_tu('label', undefined, 'shopping-check');
        const khung = document.createElement('select');
        khung.className = 'shopping-ingredient-state';
        khung.dataset.ingredient = nguyen_lieu.maNguyenLieu;
        khung.setAttribute('aria-label', `Trạng thái: ${nguyen_lieu.displayLabel}`);
        for (const [gia_tri, van_ban] of [
          ['NEEDED', 'Cần mua'],
          ['AVAILABLE', 'Đã có đủ'],
          ['PURCHASED', 'Đã mua'],
        ]) {
          const lua_chon = tao_phan_tu('option', van_ban);
          lua_chon.value = gia_tri;
          khung.append(lua_chon);
        }
        const hien_tai_trang_thai = () =>
          nguyen_lieu.daCoSan ? 'AVAILABLE' : nguyen_lieu.daMua ? 'PURCHASED' : 'NEEDED';
        khung.value = hien_tai_trang_thai();
        loc_cac_dong.push({
          card: the,
          state: hien_tai_trang_thai,
        });
        nhan.classList.add('shopping-ingredient-name');
        nhan.append(tao_phan_tu('strong', nguyen_lieu.displayLabel));
        if (nguyen_lieu.trongTuLanh) {
          const nhan_kho = nguyen_lieu.soLuongTrongKho
            ? `Trong tủ lạnh (${nguyen_lieu.soLuongTrongKho})`
            : 'Trong tủ lạnh';
          nhan.append(tao_phan_tu('span', nhan_kho, 'shopping-pantry-badge'));
        }
        const dau = tao_phan_tu('div', undefined, 'shopping-item-head');
        const goc_chi_phi = Number(nguyen_lieu.thanhTienDuKien || 0);
        dau.append(nhan);
        if (goc_chi_phi > 0) {
          dau.append(
            tao_phan_tu('span', dinh_dang_tien(nguyen_lieu.thanhTienDuKien), 'shopping-item-cost'),
          );
        }
        const thong_tin = tao_phan_tu('div', undefined, 'shopping-item-meta');
        const thao_tac_nhom = tao_phan_tu('div', undefined, 'shopping-item-actions');
        thong_tin.append(thao_tac_nhom);
        dong.append(dau, thong_tin);
        if (trang.phien?.csrfToken && nguyen_lieu.maNguyenLieu && !nguyen_lieu.trongTuLanh) {
          const den_kho_nguyen_lieu_nut = tao_nut('+ Tủ lạnh', async () => {
            den_kho_nguyen_lieu_nut.disabled = true;
            try {
              await yeu_cau_du_lieu('/pantry', {
                method: 'PUT',
                body: {
                  maNguyenLieu: nguyen_lieu.maNguyenLieu,
                },
                csrf: trang.phien.csrfToken,
              });
              nguyen_lieu.trongTuLanh = true;
              den_kho_nguyen_lieu_nut.remove();
              if (!nhan.querySelector('.shopping-pantry-badge')) {
                nhan.append(tao_phan_tu('span', 'Trong tủ lạnh', 'shopping-pantry-badge'));
              }
              trang.thong_bao.textContent = `Đã cất ${nguyen_lieu.displayLabel} vào tủ lạnh!`;
            } catch {
              den_kho_nguyen_lieu_nut.disabled = false;
            }
          });
          den_kho_nguyen_lieu_nut.classList.add(
            'shopping-to-pantry-btn',
            'shopping-inline-kho-btn',
          );
          nhan.append(den_kho_nguyen_lieu_nut);
        }
        thao_tac_nhom.append(khung);
        if (!nguyen_lieu.isAggregateLabel && nguyen_lieu.displayLabel) {
          const buyLinks = tao_phan_tu('span', undefined, 'shopping-online-links');
          const qEnc = encodeURIComponent(nguyen_lieu.displayLabel);
          const bhx = document.createElement('a');
          bhx.href = `https://www.bachhoaxanh.com/tim-kiem?key=${qEnc}`;
          bhx.target = '_blank';
          bhx.rel = 'noopener noreferrer';
          bhx.className = 'shopping-online-chip';
          bhx.textContent = 'BHX';
          bhx.title = `Tìm mua "${nguyen_lieu.displayLabel}" trên Bách Hóa Xanh`;
          const wm = document.createElement('a');
          wm.href = `https://winmart.vn/search/${qEnc}`;
          wm.target = '_blank';
          wm.rel = 'noopener noreferrer';
          wm.className = 'shopping-online-chip';
          wm.textContent = 'WinMart';
          wm.title = `Tìm mua "${nguyen_lieu.displayLabel}" trên WinMart`;
          buyLinks.append(bhx, wm);
          thao_tac_nhom.append(buyLinks);
        }
        the.append(dong);
        cai_dat_lua_chon(khung);
        if (nguyen_lieu.isAggregateLabel)
          the.append(
            tao_phan_tu(
              'p',
              'Đây là nhãn tổng hợp. Kiểm tra từng tên nguyên liệu trong chi tiết trước khi mua.',
              'auth-copy',
            ),
          );
        const uniqueMeals = new Set(nguyen_lieu.sources.map((s) => `${s.ngayAn}:${s.loaiBua}`));
        const dot_he_so = nguyen_lieu.sources.reduce(
          (mx, nguon) => Math.max(mx, Number(nguon.heSoNauGop || 1)),
          1,
        );
        if (dot_he_so > 1) {
          const dot_nhan = tao_phan_tu('span', undefined, 'shopping-batch-tag');
          dot_nhan.innerHTML = `${bieu_tuong('repeat')}<span>×${dot_he_so} ghép bữa</span>`;
          dot_nhan.title = `Bữa ăn được ghép bữa cho ${dot_he_so} bữa — định lượng đã nhân ×${dot_he_so}`;
          nhan.append(dot_nhan);
        }
        const cac_nguon = tao_phan_tu('details');
        cac_nguon.append(
          tao_phan_tu(
            'summary',
            uniqueMeals.size >= 2
              ? `Chi tiết theo món/bữa (${uniqueMeals.size} bữa)`
              : 'Chi tiết theo món/bữa',
          ),
        );
        for (const nguon of nguyen_lieu.sources) {
          const d = nguon.ngayAn.includes('-')
            ? nguon.ngayAn.split('-').reverse().slice(0, 2).join('/')
            : nguon.ngayAn;
          const bua_an = cac_bua_an[nguon.loaiBua] || nguon.loaiBua;
          const so_luong_van_ban = dinh_dang_so_luong(nguon.soLuongChot, nguon.kyHieuDonViChot);
          const la_chenh_lech_ten =
            nguyen_lieu.isAggregateLabel &&
            nguon.tenNguyenLieuChot.toLowerCase() !== nguyen_lieu.displayLabel.toLowerCase();
          const p = tao_phan_tu('p', undefined, 'shopping-source');
          p.append(
            tao_phan_tu('strong', `${bua_an} ${d}`),
            ` · ${nguon.tenMon}${la_chenh_lech_ten ? ` (${nguon.tenNguyenLieuChot})` : ''}: `,
            tao_phan_tu('strong', so_luong_van_ban),
          );
          cac_nguon.append(p);
        }
        thong_tin.prepend(cac_nguon);
        const danh_gia = tao_phan_tu('p');
        danh_gia.setAttribute('role', 'alert');
        the.append(danh_gia);
        cac_phan.get(nhom_khoa).append(the);
        khung.onchange = async () => {
          const cu = hien_tai_trang_thai();
          khung.disabled = true;
          khung._customSync?.();
          danh_gia.textContent = '';
          try {
            const noi_dung_gui = {
              daMua: khung.value === 'PURCHASED',
              daCoSan: khung.value === 'AVAILABLE',
              addToPantry: khung.value === 'PURCHASED' && autoPantryChk.checked,
            };
            if (la_tat_ca) {
              const cac_ket_qua = await Promise.all(
                nguyen_lieu._batchEntries.map((e) =>
                  trang.api(
                    `/batches/${e.batchId}/ingredients/${nguyen_lieu.maNguyenLieu}`,
                    'PUT',
                    noi_dung_gui,
                  ),
                ),
              );
              cac_ket_qua.forEach((phan_hoi, vi_tri) => {
                nguyen_lieu._batchEntries[vi_tri].item.daMua = phan_hoi.daMua;
                nguyen_lieu._batchEntries[vi_tri].item.daCoSan = phan_hoi.daCoSan;
              });
              nguyen_lieu.daCoSan = nguyen_lieu._batchEntries.every((e) => e.item.daCoSan);
              nguyen_lieu.daMua =
                !nguyen_lieu.daCoSan && nguyen_lieu._batchEntries.every((e) => e.item.daMua);
              dot.tongCanChiDuKien = dot.ingredients
                .flatMap((i) => i._batchEntries)
                .filter((e) => !e.item.daCoSan)
                .reduce(
                  (tong, e) => tong + BigInt(String(e.item.thanhTienDuKien || '0').split('.')[0]),
                  0n,
                )
                .toString();
            } else {
              const ket_qua = await trang.api(
                `/batches/${ma}/ingredients/${nguyen_lieu.maNguyenLieu}`,
                'PUT',
                noi_dung_gui,
              );
              dot.done += Number(ket_qua.daMua) - Number(nguyen_lieu.daMua);
              if (ket_qua.addedToPantry) {
                nguyen_lieu.trongTuLanh = true;
                nhan.querySelector('.shopping-to-pantry-btn')?.remove();
                if (!nhan.querySelector('.shopping-pantry-badge')) {
                  nhan.append(tao_phan_tu('span', 'Trong tủ lạnh', 'shopping-pantry-badge'));
                }
              }
              dot.available += Number(ket_qua.daCoSan) - Number(nguyen_lieu.daCoSan);
              nguyen_lieu.daMua = ket_qua.daMua;
              nguyen_lieu.daCoSan = ket_qua.daCoSan;
              dot.needed = dot.total - dot.done - dot.available;
              dot.tongCanChiDuKien = dot.ingredients
                .filter((muc) => !muc.daCoSan)
                .reduce((tong, muc) => tong + BigInt(String(muc.thanhTienDuKien).split('.')[0]), 0n)
                .toString();
            }
            du_toan_gia_tri.textContent = dinh_dang_tien(dot.tongCanChiDuKien);
            syncEstimateSub();
            const wasFocused =
              document.activeElement === khung ||
              khung.closest('.custom-select-wrapper')?.contains(document.activeElement);
            ap_dung_loc();
            if (the.hidden && wasFocused) loc_cac_nut.get(dang_chon_loc).focus();
          } catch (loi) {
            khung.value = cu;
            khung._customSync?.();
            danh_gia.textContent =
              loi.status === 0 || loi.status >= 500
                ? 'Chưa thể cập nhật trạng thái nguyên liệu. Vui lòng thử lại.'
                : loi.message;
          } finally {
            khung.disabled = false;
            khung._customSync?.();
          }
        };
      }
      ap_dung_loc();
      if (trang.tuan_da_khoa) {
        trang.noi_dung
          .querySelectorAll('.shopping-ingredient-state, .shopping-to-pantry-btn')
          .forEach((nut) => {
            nut.disabled = true;
            nut.title = 'Tuần đã kết thúc và đang ở chế độ chỉ xem.';
          });
        trang.thong_bao.textContent = 'Tuần đã kết thúc và đang ở chế độ chỉ xem.';
      }
      if (!recordExpense) trang.nhac_kho_nguyen_lieu(dot);
      if (!la_tat_ca) {
        const legacyDraft = ban_nhap('shopping-actual');
        const da_luu_chi_tieu = ban_nhap(chi_tieu_pham_vi(ma));
        const truoc_chi_tieu = legacyDraft.read();
        if (truoc_chi_tieu?.meta?.batch === ma) {
          if (!da_luu_chi_tieu.read()) da_luu_chi_tieu.write(truoc_chi_tieu);
          legacyDraft.clear();
        }
        if (
          ((recordExpense && dot.tongThucChi === null) || da_luu_chi_tieu.read()) &&
          !trang.vung_chua.querySelector('dialog[open]')
        )
          trang.thuc_te_hop_thoai(dot);
        if (recordExpense && location.hash.startsWith('#/shopping?')) thay_duong_dan('#/shopping');
      }
    } catch (loi) {
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.noi_dung.replaceChildren(
        tao_phan_tu('p', loi.message),
        tao_nut('Thử lại', () => trang.chi_tiet(ma, recordExpense)),
        tao_nut('Về danh sách', () => trang.tai(trang.bo_chon.value)),
      );
    }
  };
  thuc_te_hop_thoai = (dot) => {
    const trang = this;
    const d = trang.hop_thoai(
      dot.tongThucChi === null ? 'Ghi nhận tổng tiền' : 'Cập nhật tổng tiền',
    );
    const [so_tien_khung, so_tien] = o_nhap('Tổng tiền thực tế (VNĐ)', 'number', 'tongThucChi');
    so_tien.min = '0';
    so_tien.step = '1';
    so_tien.value = dot.tongThucChi === null ? '' : String(dot.tongThucChi).split('.')[0];
    const [ngay_khung, ngay] = o_nhap('Ngày mua', 'date', 'ngayMuaThucTe');
    ngay.max = vietnamToday();
    ngay.value = dot.ngayMuaThucTe || '';

    // Hóa đơn đi chợ: đính kèm ảnh, quét chữ OCR offline (0đ) & bóc tách đa định dạng
    const receiptBox = document.createElement('details');
    receiptBox.className = 'shopping-item-prices-details';
    receiptBox.innerHTML = `
      <summary>Ảnh hóa đơn &amp; Bóc tách văn bản đa định dạng</summary>
      <div class="shopping-receipt-tools">
        <label class="shopping-receipt-upload-label">
          <span>Chọn ảnh hóa đơn để lưu trữ (JPG/PNG/WebP):</span>
          <input type="file" accept="image/*" id="shopping-receipt-file">
        </label>
        <div id="shopping-receipt-preview"></div>
        <label>
          <span>Nội dung hóa đơn (dán trực tiếp từ BHX / WinMart / ghi chú để bóc tách tự động):</span>
          <textarea id="shopping-receipt-text" rows="4" placeholder="Dán nội dung hóa đơn…"></textarea>
        </label>
        <div class="shopping-receipt-btn-row">
          <button type="button" class="auth-secondary" id="shopping-receipt-ocr" disabled>Quét chữ từ ảnh</button>
          <button type="button" class="auth-secondary" id="shopping-receipt-parse">Bóc tách đa định dạng</button>
        </div>
        <span id="shopping-receipt-msg" class="auth-copy" role="status" aria-live="polite"></span>
      </div>
    `;
    let uploadedReceiptPath = dot.anhHoaDon || null;
    let uploadedReceiptFile = null;
    const fileInp = receiptBox.querySelector('#shopping-receipt-file');
    const previewEl = receiptBox.querySelector('#shopping-receipt-preview');
    const scanBtn = receiptBox.querySelector('#shopping-receipt-ocr');
    const parseBtn = receiptBox.querySelector('#shopping-receipt-parse');
    scanBtn.disabled = !duong_dan_anh_an_toan(uploadedReceiptPath);
    const renderReceiptPreview = (src) => {
      previewEl.replaceChildren();
      const safe = duong_dan_anh_an_toan(src);
      if (!safe) return;
      const img = document.createElement('img');
      img.src = safe;
      img.alt = 'Ảnh hóa đơn';
      img.className = 'shopping-receipt-img';
      previewEl.append(img);
    };
    renderReceiptPreview(dot.anhHoaDon);
    const receiptTextEl = receiptBox.querySelector('#shopping-receipt-text');
    const receiptMsg = receiptBox.querySelector('#shopping-receipt-msg');
    const parseJsonSafe = async (resp) => {
      try {
        return await resp.json();
      } catch {
        return null;
      }
    };
    const applyParsedResult = (parsed, sourceLabel = '') => {
      if (parsed.rawText && !receiptTextEl.value.trim()) {
        receiptTextEl.value = parsed.rawText;
      }
      const byCode = new Map((parsed.items || []).map((it) => [it.maNguyenLieu, it]));
      let matchedCount = 0;
      for (const entry of itemInputs) {
        const hit = byCode.get(entry.item.maNguyenLieu);
        if (hit && hit.soTien != null) {
          entry.input.value = String(hit.soTien);
          matchedCount += 1;
        }
      }
      if (matchedCount > 0) {
        itemDetails.open = true;
        if (syncCheckbox && !syncCheckbox.dataset.userTouched) syncCheckbox.checked = true;
      }
      if (parsed.tongTien != null) {
        so_tien.value = String(parsed.tongTien);
        receiptMsg.textContent = `${sourceLabel}Bóc tách nháp: tổng ${dinh_dang_tien(String(parsed.tongTien))}${matchedCount ? ` · khớp ${matchedCount} nguyên liệu` : ''}. Hãy kiểm tra lại trước khi bấm Lưu.`;
      } else if (matchedCount > 0) {
        receiptMsg.textContent = `${sourceLabel}Khớp nháp ${matchedCount} nguyên liệu. Hãy kiểm tra lại trước khi bấm Lưu.`;
      } else {
        receiptMsg.textContent = `${sourceLabel}Chưa nhận diện được số tiền rõ ràng. Bạn có thể chỉnh text phía trên hoặc nhập tay.`;
      }
    };
    fileInp.onchange = async () => {
      const f = fileInp.files?.[0];
      if (!f || !trang.phien?.csrfToken) return;
      receiptMsg.textContent = 'Đang tải ảnh hóa đơn…';
      fileInp.disabled = true;
      scanBtn.disabled = true;
      try {
        const upResp = await fetch('/api/images', {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'X-CSRF-Token': trang.phien.csrfToken,
            'Content-Type': f.type || 'application/octet-stream',
          },
          body: f,
        });
        const up = await parseJsonSafe(upResp);
        if (upResp.ok && (up?.path || up?.url)) {
          const newPath = up.path || up.url;
          await trang.api(`/batches/${dot.maDotMua}/receipt`, 'PUT', {
            anhHoaDon: newPath,
          });
          uploadedReceiptPath = newPath;
          uploadedReceiptFile = f;
          dot.anhHoaDon = uploadedReceiptPath;
          renderReceiptPreview(uploadedReceiptPath);
          receiptMsg.textContent =
            'Đã lưu ảnh hóa đơn. Chọn Quét chữ từ ảnh để nhận diện số tiền hoặc dán văn bản để bóc tách.';
        } else {
          receiptMsg.textContent = up?.error?.message || 'Chưa tải được ảnh hóa đơn.';
        }
      } catch (err) {
        receiptMsg.textContent = err.message || 'Chưa tải được ảnh hóa đơn.';
      } finally {
        fileInp.disabled = false;
        scanBtn.disabled = !duong_dan_anh_an_toan(uploadedReceiptPath);
      }
    };

    scanBtn.onclick = async () => {
      const safePath = duong_dan_anh_an_toan(uploadedReceiptPath);
      if (!safePath || !trang.phien?.csrfToken) return;
      scanBtn.disabled = true;
      fileInp.disabled = true;
      parseBtn.disabled = true;
      receiptMsg.textContent = 'Đang nhận diện chữ trên ảnh hóa đơn…';
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 90000);
      try {
        let image = uploadedReceiptFile;
        if (!image) {
          const saved = await fetch(safePath, { signal: controller.signal, credentials: 'same-origin' });
          if (!saved.ok) throw new Error('Chưa tải được ảnh hóa đơn đã lưu.');
          image = await saved.blob();
        }
        const response = await fetch(`/api/shopping/batches/${dot.maDotMua}/receipt/ocr`, {
          method: 'POST', credentials: 'same-origin', signal: controller.signal,
          headers: { 'X-CSRF-Token': trang.phien.csrfToken, 'Content-Type': image.type || 'application/octet-stream' },
          body: image,
        });
        const parsed = await parseJsonSafe(response);
        if (!response.ok || !parsed) throw new Error(parsed?.error?.message || 'Chưa nhận diện được ảnh hóa đơn.');
        if (receiptBox.isConnected) applyParsedResult(parsed, 'OCR: ');
      } catch (err) {
        if (receiptBox.isConnected) receiptMsg.textContent = err.name === 'AbortError'
          ? 'Quét ảnh mất quá nhiều thời gian. Vui lòng thử lại hoặc nhập văn bản hóa đơn.'
          : err.message || 'Chưa nhận diện được ảnh hóa đơn.';
      } finally {
        clearTimeout(timer);
        scanBtn.disabled = !duong_dan_anh_an_toan(uploadedReceiptPath);
        fileInp.disabled = false;
        parseBtn.disabled = false;
      }
    };

    const buyableItems = (dot.ingredients || []).filter((it) => !it.daCoSan);
    const itemInputs = [];
    let syncCheckbox = null;
    const itemDetails = document.createElement('details');
    itemDetails.className = 'shopping-item-prices-details';
    if (buyableItems.length) {
      const sumEl = document.createElement('summary');
      sumEl.textContent = `Nhập giá thực tế từng món (${buyableItems.length} nguyên liệu · tùy chọn)`;
      itemDetails.append(sumEl);
      const listBox = tao_phan_tu('div', undefined, 'shopping-item-prices-list');
      const recomputeSum = () => {
        let total = 0;
        let filled = 0;
        for (const entry of itemInputs) {
          const v = Number(entry.input.value.trim());
          if (entry.input.value.trim() !== '' && Number.isFinite(v) && v >= 0) {
            total += Math.round(v);
            filled += 1;
          }
        }
        if (filled > 0) {
          so_tien.value = String(total);
          if (syncCheckbox && !syncCheckbox.dataset.userTouched) syncCheckbox.checked = true;
        }
      };
      for (const item of buyableItems) {
        const row = tao_phan_tu('div', undefined, 'shopping-item-price-row');
        const qtyTxt = item.quantitySummary
          ? ` (${item.quantitySummary.soLuong} ${item.quantitySummary.donVi})`
          : '';
        const estTxt = dinh_dang_tien(item.thanhTienDuKien);
        const lbl = tao_phan_tu('span', `${item.displayLabel}${qtyTxt}`, 'sip-name');
        const est = tao_phan_tu('small', `Dự kiến: ${estTxt}`, 'auth-copy sip-est');
        const left = tao_phan_tu('div', undefined, 'sip-left');
        left.append(lbl, est);
        const inp = document.createElement('input');
        inp.type = 'number';
        inp.min = '0';
        inp.step = '1000';
        inp.placeholder = 'Thực trả (đ)';
        inp.className = 'sip-input';
        inp.setAttribute('aria-label', `Tiền thực trả cho ${item.displayLabel} (VNĐ)`);
        inp.oninput = recomputeSum;
        row.append(left, inp);
        listBox.append(row);
        itemInputs.push({ item, input: inp });
      }
      const syncWrap = document.createElement('label');
      syncWrap.className = 'shopping-sync-personal-prices';
      syncCheckbox = document.createElement('input');
      syncCheckbox.type = 'checkbox';
      syncCheckbox.onchange = () => {
        syncCheckbox.dataset.userTouched = '1';
      };
      syncWrap.append(
        syncCheckbox,
        document.createTextNode(' Cập nhật đơn giá thực tế vào Giá cá nhân cho tuần sau'),
      );
      itemDetails.append(listBox, syncWrap);
    }

    parseBtn.onclick = async () => {
      const rawText = (receiptTextEl.value || '').trim();
      if (!rawText) {
        receiptMsg.textContent = 'Vui lòng dán nội dung hóa đơn hoặc chọn ảnh hóa đơn trước.';
        return;
      }
      receiptMsg.textContent = 'Đang phân tích hóa đơn…';
      try {
        const parsed = await trang.api(`/batches/${dot.maDotMua}/receipt/parse`, 'POST', {
          rawText,
        });
        applyParsedResult(parsed);
      } catch (err) {
        receiptMsg.textContent = err.message || 'Chưa phân tích được hóa đơn.';
      }
    };

    d.content.prepend(
      tao_phan_tu('p', displayBatchName(dot.tenDot)),
      so_tien_khung,
      ngay_khung,
      receiptBox,
      ...(buyableItems.length ? [itemDetails] : []),
    );
    d.form.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      d.feedback.textContent = '';
      if (so_tien.value.trim() === '') {
        d.feedback.textContent = 'Vui lòng nhập tổng tiền thực tế của đợt mua.';
        so_tien.focus();
        return;
      }
      if (!/^\d+$/.test(so_tien.value.trim()) || Number(so_tien.value) < 0) {
        d.feedback.textContent = 'Tổng tiền phải là số nguyên lớn hơn hoặc bằng 0.';
        so_tien.focus();
        return;
      }
      if (!ngay.value) {
        d.feedback.textContent = 'Vui lòng chọn ngày mua thực tế.';
        ngay.focus();
        return;
      }
      if (ngay.value > vietnamToday() || !ngay.checkValidity()) {
        d.feedback.textContent = 'Ngày mua thực tế không hợp lệ.';
        ngay.focus();
        return;
      }
      d.save.disabled = true;
      d.cancel.disabled = true;
      d.close.disabled = true;
      d.save.textContent = 'Đang lưu…';
      try {
        await trang.api(`/batches/${dot.maDotMua}/actual`, 'PUT', {
          tongThucChi: so_tien.value,
          ngayMuaThucTe: ngay.value,
        });
        let syncedCount = 0;
        if (syncCheckbox?.checked && trang.phien?.csrfToken) {
          const batchPriceItems = [];
          for (const { item, input } of itemInputs) {
            const raw = input.value.trim();
            if (raw === '') continue;
            const actualAmt = Number(raw);
            const estAmt = Number(item.thanhTienDuKien || 0);
            const donGiaChot = Number(item.giaHieuLuc || 0);
            if (actualAmt >= 0 && estAmt > 0 && donGiaChot > 0) {
              const newUnitPrice = Math.round((donGiaChot * actualAmt) / estAmt);
              batchPriceItems.push({
                maNguyenLieu: item.maNguyenLieu,
                giaCaNhan: String(newUnitPrice),
              });
            }
          }
          if (batchPriceItems.length) {
            try {
              const res = await yeu_cau_du_lieu('/personal-prices/batch', {
                method: 'PUT',
                body: { items: batchPriceItems },
                csrf: trang.phien.csrfToken,
              });
              syncedCount = res.updated || batchPriceItems.length;
            } catch {
              /* Actual spend already saved; personal price sync is best-effort. */
            }
          }
        }
        da_luu_ban_nhap.clear();
        d.el.close();
        const thong_bao_text = syncedCount
          ? `Ghi nhận tổng tiền & đã cập nhật giá cá nhân cho ${syncedCount} nguyên liệu!`
          : dot.tongThucChi === null
            ? 'Ghi nhận tổng tiền thành công!'
            : 'Cập nhật thành công!';
        await trang.tai(trang.bo_chon.value, dot.maDotMua);
        trang.thong_bao.textContent = thong_bao_text;
      } catch (loi) {
        d.feedback.textContent =
          loi.status === 0 || loi.status >= 500
            ? 'Chưa thể lưu tổng tiền. Vui lòng thử lại.'
            : loi.message;
      } finally {
        d.save.disabled = false;
        d.cancel.disabled = false;
        d.close.disabled = false;
        d.save.textContent = 'Lưu';
      }
    };
    const da_luu_ban_nhap = gan_ban_nhap(d.form, chi_tieu_pham_vi(dot.maDotMua), {
      meta: {
        batch: dot.maDotMua,
      },
    });
    d.el.addEventListener('close', da_luu_ban_nhap.clear);
    d.el.showModal();
  };
}
function khoi_tao_di_cho(...tham_so) {
  return new TrangDiCho(...tham_so).khoi_tao();
}
export { khoi_tao_di_cho };
