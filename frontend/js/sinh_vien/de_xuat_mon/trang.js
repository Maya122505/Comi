import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { tao_phan_tu } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import {
  hien_goi_y,
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261228-audit-fix-v1';
import { ban_nhap, gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import {
  lay_anh_mon,
  lay_anh_nguyen_lieu,
} from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { tao_o_tai_anh_nguyen_lieu } from '../../dung_chung/hinh_anh/o_tai_anh.js?v=20261224-hero-contrast-fix';
import { luu_anh } from '../../dung_chung/hinh_anh/tai_anh.js?v=20261228-audit-fix-v1';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const mealLabels = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
function tao_truong(nhan, the, ten, loai = 'text', bat_buoc = true) {
  const khung = tao_phan_tu('label', undefined);
  const textSpan = tao_phan_tu('span', nhan, 'field-label-text');
  if (bat_buoc) {
    const star = tao_phan_tu('span', ' *', 'required-mark');
    star.setAttribute('aria-hidden', 'true');
    textSpan.append(star);
  }
  khung.append(textSpan);
  const o_nhap = document.createElement(the);
  o_nhap.name = ten;
  if (the === 'input') o_nhap.type = loai;
  o_nhap.required = Boolean(bat_buoc);
  khung.append(o_nhap);
  return [khung, o_nhap];
}
function tao_nut(nhan, hanh_dong) {
  const b = tao_phan_tu('button', nhan, 'auth-secondary');
  b.type = 'button';
  b.onclick = hanh_dong;
  return b;
}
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
const de_xuat_trang_thai = {
  CHO_DUYET: 'Chờ duyệt công khai',
  DA_DUYET: 'Đã công khai',
  TU_CHOI: 'Từ chối công khai',
};
function doc_huong_dan_nau(van_ban) {
  if (van_ban && typeof van_ban === 'object') {
    const legacy = doc_huong_dan_nau(van_ban.huongDanCheBien);
    return {
      ...legacy,
      description: van_ban.moTaNgan ?? legacy.description,
      prepTime: van_ban.thoiGianChuanBi == null ? legacy.prepTime : String(van_ban.thoiGianChuanBi),
      cookTime: van_ban.thoiGianNau == null ? legacy.cookTime : String(van_ban.thoiGianNau),
      difficulty: van_ban.doKho ?? legacy.difficulty,
      tip: van_ban.meoNau ?? legacy.tip,
    };
  }
  let cleanText = van_ban || '';
  let mo_ta = '',
    prepTime = '',
    nau_thoi_gian = '',
    difficulty = '',
    meo = '';
  const mo_ta_khop = cleanText.match(/\[MÔ TẢ:\s*([^\]]+)\]/i);
  if (mo_ta_khop) {
    mo_ta = mo_ta_khop[1].trim();
    cleanText = cleanText.replace(mo_ta_khop[0], '').trim();
  }
  const thong_tin_khop = cleanText.match(
    /\[(?:CHUẨN BỊ:\s*([^|\]]+))?(?:\s*\|\s*)?(?:(?:NẤU|THỜI GIAN):\s*([^|\]]+))?(?:\s*\|\s*)?(?:ĐỘ KHÓ:\s*([^\]]+))?\]/i,
  );
  if (thong_tin_khop) {
    if (thong_tin_khop[1]) prepTime = thong_tin_khop[1].replace(/phút/gi, '').trim();
    if (thong_tin_khop[2]) nau_thoi_gian = thong_tin_khop[2].replace(/phút/gi, '').trim();
    if (thong_tin_khop[3]) difficulty = thong_tin_khop[3].trim();
    cleanText = cleanText.replace(thong_tin_khop[0], '').trim();
  } else {
    const tgMatch = cleanText.match(/\[THỜI GIAN:\s*([^\]]+)\]/i);
    if (tgMatch) {
      nau_thoi_gian = tgMatch[1].replace(/phút/gi, '').trim();
      cleanText = cleanText.replace(tgMatch[0], '').trim();
    }
  }
  const meo_khop = cleanText.match(/\[MẸO:\s*([^\]]+)\]/i);
  if (meo_khop) {
    meo = meo_khop[1].trim();
    cleanText = cleanText.replace(meo_khop[0], '').trim();
  }
  return {
    instructions: cleanText.trim(),
    description: mo_ta,
    prepTime,
    cookTime: nau_thoi_gian,
    difficulty,
    tip: meo,
  };
}
export { doc_huong_dan_nau };
let activeEditorLoader = null;
let dang_cho_mo_de_xuat = null;
function mo_sua_de_xuat(de_xuat_du_lieu, che_do = 'create', onSaved = null) {
  if (activeEditorLoader) {
    activeEditorLoader(de_xuat_du_lieu, che_do, onSaved);
  } else {
    dang_cho_mo_de_xuat = {
      proposalData: de_xuat_du_lieu,
      mode: che_do,
      onSaved,
    };
    if (!location.hash.startsWith('#/dishes')) {
      location.hash = '#/dishes';
    }
  }
}
export { mo_sua_de_xuat };
function mo_lich_su_de_xuat(vung_chua, onChecked, autoExpand = false, dich_mon_an_ten = '') {
  const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog');
  const tieu_de = tao_phan_tu('h2', 'Đề xuất của tôi'),
    cac_ket_qua = tao_phan_tu('div');
  tieu_de.id = 'proposal-history-title';
  hop_thoai.setAttribute('aria-labelledby', tieu_de.id);
  hop_thoai.append(tieu_de, cac_ket_qua);
  hop_thoai.addEventListener('close', () => hop_thoai.remove());
  vung_chua.append(hop_thoai);
  sap_xep_hop_thoai(hop_thoai, {
    size: 'compact',
  });
  hop_thoai.showModal();
  async function tai(truoc) {
    cac_ket_qua.replaceChildren(tao_phan_tu('p', 'Đang tải đề xuất…'));
    try {
      const du_lieu = await yeu_cau_du_lieu(
        truoc ? `/proposals?before=${encodeURIComponent(truoc)}` : '/proposals',
      );
      if (!hop_thoai.open) return;
      cac_ket_qua.replaceChildren();
      if (!du_lieu.items.length) cac_ket_qua.append(tao_phan_tu('p', 'Bạn chưa gửi đề xuất nào.'));
      if (du_lieu.items.some((muc) => muc.trangThaiDuyet !== 'DA_DUYET')) {
        cac_ket_qua.append(
          tao_phan_tu(
            'p',
            'Quản trị viên duyệt để chia sẻ món với mọi người. Món đã có trong Kho món ăn của bạn thì bạn dùng riêng được ngay.',
            'auth-copy',
          ),
        );
      }
      let openedTarget = false;
      const cleanTarget = (dich_mon_an_ten || '').trim().toLowerCase();
      for (const muc of du_lieu.items) {
        const dong = tao_phan_tu('section', undefined, 'proposal-row');
        dong.dataset.status = muc.trangThaiDuyet;
        dong.setAttribute('role', 'button');
        dong.setAttribute('tabindex', '0');
        dong.setAttribute('aria-label', `Xem chi tiết đề xuất ${muc.tenMon}`);
        const tom_tat = tao_phan_tu('div', undefined, 'proposal-summary');
        const main = tao_phan_tu('div', undefined, 'proposal-main');
        const titleLine = tao_phan_tu('div', undefined, 'proposal-title-line');
        const mon_an_tieu_de = tao_phan_tu('strong', muc.tenMon, 'proposal-dish-name');
        const badgeCls =
          muc.trangThaiDuyet === 'TU_CHOI'
            ? 'badge-rejected'
            : muc.trangThaiDuyet === 'DA_DUYET'
              ? 'badge-approved'
              : 'badge-pending';
        const trang_thai_nhan = tao_phan_tu(
          'span',
          de_xuat_trang_thai[muc.trangThaiDuyet] || muc.trangThaiDuyet,
          `proposal-status-badge ${badgeCls}`,
        );
        titleLine.append(mon_an_tieu_de, trang_thai_nhan);
        main.append(titleLine);
        const chevron = tao_phan_tu('span', '›', 'proposal-chevron');
        chevron.setAttribute('aria-hidden', 'true');
        const mo_trong_bo_soan_thao = () => {
          hop_thoai.close();
          mo_sua_de_xuat(muc, muc.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
        };
        dong.onclick = mo_trong_bo_soan_thao;
        dong.onkeydown = (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            mo_trong_bo_soan_thao();
          }
        };
        tom_tat.append(main, chevron);
        dong.append(tom_tat);
        const matchesTarget = cleanTarget && muc.tenMon.toLowerCase().includes(cleanTarget);
        if (matchesTarget && !openedTarget) {
          openedTarget = true;
          setTimeout(
            () =>
              dong.scrollIntoView({
                block: 'nearest',
                behavior: 'smooth',
              }),
            50,
          );
        }
        cac_ket_qua.append(dong);
      }
      if (truoc) cac_ket_qua.append(tao_nut('Về danh sách mới nhất', () => tai()));
      if (du_lieu.nextBefore)
        cac_ket_qua.append(tao_nut('Xem đề xuất cũ hơn', () => tai(du_lieu.nextBefore)));
      if (!truoc) onChecked?.();
    } catch (loi) {
      if (hop_thoai.open)
        cac_ket_qua.replaceChildren(
          tao_phan_tu('p', loi.message),
          tao_nut('Thử lại', () => tai(truoc)),
        );
    }
  }
  tai();
}
export { mo_lich_su_de_xuat };
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
export class TrangDeXuatMon extends TrangCoSo {
  constructor(vung_chua, khi_san_sang = () => {}, phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.khi_san_sang = khi_san_sang;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.phien = undefined;
    trang.danh_muc = undefined;
    trang.cac_dong = [];
    trang.thu_tu = 0;
    trang.bo_hen_gio = undefined;
    trang.vung_chua.textContent = 'Đang tải danh mục nguyên liệu và dụng cụ…';
    try {
      trang.phien = trang.phien_da_xac_minh ?? (await yeu_cau_xac_thuc('me'));
      trang.danh_muc = await yeu_cau_du_lieu('/proposals/options');
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.vung_chua.replaceChildren(tao_phan_tu('p', loi.message));
      const lien_ket = tao_phan_tu('a', 'Đến Hồ sơ để đăng nhập', 'soft-link');
      lien_ket.href = '#/profile';
      trang.vung_chua.append(
        lien_ket,
        tao_nut('Thử lại', () => khoi_tao_de_xuat(trang.vung_chua, trang.khi_san_sang)),
      );
      return;
    }
    if (!trang.vung_chua.isConnected) return;
    trang.vung_chua.innerHTML =
      '<section class="card shopping-card"><h2>Đề xuất món ăn</h2><button type="button" id="proposal-open" class="auth-primary">Đề xuất món ăn</button><p id="proposal-success" role="status"></p></section><div id="proposal-editor"></div>';
    trang.bo_soan_thao = trang.vung_chua.querySelector('#proposal-editor');
    trang.thanh_cong = trang.vung_chua.querySelector('#proposal-success');
    trang.mo = trang.vung_chua.querySelector('#proposal-open');
    trang.mo.onclick = () => trang.mo_bieu_mau(null, 'create');
    trang.khi_san_sang(trang.mo, trang.vung_chua.querySelector('section'));
    activeEditorLoader = (de_xuat_du_lieu, che_do, onSaved = null) => {
      trang.mo_bieu_mau(de_xuat_du_lieu, che_do, onSaved);
      setTimeout(() => {
        trang.bo_soan_thao.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        });
      }, 50);
    };
    if (dang_cho_mo_de_xuat) {
      const { proposalData: de_xuat_du_lieu, mode: che_do, onSaved } = dang_cho_mo_de_xuat;
      dang_cho_mo_de_xuat = null;
      activeEditorLoader(de_xuat_du_lieu, che_do, onSaved);
    } else if (ban_nhap('proposal-editor').read()) {
      trang.mo_bieu_mau();
    }
  }
  mo_bieu_mau = (de_xuat_du_lieu = null, che_do = 'create', onSaved = null) => {
    const trang = this;
    const isEditMode = che_do === 'edit';
    const la_sua_mon_rieng = che_do === 'private-edit';
    const la_giao_dien_che_do = che_do === 'view';
    const la_tuy_chon_che_do = Boolean(de_xuat_du_lieu);
    const dang_cho = la_tuy_chon_che_do ? null : ban_nhap('proposal-editor').read();
    let uncertain = false;
    trang.cac_dong = [];
    trang.bo_soan_thao.replaceChildren();
    trang.mo.disabled = true;
    trang.thanh_cong.textContent = '';
    const bieu_mau = tao_phan_tu(
      'form',
      undefined,
      `card shopping-card proposal-form ${la_giao_dien_che_do ? 'is-view-mode' : ''}`,
    );
    trang.bo_soan_thao.append(bieu_mau);
    const tren_thanh = tao_phan_tu('div', undefined, 'proposal-top-bar');
    const topBack = tao_phan_tu(
      'button',
      la_sua_mon_rieng
        ? '← Quay lại kho món ăn'
        : la_tuy_chon_che_do
          ? '← Quay lại Đề xuất của tôi'
          : '← Quay lại danh sách món',
      'soft-link proposal-top-back-btn',
    );
    topBack.type = 'button';
    topBack.onclick = () => dong_bo_soan_thao();
    tren_thanh.append(topBack);
    bieu_mau.append(tren_thanh);

    // 1. Top status banner for review or editing rejected proposals / private dishes
    if (de_xuat_du_lieu) {
      const bang_nhac = tao_phan_tu('div', undefined, 'proposal-status-banner');
      if (la_sua_mon_rieng) {
        bang_nhac.classList.add('banner-pending');
        const nhan_dong = tao_phan_tu('div', undefined, 'banner-badge-row');
        nhan_dong.append(
          tao_phan_tu('span', 'Món riêng của bạn', 'proposal-status-badge badge-pending'),
          tao_phan_tu('strong', 'Chỉnh sửa công thức món riêng'),
        );
        const goi_y = tao_phan_tu(
          'p',
          'Khi lưu, Comi tạo phiên bản công thức mới để bảo toàn thực đơn bạn đã lập trước đó.',
          'banner-tip',
        );
        bang_nhac.append(nhan_dong, goi_y);
      } else if (isEditMode) {
        bang_nhac.classList.add('banner-rejected');
        const nhan_dong = tao_phan_tu('div', undefined, 'banner-badge-row');
        nhan_dong.append(
          tao_phan_tu('span', 'Từ chối công khai', 'proposal-status-badge badge-rejected'),
          tao_phan_tu('strong', 'Đề xuất cần chỉnh sửa để duyệt lại'),
        );
        const ly_do_khung = tao_phan_tu('div', undefined, 'banner-reason-box');
        ly_do_khung.append(
          tao_phan_tu('strong', 'Lý do từ chối: '),
          tao_phan_tu(
            'span',
            de_xuat_du_lieu.lyDoTuChoi || 'Vui lòng bổ sung thêm thông tin theo yêu cầu.',
            'proposal-reason',
          ),
        );
        const goi_y = tao_phan_tu(
          'p',
          'Bạn có thể chỉnh sửa các thông tin bên dưới (nguyên liệu, cách nấu, định lượng...) rồi bấm "Gửi lại đề xuất" để Quản trị viên duyệt lại.',
          'banner-tip',
        );
        bang_nhac.append(nhan_dong, ly_do_khung, goi_y);
      } else if (de_xuat_du_lieu.trangThaiDuyet === 'DA_DUYET') {
        bang_nhac.classList.add('banner-approved');
        const nhan_dong = tao_phan_tu('div', undefined, 'banner-badge-row');
        nhan_dong.append(
          tao_phan_tu('span', 'Đã công khai', 'proposal-status-badge badge-approved'),
          tao_phan_tu('strong', 'Đề xuất đã được duyệt và đưa vào kho món'),
        );
        const goi_y = tao_phan_tu(
          'p',
          'Công thức món ăn này đã được phê duyệt và công khai trong kho món chung để mọi sinh viên cùng tham khảo. Bạn đang xem lại nội dung đã gửi.',
          'banner-tip',
        );
        bang_nhac.append(nhan_dong, goi_y);
      } else {
        bang_nhac.classList.add('banner-pending');
        const nhan_dong = tao_phan_tu('div', undefined, 'banner-badge-row');
        nhan_dong.append(
          tao_phan_tu('span', 'Đang chờ duyệt', 'proposal-status-badge badge-pending'),
          tao_phan_tu('strong', 'Đề xuất đang chờ Quản trị viên xem xét'),
        );
        const goi_y = tao_phan_tu(
          'p',
          'Đề xuất của bạn đang trong danh sách chờ duyệt. Dưới đây là thông tin chi tiết bạn đã gửi.',
          'banner-tip',
        );
        bang_nhac.append(nhan_dong, goi_y);
      }
      bieu_mau.append(bang_nhac);
    }
    bieu_mau.addEventListener(
      'invalid',
      (su_kien) => {
        const o_nhap = su_kien.target;
        const nhan =
          o_nhap.closest('label')?.querySelector('.field-label-text')?.textContent ||
          o_nhap.closest('label')?.firstChild?.textContent ||
          'thông tin';
        const cleanLabel = nhan.replace(/\*/g, '').trim();
        o_nhap.setCustomValidity(
          o_nhap.name === 'soLuong'
            ? 'Vui lòng nhập định lượng lớn hơn 0, tối đa 3 chữ số thập phân.'
            : `Vui lòng bổ sung ${cleanLabel}.`,
        );
      },
      true,
    );
    bieu_mau.addEventListener('input', (su_kien) => {
      if (su_kien.target.setCustomValidity) su_kien.target.setCustomValidity('');
    });

    // --- Section 1: Thông tin cơ bản ---
    const [ten_khung, ten] = tao_truong('Tên món ăn', 'input', 'tenMon', 'text', true);
    ten.maxLength = 200;
    ten.placeholder = 'Ví dụ: Canh rau ngót nấu thịt băm';
    const [nguoi_khung, nguoi] = tao_truong(
      'Khẩu phần',
      'input',
      'soNguoiCongThuc',
      'number',
      true,
    );
    nguoi.min = '1';
    nguoi.step = '1';
    nguoi.value = '1';
    nguoi.placeholder = 'Số người ăn (ví dụ: 2)';
    const [che_do_an_khung, che_do_an] = tao_truong(
      'Chế độ ăn',
      'select',
      'loaiChayMan',
      'text',
      true,
    );
    for (const [gia_tri, van_ban] of [
      ['MAN', 'Mặn'],
      ['CHAY', 'Chay'],
    ]) {
      const o = tao_phan_tu('option', van_ban);
      o.value = gia_tri;
      che_do_an.append(o);
    }
    const [loai_khung, loai] = tao_truong('Loại món', 'select', 'loaiMon', 'text', true);
    for (const [gia_tri, nhan] of [
      ['', 'Chọn loại món'],
      ['CANH', 'Canh'],
      ['KHO', 'Kho'],
      ['XAO', 'Xào'],
      ['CHIEN_RAN', 'Chiên/rán'],
      ['LUOC_HAP', 'Luộc/hấp'],
      ['MON_NUOC', 'Món nước'],
      ['MON_TINH_BOT', 'Cơm/bún/mì'],
      ['KHAC', 'Khác'],
    ]) {
      const lua_chon = tao_phan_tu('option', nhan);
      lua_chon.value = gia_tri;
      loai.append(lua_chon);
    }

    // Modern Photo Uploader Component
    const anh_phan = tao_phan_tu('div', undefined, 'proposal-photo-section');
    const anh_nhan = tao_phan_tu('label', undefined, 'proposal-photo-label');
    anh_nhan.append(tao_phan_tu('span', 'Ảnh món ăn', 'field-label-text'));
    const dropzone = tao_phan_tu('div', undefined, 'proposal-dropzone');
    dropzone.id = 'proposal-photo-dropzone';
    const tep_o_nhap = document.createElement('input');
    tep_o_nhap.type = 'file';
    tep_o_nhap.accept = 'image/*';
    tep_o_nhap.className = 'proposal-photo-file-input';
    tep_o_nhap.hidden = true;

    // 1. Empty State
    const rong_trang_thai = tao_phan_tu('div', undefined, 'dropzone-empty-state');
    const iconCircle = tao_phan_tu('div', undefined, 'dropzone-icon-circle');
    iconCircle.innerHTML = `
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>
        <circle cx="12" cy="13" r="4"/>
      </svg>
    `;
    const van_ban_nhom = tao_phan_tu('div', undefined, 'dropzone-text-group');
    van_ban_nhom.innerHTML = `
      <span class="dropzone-primary-text">Bấm để tải ảnh lên <span class="dropzone-muted-text desktop-only">hoặc kéo thả vào đây</span></span>
      <span class="dropzone-sub-text">Hỗ trợ JPG, PNG, WebP (tối đa 5MB)</span>
    `;
    rong_trang_thai.append(iconCircle, van_ban_nhom);

    // 2. Preview State
    const xem_truoc_trang_thai = tao_phan_tu('div', undefined, 'dropzone-preview-state');
    xem_truoc_trang_thai.hidden = true;
    const xem_truoc_anh = document.createElement('img');
    xem_truoc_anh.className = 'dropzone-preview-img';
    xem_truoc_anh.alt = 'Ảnh món ăn';
    xem_truoc_anh.loading = 'lazy';
    const xem_truoc_cac_thao_tac = tao_phan_tu('div', undefined, 'dropzone-preview-actions');
    const changeBtn = tao_phan_tu('button', undefined, 'dropzone-action-btn change-btn');
    changeBtn.type = 'button';
    changeBtn.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
        <path d="M3 3v5h5"/>
        <path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/>
        <path d="M16 21v-5h5"/>
      </svg>
      <span>Đổi ảnh</span>
    `;
    const xoa_nut = tao_phan_tu('button', undefined, 'dropzone-action-btn remove-btn');
    xoa_nut.type = 'button';
    xoa_nut.innerHTML = `
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 6h18m-2 0v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6m3 0V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>
      </svg>
      <span>Bỏ ảnh</span>
    `;
    xem_truoc_cac_thao_tac.append(changeBtn, xoa_nut);
    xem_truoc_trang_thai.append(xem_truoc_anh, xem_truoc_cac_thao_tac);
    dropzone.append(tep_o_nhap, rong_trang_thai, xem_truoc_trang_thai);
    anh_phan.append(anh_nhan, dropzone);
    let tuy_chon_anh_du_lieu_dia_chi = null;
    const tap_anh = (du_lieu_dia_chi) => {
      tuy_chon_anh_du_lieu_dia_chi = du_lieu_dia_chi;
      if (du_lieu_dia_chi) {
        xem_truoc_anh.src = du_lieu_dia_chi;
        rong_trang_thai.hidden = true;
        xem_truoc_trang_thai.hidden = false;
        dropzone.classList.add('has-preview');
      } else {
        tep_o_nhap.value = '';
        rong_trang_thai.hidden = false;
        xem_truoc_trang_thai.hidden = true;
        dropzone.classList.remove('has-preview');
      }
    };
    dropzone.onclick = (e) => {
      if (la_giao_dien_che_do) return;
      if (e.target.closest('.remove-btn')) {
        e.stopPropagation();
        tap_anh(null);
        return;
      }
      tep_o_nhap.click();
    };
    tep_o_nhap.onchange = () => {
      const tep = tep_o_nhap.files?.[0];
      if (!tep) return;
      if (!tep.type.startsWith('image/')) {
        hien_goi_y({
          title: 'Tệp ảnh chưa hợp lệ',
          body: 'Vui lòng chọn tệp hình ảnh (JPG, PNG, WebP).',
        });
        return;
      }
      const reader = new FileReader();
      reader.onload = (e) => {
        tap_anh(e.target?.result);
      };
      reader.readAsDataURL(tep);
    };
    dropzone.ondragover = (e) => {
      if (la_giao_dien_che_do) return;
      e.preventDefault();
      dropzone.classList.add('is-dragover');
    };
    dropzone.ondragleave = () => {
      dropzone.classList.remove('is-dragover');
    };
    dropzone.ondrop = (e) => {
      if (la_giao_dien_che_do) return;
      e.preventDefault();
      dropzone.classList.remove('is-dragover');
      const tep = e.dataTransfer?.files?.[0];
      if (!tep) return;
      if (!tep.type.startsWith('image/')) {
        hien_goi_y({
          title: 'Tệp ảnh chưa hợp lệ',
          body: 'Vui lòng chọn tệp hình ảnh (JPG, PNG, WebP).',
        });
        return;
      }
      const reader = new FileReader();
      reader.onload = (su_kien) => {
        tap_anh(su_kien.target?.result);
      };
      reader.readAsDataURL(tep);
    };
    if (de_xuat_du_lieu) {
      const mac_dinh_dia_chi =
        de_xuat_du_lieu.duongDanAnh ||
        lay_anh_mon(
          de_xuat_du_lieu.tenMon || '',
          de_xuat_du_lieu.loaiChayMan || 'MAN',
          de_xuat_du_lieu.loaiMon || '',
        );
      tap_anh(mac_dinh_dia_chi);
    }
    const [mo_ta_khung, shortDesc] = tao_truong(
      'Giới thiệu món',
      'textarea',
      'moTaNgan',
      'text',
      false,
    );
    shortDesc.rows = 2;
    shortDesc.placeholder =
      'Ví dụ: Món canh thanh mát giải nhiệt, đậm đà bắt cơm, nguyên liệu dễ tìm cho sinh viên…';
    const cac_bua_an = tao_phan_tu('fieldset', undefined, 'proposal-fieldset');
    const mealLegend = tao_phan_tu('legend', undefined, 'proposal-legend');
    const mealLegendText = tao_phan_tu('span', 'Bữa ăn phù hợp', 'field-label-text');
    const mealStar = tao_phan_tu('span', ' *', 'required-mark');
    mealStar.setAttribute('aria-hidden', 'true');
    mealLegendText.append(mealStar);
    mealLegend.append(mealLegendText);
    cac_bua_an.append(mealLegend);
    const bua_an_cac_the_nho = tao_phan_tu('div', undefined, 'proposal-chips-group');
    for (const [gia_tri, van_ban] of Object.entries(mealLabels)) {
      const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
      const khung = document.createElement('input');
      khung.type = 'checkbox';
      khung.name = 'buaAn';
      khung.value = gia_tri;
      const textSpan = tao_phan_tu('span', van_ban, 'chip-text');
      nhan.append(khung, textSpan);
      bua_an_cac_the_nho.append(nhan);
    }
    cac_bua_an.append(bua_an_cac_the_nho);

    // --- Section 2: Dụng cụ & Cách nấu ---
    const cac_dung_cu = tao_phan_tu('fieldset', undefined, 'proposal-fieldset');
    const toolLegend = tao_phan_tu('legend', undefined, 'proposal-legend');
    const toolLegendText = tao_phan_tu('span', 'Dụng cụ cần có', 'field-label-text');
    const toolStar = tao_phan_tu('span', ' *', 'required-mark');
    toolStar.setAttribute('aria-hidden', 'true');
    toolLegendText.append(toolStar);
    toolLegend.append(toolLegendText);
    cac_dung_cu.append(toolLegend);
    const dung_cu_cac_lua_chon = tao_phan_tu(
      'div',
      undefined,
      'proposal-chips-group proposal-tool-chips',
    );
    for (const dung_cu of trang.danh_muc.tools) {
      const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
      const khung = document.createElement('input');
      khung.type = 'checkbox';
      khung.name = 'dungCu';
      khung.value = dung_cu.maDungCu;
      const textSpan = tao_phan_tu('span', dung_cu.tenDungCu, 'chip-text');
      nhan.append(khung, textSpan);
      dung_cu_cac_lua_chon.append(nhan);
    }
    const dung_cu_ban_nhap = dang_cho?.extra?.newTools || [];
    const moi_cac_dung_cu = tao_phan_tu('div', undefined, 'proposal-new-tools');
    function them_dung_cu(gia_tri = '') {
      const [nhan, o_nhap] = tao_truong('Tên dụng cụ mới', 'input', 'dungCuMoi');
      o_nhap.maxLength = 200;
      o_nhap.value = gia_tri;
      const dong = tao_phan_tu('div', undefined, 'proposal-new-tool');
      o_nhap.placeholder = 'Ví dụ: Nồi áp suất';
      const xoa = document.createElement('button');
      xoa.type = 'button';
      xoa.className = 'proposal-tool-remove';
      xoa.setAttribute('aria-label', 'Bỏ dụng cụ mới');
      xoa.innerHTML =
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
      xoa.onclick = () => {
        dong.remove();
        da_luu_ban_nhap?.save();
        them_moi_dung_cu.focus();
      };
      dong.append(nhan, xoa);
      moi_cac_dung_cu.append(dong);
      return o_nhap;
    }
    dung_cu_ban_nhap.forEach(them_dung_cu);
    const them_moi_dung_cu = tao_nut('+ Đề xuất dụng cụ khác', () => them_dung_cu().focus());
    them_moi_dung_cu.id = 'proposal-new-tool-btn';
    them_moi_dung_cu.type = 'button';
    them_moi_dung_cu.className = 'proposal-chip proposal-chip-add';
    dung_cu_cac_lua_chon.append(them_moi_dung_cu);
    cac_dung_cu.append(dung_cu_cac_lua_chon, moi_cac_dung_cu);

    // --- Section 3: Nguyên liệu & Định lượng ---
    const khau_phan_ghi_chu = tao_phan_tu('p', '', 'workflow-note proposal-serving-note');
    khau_phan_ghi_chu.hidden = true;
    khau_phan_ghi_chu.style.display = 'none';
    const cac_nguyen_lieu = tao_phan_tu('div');
    cac_nguyen_lieu.id = 'proposal-ingredients';
    const bua_an_loi = tao_phan_tu('p'),
      dung_cu_loi = tao_phan_tu('p'),
      nguyen_lieu_loi = tao_phan_tu('p');
    for (const [loi, ma] of [
      [bua_an_loi, 'proposal-meals-error'],
      [dung_cu_loi, 'proposal-tools-error'],
      [nguyen_lieu_loi, 'proposal-ingredients-error'],
    ]) {
      loi.id = ma;
      loi.setAttribute('role', 'alert');
    }
    cac_bua_an.append(bua_an_loi);
    cac_bua_an.setAttribute('aria-describedby', bua_an_loi.id);
    cac_dung_cu.append(dung_cu_loi);
    cac_dung_cu.setAttribute('aria-describedby', dung_cu_loi.id);
    cac_nguyen_lieu.setAttribute('aria-describedby', nguyen_lieu_loi.id);
    cac_bua_an.addEventListener('change', () => {
      bua_an_loi.textContent = '';
    });
    cac_dung_cu.addEventListener('change', () => {
      dung_cu_loi.textContent = '';
    });
    const quote = tao_phan_tu('p', 'Thêm nguyên liệu và định lượng để xem dự toán.');
    quote.id = 'proposal-quote';
    quote.setAttribute('role', 'status');
    const danh_gia = tao_phan_tu('p');
    danh_gia.id = 'proposal-error';
    danh_gia.setAttribute('role', 'alert');
    function mo_thong_bao_chua_xac_dinh() {
      const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog');
      const khung = tao_phan_tu('div');
      khung.append(
        tao_phan_tu('h2', 'Chưa xác định được kết quả gửi'),
        tao_phan_tu(
          'p',
          'Nội dung đề xuất của bạn vẫn được giữ trong bản nháp. Nếu thấy món trong danh sách đã gửi, hãy hủy bản nháp; nếu chưa thấy, đợi một lúc rồi gửi lại để tránh trùng đề xuất.',
        ),
      );
      const thu_lai_gui = tao_nut('Cho phép gửi lại', () => {
        uncertain = false;
        gui.disabled = false;
        hop_thoai.close();
        gui.focus();
      });
      thu_lai_gui.hidden = true;
      const checkHistory = tao_nut('Kiểm tra đề xuất đã gửi', () => {
        mo_lich_su_de_xuat(trang.vung_chua, () => {
          thu_lai_gui.hidden = false;
        });
      });
      const dong_nut = tao_nut('Đóng', () => hop_thoai.close());
      const actRow = tao_phan_tu('div', undefined, 'editor-actions');
      actRow.append(checkHistory, thu_lai_gui, dong_nut);
      khung.append(actRow);
      hop_thoai.append(khung);
      trang.vung_chua.append(hop_thoai);
      sap_xep_hop_thoai(hop_thoai, {
        size: 'compact',
      });
      hop_thoai.addEventListener('close', () => hop_thoai.remove(), {
        once: true,
      });
      hop_thoai.showModal();
    }

    // --- Cooking Metadata (Prep time, Cook time, Difficulty) ---
    const nau_nuong_thong_tin = tao_phan_tu(
      'div',
      undefined,
      'proposal-cooking-meta proposal-grid-3',
    );
    const [prepWrap, prepTime] = tao_truong(
      'Chuẩn bị (phút)',
      'input',
      'thoiGianChuanBi',
      'number',
      false,
    );
    prepTime.min = '1';
    prepTime.placeholder = 'Ví dụ: 10';
    const [nau_khung, nau_nuong_thoi_gian] = tao_truong(
      'Nấu (phút)',
      'input',
      'thoiGianNau',
      'number',
      false,
    );
    nau_nuong_thoi_gian.min = '1';
    nau_nuong_thoi_gian.placeholder = 'Ví dụ: 15';
    const [chenh_lech_khung, difficulty] = tao_truong('Độ khó', 'select', 'doKho', 'text', false);
    for (const [gia_tri, nhan] of [
      ['', 'Chưa chọn độ khó'],
      ['Dễ', 'Dễ'],
      ['Trung bình', 'Trung bình'],
      ['Cần khéo tay', 'Cần khéo tay'],
    ]) {
      const lua_chon = tao_phan_tu('option', nhan);
      lua_chon.value = gia_tri;
      difficulty.append(lua_chon);
    }
    nau_nuong_thong_tin.append(prepWrap, nau_khung, chenh_lech_khung);
    const [huong_dan_khung, huong_dan] = tao_truong(
      'Các bước nấu',
      'textarea',
      'huongDanCheBien',
      'text',
      true,
    );
    huong_dan.rows = 5;
    huong_dan.placeholder =
      'Ví dụ:\n1. Sơ chế nguyên liệu: Rửa sạch rau, thái nhỏ thịt...\n2. Bắt chảo xào chín, nêm nếm vừa ăn...\n3. Trình bày ra đĩa thưởng thức.';
    const [meo_khung, nau_nuong_meo] = tao_truong(
      'Mẹo nấu ngon',
      'textarea',
      'meoNau',
      'text',
      false,
    );
    nau_nuong_meo.rows = 2;
    nau_nuong_meo.placeholder =
      'Ví dụ: Phi thơm tỏi trước khi cho rau vào, xào lửa lớn để giữ màu xanh và độ giòn ngọt…';
    const cac_thao_tac = tao_phan_tu('div', undefined, 'editor-actions');
    const gui = tao_phan_tu(
      'button',
      la_sua_mon_rieng ? 'Lưu thay đổi' : isEditMode ? 'Gửi lại đề xuất' : 'Gửi đề xuất',
      'auth-primary',
    );
    gui.type = 'submit';
    const dong_bo_soan_thao = () => {
      if (!la_tuy_chon_che_do) {
        da_luu_ban_nhap?.clear();
        ban_nhap('proposal-new-ingredient').clear();
      }
      clearTimeout(trang.bo_hen_gio);
      ++trang.thu_tu;
      trang.bo_soan_thao.replaceChildren();
      trang.cac_dong = [];
      trang.mo.disabled = false;
      if (la_tuy_chon_che_do && !la_sua_mon_rieng) {
        mo_lich_su_de_xuat(trang.vung_chua);
      } else {
        trang.vung_chua.querySelector('.catalog-heading')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        });
      }
    };
    const cancel = tao_nut(
      la_giao_dien_che_do
        ? '← Quay lại Đề xuất của tôi'
        : isEditMode || la_sua_mon_rieng
          ? 'Hủy sửa'
          : 'Hủy',
      dong_bo_soan_thao,
    );
    cac_thao_tac.append(cancel);
    if (la_giao_dien_che_do) {
      const newFromHere = tao_phan_tu('button', 'Tạo đề xuất mới', 'auth-primary');
      newFromHere.type = 'button';
      newFromHere.onclick = () => trang.mo_bieu_mau(null, 'create');
      cac_thao_tac.append(newFromHere);
    } else {
      cac_thao_tac.append(gui);
    }
    const nguyen_lieu_cac_thao_tac = tao_phan_tu('div', undefined, 'proposal-ingredient-actions');
    const them_nguyen_lieu_nut = tao_nut('+ Thêm nguyên liệu', () => them_dong());
    nguyen_lieu_cac_thao_tac.append(them_nguyen_lieu_nut);

    // Section 1: Thông tin cơ bản
    const s1 = tao_phan_tu('section', undefined, 'proposal-section proposal-card');
    const h1 = tao_phan_tu('div', undefined, 'proposal-card-header');
    h1.append(tao_phan_tu('h3', '1. Thông tin cơ bản'));
    const facts = tao_phan_tu('div', undefined, 'proposal-facts');
    facts.append(ten_khung, nguoi_khung, che_do_an_khung, loai_khung);
    s1.append(h1, facts, cac_bua_an);

    // Section 2: Dụng cụ & Nguyên liệu
    const s2 = tao_phan_tu('section', undefined, 'proposal-section proposal-card');
    const h2 = tao_phan_tu('div', undefined, 'proposal-card-header');
    h2.append(tao_phan_tu('h3', '2. Dụng cụ & Nguyên liệu *'));
    quote.classList.add('proposal-estimate');
    s2.append(
      h2,
      cac_dung_cu,
      khau_phan_ghi_chu,
      cac_nguyen_lieu,
      nguyen_lieu_loi,
      nguyen_lieu_cac_thao_tac,
      quote,
    );

    // Section 3: Cách nấu món ăn
    const s3 = tao_phan_tu('section', undefined, 'proposal-section proposal-card');
    const h3 = tao_phan_tu('div', undefined, 'proposal-card-header');
    h3.append(tao_phan_tu('h3', '3. Cách nấu món ăn *'));
    s3.append(h3, huong_dan_khung);

    // Section 4: Thêm chi tiết
    const s4 = tao_phan_tu('section', undefined, 'proposal-section proposal-card');
    const h4 = tao_phan_tu('div', undefined, 'proposal-card-header');
    h4.append(tao_phan_tu('h3', '4. Thêm chi tiết (không bắt buộc)'));
    s4.append(h4, anh_phan, nau_nuong_thong_tin, mo_ta_khung, meo_khung);

    if (!la_giao_dien_che_do) {
      bieu_mau.classList.add('flow-wizard');
      const propTopbar = tao_phan_tu('div', undefined, 'flow-wizard-topbar');
      propTopbar.innerHTML = `<button type="button" class="wizard-icon-btn flow-back-icon" aria-label="Quay lại bước trước" hidden>←</button><div class="wizard-segments" role="progressbar" aria-valuemin="1" aria-valuemax="4" aria-valuenow="1"><span class="wizard-seg is-filled"></span><span class="wizard-seg"></span><span class="wizard-seg"></span><span class="wizard-seg"></span></div><span class="flow-wizard-counter">Bước 1 / 4</span><button type="button" class="flow-wizard-skip" hidden>Bỏ qua &amp; Gửi</button><button type="button" class="wizard-icon-btn flow-close-icon" aria-label="Đóng">×</button>`;
      const propSteps = [s1, s2, s3, s4];
      const propTrack = propTopbar.querySelector('.wizard-segments');
      const propCounter = propTopbar.querySelector('.flow-wizard-counter');
      const propSkip = propTopbar.querySelector('.flow-wizard-skip');
      const propBack = propTopbar.querySelector('.flow-back-icon');
      const propClose = propTopbar.querySelector('.flow-close-icon');
      propClose.onclick = () => cancel.click();
      const propNext = tao_phan_tu('button', 'Tiếp tục', 'auth-primary');
      propNext.type = 'button';
      gui.hidden = true;
      cac_thao_tac.classList.add('flow-wizard-footer', 'is-single-cta');
      cac_thao_tac.replaceChildren(propNext, gui);
      let propStep = 1;
      const setPropStep = (idx, dir = 'next') => {
        propStep = idx;
        danh_gia.textContent = '';
        propSteps.forEach((sec, i) => {
          const on = i + 1 === propStep;
          sec.hidden = !on;
          sec.classList.add('flow-step');
          sec.classList.remove('is-active', 'anim-next', 'anim-prev');
          if (on) sec.classList.add('is-active', dir === 'prev' ? 'anim-prev' : 'anim-next');
        });
        propTrack.querySelectorAll('.wizard-seg').forEach((seg, i) => {
          seg.classList.toggle('is-filled', i < propStep);
        });
        propTrack.setAttribute('aria-valuenow', String(propStep));
        propCounter.textContent = `Bước ${propStep} / ${propSteps.length}`;
        propBack.hidden = propStep === 1;
        propNext.hidden = propStep === propSteps.length;
        gui.hidden = propStep !== propSteps.length;
        propSkip.hidden = propStep !== propSteps.length;
      };
      propBack.onclick = () => setPropStep(Math.max(1, propStep - 1), 'prev');
      propNext.onclick = () => {
        if (propStep === 1 && !ten.value.trim()) {
          danh_gia.textContent = 'Vui lòng nhập tên món ăn trước khi tiếp tục.';
          ten.focus();
          return;
        }
        if (propStep === 3 && !huong_dan.value.trim()) {
          danh_gia.textContent = 'Vui lòng nhập các bước nấu trước khi tiếp tục.';
          huong_dan.focus();
          return;
        }
        setPropStep(Math.min(propSteps.length, propStep + 1), 'next');
      };
      propSkip.onclick = () => bieu_mau.requestSubmit();
      setPropStep(1, 'next');
      bieu_mau.append(propTopbar, s1, s2, s3, s4, danh_gia, cac_thao_tac);
    } else {
      bieu_mau.append(s1, s2, s3, s4, danh_gia, cac_thao_tac);
    }
    function hien_thi_chua_xac_dinh() {
      gui.disabled = uncertain;
      if (uncertain) {
        danh_gia.textContent =
          'Chưa xác định được kết quả gửi. Nội dung của bạn vẫn được giữ trong bản nháp.';
        mo_thong_bao_chua_xac_dinh();
      } else {
        danh_gia.textContent = '';
      }
    }
    function nguoi_so_luong() {
      const v = nguoi.value.trim();
      if (!/^[1-9][0-9]*$/.test(v) || BigInt(v) > 9223372036854775807n) {
        throw new Error('Số người của công thức phải là số nguyên từ 1 trở lên.');
      }
      if (BigInt(v) > BigInt(Number.MAX_SAFE_INTEGER)) {
        throw new Error('Số người quá lớn để nhập chính xác trên trình duyệt.');
      }
      return Number(v);
    }
    function dong_bo_khau_phan_ghi_chu() {
      const v = nguoi.value.trim();
      const hop_le = /^[1-9][0-9]*$/.test(v) && BigInt(v) >= 2n;
      khau_phan_ghi_chu.hidden = !hop_le;
      khau_phan_ghi_chu.style.display = hop_le ? '' : 'none';
      if (hop_le) {
        khau_phan_ghi_chu.textContent = `Bạn đang nhập cho ${v} người ăn — hãy điền tổng lượng nguyên liệu cho cả ${v} người, Comi sẽ tự chia cho 1 người khi lưu.`;
      }
    }
    dong_bo_khau_phan_ghi_chu();
    nguoi.oninput = lich;
    function cac_dong() {
      return trang.cac_dong.map((dong) => dong.value());
    }
    function lich() {
      dong_bo_khau_phan_ghi_chu();
      trang.cac_dong.forEach((dong) => dong.refreshLabel());
      nguyen_lieu_loi.textContent = '';
      clearTimeout(trang.bo_hen_gio);
      ++trang.thu_tu;
      quote.textContent = 'Đang cập nhật dự toán…';
      trang.bo_hen_gio = setTimeout(tinh, 300);
    }
    async function tinh() {
      const yeu_cau = ++trang.thu_tu;
      if (!trang.cac_dong.length) {
        quote.textContent = 'Vui lòng thêm ít nhất một nguyên liệu.';
        return;
      }
      try {
        const cac_nguyen_lieu_du_lieu = cac_dong();
        const gia_tri = await yeu_cau_du_lieu('/proposals/quote', {
          method: 'POST',
          csrf: trang.phien.csrfToken,
          body: {
            ingredients: cac_nguyen_lieu_du_lieu,
            soNguoiCongThuc: nguoi_so_luong(),
          },
        });
        if (!bieu_mau.isConnected || yeu_cau !== trang.thu_tu) return;
        quote.textContent = gia_tri.complete
          ? `Chi phí dự kiến cho cả công thức (${gia_tri.soNguoiCongThuc} người): ${dinh_dang_tien(gia_tri.tongCaCongThuc)}`
          : gia_tri.message;
      } catch (loi) {
        if (bieu_mau.isConnected && yeu_cau === trang.thu_tu) {
          quote.textContent = `Chưa tính được dự toán: ${loi.message}`;
        }
      }
    }
    function them_dong(moi_nguon = null, prefill = null) {
      const the = tao_phan_tu('section', undefined, 'proposal-row');
      let da_chon, don_vi;
      if (moi_nguon) {
        the.classList.add('proposal-new-source');
        const anh_dia_chi =
          moi_nguon.anhNguyenLieu || lay_anh_nguyen_lieu(moi_nguon.tenNguyenLieuMoi);
        const anh_nho = document.createElement('img');
        anh_nho.className = 'proposal-ingredient-thumb';
        anh_nho.src = anh_dia_chi;
        anh_nho.alt = moi_nguon.tenNguyenLieuMoi;
        const chi_tiet = tao_phan_tu('div', undefined, 'proposal-new-source-details');
        chi_tiet.append(
          tao_phan_tu('strong', `Nguyên liệu đề xuất mới: ${moi_nguon.tenNguyenLieuMoi}`),
          tao_phan_tu('p', `${moi_nguon.giaUocTinh} VNĐ / ${moi_nguon.tenDonViDeXuat}`),
        );
        the.append(anh_nho, chi_tiet);
      } else {
        const [o_chon_khung, o_nhap] = tao_truong('Tên nguyên liệu', 'input', 'nguyenLieu');
        o_chon_khung.className = 'proposal-ingredient-select';
        o_nhap.placeholder = 'Nhập tên và chọn nguyên liệu';
        o_nhap.autocomplete = 'off';
        const anh_nho = document.createElement('img');
        anh_nho.className = 'row-ingredient-thumb';
        anh_nho.src = '/assets/ingredients/default-ingredient.jpg';
        anh_nho.alt = 'Ảnh nguyên liệu';
        anh_nho.loading = 'lazy';
        const anh_nho_khung = tao_phan_tu('div', undefined, 'ingredient-input-thumb-box');
        o_nhap.remove();
        anh_nho_khung.append(anh_nho, o_nhap);
        o_chon_khung.append(anh_nho_khung);
        const tuy_chon = tao_phan_tu('datalist');
        tuy_chon.id = `ingredient-options-${crypto.randomUUID()}`;
        o_nhap.setAttribute('list', tuy_chon.id);
        for (const nguyen_lieu of trang.danh_muc.ingredients) {
          const lua_chon = tao_phan_tu('option');
          lua_chon.value = nguyen_lieu.tenNguyenLieu;
          tuy_chon.append(lua_chon);
        }
        da_chon = document.createElement('input');
        da_chon.type = 'hidden';
        da_chon.name = 'maNguyenLieu';
        const [don_vi_khung, don_vi_o_nhap] = tao_truong('Đơn vị', 'select', 'maDonVi');
        don_vi = don_vi_o_nhap;
        don_vi_khung.className = 'proposal-unit';
        const khong_tim_thay_khung = tao_phan_tu('div', undefined, 'proposal-not-found-prompt');
        khong_tim_thay_khung.hidden = true;
        const suggestionsBox = tao_phan_tu('div', undefined, 'proposal-suggestions');
        const khong_tim_thay_thong_bao = tao_phan_tu(
          'span',
          'Chưa có trong kho? ',
          'not-found-msg',
        );
        const khong_tim_thay_nut = tao_phan_tu(
          'button',
          'Đề xuất nguyên liệu mới',
          'not-found-btn',
        );
        khong_tim_thay_nut.type = 'button';
        khong_tim_thay_nut.onclick = () => {
          moi_nguyen_lieu(o_nhap.value.trim(), the);
        };
        khong_tim_thay_khung.append(suggestionsBox, khong_tim_thay_thong_bao, khong_tim_thay_nut);
        const khoa = (gia_tri) =>
          (gia_tri || '').normalize('NFC').trim().replace(/\s+/gu, ' ').toLocaleLowerCase('vi-VN');
        const fold = (gia_tri) =>
          (gia_tri || '')
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/gu, '')
            .replace(/đ/gu, 'd')
            .replace(/Đ/gu, 'D')
            .trim()
            .replace(/\s+/gu, ' ')
            .toLowerCase();
        const cap_nhat_nguyen_lieu_lua_chon = () => {
          const gia_tri = o_nhap.value.trim();
          const truy_van_khoa = khoa(gia_tri);
          const queryFold = fold(gia_tri);
          let nguyen_lieu = trang.danh_muc.ingredients.find(
            (muc) => khoa(muc.tenNguyenLieu) === truy_van_khoa,
          );
          if (!nguyen_lieu && queryFold) {
            nguyen_lieu = trang.danh_muc.ingredients.find(
              (muc) => fold(muc.tenNguyenLieu) === queryFold,
            );
          }
          da_chon.value = nguyen_lieu ? String(nguyen_lieu.maNguyenLieu) : '';
          anh_nho.src = nguyen_lieu
            ? nguyen_lieu.duongDanAnh || lay_anh_nguyen_lieu(nguyen_lieu.tenNguyenLieu)
            : gia_tri
              ? lay_anh_nguyen_lieu(gia_tri)
              : '/assets/ingredients/default-ingredient.jpg';
          don_vi.replaceChildren();
          for (const mot of nguyen_lieu?.units || []) {
            const lua_chon = tao_phan_tu('option', mot.kyHieu);
            lua_chon.value = mot.maDonVi;
            don_vi.append(lua_chon);
          }
          if (nguyen_lieu) {
            khong_tim_thay_khung.hidden = true;
            suggestionsBox.replaceChildren();
            o_nhap.setCustomValidity('');
          } else if (gia_tri) {
            khong_tim_thay_khung.hidden = false;
            const partials = trang.danh_muc.ingredients
              .filter((muc) => {
                const itemFold = fold(muc.tenNguyenLieu);
                return (
                  itemFold.includes(queryFold) ||
                  (queryFold.length >= 2 && queryFold.includes(itemFold))
                );
              })
              .slice(0, 4);
            suggestionsBox.replaceChildren();
            if (partials.length > 0) {
              const suggTitle = tao_phan_tu('span', 'Gợi ý từ kho: ', 'suggestions-title');
              suggestionsBox.append(suggTitle);
              for (const p of partials) {
                const the_nho = tao_phan_tu('button', p.tenNguyenLieu, 'proposal-suggestion-chip');
                the_nho.type = 'button';
                the_nho.onclick = () => {
                  o_nhap.value = p.tenNguyenLieu;
                  cap_nhat_nguyen_lieu_lua_chon();
                  lich();
                };
                suggestionsBox.append(the_nho);
              }
              suggestionsBox.hidden = false;
            } else {
              suggestionsBox.hidden = true;
            }
            khong_tim_thay_thong_bao.textContent = `Chưa có "${gia_tri}" trong danh mục? `;
            khong_tim_thay_nut.textContent = `+ Đề xuất "${gia_tri}" là nguyên liệu mới`;
            o_nhap.setCustomValidity(
              'Vui lòng chọn nguyên liệu trong danh sách hoặc bấm "Đề xuất nguyên liệu mới".',
            );
          } else {
            khong_tim_thay_khung.hidden = true;
            suggestionsBox.replaceChildren();
            o_nhap.setCustomValidity('');
          }
        };
        o_nhap.addEventListener('input', () => {
          cap_nhat_nguyen_lieu_lua_chon();
          lich();
        });
        the.append(o_chon_khung, tuy_chon, da_chon, don_vi_khung, khong_tim_thay_khung);
        if (prefill) {
          o_nhap.value = prefill.tenNguyenLieu || '';
          cap_nhat_nguyen_lieu_lua_chon();
          if (prefill.donVi && don_vi) {
            const khop_lua_chon = [...don_vi.options].find(
              (lua_chon) =>
                lua_chon.textContent.trim() === prefill.donVi.trim() ||
                String(lua_chon.value) === String(prefill.maDonVi),
            );
            if (khop_lua_chon) don_vi.value = khop_lua_chon.value;
          }
        }
      }
      const [so_luong_khung, so_luong] = tao_truong(
        'Định lượng',
        'input',
        'soLuong',
        'number',
        true,
      );
      so_luong_khung.className = 'proposal-quantity';
      so_luong.placeholder = moi_nguon
        ? `Số ${moi_nguon.tenDonViDeXuat}, ví dụ: 0.5`
        : 'Ví dụ: 100';
      so_luong.min = '.001';
      so_luong.step = '.001';
      if (prefill?.soLuong) {
        so_luong.value = prefill.soLuong;
      }
      the.append(so_luong_khung);
      const lam_moi_nhan = () => {
        const textSpan = so_luong_khung.querySelector('.field-label-text');
        if (textSpan) {
          textSpan.textContent = 'Định lượng';
          const star = tao_phan_tu('span', ' *', 'required-mark');
          star.setAttribute('aria-hidden', 'true');
          textSpan.append(star);
        }
      };
      const dong = {
        card: the,
        refreshLabel: lam_moi_nhan,
        source: moi_nguon || null,
        value: () => {
          if (!so_luong.value || Number(so_luong.value) <= 0)
            throw new Error('Vui lòng nhập định lượng lớn hơn 0.');
          if (moi_nguon) {
            const { anhNguyenLieu: _ignored, ...cleanSource } = moi_nguon;
            return {
              ...cleanSource,
              soLuong: so_luong.value,
            };
          }
          if (!da_chon.value || !don_vi.value)
            throw new Error('Vui lòng chọn nguyên liệu và đơn vị tương ứng.');
          return {
            maNguyenLieu: da_chon.value,
            maDonVi: Number(don_vi.value),
            soLuong: so_luong.value,
          };
        },
      };
      const xoa = document.createElement('button');
      xoa.type = 'button';
      xoa.className = 'proposal-remove';
      xoa.setAttribute('aria-label', 'Bỏ dòng nguyên liệu');
      xoa.title = 'Bỏ dòng nguyên liệu';
      xoa.innerHTML =
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18m-2 0v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>';
      xoa.onclick = () => {
        trang.cac_dong = trang.cac_dong.filter((r) => r !== dong);
        the.remove();
        lich();
      };
      the.append(xoa);
      trang.cac_dong.push(dong);
      cac_nguyen_lieu.append(the);
      so_luong.oninput = lich;
      if (don_vi) don_vi.onchange = lich;
      if (la_giao_dien_che_do) {
        xoa.hidden = true;
        so_luong.disabled = true;
        if (don_vi) don_vi.disabled = true;
        const nguyen_lieu_o_nhap = the.querySelector('[name=nguyenLieu]');
        if (nguyen_lieu_o_nhap) nguyen_lieu_o_nhap.disabled = true;
      }
      lich();
    }
    function moi_nguyen_lieu(mac_dinh_ten = '', originCard = null) {
      const hop_thoai = n('dialog', undefined, 'profile-dialog');
      const con = document.createElement('form');
      con.append(n('h2', 'Đề xuất nguyên liệu mới'));
      const anh_bo_tai_anh = tao_o_tai_anh_nguyen_lieu({
        labelText: 'Ảnh nguyên liệu mới',
        subText: 'Tải ảnh chụp thực tế lên hoặc xem trước theo kho ảnh Comi',
        initialUrl: mac_dinh_ten ? lay_anh_nguyen_lieu(mac_dinh_ten) : null,
        getName: () => n.value.trim(),
        getGroup: () => '',
        compact: true,
      });
      const [nWrap, n] = tao_truong(
        'Tên nguyên liệu mới',
        'input',
        'tenNguyenLieuMoi',
        'text',
        true,
      );
      n.maxLength = 200;
      if (mac_dinh_ten) n.value = mac_dinh_ten;
      const trung_canh_bao = n('div', undefined, 'proposal-dup-warning');
      trung_canh_bao.hidden = true;
      const khoa = (gia_tri) =>
        (gia_tri || '').normalize('NFC').trim().replace(/\s+/gu, ' ').toLocaleLowerCase('vi-VN');
      const fold = (gia_tri) =>
        (gia_tri || '')
          .normalize('NFD')
          .replace(/[\u0300-\u036f]/gu, '')
          .replace(/đ/gu, 'd')
          .replace(/Đ/gu, 'D')
          .trim()
          .replace(/\s+/gu, ' ')
          .toLowerCase();
      function o_danh_dau_trung_ten() {
        const gia_tri = n.value.trim();
        const truy_van_khoa = khoa(gia_tri);
        const queryFold = fold(gia_tri);
        let hien_co = trang.danh_muc.ingredients.find(
          (muc) => khoa(muc.tenNguyenLieu) === truy_van_khoa,
        );
        if (!hien_co && queryFold) {
          hien_co = trang.danh_muc.ingredients.find((muc) => fold(muc.tenNguyenLieu) === queryFold);
        }
        if (hien_co) {
          trung_canh_bao.hidden = false;
          trung_canh_bao.replaceChildren();
          trung_canh_bao.append(
            n(
              'p',
              `Nguyên liệu "${hien_co.tenNguyenLieu}" đã có sẵn trong kho! Bạn có thể chọn dùng ngay:`,
            ),
            tao_nut(`Dùng "${hien_co.tenNguyenLieu}" từ kho`, () => {
              if (originCard && originCard.isConnected) {
                const nguyen_lieu_o_nhap = originCard.querySelector('[name=nguyenLieu]');
                if (nguyen_lieu_o_nhap) {
                  nguyen_lieu_o_nhap.value = hien_co.tenNguyenLieu;
                  nguyen_lieu_o_nhap.dispatchEvent(new Event('input'));
                }
              }
              con_ban_nhap.clear();
              hop_thoai.close();
            }),
          );
        } else {
          trung_canh_bao.hidden = true;
        }
      }
      n.addEventListener('input', () => {
        n.setCustomValidity('');
        o_danh_dau_trung_ten();
        anh_bo_tai_anh.syncFromCatalog();
      });
      const [uWrap, u] = tao_truong('Đơn vị tính', 'input', 'tenDonViDeXuat', 'text', true);
      u.maxLength = 200;
      const [pWrap, p] = tao_truong(
        'Giá ước tính theo đơn vị (VNĐ)',
        'input',
        'giaUocTinh',
        'number',
        true,
      );
      p.min = '.01';
      p.step = '.01';
      const them = n('button', 'Thêm vào đề xuất', 'auth-primary');
      them.type = 'submit';
      con.append(
        anh_bo_tai_anh.element,
        nWrap,
        trung_canh_bao,
        uWrap,
        pWrap,
        tao_nut('Hủy', () => hop_thoai.close()),
        them,
      );
      hop_thoai.append(con);
      trang.vung_chua.append(hop_thoai);
      const con_ban_nhap = gan_ban_nhap(con, 'proposal-new-ingredient');
      o_danh_dau_trung_ten();
      hop_thoai.onclose = () => {
        con_ban_nhap.clear();
        hop_thoai.remove();
      };
      con.onsubmit = (e) => {
        e.preventDefault();
        if (!n.value.trim() || !u.value.trim()) {
          n.setCustomValidity('Vui lòng nhập tên và đơn vị.');
          n.reportValidity();
          return;
        }
        if (
          originCard &&
          originCard.isConnected &&
          !originCard.querySelector('[name=maNguyenLieu]')?.value
        ) {
          const the_vi_tri = trang.cac_dong.findIndex((r) => r.card === originCard);
          if (the_vi_tri !== -1) trang.cac_dong.splice(the_vi_tri, 1);
          originCard.remove();
        }
        const anh_du_lieu = anh_bo_tai_anh.getDataUrl();
        them_dong({
          tenNguyenLieuMoi: n.value.trim(),
          tenDonViDeXuat: u.value.trim(),
          giaUocTinh: p.value,
          anhNguyenLieu: anh_du_lieu || anh_bo_tai_anh.getCurrentUrl(),
        });
        da_luu_ban_nhap?.save();
        con_ban_nhap.clear();
        hop_thoai.close();
      };
      u.oninput = () => u.setCustomValidity('');
      sap_xep_hop_thoai(hop_thoai, {
        size: 'compact',
      });
      hop_thoai.showModal();
    }

    // Prefill data if editing or viewing an existing proposal
    if (de_xuat_du_lieu) {
      ten.value = de_xuat_du_lieu.tenMon || '';
      nguoi.value = String(de_xuat_du_lieu.soNguoiCongThuc || 1);
      che_do_an.value = de_xuat_du_lieu.loaiChayMan || 'MAN';
      if (de_xuat_du_lieu.loaiMon) loai.value = de_xuat_du_lieu.loaiMon;
      const parsed = doc_huong_dan_nau(de_xuat_du_lieu);
      shortDesc.value = parsed.description || '';
      prepTime.value = parsed.prepTime || '';
      nau_nuong_thoi_gian.value = parsed.cookTime || '';
      if (parsed.difficulty) difficulty.value = parsed.difficulty;
      huong_dan.value = parsed.instructions || '';
      nau_nuong_meo.value = parsed.tip || '';
      const bua_nguon = de_xuat_du_lieu.meals || de_xuat_du_lieu.buaAn || [];
      for (const khung of cac_bua_an.querySelectorAll('input[type="checkbox"]')) {
        khung.checked = bua_nguon.includes(khung.value);
      }
      for (const khung of dung_cu_cac_lua_chon.querySelectorAll('input[type="checkbox"]')) {
        const toolObj = trang.danh_muc.tools.find((t) => String(t.maDungCu) === khung.value);
        khung.checked =
          (de_xuat_du_lieu.dungCuIds || []).includes(Number(khung.value)) ||
          (toolObj && (de_xuat_du_lieu.tools || []).includes(toolObj.tenDungCu));
      }
      if (Array.isArray(de_xuat_du_lieu.dungCuMoi)) {
        for (const ten_dc of de_xuat_du_lieu.dungCuMoi) {
          them_dung_cu(ten_dc);
        }
      }
      if (de_xuat_du_lieu.ingredients?.length) {
        for (const nguyen_lieu of de_xuat_du_lieu.ingredients) {
          const la_danh_muc =
            !nguyen_lieu.laNguyenLieuRieng &&
            trang.danh_muc.ingredients.some(
              (ci) =>
                ci.tenNguyenLieu.toLowerCase() === (nguyen_lieu.tenNguyenLieu || '').toLowerCase(),
            );
          if (la_danh_muc) {
            them_dong(null, nguyen_lieu);
          } else {
            them_dong(
              {
                tenNguyenLieuMoi: nguyen_lieu.tenNguyenLieu,
                tenDonViDeXuat: nguyen_lieu.donVi,
                giaUocTinh: nguyen_lieu.giaUocTinh || nguyen_lieu.giaThamChieu || '10000',
                anhNguyenLieu: nguyen_lieu.duongDanAnh,
              },
              nguyen_lieu,
            );
          }
        }
      } else {
        them_dong();
      }
      if (la_giao_dien_che_do) {
        bieu_mau.classList.add('is-view-mode');
        for (const o_nhap of bieu_mau.querySelectorAll('input, select, textarea')) {
          o_nhap.disabled = true;
        }
        nguyen_lieu_cac_thao_tac.hidden = true;
        them_moi_dung_cu.hidden = true;
        xem_truoc_cac_thao_tac.hidden = true;
      }
    } else {
      if (dang_cho?.extra?.sources) dang_cho.extra.sources.forEach(them_dong);
      else them_dong();
    }
    bieu_mau.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      if (uncertain || gui.disabled) return;
      danh_gia.textContent = '';
      clearTimeout(trang.bo_hen_gio);
      ++trang.thu_tu;
      const buaAn = [...cac_bua_an.querySelectorAll('input:checked')].map((x) => x.value);
      const dungCu = [...cac_dung_cu.querySelectorAll('input:checked')].map((x) => Number(x.value));
      bua_an_loi.textContent = buaAn.length ? '' : 'Vui lòng bổ sung phân loại bữa ăn.';
      const dungCuMoi = [...moi_cac_dung_cu.querySelectorAll('input')].map((o_nhap) =>
        o_nhap.value.trim(),
      );
      dung_cu_loi.textContent =
        dungCu.length || dungCuMoi.length ? '' : 'Vui lòng bổ sung dụng cụ.';
      nguyen_lieu_loi.textContent = trang.cac_dong.length ? '' : 'Vui lòng bổ sung nguyên liệu.';
      for (const [o_nhap, nhan] of [
        [ten, 'Tên món ăn'],
        [huong_dan, 'Các bước nấu'],
      ]) {
        if (!o_nhap.value.trim()) {
          o_nhap.setCustomValidity(`Vui lòng bổ sung ${nhan}.`);
          o_nhap.reportValidity();
          return;
        }
      }
      if (!buaAn.length || (!dungCu.length && !dungCuMoi.length) || !trang.cac_dong.length) return;
      const goc_anh = tuy_chon_anh_du_lieu_dia_chi;
      let noi_dung;
      try {
        noi_dung = {
          tenMon: ten.value,
          soNguoiCongThuc: nguoi_so_luong(),
          loaiMon: loai.value,
          loaiChayMan: che_do_an.value,
          duongDanAnh: null,
          buaAn,
          dungCu,
          dungCuMoi,
          ingredients: cac_dong(),
          huongDanCheBien: huong_dan.value.trim(),
          moTaNgan: shortDesc.value.trim(),
          thoiGianChuanBi: prepTime.value.trim() === '' ? null : Number(prepTime.value),
          thoiGianNau:
            nau_nuong_thoi_gian.value.trim() === '' ? null : Number(nau_nuong_thoi_gian.value),
          doKho: difficulty.value,
          meoNau: nau_nuong_meo.value.trim(),
        };
      } catch (loi) {
        danh_gia.textContent = loi.message;
        return;
      }
      const cac_o_nhap = [...bieu_mau.querySelectorAll('input,select,textarea,button')];
      cac_o_nhap.forEach((x) => {
        x.disabled = true;
      });
      gui.textContent = 'Đang gửi…';
      uncertain = true;
      if (!la_tuy_chon_che_do) da_luu_ban_nhap?.save();
      try {
        noi_dung.duongDanAnh = await luu_anh(goc_anh, trang.phien.csrfToken);
        for (let vi_tri = 0; vi_tri < noi_dung.ingredients.length; vi_tri++) {
          const anh = trang.cac_dong[vi_tri]?.source?.anhNguyenLieu;
          if (anh)
            noi_dung.ingredients[vi_tri].duongDanAnh = await luu_anh(anh, trang.phien.csrfToken);
        }
        const ket_qua = la_sua_mon_rieng
          ? await yeu_cau_du_lieu(`/catalog/dishes/${de_xuat_du_lieu.maMon}/private`, {
              method: 'PUT',
              csrf: trang.phien.csrfToken,
              body: noi_dung,
            })
          : await yeu_cau_du_lieu('/proposals', {
              method: 'POST',
              csrf: trang.phien.csrfToken,
              body: noi_dung,
            });
        if (!trang.vung_chua.isConnected) return;
        if (!la_tuy_chon_che_do) {
          da_luu_ban_nhap?.clear();
          ban_nhap('proposal-new-ingredient').clear();
        }
        trang.bo_soan_thao.replaceChildren();
        trang.cac_dong = [];
        trang.mo.disabled = false;
        trang.thanh_cong.replaceChildren();
        if (la_sua_mon_rieng) {
          hien_goi_y({
            title: 'Đã cập nhật món riêng',
            body:
              ket_qua.message ||
              'Công thức món riêng đã được cập nhật với phiên bản mới. Thực đơn cũ không bị thay đổi.',
          });
          onSaved?.();
        } else if (ket_qua.privateReady) {
          hien_goi_y({
            title: 'Đã gửi đề xuất món ăn',
            body: 'Bạn đã có thể dùng riêng món này. Comi vẫn đang chờ duyệt để chia sẻ món với mọi người.',
            actions: [
              { label: 'Xem trong Kho món ăn', href: '#/dishes' },
              { label: 'Lập thực đơn ngay', href: '#/menu', primary: true },
            ],
          });
        } else {
          hien_goi_y({
            title: 'Đã gửi đề xuất món ăn',
            body: ket_qua.message || 'Đề xuất của bạn đã được gửi chờ duyệt.',
          });
        }
      } catch (loi) {
        uncertain = !loi.status || loi.status >= 500;
        if (bieu_mau.isConnected && !uncertain) danh_gia.textContent = loi.message;
      } finally {
        cac_o_nhap.forEach((x) => {
          x.disabled = false;
        });
        gui.textContent = la_sua_mon_rieng
          ? 'Lưu thay đổi'
          : isEditMode
            ? 'Gửi lại đề xuất'
            : 'Gửi đề xuất';
        if (bieu_mau.isConnected) {
          hien_thi_chua_xac_dinh();
          if (!la_tuy_chon_che_do) da_luu_ban_nhap?.save();
        }
      }
    };
    let da_luu_ban_nhap = null;
    if (!la_tuy_chon_che_do) {
      da_luu_ban_nhap = gan_ban_nhap(bieu_mau, 'proposal-editor', {
        extra: () => ({
          sources: trang.cac_dong.map((r) => r.source),
          uncertain,
          newTools: [...moi_cac_dung_cu.querySelectorAll('input')].map((o_nhap) => o_nhap.value),
        }),
      });
    }
    if (!la_tuy_chon_che_do && ban_nhap('proposal-new-ingredient').read()) moi_nguyen_lieu();
    ten.focus();
  };
}
function khoi_tao_de_xuat(...tham_so) {
  return new TrangDeXuatMon(...tham_so).khoi_tao();
}
export { khoi_tao_de_xuat };
