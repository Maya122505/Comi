import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import {
  yeu_cau_du_lieu,
  hien_goi_y,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { cai_dat_chon_ngay } from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const mon_an_cac_loai = {
  CANH: 'Canh',
  KHO: 'Kho',
  XAO: 'Xào',
  CHIEN_RAN: 'Chiên/rán',
  LUOC_HAP: 'Luộc/hấp',
  MON_NUOC: 'Món nước',
  MON_TINH_BOT: 'Cơm/bún/mì',
  KHAC: 'Khác',
};
const bua_an_cac_ten = {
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
const ngay_ten = (ngay) =>
  new Intl.DateTimeFormat('vi-VN', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    timeZone: 'UTC',
  }).format(new Date(`${ngay}T00:00:00Z`));
const draftOwners = new WeakMap();
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
export class TrangLapThucDon extends TrangCoSo {
  constructor(
    vung_chua,
    {
      session: phien,
      start: ngay_bat_dau,
      onSaved: khi_da_luu,
      onCancel: khi_huy,
      presetDays = null,
    },
  ) {
    super(vung_chua, phien);
    this.presetDays = presetDays;
    this.vung_chua = vung_chua;
    this.phien = phien;
    this.ngay_bat_dau = ngay_bat_dau;
    this.khi_da_luu = khi_da_luu;
    this.khi_huy = khi_huy;
  }
  async khoi_tao() {
    const trang = this;
    trang.chu_so_huu = {};
    draftOwners.set(trang.vung_chua, trang.chu_so_huu);
    trang.kho_luu = ban_nhap('planning');
    trang.da_luu = trang.kho_luu.read();
    if (trang.da_luu?.start && !trang.ngay_bat_dau) trang.ngay_bat_dau = trang.da_luu.start;
    trang.ho_so = undefined;
    trang.lich = undefined;
    trang.du_lieu = null;
    trang.thu_tu = 0;
    trang.xem_truoc_ngay = null;
    trang.uu_tien_thu_tu = new Set();
    trang.da_chon = new Map();
    trang.cac_so_luong = new Map();
    trang.requestedTypes = new Map();
    trang.riceChoices = new Map();
    trang.bua_an_phut = new Map();
    trang.an_ngoai_ban_nhap = new Map();
    trang.dot_ban_nhap = new Map();
    trang.dot_cac_dich = new Map();
    trang.dang_chon_ngay = null;
    trang.ke_hoach_che_do = 'quick';
    trang.customInitialized = false;
    trang.luu_ban_nhap = () => {
      if (draftOwners.get(trang.vung_chua) !== trang.chu_so_huu || !trang.vung_chua.isConnected) {
        window.removeEventListener('pagehide', trang.luu_ban_nhap);
        return;
      }
      if (trang.vung_chua.querySelector('.planner'))
        trang.kho_luu.write({
          start: trang.lich?.start,
          chosen: [...trang.da_chon],
          counts: [...trang.cac_so_luong],
          types: [...trang.requestedTypes],
          rice: [...trang.riceChoices],
          mealMinutes: [...trang.bua_an_phut],
          eatOut: [...trang.an_ngoai_ban_nhap],
          batch: [...trang.dot_ban_nhap],
          batchTargets: [...trang.dot_cac_dich],
          priorityOrder: [...trang.uu_tien_thu_tu],
          activeDate: trang.dang_chon_ngay,
          previewDay: trang.xem_truoc_ngay,
          planMode: trang.ke_hoach_che_do,
          customInitialized: trang.customInitialized,
          model: trang.du_lieu,
        });
    };
    window.addEventListener('pagehide', trang.luu_ban_nhap);
    trang.vung_chua.addEventListener('input', () => queueMicrotask(trang.luu_ban_nhap));
    trang.vung_chua.addEventListener('change', () => queueMicrotask(trang.luu_ban_nhap));
    trang.vung_chua.addEventListener('click', () => queueMicrotask(trang.luu_ban_nhap));
    trang.cancel = () => {
      trang.kho_luu.clear();
      trang.khi_huy();
    };
    trang.vung_chua.innerHTML = '<p role="status">Đang tải điều kiện lập thực đơn…</p>';
    try {
      const [ho_so_phan_hoi, calRes] = await Promise.all([
        yeu_cau_du_lieu('/profile'),
        yeu_cau_du_lieu(
          `/calendar/week${trang.ngay_bat_dau ? `?start=${encodeURIComponent(trang.ngay_bat_dau)}` : ''}`,
        ),
      ]);
      trang.ho_so = ho_so_phan_hoi;
      trang.lich = calRes;
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.vung_chua.innerHTML =
        '<section class="card"><p role="alert"></p><button class="auth-secondary" type="button">Quay lại</button></section>';
      trang.vung_chua.querySelector('p').textContent = loi.message;
      trang.vung_chua.querySelector('button').onclick = trang.khi_huy;
      return;
    }
    if (!trang.vung_chua.isConnected) return;
    trang.co_da_luu_lua_chon =
      trang.da_luu?.start === trang.lich.start && Array.isArray(trang.da_luu.chosen);
    if (trang.da_luu && trang.da_luu.start === trang.lich.start) {
      if (Array.isArray(trang.da_luu.priorityOrder)) {
        for (const criterion of trang.da_luu.priorityOrder) {
          if (['OWN', 'FAVORITES', 'PANTRY'].includes(criterion))
            trang.uu_tien_thu_tu.add(criterion);
        }
      }
      for (const [bang_anh_xa, cac_muc] of [
        [trang.da_chon, trang.da_luu.chosen],
        [trang.cac_so_luong, trang.da_luu.counts],
        [trang.requestedTypes, trang.da_luu.types],
        [trang.riceChoices, trang.da_luu.rice],
        [trang.bua_an_phut, trang.da_luu.mealMinutes],
        [trang.an_ngoai_ban_nhap, trang.da_luu.eatOut],
        [trang.dot_ban_nhap, trang.da_luu.batch],
        [trang.dot_cac_dich, trang.da_luu.batchTargets],
      ])
        if (Array.isArray(cac_muc))
          for (const muc of cac_muc)
            if (Array.isArray(muc) && muc.length === 2) bang_anh_xa.set(...muc);
      trang.dang_chon_ngay = trang.da_luu.activeDate;
      trang.xem_truoc_ngay = trang.da_luu.previewDay;
      if (trang.da_luu.planMode === 'custom') trang.ke_hoach_che_do = 'custom';
      trang.customInitialized =
        trang.da_luu.customInitialized ?? trang.ke_hoach_che_do === 'custom';
      if (trang.da_luu.model?.proof) {
        try {
          trang.du_lieu = await yeu_cau_du_lieu('/planning/restore', {
            method: 'POST',
            body: {
              proof: trang.da_luu.model.proof,
            },
            csrf: trang.phien.csrfToken,
          });
        } catch (loi) {
          trang.du_lieu = null;
          if (![409, 422].includes(loi.status)) {
            trang.vung_chua.innerHTML =
              '<section class="card"><p role="alert">Chưa thể kiểm tra bản xem trước. Bản nháp vẫn được giữ.</p><button type="button" class="auth-secondary">Thử lại</button></section>';
            trang.vung_chua.querySelector('button').onclick = () =>
              khoi_tao_lap_thuc_don(trang.vung_chua, {
                session: trang.phien,
                start: trang.ngay_bat_dau,
                onSaved: trang.khi_da_luu,
                onCancel: trang.khi_huy,
              });
            return;
          }
        }
      }
    }
    if (Array.isArray(trang.presetDays) && trang.da_chon.size === 0 && trang.lich?.days?.length) {
      const todayIso = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Ho_Chi_Minh',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      }).format(new Date());
      trang.lich.days.forEach((dayObj, vi_tri) => {
        if (dayObj.date < todayIso) return;
        const srcDay = trang.presetDays[vi_tri];
        if (!srcDay) return;
        for (const m of srcDay.meals || []) {
          const cnt = (m.dishes || []).filter(
            (d) => !/^cơm trắng/i.test((d.tenMon || '').trim()),
          ).length;
          if (cnt > 0) trang.da_chon.set(`${dayObj.date}:${m.loaiBua}`, String(Math.min(8, cnt)));
        }
      });
    }
    if (!trang.ho_so.complete) {
      const thieu = [];
      if (trang.ho_so.nganSachTuan == null) thieu.push('ngân sách mua thực phẩm');
      if (!trang.ho_so.dungCu.length) thieu.push('dụng cụ nấu nướng');
      if (!trang.ho_so.cheDoAn) thieu.push('chế độ ăn');
      trang.vung_chua.innerHTML = `<section class="card">
      <h2>Chọn cấu hình trước khi lập thực đơn</h2>
      <p id="planning-missing"></p>
      <p class="auth-copy">Cấu hình gợi ý chỉ điền và lưu các mục còn thiếu. Kiểm tra các lựa chọn bên dưới trước khi áp dụng.</p>
      ${trang.ho_so.nganSachTuan == null ? '<label>Ngân sách tuần (VNĐ)<input id="planning-instant-budget" type="number" inputmode="numeric" min="1" step="1" value="500000" required></label>' : ''}
      <p id="planning-default-values"></p>
      <p id="planning-instant-err" role="alert"></p>
      <div class="editor-actions">
        <a class="soft-link" href="#/profile?quick=1">Tự thiết lập</a>
        <button type="button" class="auth-primary" id="planning-instant-default">Lưu cấu hình gợi ý</button>
      </div>
    </section>`;
      trang.vung_chua.querySelector('#planning-missing').textContent = thieu.length
        ? `Hồ sơ còn thiếu: ${thieu.join(', ')}.`
        : 'Vui lòng kiểm tra lại hồ sơ ăn uống.';
      const mac_dinh = [];
      if (trang.ho_so.nganSachTuan == null) mac_dinh.push(`${trang.ho_so.soNguoiAn || 1} người ăn`);
      if (!trang.ho_so.dungCu.length) mac_dinh.push('bộ dụng cụ nấu gợi ý');
      if (!trang.ho_so.cheDoAn) mac_dinh.push('Ăn bình thường');
      trang.vung_chua.querySelector('#planning-default-values').textContent = mac_dinh.join(' · ');
      const instantBtn = trang.vung_chua.querySelector('#planning-instant-default');
      const instantBudget = trang.vung_chua.querySelector('#planning-instant-budget');
      instantBtn.onclick = async () => {
        if (
          instantBudget &&
          (!instantBudget.reportValidity() || !/^[0-9]+$/.test(instantBudget.value))
        ) {
          trang.vung_chua.querySelector('#planning-instant-err').textContent =
            'Nhập ngân sách tuần bằng số nguyên lớn hơn 0.';
          return;
        }
        instantBtn.disabled = true;
        instantBtn.textContent = 'Đang chuẩn bị…';
        try {
          const toolsCat = await yeu_cau_du_lieu('/catalog/tools');
          const co_ban_cac_ma = toolsCat
            .filter((t) => /nồi|chảo|bếp/i.test(t.tenDungCu))
            .map((t) => t.maDungCu);
          const dung_cu_cac_ma = co_ban_cac_ma.length
            ? co_ban_cac_ma
            : toolsCat.slice(0, 3).map((t) => t.maDungCu);
          if (trang.ho_so.nganSachTuan == null) {
            await yeu_cau_du_lieu('/profile/budget', {
              method: 'PUT',
              body: {
                nganSachTuan: instantBudget.value,
                soNguoiAn: trang.ho_so.soNguoiAn || 1,
              },
              csrf: trang.phien.csrfToken,
            });
          }
          if (!trang.ho_so.dungCu.length && dung_cu_cac_ma.length) {
            await yeu_cau_du_lieu('/profile/tools', {
              method: 'PUT',
              body: {
                dungCu: dung_cu_cac_ma,
              },
              csrf: trang.phien.csrfToken,
            });
          }
          if (!trang.ho_so.cheDoAn) {
            await yeu_cau_du_lieu('/profile/diet', {
              method: 'PUT',
              body: {
                cheDoAn: 'AN_MAN',
                ngayAnChay: [],
                ngayKhongAnChay: [],
              },
              csrf: trang.phien.csrfToken,
            });
          }
          return khoi_tao_lap_thuc_don(trang.vung_chua, {
            session: trang.phien,
            start: trang.ngay_bat_dau,
            onSaved: trang.khi_da_luu,
            onCancel: trang.khi_huy,
          });
        } catch (loi) {
          trang.vung_chua.querySelector('#planning-instant-err').textContent =
            loi.message || 'Chưa thể áp dụng cấu hình nhanh.';
          instantBtn.disabled = false;
          instantBtn.textContent = 'Lưu cấu hình gợi ý';
        }
      };
      return;
    }
    trang.xem_truoc_che_do = 'day';
    if (trang.du_lieu) trang.hien_thi_xem_truoc();
    else trang.hien_thi_cau_hinh();
    trang.luu_ban_nhap();
  }
  hien_loi = (phan_tu, thong_bao) => {
    const trang = this;
    phan_tu.classList.add('planning-error');
    phan_tu.textContent = thong_bao;
    phan_tu.setAttribute('tabindex', '-1');
    phan_tu.focus({
      preventScroll: true,
    });
    phan_tu.scrollIntoView({
      block: 'nearest',
      behavior: 'smooth',
    });
  };
  hien_thi_cau_hinh = () => {
    const trang = this;
    if (!trang.vung_chua.isConnected) return;
    trang.vung_chua.innerHTML = `<section class="card planner planner-quick flow-wizard">
      <div class="flow-wizard-topbar">
        <button type="button" class="wizard-icon-btn flow-back-icon" id="planning-step-back" aria-label="Quay lại bước trước" hidden>←</button>
        <div class="flow-wizard-track" role="progressbar" aria-valuemin="1" aria-valuemax="3" aria-valuenow="1" style="flex:1;height:12px;border-radius:999px;background:#e2e8f0;overflow:hidden;">
          <span class="flow-wizard-fill" style="display:block;width:33%;height:12px;border-radius:999px;background:linear-gradient(90deg,#e11d48,#cc010a);">&nbsp;</span>
        </div>
        <span class="flow-wizard-counter" id="planning-step-counter">Bước 1 / 3</span>
        <button type="button" class="flow-wizard-skip" id="planning-step-skip" hidden>Bỏ qua &amp; Xem gợi ý</button>
        <button type="button" class="wizard-icon-btn flow-close-icon" id="planning-cancel" aria-label="Đóng">×</button>
      </div>
      <div class="flow-step is-active" data-flow-step="1">
        <p class="flow-wizard-eyebrow">Thời gian &amp; ngân sách</p>
        <header class="planning-top-bar"><div class="planning-title-area"><h2 id="planning-title">Tạo thực đơn</h2><label class="planning-week-picker"><span>Chọn tuần</span><input id="planning-week" type="date"></label></div></header>
        <div id="planning-profile" class="planning-profile-badges" aria-label="Ngân sách và chế độ ăn"></div>
        <details class="planning-budget-help">
          <summary>Cách tính dự toán</summary>
          <p>Chỉ tính nguyên liệu cần mua thêm. Nguyên liệu trong tủ lạnh được xem là đã đủ.</p>
          <p>Tiền tự nấu và ăn ngoài cùng tính vào mức tối đa mỗi ngày. Bạn có thể chi ít hơn mức này.</p>
        </details>
      </div>
      <div class="flow-step" data-flow-step="2" hidden>
        <p class="flow-wizard-eyebrow">Lịch nấu ăn trong tuần</p>
        <h3 class="flow-wizard-question">Bạn muốn tự nấu những bữa nào?</h3>
        <div class="planning-mode-switch" role="group" aria-label="Chế độ lập thực đơn">
          <button type="button" class="planning-mode-btn" data-plan-mode="quick" aria-pressed="true">Lập nhanh</button>
          <button type="button" class="planning-mode-btn" data-plan-mode="custom" aria-pressed="false">Lập theo từng bữa</button>
        </div>
        <div id="planning-quick-panel" class="planning-quick-panel">
          <div class="quick-panel-head">
            <strong>Lịch tự nấu</strong>
            <span class="quick-selected-badge" id="planning-quick-count">0 bữa đã chọn</span>
          </div>
          <div class="quick-preset-row">
            <button type="button" class="quick-chip" data-quick-preset="all">Cả ngày (3 bữa)</button>
            <button type="button" class="quick-chip" data-quick-preset="lunch-dinner">Trưa, tối (2 bữa)</button>
          </div>
        </div>
        <div class="planning-day-picker" aria-label="Chọn ngày" hidden></div>
        <div id="planning-days" hidden></div>
        <div id="planning-custom-types" hidden></div>
      </div>
      <div class="flow-step" data-flow-step="3" hidden>
        <p class="flow-wizard-eyebrow">Tùy chọn · Có thể bỏ qua</p>
        <section aria-labelledby="planning-priority-title">
          <h3 id="planning-priority-title" class="flow-wizard-question">Ưu tiên gợi ý món theo tiêu chí nào?</h3>
          <details class="planning-extra-opts" open>
            <summary><span>Chọn tiêu chí ưu tiên</span><span class="planning-details-chevron" aria-hidden="true"></span></summary>
            <p class="auth-copy" id="planning-priority-help">Chọn tiêu chí quan trọng nhất trước.</p>
            <div class="planning-priority-toggles">
              <label class="planning-ricecooker-toggle"><input type="checkbox" data-priority="OWN" aria-describedby="planning-priority-help"><span>Món mình đề xuất</span><output class="planning-priority-rank" aria-live="polite"></output></label>
              <label class="planning-ricecooker-toggle"><input type="checkbox" data-priority="FAVORITES" aria-describedby="planning-priority-help"><span>Món yêu thích</span><output class="planning-priority-rank" aria-live="polite"></output></label>
              <label class="planning-ricecooker-toggle"><input type="checkbox" data-priority="PANTRY" aria-describedby="planning-priority-help"><span>Món dùng nguyên liệu có sẵn</span><output class="planning-priority-rank" aria-live="polite"></output></label>
            </div>
          </details>
        </section>
      </div>
      <p id="planning-feedback" role="alert" aria-live="polite"></p>
      <div class="editor-actions flow-wizard-footer is-single-cta">
        <button type="button" class="auth-primary" id="planning-step-next">Tiếp tục</button>
        <button type="button" class="auth-primary" id="planning-generate" hidden>Xem gợi ý</button>
      </div>
    </section>`;
    const flowSteps = [...trang.vung_chua.querySelectorAll('.flow-step')];
    const flowFill = trang.vung_chua.querySelector('.flow-wizard-fill');
    const flowTrack = trang.vung_chua.querySelector('.flow-wizard-track');
    const flowCounter = trang.vung_chua.querySelector('#planning-step-counter');
    const flowSkip = trang.vung_chua.querySelector('#planning-step-skip');
    const flowBack = trang.vung_chua.querySelector('#planning-step-back');
    const flowCancel = trang.vung_chua.querySelector('#planning-cancel');
    const flowNext = trang.vung_chua.querySelector('#planning-step-next');
    const flowGen = trang.vung_chua.querySelector('#planning-generate');
    let planningStep = 1;
    const setPlanningStep = (nextIdx, dir = 'next') => {
      planningStep = nextIdx;
      const fbEl = trang.vung_chua.querySelector('#planning-feedback');
      if (fbEl) {
        fbEl.textContent = '';
        fbEl.classList.remove('planning-error');
      }
      flowSteps.forEach((el) => {
        const idx = Number(el.dataset.flowStep);
        const on = idx === planningStep;
        el.hidden = !on;
        el.classList.remove('is-active', 'anim-next', 'anim-prev');
        if (on) el.classList.add('is-active', dir === 'prev' ? 'anim-prev' : 'anim-next');
      });
      flowFill.style.width = `${Math.round((planningStep / flowSteps.length) * 100)}%`;
      flowTrack.setAttribute('aria-valuenow', String(planningStep));
      flowCounter.textContent = `Bước ${planningStep} / ${flowSteps.length}`;
      flowBack.hidden = planningStep === 1;
      flowNext.hidden = planningStep === flowSteps.length;
      flowGen.hidden = planningStep !== flowSteps.length;
      flowSkip.hidden = planningStep !== flowSteps.length;
    };
    flowBack.onclick = () => setPlanningStep(Math.max(1, planningStep - 1), 'prev');
    flowNext.onclick = () => {
      if (planningStep === 2 && trang.da_chon.size === 0) {
        const fbEl = trang.vung_chua.querySelector('#planning-feedback');
        if (fbEl) trang.hien_loi(fbEl, 'Vui lòng chọn ít nhất 1 bữa tự nấu trước khi tiếp tục.');
        return;
      }
      setPlanningStep(Math.min(flowSteps.length, planningStep + 1), 'next');
    };
    flowSkip.onclick = () => flowGen.click();
    const priorityInputs = trang.vung_chua.querySelectorAll('[data-priority]');
    const renderRanks = () => {
      const thu_tu = [...trang.uu_tien_thu_tu];
      for (const o_nhap of priorityInputs) {
        const rank = thu_tu.indexOf(o_nhap.dataset.priority) + 1;
        o_nhap.checked = rank > 0;
        o_nhap.closest('label').querySelector('output').textContent = rank || '';
      }
    };
    for (const o_nhap of priorityInputs) {
      o_nhap.addEventListener('change', () => {
        if (o_nhap.checked) trang.uu_tien_thu_tu.add(o_nhap.dataset.priority);
        else trang.uu_tien_thu_tu.delete(o_nhap.dataset.priority);
        renderRanks();
      });
    }
    renderRanks();
    const lam_moi_loai_cac_lua_chon = new Set();
    const rcToggle = trang.vung_chua.querySelector('#planning-ricecooker-only');
    if (rcToggle) {
      rcToggle.checked = sessionStorage.getItem('comi-ricecooker-mode') === '1';
      rcToggle.onchange = () => {
        sessionStorage.setItem('comi-ricecooker-mode', rcToggle.checked ? '1' : '');
        if (rcToggle.checked) {
          const rcTypes = ['KHO', 'LUOC_HAP', 'CANH', 'MON_TINH_BOT'];
          let vi_tri = 0;
          for (const [k, cnt] of trang.da_chon.entries()) {
            const hien_co = trang.requestedTypes.get(k);
            if (!hien_co || hien_co.every((v) => !v)) {
              const n = Number(cnt) || 1;
              trang.requestedTypes.set(
                k,
                Array.from(
                  {
                    length: n,
                  },
                  () => rcTypes[vi_tri++ % rcTypes.length],
                ),
              );
            }
          }
          for (const lam_moi_cac_loai of lam_moi_loai_cac_lua_chon) lam_moi_cac_loai();
        }
      };
    }
    trang.vung_chua.querySelector('#planning-title').textContent =
      `Tạo thực đơn cho ${trang.ho_so.soNguoiAn || 1} người`;
    const che_do_an_van_ban =
      trang.ho_so.cheDoAn === 'AN_MAN'
        ? 'Ăn bình thường'
        : trang.ho_so.cheDoAn === 'CHAY_TRUONG'
          ? 'Ăn chay trường'
          : 'Ăn chay linh hoạt';
    const hang_tuan_goc = BigInt(trang.ho_so.nganSachTuan.split('.')[0]);
    const tinh_tuan_an_ngoai = () => {
      let tong = 0n;
      for (const d of trang.lich.days) {
        for (const k of ['SANG', 'TRUA', 'TOI']) {
          if (trang.an_ngoai_ban_nhap.get(`${d.date}:${k}`)?.active) {
            const gia_tri = trang.an_ngoai_ban_nhap.get(`${d.date}:${k}`)?.cost || '0';
            if (/^\d+$/.test(gia_tri)) tong += BigInt(gia_tri);
          }
        }
      }
      return tong;
    };
    const updateHybridBadges = () => {
      const an_ngoai = tinh_tuan_an_ngoai();
      const con_lai = hang_tuan_goc > an_ngoai ? hang_tuan_goc - an_ngoai : 0n;
      const hang_ngay_lon_nhat = dinh_dang_tien((hang_tuan_goc / 7n).toString());
      const nhan_phan_tu = trang.vung_chua.querySelector('#planning-profile');
      if (!nhan_phan_tu) return;
      nhan_phan_tu.innerHTML = `
        <span class="profile-badge badge-budget">Ngân sách tuần: <strong>${dinh_dang_tien(trang.ho_so.nganSachTuan)}</strong></span>
        ${
          an_ngoai > 0n
            ? `<span class="profile-badge badge-eatout">Ăn ngoài của bạn: <strong>−${dinh_dang_tien(an_ngoai.toString())}</strong></span>
        <span class="profile-badge badge-remaining ${hang_tuan_goc < an_ngoai ? 'is-over' : ''}">Còn đi chợ: <strong>${hang_tuan_goc >= an_ngoai ? dinh_dang_tien(con_lai.toString()) : '0 VNĐ (Vượt)'}</strong></span>`
            : ''
        }
        <span class="profile-badge badge-daily">Mức tối đa mỗi ngày: <strong>${hang_ngay_lon_nhat}</strong></span>
        <span class="profile-badge badge-diet ${trang.ho_so.cheDoAn !== 'AN_MAN' ? 'is-veg' : ''}">${che_do_an_van_ban}</span>
      `;
    };
    updateHybridBadges();
    const bo_chon = trang.vung_chua.querySelector('#planning-week');
    bo_chon.value = trang.lich.start;
    bo_chon.onchange = async () => {
      const version = ++trang.thu_tu;
      const tao_nut = trang.vung_chua.querySelector('#planning-generate');
      tao_nut.disabled = true;
      try {
        const tiep_theo = await yeu_cau_du_lieu(
          `/calendar/week?start=${encodeURIComponent(bo_chon.value)}`,
        );
        if (!trang.vung_chua.isConnected || version !== trang.thu_tu) return;
        if (tiep_theo.start !== trang.lich.start) {
          trang.customInitialized = false;
          trang.da_chon.clear();
          trang.cac_so_luong.clear();
          trang.requestedTypes.clear();
          trang.riceChoices.clear();
          trang.bua_an_phut.clear();
          trang.an_ngoai_ban_nhap.clear();
          trang.dot_ban_nhap.clear();
          trang.dot_cac_dich.clear();
          trang.dang_chon_ngay = null;
        }
        trang.lich = tiep_theo;
        trang.hien_thi_cau_hinh();
      } catch (loi) {
        if (trang.vung_chua.isConnected && version === trang.thu_tu) {
          bo_chon.value = trang.lich.start;
          trang.hien_loi(
            trang.vung_chua.querySelector('#planning-feedback'),
            'Chưa tải được tuần mới. Bạn vẫn đang ở tuần trước đó. Hãy chọn lại ngày để thử lại.',
          );
          tao_nut.disabled = false;
        }
      }
    };
    cai_dat_chon_ngay(bo_chon);
    const hom_nay = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date());
    const hop_le_hom_nay = trang.lich.days.find((d) => d.date >= hom_nay)?.date || trang.lich.start;
    if (
      !trang.dang_chon_ngay ||
      trang.dang_chon_ngay < hom_nay ||
      !trang.lich.days.some((ngay) => ngay.date === trang.dang_chon_ngay)
    ) {
      trang.dang_chon_ngay = hop_le_hom_nay;
    }
    function hien_ngay(ngay) {
      trang.dang_chon_ngay = ngay;
      trang.vung_chua.querySelectorAll('#planning-days > section').forEach((phan_tu) => {
        phan_tu.hidden = phan_tu.dataset.date !== ngay;
      });
      trang.vung_chua
        .querySelectorAll('[data-config-day]')
        .forEach((phan_tu) =>
          phan_tu.setAttribute('aria-pressed', String(phan_tu.dataset.configDay === ngay)),
        );
    }
    for (const ngay of trang.lich.days) {
      const la_da_qua = ngay.date < hom_nay;
      const ngay_nut = document.createElement('button');
      ngay_nut.type = 'button';
      ngay_nut.dataset.configDay = ngay.date;
      ngay_nut.setAttribute('aria-label', `${ngay_ten(ngay.date)}${la_da_qua ? ' (Đã qua)' : ''}`);
      if (la_da_qua) {
        ngay_nut.classList.add('is-past-day');
        ngay_nut.dataset.past = 'true';
      }
      const parsed = new Date(`${ngay.date}T00:00:00Z`);
      const thu = document.createElement('span');
      thu.className = 'day-name';
      thu.textContent = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'][parsed.getUTCDay()];
      const ngay_ngay = document.createElement('strong');
      ngay_ngay.className = 'day-number';
      ngay_ngay.textContent = ngay.date.slice(8, 10);
      ngay_nut.append(thu, ngay_ngay);
      if (la_da_qua) {
        const da_qua_nhan = document.createElement('span');
        da_qua_nhan.className = 'day-past-badge';
        da_qua_nhan.textContent = 'Đã qua';
        ngay_nut.append(da_qua_nhan);
      }
      ngay_nut.onclick = () => hien_ngay(ngay.date);
      trang.vung_chua.querySelector('.planning-day-picker').append(ngay_nut);
      const nhom = document.createElement('section');
      nhom.className = `planning-day${la_da_qua ? ' is-past-day' : ''}`;
      nhom.dataset.date = ngay.date;
      nhom.hidden = ngay.date !== trang.dang_chon_ngay;
      const ngay_dau = document.createElement('div');
      ngay_dau.className = 'planning-day-header';
      const ngay_thong_tin = document.createElement('div');
      ngay_thong_tin.className = 'planning-day-info';
      const tieu_de_muc = document.createElement('h3');
      tieu_de_muc.textContent = ngay_ten(ngay.date);
      ngay_thong_tin.append(tieu_de_muc);
      const am_lich = document.createElement('small');
      am_lich.className = 'auth-copy';
      am_lich.textContent = ngay.lunar
        ? `Âm ${ngay.lunar.day}/${ngay.lunar.month}${ngay.lunar.leap ? ' nhuận' : ''}`
        : 'Ngoài miền lịch âm';
      ngay_thong_tin.append(am_lich);
      if (la_da_qua) {
        const da_qua_nhan = document.createElement('span');
        da_qua_nhan.className = 'planning-day-past-tag';
        da_qua_nhan.textContent = 'Đã qua';
        ngay_thong_tin.append(da_qua_nhan);
      }
      if (
        trang.ho_so.cheDoAn === 'CHAY_TRUONG' ||
        (trang.ho_so.cheDoAn === 'CHAY_LINH_HOAT' &&
          !(trang.ho_so.ngayKhongAnChay || []).includes(ngay.date) &&
          (trang.ho_so.ngayAnChay.includes(ngay.date) ||
            Boolean(ngay.lunar && [1, 15].includes(ngay.lunar.day))))
      ) {
        const nhan = document.createElement('span');
        nhan.className = 'planning-vegetarian';
        nhan.textContent = 'Chay';
        nhan.title = 'Ngày ăn chay';
        ngay_thong_tin.append(nhan);
      }
      ngay_dau.append(ngay_thong_tin);
      nhom.append(ngay_dau);
      if (la_da_qua) {
        const da_qua_bang_nhac = document.createElement('div');
        da_qua_bang_nhac.className = 'planning-past-banner';
        da_qua_bang_nhac.innerHTML =
          '<span>⏱ Ngày này đã trôi qua. Bạn hãy chọn nấu các bữa từ hôm nay trở đi.</span>';
        nhom.append(da_qua_bang_nhac);
      }
      for (const [kind, ten] of Object.entries(bua_an_cac_ten)) {
        const khoa = `${ngay.date}:${kind}`;
        const an_ngoai_du_lieu = trang.an_ngoai_ban_nhap.get(khoa);
        const accountEatsOut = Boolean(an_ngoai_du_lieu?.active);
        if (accountEatsOut) {
          trang.da_chon.delete(khoa);
        }
        if (la_da_qua) trang.da_chon.delete(khoa);
        const dong = document.createElement('div');
        dong.className = `planning-meal meal-${kind.toLowerCase()}${la_da_qua ? ' is-past-meal' : ''}${!la_da_qua && trang.da_chon.has(khoa) ? ' is-cooked' : ''}`;
        dong.dataset.kind = kind;
        const dau = document.createElement('div');
        dau.className = 'planning-meal-head';
        const nhan = document.createElement('label');
        nhan.className = 'meal-toggle-label';
        const o_danh_dau = document.createElement('input');
        o_danh_dau.type = 'checkbox';
        o_danh_dau.className = 'sr-only-input';
        o_danh_dau.dataset.meal = khoa;
        o_danh_dau.checked = !la_da_qua && trang.da_chon.has(khoa);
        if (la_da_qua) o_danh_dau.disabled = true;
        const bua_an_tieu_de = document.createElement('span');
        bua_an_tieu_de.className = 'meal-title';
        bua_an_tieu_de.textContent = ten;
        nhan.append(o_danh_dau, bua_an_tieu_de);
        const che_do_thanh = document.createElement('div');
        che_do_thanh.className = 'planning-meal-modes';
        che_do_thanh.setAttribute('role', 'group');
        che_do_thanh.setAttribute('aria-label', `Chế độ ${ten} ${ngay_ten(ngay.date)}`);
        const che_do_nau_nut = document.createElement('button');
        che_do_nau_nut.type = 'button';
        che_do_nau_nut.className = 'planning-mode-btn';
        che_do_nau_nut.dataset.mode = 'cook';
        che_do_nau_nut.textContent = 'Tự nấu';
        const che_do_an_nut = document.createElement('button');
        che_do_an_nut.type = 'button';
        che_do_an_nut.className = 'planning-mode-btn';
        che_do_an_nut.dataset.mode = 'eatout';
        che_do_an_nut.textContent = 'Ăn ngoài';
        const che_do_bo_qua_nut = document.createElement('button');
        che_do_bo_qua_nut.type = 'button';
        che_do_bo_qua_nut.className = 'planning-mode-btn';
        che_do_bo_qua_nut.dataset.mode = 'skip';
        che_do_bo_qua_nut.textContent = 'Bỏ bữa';
        if (la_da_qua) {
          che_do_nau_nut.disabled = true;
          che_do_an_nut.disabled = true;
          che_do_bo_qua_nut.disabled = true;
        }
        che_do_thanh.append(che_do_nau_nut, che_do_an_nut, che_do_bo_qua_nut);
        const so_luong_khung = document.createElement('div');
        so_luong_khung.className = 'meal-count-stepper';
        const countMinus = document.createElement('button');
        countMinus.type = 'button';
        countMinus.className = 'meal-count-btn';
        countMinus.textContent = '−';
        countMinus.setAttribute('aria-label', `Giảm số món ${ten}`);
        if (la_da_qua) countMinus.disabled = true;
        const so_luong_nhan = document.createElement('label');
        so_luong_nhan.className = 'planning-count-label';
        const so_luong = document.createElement('input');
        so_luong.type = 'number';
        so_luong.min = '1';
        so_luong.step = '1';
        so_luong.inputMode = 'numeric';
        so_luong.value = trang.cac_so_luong.get(khoa) ?? trang.da_chon.get(khoa) ?? '1';
        so_luong.dataset.count = khoa;
        so_luong.setAttribute('aria-label', `Số món ${ten} ${ngay_ten(ngay.date)}`);
        if (la_da_qua) so_luong.disabled = true;
        so_luong_nhan.append(so_luong);
        const so_luong_don_vi = document.createElement('span');
        so_luong_don_vi.className = 'meal-count-unit';
        so_luong_don_vi.textContent = 'món';
        const countPlus = document.createElement('button');
        countPlus.type = 'button';
        countPlus.className = 'meal-count-btn';
        countPlus.textContent = '+';
        countPlus.setAttribute('aria-label', `Tăng số món ${ten}`);
        if (la_da_qua) countPlus.disabled = true;
        countMinus.onclick = () => {
          const gia_tri = parseInt(so_luong.value, 10);
          if (gia_tri > 1) {
            so_luong.value = String(gia_tri - 1);
            so_luong.dispatchEvent(new Event('input'));
          }
        };
        countPlus.onclick = () => {
          const gia_tri = parseInt(so_luong.value, 10) || 1;
          if (gia_tri < 8) {
            so_luong.value = String(gia_tri + 1);
            so_luong.dispatchEvent(new Event('input'));
          }
        };
        so_luong_khung.append(countMinus, so_luong_nhan, so_luong_don_vi, countPlus);
        dau.append(nhan);
        const loai_cac_lua_chon = document.createElement('div');
        loai_cac_lua_chon.className = 'planning-type-options';
        loai_cac_lua_chon.hidden = la_da_qua;
        const loai_tieu_de = document.createElement('p');
        loai_tieu_de.className = 'planning-type-heading';
        loai_tieu_de.textContent = 'Tùy chọn loại món';
        const typeSlots = document.createElement('div');
        typeSlots.className = 'planning-type-slots';
        loai_cac_lua_chon.append(loai_tieu_de, typeSlots);
        function hien_thi_cac_loai() {
          typeSlots.replaceChildren();
          if (
            !/^[0-9]+$/.test(so_luong.value) ||
            BigInt(so_luong.value) < 1n ||
            BigInt(so_luong.value) > BigInt(Object.keys(mon_an_cac_loai).length)
          ) {
            typeSlots.textContent =
              'Hệ thống hiện có 8 nhóm món để phối hợp. Hãy điều chỉnh số món để chọn loại riêng.';
            return;
          }
          const cac_gia_tri = trang.requestedTypes.get(khoa) || [];
          for (let i = 0; i < Number(so_luong.value); i++) {
            const khung = document.createElement('label');
            khung.textContent = `Món ${i + 1}`;
            const o_chon = document.createElement('select');
            o_chon.setAttribute('aria-label', `Loại món ${ten} ${ngay_ten(ngay.date)} ${i + 1}`);
            o_chon.add(new Option('Để hệ thống chọn', ''));
            for (const [code, van_ban] of Object.entries(mon_an_cac_loai))
              o_chon.add(new Option(van_ban, code));
            o_chon.value = cac_gia_tri[i] || '';
            o_chon.onchange = () => {
              const tiep_theo = trang.requestedTypes.get(khoa) || [];
              tiep_theo[i] = o_chon.value || null;
              trang.requestedTypes.set(khoa, tiep_theo);
              if (!o_danh_dau.checked) {
                o_danh_dau.checked = true;
                trang.da_chon.set(khoa, so_luong.value);
                dong_bo_ngay();
              }
            };
            khung.append(o_chon);
            typeSlots.append(khung);
          }
        }
        lam_moi_loai_cac_lua_chon.add(hien_thi_cac_loai);
        hien_thi_cac_loai();
        so_luong.addEventListener('input', hien_thi_cac_loai);
        const com = document.createElement('div');
        com.className = 'planning-rice';
        const com_nhan = document.createElement('label');
        const com_o_danh_dau = document.createElement('input');
        com_o_danh_dau.type = 'checkbox';
        com_o_danh_dau.dataset.rice = khoa;
        const com_trang_thai = trang.riceChoices.get(khoa) || {
          enabled: true,
          tins: '1',
        };
        com_o_danh_dau.checked = !la_da_qua && com_trang_thai.enabled;
        if (la_da_qua) com_o_danh_dau.disabled = true;
        const riceCopy = document.createElement('span');
        riceCopy.className = 'rice-option-copy';
        const com_tieu_de = document.createElement('span');
        com_tieu_de.textContent = 'Cơm kèm';
        riceCopy.append(com_tieu_de);
        com_nhan.append(com_o_danh_dau, riceCopy);
        const com_so_tien = document.createElement('input');
        com_so_tien.type = 'text';
        com_so_tien.inputMode = 'decimal';
        com_so_tien.placeholder = '0,5';
        com_so_tien.value = com_trang_thai.tins;
        com_so_tien.dataset.riceAmount = khoa;
        com_so_tien.setAttribute(
          'aria-label',
          `Số lon gạo ${ten} ${ngay_ten(ngay.date)} cho cả nhóm`,
        );
        if (la_da_qua) com_so_tien.disabled = true;
        const so_tien_nhan = document.createElement('div');
        so_tien_nhan.className = 'rice-amount-control';
        so_tien_nhan.setAttribute('role', 'group');
        so_tien_nhan.setAttribute('aria-label', `Lượng gạo ${ten} ${ngay_ten(ngay.date)}`);
        const com_don_vi = document.createElement('span');
        com_don_vi.textContent = 'lon';
        const minus = document.createElement('button'),
          plus = document.createElement('button');
        for (const [tao_nut, van_ban, hanh_dong] of [
          [minus, '−', 'Giảm'],
          [plus, '+', 'Tăng'],
        ]) {
          tao_nut.type = 'button';
          tao_nut.className = 'rice-step';
          tao_nut.textContent = van_ban;
          tao_nut.setAttribute(
            'aria-label',
            `${hanh_dong} 0,5 lon gạo ${ten} ${ngay_ten(ngay.date)}`,
          );
        }
        if (la_da_qua) {
          minus.disabled = true;
          plus.disabled = true;
        }
        so_tien_nhan.append(minus, com_so_tien, com_don_vi, plus);
        const parsedRice = () => {
          const gia_tri = com_so_tien.value.trim().replace(',', '.');
          if (!/^\d+(\.\d+)?$/.test(gia_tri)) return null;
          const [phan_nguyen, phan_le = ''] = gia_tri.split('.');
          const ty_le = Math.max(1, phan_le.length),
            he_so = 10n ** BigInt(ty_le);
          return {
            value: BigInt(phan_nguyen) * he_so + BigInt(phan_le.padEnd(ty_le, '0')),
            factor: he_so,
            scale: ty_le,
          };
        };
        const cap_nhat_com = () => {
          trang.riceChoices.set(khoa, {
            enabled: com_o_danh_dau.checked,
            tins: com_so_tien.value,
          });
          so_tien_nhan.hidden = !com_o_danh_dau.checked;
          const parsed = parsedRice();
          minus.disabled = !parsed || parsed.value <= parsed.factor / 2n;
        };
        const stepRice = (direction) => {
          const parsed = parsedRice();
          if (!parsed || parsed.value <= 0n) {
            com_so_tien.value = '1';
            cap_nhat_com();
            return;
          }
          const tiep_theo = parsed.value + BigInt(direction) * (parsed.factor / 2n);
          if (tiep_theo <= 0n) return;
          const chu_so = tiep_theo.toString().padStart(parsed.scale + 1, '0');
          com_so_tien.value = (
            chu_so.slice(0, -parsed.scale) +
            '.' +
            chu_so.slice(-parsed.scale)
          ).replace(/\.?0+$/, '');
          cap_nhat_com();
        };
        minus.onclick = () => stepRice(-1);
        plus.onclick = () => stepRice(1);
        com_o_danh_dau.onchange = () => {
          if (com_o_danh_dau.checked && !o_danh_dau.checked) {
            o_danh_dau.checked = true;
            o_danh_dau.dispatchEvent(new Event('change'));
          }
          cap_nhat_com();
        };
        com_so_tien.oninput = cap_nhat_com;
        com.append(com_nhan, so_tien_nhan);
        cap_nhat_com();
        dong.append(dau, che_do_thanh);
        const tuy_chon = document.createElement('details');
        tuy_chon.className = 'planning-meal-options';
        tuy_chon.hidden = !o_danh_dau.checked;
        const cac_lua_chon_tieu_de = document.createElement('summary');
        cac_lua_chon_tieu_de.innerHTML =
          '<span>Tùy chỉnh bữa</span><span class="planning-details-chevron" aria-hidden="true"></span>';
        const mon_an_so_luong = document.createElement('div');
        mon_an_so_luong.className = 'planning-meal-setting';
        const mon_an_so_luong_van_ban = document.createElement('span');
        mon_an_so_luong_van_ban.textContent = 'Số món';
        mon_an_so_luong.append(mon_an_so_luong_van_ban, so_luong_khung);
        tuy_chon.append(cac_lua_chon_tieu_de, mon_an_so_luong, loai_cac_lua_chon, com);
        dong.append(tuy_chon);
        if (!la_da_qua) {
          const thoi_gian_nhan = document.createElement('label');
          thoi_gian_nhan.className = 'planning-meal-setting planning-meal-time';
          const thoi_gian_van_ban = document.createElement('span');
          thoi_gian_van_ban.textContent = 'Số phút nấu tối đa';
          const thoi_gian_o_nhap = document.createElement('input');
          thoi_gian_o_nhap.type = 'number';
          thoi_gian_o_nhap.min = '1';
          thoi_gian_o_nhap.step = '1';
          thoi_gian_o_nhap.inputMode = 'numeric';
          thoi_gian_o_nhap.placeholder = 'VD: 30';
          thoi_gian_o_nhap.setAttribute('aria-label', 'Thời gian nấu tối đa (phút, tùy chọn)');
          thoi_gian_o_nhap.value = trang.bua_an_phut.get(khoa) || '';
          thoi_gian_o_nhap.oninput = () => trang.bua_an_phut.set(khoa, thoi_gian_o_nhap.value);
          thoi_gian_nhan.append(thoi_gian_van_ban, thoi_gian_o_nhap);
          tuy_chon.append(thoi_gian_nhan);
          const thoi_gian_goi_y = document.createElement('small');
          thoi_gian_goi_y.id = `meal-time-hint-${ngay.date}-${kind}`;
          thoi_gian_goi_y.className = 'planning-meal-time-hint';
          thoi_gian_goi_y.textContent = 'Có thể để trống nếu không giới hạn.';
          thoi_gian_o_nhap.setAttribute('aria-describedby', thoi_gian_goi_y.id);
          tuy_chon.append(thoi_gian_goi_y);
        }
        if (!la_da_qua) {
          // Đột phá 2: Tùy chọn Ăn ngoài (trừ thẳng vào ngân sách đi chợ)
          const la_an_ngoai = accountEatsOut;
          const an_ngoai_thanh = document.createElement('div');
          an_ngoai_thanh.className = 'planning-eatout-bar' + (la_an_ngoai ? ' is-active' : '');
          const an_ngoai_nhan = document.createElement('label');
          an_ngoai_nhan.className = 'planning-eatout-label';
          const an_ngoai_o_danh_dau = document.createElement('input');
          an_ngoai_o_danh_dau.type = 'checkbox';
          an_ngoai_o_danh_dau.className = 'planning-eatout-check';
          an_ngoai_o_danh_dau.checked = la_an_ngoai;
          const eatOutSpan = document.createElement('span');
          eatOutSpan.innerHTML = `${bieu_tuong('store')} Bạn ăn ngoài`;
          const an_ngoai_goi_y = document.createElement('small');
          an_ngoai_goi_y.className = 'planning-eatout-hint';
          an_ngoai_goi_y.textContent =
            'Chỉ ghi nhận chi phí ăn ngoài của bạn; chi phí của người khác tính riêng.';
          an_ngoai_goi_y.hidden = !la_an_ngoai;
          const an_ngoai_ghi_chu = document.createElement('input');
          an_ngoai_ghi_chu.type = 'text';
          an_ngoai_ghi_chu.maxLength = 120;
          an_ngoai_ghi_chu.className = 'planning-eatout-note';
          an_ngoai_ghi_chu.placeholder = 'Tên món (vd: Mỳ Quảng)';
          an_ngoai_ghi_chu.value = an_ngoai_du_lieu?.note || '';
          an_ngoai_ghi_chu.setAttribute('aria-label', `Tên món ăn ngoài ${ten}`);
          an_ngoai_ghi_chu.hidden = !la_an_ngoai;
          const an_ngoai_o_nhap = document.createElement('input');
          an_ngoai_o_nhap.type = 'number';
          an_ngoai_o_nhap.min = '0';
          an_ngoai_o_nhap.step = '1000';
          an_ngoai_o_nhap.className = 'planning-eatout-input';
          an_ngoai_o_nhap.placeholder = 'Nhập tiền (đ)';
          an_ngoai_o_nhap.value = an_ngoai_du_lieu?.cost || '';
          an_ngoai_o_nhap.setAttribute('aria-label', `Chi phí ăn ngoài của bạn ${ten}`);
          an_ngoai_o_nhap.hidden = !la_an_ngoai;
          an_ngoai_nhan.append(an_ngoai_o_danh_dau, eatOutSpan);
          an_ngoai_thanh.append(an_ngoai_nhan, an_ngoai_goi_y, an_ngoai_ghi_chu, an_ngoai_o_nhap);
          let dot_thanh = null;
          let batchSel = null;
          const cap_nhat_an_ngoai_ban_nhap = () => {
            trang.an_ngoai_ban_nhap.set(khoa, {
              active: an_ngoai_o_danh_dau.checked,
              note: an_ngoai_ghi_chu.value,
              cost: an_ngoai_o_nhap.value,
            });
            updateHybridBadges();
            dong_bo_ngay();
          };
          const tap_an_ngoai = (dang_chon) => {
            an_ngoai_o_danh_dau.checked = dang_chon;
            const da_dung_lai_tu = trang.dot_cac_dich.get(khoa);
            if (dang_chon && da_dung_lai_tu) {
              const nguon_khoa = `${da_dung_lai_tu.date}:${da_dung_lai_tu.kind}`;
              const nguon_o_chon = trang.vung_chua
                .querySelector(`input[data-meal="${nguon_khoa}"]`)
                ?.closest('.planning-meal')
                ?.querySelector('.planning-batch-select');
              if (nguon_o_chon) {
                nguon_o_chon.value = '1';
                nguon_o_chon.dispatchEvent(new Event('change'));
              }
            }
            if (dang_chon && (trang.dot_ban_nhap.get(khoa) || 1) > 1) {
              trang.dot_ban_nhap.set(khoa, 1);
              if (batchSel) batchSel.value = '1';
              dot_thanh?.classList.remove('is-active');
              for (const [dich, nguon] of trang.dot_cac_dich) {
                if (nguon.date !== ngay.date || nguon.kind !== kind) continue;
                trang.dot_cac_dich.delete(dich);
                trang.vung_chua
                  .querySelector(`input[data-meal="${dich}"]`)
                  ?.closest('.planning-meal')
                  ?.querySelector('.planning-batch-reused-note')
                  ?.remove();
              }
            }
            an_ngoai_ghi_chu.hidden = !dang_chon;
            an_ngoai_o_nhap.hidden = !dang_chon;
            an_ngoai_goi_y.hidden = !dang_chon;
            an_ngoai_thanh.classList.toggle('is-active', dang_chon);
            if (dang_chon) {
              o_danh_dau.checked = false;
              trang.da_chon.delete(khoa);
            }
            dong_bo_che_do_cac_nut();
            cap_nhat_an_ngoai_ban_nhap();
            dong_bo_ngay();
          };
          const dong_bo_che_do_cac_nut = () => {
            const che_do = o_danh_dau.checked
              ? 'cook'
              : an_ngoai_o_danh_dau.checked
                ? 'eatout'
                : 'skip';
            che_do_nau_nut.classList.toggle('is-active', che_do === 'cook');
            che_do_an_nut.classList.toggle('is-active', che_do === 'eatout');
            che_do_bo_qua_nut.classList.toggle('is-active', che_do === 'skip');
            dong.classList.toggle('is-cooked', che_do === 'cook');
            dong.classList.toggle('is-eatout', che_do === 'eatout');
          };
          che_do_nau_nut.onclick = () => {
            o_danh_dau.checked = true;
            trang.da_chon.set(khoa, so_luong.value);
            if (an_ngoai_o_danh_dau.checked) tap_an_ngoai(false);
            dong_bo_ngay();
            dong_bo_che_do_cac_nut();
          };
          che_do_an_nut.onclick = () => {
            tap_an_ngoai(true);
            dong_bo_ngay();
            dong_bo_che_do_cac_nut();
          };
          che_do_bo_qua_nut.onclick = () => {
            if (o_danh_dau.checked) {
              o_danh_dau.checked = false;
              trang.da_chon.delete(khoa);
            }
            if (an_ngoai_o_danh_dau.checked) tap_an_ngoai(false);
            dong_bo_ngay();
            dong_bo_che_do_cac_nut();
          };
          dong_bo_che_do_cac_nut();
          an_ngoai_o_danh_dau.onchange = () => tap_an_ngoai(an_ngoai_o_danh_dau.checked);
          an_ngoai_ghi_chu.oninput = cap_nhat_an_ngoai_ban_nhap;
          an_ngoai_o_nhap.oninput = cap_nhat_an_ngoai_ban_nhap;
          o_danh_dau.onchange = () => {
            if (o_danh_dau.checked) {
              trang.da_chon.set(khoa, so_luong.value);
              if (an_ngoai_o_danh_dau.checked) tap_an_ngoai(false);
            } else {
              trang.da_chon.delete(khoa);
            }
            dong_bo_ngay();
            dong_bo_che_do_cac_nut();
          };
          so_luong.oninput = () => {
            trang.cac_so_luong.set(khoa, so_luong.value);
            if (o_danh_dau.checked) trang.da_chon.set(khoa, so_luong.value);
          };
          dong.append(an_ngoai_thanh);

          // Đột phá 1: Nấu 1 bữa ăn nhiều bữa (Sáng -> Trưa/Tối trong ngày, hoặc Trưa/Tối -> các bữa tiếp theo)
          if (kind === 'SANG' || kind === 'TRUA' || kind === 'TOI') {
            const hien_tai_he_so = trang.dot_ban_nhap.get(khoa) || 1;
            dot_thanh = document.createElement('div');
            dot_thanh.className = 'planning-batch-bar' + (hien_tai_he_so > 1 ? ' is-active' : '');
            const dot_nhan = document.createElement('label');
            dot_nhan.className = 'planning-batch-label';
            const dot_bieu_tuong = document.createElement('span');
            dot_bieu_tuong.textContent = 'Ghép bữa';
            batchSel = document.createElement('select');
            batchSel.className = 'planning-batch-select';
            batchSel.setAttribute('aria-label', `Nấu nhiều bữa ${ten} ${ngay_ten(ngay.date)}`);
            const cac_lua_chon =
              kind === 'SANG'
                ? [
                    ['1', 'Chỉ nấu bữa này'],
                    ['2', 'Ăn luôn Trưa nay (×2)'],
                    ['3', 'Ăn đến Tối nay (×3)'],
                  ]
                : kind === 'TRUA'
                  ? [
                      ['1', 'Chỉ nấu bữa này'],
                      ['2', 'Ăn luôn Tối nay (×2)'],
                      ['3', 'Ăn đến Trưa mai (×3)'],
                      ['4', 'Ăn 2 ngày (×4)'],
                    ]
                  : [
                      ['1', 'Chỉ nấu bữa này'],
                      ['2', 'Để dành Trưa mai (×2)'],
                      ['3', 'Để dành cả ngày mai (×3)'],
                      ['4', 'Ăn 2 ngày (×4)'],
                    ];
            for (const [gia_tri, van_ban] of cac_lua_chon)
              batchSel.add(new Option(van_ban, gia_tri));
            const lon_nhat_he_so = kind === 'SANG' ? 3 : 4;
            batchSel.value = String(
              hien_tai_he_so >= 1 && hien_tai_he_so <= lon_nhat_he_so ? hien_tai_he_so : 1,
            );
            dot_nhan.append(dot_bieu_tuong, batchSel);
            dot_thanh.append(dot_nhan);
            const nextSlotsFor = (sDate, sKind, m) => {
              const phan_hoi = [];
              let dtObj = new Date(`${sDate}T00:00:00Z`);
              let k = sKind;
              for (let i = 1; i < m; i++) {
                if (k === 'SANG') k = 'TRUA';
                else if (k === 'TRUA') k = 'TOI';
                else {
                  dtObj.setUTCDate(dtObj.getUTCDate() + 1);
                  k = 'TRUA';
                }
                phan_hoi.push({
                  date: dtObj.toISOString().slice(0, 10),
                  kind: k,
                });
              }
              return phan_hoi;
            };
            batchSel.onchange = () => {
              const moi_he_so = Number(batchSel.value);
              for (const [dich, nguon] of trang.dot_cac_dich) {
                if (nguon.date !== ngay.date || nguon.kind !== kind) continue;
                trang.dot_cac_dich.delete(dich);
                trang.vung_chua
                  .querySelector(`input[data-meal="${dich}"]`)
                  ?.closest('.planning-meal')
                  ?.querySelector('.planning-batch-reused-note')
                  ?.remove();
              }
              trang.dot_ban_nhap.set(khoa, moi_he_so);
              dot_thanh.classList.toggle('is-active', moi_he_so > 1);
              if (moi_he_so > 1) {
                if (an_ngoai_o_danh_dau.checked) tap_an_ngoai(false);
                if (!o_danh_dau.checked) {
                  o_danh_dau.checked = true;
                  trang.da_chon.set(khoa, so_luong.value);
                  dong.classList.add('is-cooked');
                  if (an_ngoai_o_danh_dau.checked) tap_an_ngoai(false);
                }
                const cac_loai = trang.requestedTypes.get(khoa) || [];
                if (!cac_loai[0]) {
                  cac_loai[0] = 'KHO';
                  trang.requestedTypes.set(khoa, cac_loai);
                  hien_thi_cac_loai();
                }
                const cac_dich = nextSlotsFor(ngay.date, kind, moi_he_so);
                for (const tSlot of cac_dich) {
                  trang.dot_cac_dich.set(`${tSlot.date}:${tSlot.kind}`, {
                    date: ngay.date,
                    kind,
                  });
                  const tRow = trang.vung_chua.querySelector(
                    `#planning-days > section[data-date="${tSlot.date}"] .meal-${tSlot.kind.toLowerCase()}`,
                  );
                  if (tRow) {
                    const tCheck = tRow.querySelector('input[data-meal]');
                    const tEatout = tRow.querySelector('.planning-eatout-check');
                    if (tEatout && tEatout.checked) {
                      tEatout.checked = false;
                      tEatout.dispatchEvent(new Event('change'));
                    }
                    if (tCheck && tCheck.checked) {
                      tCheck.checked = false;
                      tCheck.dispatchEvent(new Event('change'));
                    }
                    let ghi_chu = tRow.querySelector('.planning-batch-reused-note');
                    if (!ghi_chu) {
                      ghi_chu = document.createElement('p');
                      ghi_chu.className = 'planning-batch-reused-note';
                      tRow.append(ghi_chu);
                    }
                    ghi_chu.textContent = `Dùng lại món từ bữa ${bua_an_cac_ten[kind]} ${ngay.date.slice(8, 10)}/${ngay.date.slice(5, 7)} (đã ghép bữa)`;
                  }
                }
              }
              dong_bo_ngay();
            };
            tuy_chon.append(dot_thanh);
          }
          const nguon = trang.dot_cac_dich.get(khoa);
          if (nguon) {
            o_danh_dau.checked = false;
            trang.da_chon.delete(khoa);
            const ghi_chu = document.createElement('p');
            ghi_chu.className = 'planning-batch-reused-note';
            ghi_chu.textContent = `Dùng lại món từ bữa ${bua_an_cac_ten[nguon.kind]} ${ngay_ten(nguon.date)}`;
            dong.append(ghi_chu);
          }
        } else {
          o_danh_dau.onchange = () => {
            if (o_danh_dau.checked) trang.da_chon.set(khoa, so_luong.value);
            else trang.da_chon.delete(khoa);
            dong_bo_ngay();
          };
          so_luong.oninput = () => {
            trang.cac_so_luong.set(khoa, so_luong.value);
            if (o_danh_dau.checked) trang.da_chon.set(khoa, so_luong.value);
          };
        }
        nhom.append(dong);
      }
      const dong_bo_ngay = () => {
        for (const [nguon, he_so] of trang.dot_ban_nhap) {
          if (he_so <= 1 || trang.da_chon.has(nguon)) continue;
          trang.dot_ban_nhap.delete(nguon);
          const nguon_dong = trang.vung_chua
            .querySelector(`input[data-meal="${nguon}"]`)
            ?.closest('.planning-meal');
          const o_chon = nguon_dong?.querySelector('.planning-batch-select');
          if (o_chon) {
            o_chon.value = '1';
          }
          nguon_dong?.querySelector('.planning-batch-bar')?.classList.remove('is-active');
        }
        for (const [dich, nguon] of trang.dot_cac_dich) {
          if (trang.dot_ban_nhap.has(`${nguon.date}:${nguon.kind}`)) continue;
          trang.dot_cac_dich.delete(dich);
          trang.vung_chua
            .querySelector(`input[data-meal="${dich}"]`)
            ?.closest('.planning-meal')
            ?.querySelector('.planning-batch-reused-note')
            ?.remove();
        }
        const cac_khung = [...nhom.querySelectorAll('input[data-meal]')];
        for (const khung of cac_khung) {
          const bua_an_phan_tu = khung.closest('.planning-meal');
          if (!bua_an_phan_tu) continue;
          bua_an_phan_tu.classList.toggle('is-cooked', khung.checked);
          const tuy_chon = bua_an_phan_tu.querySelector('.planning-meal-options');
          tuy_chon.hidden = !khung.checked;
          const eatChk = bua_an_phan_tu.querySelector('.planning-eatout-check');
          const che_do = khung.checked ? 'cook' : eatChk?.checked ? 'eatout' : 'skip';
          bua_an_phan_tu.classList.toggle('is-eatout', che_do === 'eatout');
          bua_an_phan_tu
            .querySelectorAll('.planning-mode-btn')
            .forEach((b) => b.classList.toggle('is-active', b.dataset.mode === che_do));
        }
      };
      dong_bo_ngay();
      trang.vung_chua.querySelector('#planning-days').append(nhom);
    }
    hien_ngay(trang.dang_chon_ngay);
    const nhanh_bang = trang.vung_chua.querySelector('#planning-quick-panel');
    const ngay_bo_chon_phan_tu = trang.vung_chua.querySelector('.planning-day-picker');
    const cac_ngay_phan_tu = trang.vung_chua.querySelector('#planning-days');
    const nhanh_so_luong_phan_tu = trang.vung_chua.querySelector('#planning-quick-count');
    const cap_nhat_nhanh_so_luong = () => {
      if (nhanh_so_luong_phan_tu)
        nhanh_so_luong_phan_tu.textContent = `${trang.da_chon.size} bữa đã chọn`;
    };
    cap_nhat_nhanh_so_luong();
    const tap_ke_hoach_che_do = (che_do) => {
      const la_nhanh = che_do === 'quick';
      if (!la_nhanh && !trang.customInitialized) {
        trang.customInitialized = true;
        if (!Array.isArray(trang.presetDays))
          trang.vung_chua.querySelector('[data-quick-preset="all"]')?.click();
      }
      trang.ke_hoach_che_do = la_nhanh ? 'quick' : 'custom';
      trang.vung_chua
        .querySelectorAll('[data-plan-mode]')
        .forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.planMode === che_do)));
      if (nhanh_bang) nhanh_bang.hidden = !la_nhanh;
      if (ngay_bo_chon_phan_tu) ngay_bo_chon_phan_tu.hidden = la_nhanh;
      if (cac_ngay_phan_tu) cac_ngay_phan_tu.hidden = la_nhanh;
      trang.vung_chua.querySelector('#planning-custom-types').hidden = la_nhanh;
      cap_nhat_nhanh_so_luong();
    };
    trang.vung_chua.querySelectorAll('[data-plan-mode]').forEach((b) => {
      b.onclick = () => tap_ke_hoach_che_do(b.dataset.planMode);
    });
    const duoc_bat_cac_phan = [
      ...trang.vung_chua.querySelectorAll('#planning-days > section:not(.is-past-day)'),
    ];
    trang.vung_chua.querySelectorAll('[data-quick-preset]').forEach((nut) => {
      nut.onclick = () => {
        const preset = nut.dataset.quickPreset;
        trang.vung_chua
          .querySelectorAll('[data-quick-preset]')
          .forEach((x) => x.classList.toggle('is-selected', x === nut));
        const allowedMeals =
          preset === 'lunch-dinner' ? new Set(['TRUA', 'TOI']) : new Set(['SANG', 'TRUA', 'TOI']);
        for (const sec of duoc_bat_cac_phan) {
          sec.querySelectorAll('input[data-meal]').forEach((cb) => {
            const kind = cb.dataset.meal.split(':')[1];
            const shouldCheck = allowedMeals.has(kind);
            if (cb.checked !== shouldCheck) {
              cb.checked = shouldCheck;
              cb.dispatchEvent(new Event('change'));
            }
          });
        }
        cap_nhat_nhanh_so_luong();
      };
    });
    if (trang.da_chon.size === 0 && !trang.co_da_luu_lua_chon && !Array.isArray(trang.presetDays)) {
      trang.vung_chua.querySelector('[data-quick-preset="all"]')?.click();
    }
    tap_ke_hoach_che_do(trang.ke_hoach_che_do);
    trang.vung_chua
      .querySelector('.planner-quick')
      .addEventListener('change', cap_nhat_nhanh_so_luong);
    trang.vung_chua.scrollIntoView({
      block: 'start',
    });
    trang.vung_chua.querySelector('#planning-cancel').onclick = trang.cancel;
    trang.vung_chua.querySelector('#planning-generate').onclick = async (su_kien) => {
      const danh_gia = trang.vung_chua.querySelector('#planning-feedback');
      const cac_bua_an = [];
      for (const [khoa, gia_tri] of trang.da_chon) {
        const [ngay, kind] = khoa.split(':');
        if (ngay < hom_nay) {
          trang.da_chon.delete(khoa);
          continue;
        }
        if (!/^[0-9]+$/.test(gia_tri) || BigInt(gia_tri) < 1n) {
          trang.hien_loi(danh_gia, 'Số món của mỗi bữa phải là số nguyên từ 1 trở lên.');
          return;
        }
        // Emit a validated integer literal instead of converting through a lossy JS Number.
        const cac_loai = trang.requestedTypes.get(khoa);
        const loai_phan = cac_loai
          ? `,"types":${JSON.stringify(
              Array.from(
                {
                  length: Number(gia_tri) <= 8 ? Number(gia_tri) : 0,
                },
                (_, i) => cac_loai[i] || null,
              ),
            )}`
          : '';
        if (cac_loai && BigInt(gia_tri) > 8n) {
          trang.hien_loi(
            danh_gia,
            `Bữa ${bua_an_cac_ten[kind]} ${ngay_ten(ngay)} có số món lớn hơn số loại món hiện có. Hãy giảm số món của bữa này.`,
          );
          return;
        }
        const com = trang.riceChoices.get(khoa);
        let com_phan = '';
        if (com?.enabled) {
          const lon = com.tins.trim().replace(',', '.');
          if (!/^\d+(\.\d+)?$/.test(lon) || !/[1-9]/.test(lon)) {
            trang.hien_loi(
              danh_gia,
              `Vui lòng nhập số lon gạo lớn hơn 0 cho bữa ${bua_an_cac_ten[kind]} ${ngay_ten(ngay)}.`,
            );
            return;
          }
          com_phan = `,"riceTins":${JSON.stringify(lon)}`;
        }
        const he_so = trang.dot_ban_nhap.get(khoa) || 1;
        const phut = trang.bua_an_phut.get(khoa) || '';
        if (
          phut &&
          (!/^[0-9]+$/.test(phut) || !Number.isSafeInteger(Number(phut)) || Number(phut) < 1)
        ) {
          trang.hien_loi(
            danh_gia,
            `Thời gian tối đa của bữa ${bua_an_cac_ten[kind]} ${ngay_ten(ngay)} phải là số nguyên dương.`,
          );
          return;
        }
        const thoi_gian_phan = phut ? `,"maxMinutes":${Number(phut)}` : '';
        const he_so_phan = he_so > 1 ? `,"multiplier":${he_so}` : '';
        cac_bua_an.push(
          `{"date":${JSON.stringify(ngay)},"loaiBua":${JSON.stringify(kind)},"count":${BigInt(gia_tri).toString()}${he_so_phan}${loai_phan}${com_phan}${thoi_gian_phan}}`,
        );
      }
      if (!cac_bua_an.length) {
        trang.hien_loi(
          danh_gia,
          'Bạn chưa chọn bữa nào. Hãy tích ít nhất một bữa muốn tự nấu (từ hôm nay trở đi).',
        );
        return;
      }
      const an_ngoai_cac_bua_an = [];
      for (const [khoa, muc] of trang.an_ngoai_ban_nhap) {
        if (!muc.active) continue;
        const [ngay, kind] = khoa.split(':');
        const chi_phi = muc.cost || '0';
        if (!/^[0-9]+$/.test(chi_phi) || !Number.isSafeInteger(Number(chi_phi))) {
          trang.hien_loi(
            danh_gia,
            `Chi phí ăn ngoài của bữa ${bua_an_cac_ten[kind]} ${ngay_ten(ngay)} phải là số nguyên không âm.`,
          );
          return;
        }
        an_ngoai_cac_bua_an.push({
          ngayAn: ngay,
          loaiBua: kind,
          chiPhi: Number(chi_phi),
          ghiChu: muc.note.trim() || null,
        });
      }
      const an_ngoai_phan = `,"eatOutMeals":${JSON.stringify(an_ngoai_cac_bua_an)}`;
      const noi_dung_gui = `{"start":${JSON.stringify(trang.lich.start)},"meals":[${cac_bua_an.join(',')}]${an_ngoai_phan},"priorityOrder":${JSON.stringify([...trang.uu_tien_thu_tu])}}`;
      const tao_nut = su_kien.currentTarget;
      tao_nut.disabled = true;
      bo_chon.disabled = true;
      danh_gia.classList.remove('planning-error');
      danh_gia.textContent = 'Đang tạo thực đơn…';
      try {
        trang.du_lieu = await yeu_cau_du_lieu('/planning/preview', {
          method: 'POST',
          body: noi_dung_gui,
          csrf: trang.phien.csrfToken,
        });
        trang.hien_thi_xem_truoc();
      } catch (loi) {
        if (trang.vung_chua.isConnected) {
          trang.hien_loi(danh_gia, loi.message);
          tao_nut.disabled = false;
          bo_chon.disabled = false;
        }
      }
    };
    trang.luu_ban_nhap();
  };
  hien_thi_xem_truoc = () => {
    const trang = this;
    if (!trang.vung_chua.isConnected) return;
    trang.vung_chua.innerHTML =
      '<div class="planner-preview"><section class="card preview-header-card"><header class="preview-heading"><h2>Xem trước thực đơn</h2><p class="workflow-note"></p></header><div class="menu-tabs preview-tabs" role="group" aria-label="Chế độ xem trước"><button type="button" class="auth-secondary" data-preview-mode="day" aria-pressed="true">Theo ngày</button><button type="button" class="auth-secondary" data-preview-mode="week" aria-pressed="false">Theo tuần</button></div><div class="preview-day-picker" aria-label="Chọn ngày xem trước"></div></section><section class="planner preview-body-card"><div class="preview-day-heading"><h3 id="preview-day-title"></h3><p id="preview-day-total" role="status"></p></div><div id="preview-meals"></div></section><section class="card preview-footer-card"><dl class="preview-budget"></dl><p id="planning-feedback" role="alert" aria-live="polite"></p><div class="editor-actions preview-actions"><button type="button" class="auth-secondary" id="preview-cancel">Hủy</button><button type="button" class="auth-secondary" id="preview-edit"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>Điều chỉnh</button><button type="button" class="auth-primary" id="preview-save">Lưu thực đơn</button></div></section></div>';
    trang.vung_chua.querySelector('.preview-heading p').textContent =
      `Thực đơn dành cho ${trang.du_lieu.soNguoiAn || 1} người. Chọn từng ngày để xem và đổi món trước khi lưu.`;
    const cac_ngay = Array.from(
      {
        length: 7,
      },
      (_, i) => {
        const ngay = new Date(`${trang.du_lieu.start}T00:00:00Z`);
        ngay.setUTCDate(ngay.getUTCDate() + i);
        return ngay.toISOString().slice(0, 10);
      },
    );
    const an_ngoai_tong = BigInt(String(trang.du_lieu.eatOutTotal || '0').split('.')[0]);
    const metrics =
      an_ngoai_tong > 0n
        ? [
            ['Còn lại để tự nấu', trang.du_lieu.nganSach],
            ['Mức tối đa mỗi ngày', trang.du_lieu.nganSachNgay],
            ['Ước tính tự nấu', trang.du_lieu.tongDuToan],
          ]
        : [
            ['Ngân sách tuần', trang.du_lieu.nganSach],
            ['Mức tối đa mỗi ngày', trang.du_lieu.nganSachNgay],
            ['Ước tính cả tuần', trang.du_lieu.tongDuToan],
          ];
    for (const [vi_tri, [nhan, gia_tri]] of metrics.entries()) {
      const nhom = document.createElement('div');
      if (vi_tri === 2) nhom.className = 'preview-budget-main';
      const tieu_de = document.createElement('dt');
      tieu_de.textContent = nhan;
      const so_tien = document.createElement('dd');
      so_tien.textContent = dinh_dang_tien(gia_tri);
      nhom.append(tieu_de, so_tien);
      trang.vung_chua.querySelector('.preview-budget').append(nhom);
    }
    if (!cac_ngay.includes(trang.xem_truoc_ngay))
      trang.xem_truoc_ngay = trang.du_lieu.meals[0]?.date || trang.du_lieu.start;
    for (const ngay of cac_ngay) {
      const tao_nut = document.createElement('button');
      tao_nut.type = 'button';
      tao_nut.dataset.previewDate = ngay;
      tao_nut.setAttribute('aria-label', ngay_ten(ngay));
      const thu = document.createElement('span');
      thu.className = 'day-name';
      const so = document.createElement('strong');
      so.className = 'day-number';
      thu.textContent = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'][
        new Date(`${ngay}T00:00:00Z`).getUTCDay()
      ];
      so.textContent = ngay.slice(8);
      tao_nut.append(thu, so);
      tao_nut.onclick = () => {
        trang.xem_truoc_ngay = ngay;
        trang.xem_truoc_che_do = 'day';
        hien_thi_ngay();
      };
      trang.vung_chua.querySelector('.preview-day-picker').append(tao_nut);
    }
    trang.vung_chua.querySelectorAll('[data-preview-mode]').forEach((nut) => {
      nut.onclick = () => {
        trang.xem_truoc_che_do = nut.dataset.previewMode;
        hien_thi_ngay();
      };
    });
    function tinh_ngay_tong(dich_ngay) {
      const tong = trang.du_lieu.meals
        .filter((bua_an) => bua_an.date === dich_ngay)
        .reduce(
          (tong, bua_an) =>
            tong +
            bua_an.dishes.reduce(
              (chi_phi, mon_an) => chi_phi + BigInt(mon_an.chiPhi.split('.')[0]),
              0n,
            ) +
            BigInt(bua_an.rice?.chiPhi?.split('.')[0] || '0'),
          0n,
        );
      const an_ngoai = (trang.du_lieu.eatOutMeals || [])
        .filter((bua_an) => bua_an.ngayAn === dich_ngay)
        .reduce((tong, bua_an) => tong + BigInt(String(bua_an.chiPhi).split('.')[0]), 0n);
      return tong + an_ngoai;
    }
    function hien_thi_cac_bua_an_cho_ngay(dich_ngay, vung_chua_noi_dung) {
      for (const [kind, nhan] of Object.entries(bua_an_cac_ten)) {
        const bua_an_vi_tri = trang.du_lieu.meals.findIndex(
            (bua_an) => bua_an.date === dich_ngay && bua_an.loaiBua === kind,
          ),
          bua_an = trang.du_lieu.meals[bua_an_vi_tri];
        const the = document.createElement('section');
        the.className = 'meal-card preview-meal';
        if (!bua_an) the.classList.add('preview-meal-empty');
        const dau = document.createElement('div');
        dau.className = 'preview-meal-heading';
        const tieu_de = document.createElement('h3');
        tieu_de.textContent = nhan;
        dau.append(tieu_de);
        if (bua_an) {
          const so_luong = document.createElement('span');
          so_luong.textContent = `${bua_an.count} món${bua_an.rice ? ' + cơm' : ''}`;
          dau.append(so_luong);
        }
        the.append(dau);
        const tai_khoan_an_ngoai = trang.du_lieu.eatOutMeals?.find(
          (e) => e.ngayAn === dich_ngay && e.loaiBua === kind,
        );
        if (bua_an?.maxMinutes != null) {
          const thoi_gian = document.createElement('p');
          thoi_gian.textContent = `Thời gian ước tính: ${bua_an.estimatedMinutes} / ${bua_an.maxMinutes} phút`;
          the.append(thoi_gian);
        }
        if (!bua_an) {
          const srcRef = trang.dot_cac_dich.get(`${dich_ngay}:${kind}`);
          const srcMeal = srcRef
            ? trang.du_lieu.meals.find((m) => m.date === srcRef.date && m.loaiBua === srcRef.kind)
            : null;
          if (srcMeal?.dishes?.length) {
            the.classList.remove('preview-meal-empty');
            const dung_lai_nhan = document.createElement('span');
            dung_lai_nhan.textContent = `Ăn lại món bữa ${bua_an_cac_ten[srcRef.kind]} ${srcRef.date.slice(8, 10)}/${srcRef.date.slice(5, 7)}`;
            dau.append(dung_lai_nhan);
            for (const mon_an of srcMeal.dishes) {
              const dong = document.createElement('div');
              dong.className = 'menu-dish preview-dish';
              const main = document.createElement('div');
              main.className = 'preview-dish-main';
              const anh = document.createElement('img');
              anh.className = 'menu-dish-photo';
              anh.src = lay_anh_mon(
                mon_an.tenMon,
                mon_an.loaiChayMan,
                mon_an.loaiMon,
                mon_an.duongDanAnh || '',
              );
              anh.alt = mon_an.tenMon;
              anh.loading = 'lazy';
              const noi_dung = document.createElement('div');
              noi_dung.className = 'preview-dish-body';
              const ten = document.createElement('strong');
              ten.textContent = mon_an.tenMon;
              const che_do_an = document.createElement('span');
              che_do_an.className = 'preview-diet';
              che_do_an.textContent = `Ghép bữa từ bữa ${bua_an_cac_ten[srcRef.kind]}`;
              noi_dung.append(ten, che_do_an);
              main.append(anh, noi_dung);
              dong.append(main);
              the.append(dong);
            }
          } else {
            const rong = document.createElement('p');
            rong.className = 'auth-copy';
            if (tai_khoan_an_ngoai) {
              rong.textContent = `Bạn ăn ngoài (${dinh_dang_tien(String(tai_khoan_an_ngoai.chiPhi))})`;
            } else {
              rong.textContent = 'Không tự nấu';
            }
            the.append(rong);
          }
        } else {
          bua_an.dishes.forEach((mon_an, slotIndex) => {
            const dong = document.createElement('div');
            dong.className = 'menu-dish preview-dish';
            const main = document.createElement('div');
            main.className = 'preview-dish-main';
            const anh = document.createElement('img');
            anh.className = 'menu-dish-photo';
            anh.src = lay_anh_mon(
              mon_an.tenMon,
              mon_an.loaiChayMan,
              mon_an.loaiMon,
              mon_an.duongDanAnh || '',
            );
            anh.alt = mon_an.tenMon;
            anh.loading = 'lazy';
            const noi_dung = document.createElement('div');
            noi_dung.className = 'preview-dish-body';
            const ten = document.createElement('strong');
            ten.textContent = mon_an.tenMon;
            const tieu_de_muc = document.createElement('div');
            tieu_de_muc.className = 'preview-dish-heading';
            const chi_phi = document.createElement('span');
            chi_phi.className = 'preview-dish-cost';
            chi_phi.textContent = dinh_dang_tien(mon_an.chiPhi);
            tieu_de_muc.append(ten, chi_phi);
            const cac_thao_tac = document.createElement('div');
            cac_thao_tac.className = 'preview-dish-actions';
            const tao_nut = document.createElement('button');
            tao_nut.type = 'button';
            tao_nut.className = 'auth-secondary preview-swap-action';
            tao_nut.title = 'Đổi món';
            tao_nut.innerHTML = bieu_tuong('repeat');
            tao_nut.dataset.swap = `${bua_an_vi_tri}:${slotIndex}`;
            tao_nut.setAttribute('aria-label', `Đổi món ${mon_an.tenMon}`);
            tao_nut.onclick = () => trang.chon_mon_thay_the(bua_an_vi_tri, slotIndex);
            cac_thao_tac.append(tao_nut);
            noi_dung.append(tieu_de_muc, cac_thao_tac);
            main.append(anh, noi_dung);
            dong.append(main);
            the.append(dong);
          });
          if (bua_an.rice) {
            const dong = document.createElement('div');
            dong.className = 'preview-rice';
            const tren = document.createElement('div');
            tren.className = 'preview-rice-top';
            const ten = document.createElement('strong');
            ten.textContent = 'Cơm trắng';
            const chi_phi = document.createElement('span');
            chi_phi.className = 'preview-rice-cost';
            chi_phi.textContent = dinh_dang_tien(bua_an.rice.chiPhi);
            tren.append(ten, chi_phi);
            dong.append(tren);
            the.append(dong);
          }
        }
        vung_chua_noi_dung.append(the);
      }
    }
    function hien_thi_ngay() {
      trang.vung_chua
        .querySelectorAll('[data-preview-mode]')
        .forEach((nut) =>
          nut.setAttribute(
            'aria-pressed',
            String(nut.dataset.previewMode === trang.xem_truoc_che_do),
          ),
        );
      trang.vung_chua
        .querySelectorAll('[data-preview-date]')
        .forEach((tao_nut) =>
          tao_nut.setAttribute(
            'aria-pressed',
            String(
              trang.xem_truoc_che_do === 'day' &&
                tao_nut.dataset.previewDate === trang.xem_truoc_ngay,
            ),
          ),
        );
      trang.vung_chua.querySelector('.preview-day-picker').hidden =
        trang.xem_truoc_che_do === 'week';
      const ngay_tieu_de = trang.vung_chua.querySelector('.preview-day-heading');
      const bodyCard = trang.vung_chua.querySelector('.preview-body-card');
      const danh_sach = trang.vung_chua.querySelector('#preview-meals');
      bodyCard.classList.toggle('is-week-mode', trang.xem_truoc_che_do === 'week');
      danh_sach.classList.toggle('is-week-mode', trang.xem_truoc_che_do === 'week');
      danh_sach.replaceChildren();
      if (trang.xem_truoc_che_do === 'week') {
        ngay_tieu_de.hidden = true;
        for (const d of cac_ngay) {
          const ngay_khung = document.createElement('section');
          ngay_khung.className = 'preview-week-day';
          const dh = document.createElement('div');
          dh.className = 'preview-day-heading';
          const h3 = document.createElement('h3');
          h3.textContent = ngay_ten(d);
          const tot = document.createElement('p');
          tot.textContent = `Ước tính ${dinh_dang_tien(String(tinh_ngay_tong(d)))} / ${dinh_dang_tien(trang.du_lieu.nganSachNgay)}`;
          dh.append(h3, tot);
          const mealsGrid = document.createElement('div');
          mealsGrid.className = 'preview-week-meals';
          hien_thi_cac_bua_an_cho_ngay(d, mealsGrid);
          ngay_khung.append(dh, mealsGrid);
          danh_sach.append(ngay_khung);
        }
      } else {
        ngay_tieu_de.hidden = false;
        const xem_truoc_tieu_de = trang.vung_chua.querySelector('#preview-day-title');
        xem_truoc_tieu_de.textContent = ngay_ten(trang.xem_truoc_ngay);
        xem_truoc_tieu_de.hidden = true;
        trang.vung_chua.querySelector('#preview-day-total').textContent =
          `Ước tính ${dinh_dang_tien(String(tinh_ngay_tong(trang.xem_truoc_ngay)))} / ${dinh_dang_tien(trang.du_lieu.nganSachNgay)}`;
        hien_thi_cac_bua_an_cho_ngay(trang.xem_truoc_ngay, danh_sach);
      }
    }
    hien_thi_ngay();
    trang.vung_chua.scrollIntoView({
      block: 'start',
    });
    trang.vung_chua.querySelector('#preview-cancel').onclick = trang.cancel;
    trang.vung_chua.querySelector('#preview-edit').onclick = () => {
      trang.du_lieu = null;
      trang.xem_truoc_ngay = null;
      trang.hien_thi_cau_hinh();
    };
    trang.vung_chua.querySelector('#preview-save').onclick = trang.xac_nhan_hop_thoai;
    trang.luu_ban_nhap();
  };
  chon_mon_thay_the = (bua_an_vi_tri, slotIndex) => {
    const trang = this;
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog replacement-dialog';
    hop_thoai.innerHTML =
      '<h2>Chọn món thay thế</h2><div class="replacement-choices" role="status">Đang tải…</div><p role="alert" class="replace-error"></p><button type="button" class="auth-secondary">Đóng</button>';
    hop_thoai.setAttribute('aria-label', 'Chọn món thay thế');
    trang.vung_chua.append(hop_thoai);
    hop_thoai.querySelector('button').onclick = () => hop_thoai.close();
    hop_thoai.onclose = () => hop_thoai.remove();
    let dang_doi = false;
    hop_thoai.oncancel = (su_kien) => {
      if (dang_doi) su_kien.preventDefault();
    };
    sap_xep_hop_thoai(hop_thoai);
    hop_thoai.showModal();
    async function tai_cac_lua_chon() {
      const bang_noi_dung = hop_thoai.querySelector('.replacement-choices');
      try {
        const ket_qua = await yeu_cau_du_lieu('/planning/alternatives', {
          method: 'POST',
          body: {
            proof: trang.du_lieu.proof,
            mealIndex: bua_an_vi_tri,
            slotIndex,
          },
          csrf: trang.phien.csrfToken,
        });
        if (!hop_thoai.isConnected) return;
        bang_noi_dung.replaceChildren();
        if (!ket_qua.choices.length)
          bang_noi_dung.textContent = 'Chưa có món thay thế đáp ứng các điều kiện của kế hoạch.';
        for (const mon_an of ket_qua.choices) {
          const tao_nut = document.createElement('button');
          tao_nut.type = 'button';
          tao_nut.className = 'auth-secondary';
          const ten = document.createElement('span');
          ten.textContent = mon_an.tenMon;
          const chi_phi = document.createElement('span');
          chi_phi.className = 'replacement-cost';
          chi_phi.textContent = dinh_dang_tien(mon_an.chiPhi);
          tao_nut.append(ten, chi_phi);
          tao_nut.onclick = async () => {
            dang_doi = true;
            const cac_nut = hop_thoai.querySelectorAll('button');
            cac_nut.forEach((x) => {
              x.disabled = true;
            });
            try {
              trang.du_lieu = await yeu_cau_du_lieu('/planning/swap', {
                method: 'POST',
                body: {
                  proof: trang.du_lieu.proof,
                  mealIndex: bua_an_vi_tri,
                  slotIndex,
                  maPhienBan: mon_an.maPhienBan,
                },
                csrf: trang.phien.csrfToken,
              });
              hop_thoai.close();
              trang.hien_thi_xem_truoc();
            } catch (loi) {
              trang.hien_loi(hop_thoai.querySelector('.replace-error'), loi.message);
              cac_nut.forEach((x) => {
                x.disabled = false;
              });
            } finally {
              dang_doi = false;
            }
          };
          bang_noi_dung.append(tao_nut);
        }
      } catch (loi) {
        trang.hien_loi(bang_noi_dung, loi.message);
        const thu_lai = document.createElement('button');
        thu_lai.type = 'button';
        thu_lai.className = 'auth-secondary';
        thu_lai.textContent = 'Thử lại';
        thu_lai.onclick = tai_cac_lua_chon;
        bang_noi_dung.append(thu_lai);
      }
    }
    tai_cac_lua_chon();
  };
  xac_nhan_hop_thoai = () => {
    const trang = this;
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog confirm-save-dialog';
    hop_thoai.setAttribute('aria-label', 'Xác nhận lưu thực đơn');
    hop_thoai.innerHTML =
      '<h2>Xác nhận lưu thực đơn</h2><p>Lưu thực đơn để dùng các bữa đã chọn khi lập danh sách đi chợ.</p><p class="confirm-error" role="alert"></p><div class="editor-actions"><button type="button" class="auth-secondary" id="confirm-back">Quay lại</button><button type="button" class="auth-primary" id="confirm-save">Lưu thực đơn</button></div>';
    trang.vung_chua.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    hop_thoai.querySelector('#confirm-back').onclick = () => hop_thoai.close();
    sap_xep_hop_thoai(hop_thoai, {
      size: 'compact',
    });
    hop_thoai.showModal();
    let saving = false;
    hop_thoai.oncancel = (su_kien) => {
      if (saving) su_kien.preventDefault();
    };
    hop_thoai.querySelector('#confirm-save').onclick = async () => {
      if (saving) return;
      saving = true;
      const cac_nut = hop_thoai.querySelectorAll('button');
      cac_nut.forEach((x) => {
        x.disabled = true;
      });
      hop_thoai.querySelector('.confirm-error').textContent = 'Đang lưu…';
      try {
        const da_luu = await yeu_cau_du_lieu('/planning/confirm', {
          method: 'POST',
          body: {
            proof: trang.du_lieu.proof,
          },
          csrf: trang.phien.csrfToken,
        });
        trang.kho_luu.clear();
        hop_thoai.close();
        hien_goi_y({
          title: 'Đã lưu thực đơn tuần',
          body: 'Chọn các bữa cần mua để Comi gom nguyên liệu thành một danh sách.',
          actions: [
            {
              label: 'Lập danh sách đi chợ',
              href: `#/shopping?start=${encodeURIComponent(da_luu.start)}`,
              primary: true,
            },
          ],
        });
        if (trang.vung_chua.isConnected) trang.khi_da_luu(da_luu.start);
      } catch (loi) {
        trang.hien_loi(
          hop_thoai.querySelector('.confirm-error'),
          loi.status === 0 || loi.status >= 500
            ? 'Chưa thể lưu thực đơn. Nội dung đang chọn vẫn được giữ. Vui lòng thử lại.'
            : loi.message,
        );
        cac_nut.forEach((x) => {
          x.disabled = false;
        });
        saving = false;
      }
    };
  };
}
function khoi_tao_lap_thuc_don(...tham_so) {
  return new TrangLapThucDon(...tham_so).khoi_tao();
}
export { khoi_tao_lap_thuc_don };
