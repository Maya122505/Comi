import { lay_anh_mon } from '../hinh_anh/anh_mon_an.js?v=20261207-photos-v3';
import { bieu_tuong } from '../hinh_anh/bieu_tuong.js?v=20261204-oop-v1';
let tiep_theo_hop_thoai_ma = 0;

// Shared presentation for existing student dialogs; native modal/focus behavior stays intact.
function sap_xep_hop_thoai(hop_thoai, { size: kich_thuoc = 'regular' } = {}) {
  if (hop_thoai.dataset.arranged) return hop_thoai.querySelector('.student-dialog-body');
  hop_thoai.dataset.arranged = 'true';
  hop_thoai.dataset.size = kich_thuoc;
  const khung = hop_thoai.querySelector(':scope > form') || hop_thoai;
  khung.classList.add('student-dialog-frame');
  const tieu_de = khung.querySelector(':scope > h2');
  let chan = khung.querySelector(':scope > .editor-actions');
  if (!chan) {
    chan = document.createElement('div');
    chan.className = 'editor-actions';
    for (const tao_nut of [...khung.children].filter((n) => n.tagName === 'BUTTON'))
      chan.append(tao_nut);
  }
  const cac_phan_tu_con = [...khung.childNodes].filter((n) => n !== tieu_de && n !== chan);
  const dau = document.createElement('div');
  dau.className = 'student-dialog-header';
  if (tieu_de) {
    if (!tieu_de.id) {
      let ma;
      do {
        ma = `dialog-title-${++tiep_theo_hop_thoai_ma}`;
      } while (document.getElementById(ma));
      tieu_de.id = ma;
    }
    tieu_de.tabIndex = -1;
    tieu_de.autofocus = true;
    hop_thoai.setAttribute('aria-labelledby', tieu_de.id);
    dau.append(tieu_de);
  }
  const dong = document.createElement('button');
  dong.type = 'button';
  dong.className = 'student-dialog-close';
  dong.textContent = '×';
  dong.setAttribute('aria-label', 'Đóng cửa sổ');
  dong.onclick = () => {
    if (
      hop_thoai.dispatchEvent(
        new Event('cancel', {
          cancelable: true,
        }),
      )
    )
      hop_thoai.close();
  };
  dau.append(dong);
  const noi_dung = document.createElement('div');
  noi_dung.className = 'student-dialog-body';
  noi_dung.append(...cac_phan_tu_con);
  chan.classList.add('student-dialog-footer');
  khung.replaceChildren(dau, noi_dung, chan);
  return noi_dung;
}
export { sap_xep_hop_thoai };
function rut_gon_don_vi_hien_thi(don_vi = '') {
  const u = (don_vi || '').trim();
  const uLower = u.toLowerCase();
  if (uLower === 'muỗng cà phê') return 'mcf';
  if (uLower === 'muỗng canh') return 'mc';
  return u;
}
function dinh_dang_so_luong(goc, don_vi = '') {
  if (goc === null || goc === undefined || goc === '') return '';
  const u = rut_gon_don_vi_hien_thi(don_vi);
  const gia_tri = parseFloat(String(goc));
  if (isNaN(gia_tri) || gia_tri <= 0) return `${goc} ${u}`.trim();
  const uLower = u.toLowerCase();

  // Grams / Milliliters: round decimals to natural approximate values
  if (uLower === 'g' || uLower === 'ml') {
    if (Math.abs(gia_tri - Math.round(gia_tri)) < 0.01) {
      return `${Math.round(gia_tri)} ${u}`;
    }
    const da_lam_tron = Math.max(1, Math.round(gia_tri / 5) * 5);
    return `khoảng ${da_lam_tron} ${u}`;
  }

  // Exact integers
  if (Math.abs(gia_tri - Math.round(gia_tri)) < 0.02) {
    return `${Math.round(gia_tri)} ${u}`.trim();
  }
  const phan_nguyen = Math.floor(gia_tri);
  const phan_le = gia_tri - phan_nguyen;

  // Map fraction to common cooking ratios
  let phan_le_van_ban = '';
  if (phan_le >= 0.44 && phan_le <= 0.56) {
    phan_le_van_ban = '1/2';
  } else if (phan_le >= 0.28 && phan_le <= 0.38) {
    phan_le_van_ban = '1/3';
  } else if (phan_le >= 0.62 && phan_le <= 0.72) {
    phan_le_van_ban = '2/3';
  } else if (phan_le >= 0.21 && phan_le <= 0.27) {
    phan_le_van_ban = '1/4';
  } else if (phan_le >= 0.73 && phan_le <= 0.79) {
    phan_le_van_ban = '3/4';
  } else if (phan_le >= 0.18 && phan_le <= 0.22) {
    phan_le_van_ban = '1/5';
  } else if (phan_le >= 0.1 && phan_le <= 0.16) {
    phan_le_van_ban = '1/8';
  } else if (phan_le >= 0.88) {
    return `${phan_nguyen + 1} ${u}`.trim();
  } else if (phan_le <= 0.06) {
    return `${phan_nguyen || 1} ${u}`.trim();
  }
  const isCountable =
    /^(quả|trái|củ|bó|miếng|cây|bắp|tép|nhánh|con|lát|bát|chén|lon|bìa|nải)$/i.test(uLower);
  const isKg = /^(kg|kí|ký)$/i.test(uLower);
  const isLang = /^(lạng)$/i.test(uLower);
  if (phan_le_van_ban) {
    if (phan_nguyen === 0) {
      if (phan_le_van_ban === '1/2') {
        if (isCountable) return `1/2 (nửa) ${u}`.trim();
        if (isKg) return `1/2 kg (nửa ký)`;
        if (isLang) return `1/2 lạng (nửa lạng)`;
        return `1/2 ${u}`.trim();
      }
      return `${phan_le_van_ban} ${u}`.trim();
    } else {
      if (phan_le_van_ban === '1/2') {
        if (phan_nguyen === 1 && (isCountable || isKg || isLang))
          return `1 1/2 (1 rưỡi) ${u}`.trim();
        return `${phan_nguyen} 1/2 ${u}`.trim();
      }
      return `${phan_nguyen} ${phan_le_van_ban} ${u}`.trim();
    }
  }
  const clean = String(Math.round(gia_tri * 10) / 10).replace(/(\.\d*?[1-9])0+$|\.0+$/, '$1');
  return `khoảng ${clean} ${u}`.trim();
}
export { dinh_dang_so_luong };
function hien_noi_dung_cong_thuc(bang_noi_dung, du_lieu) {
  const n = (the, van_ban, className = '') => {
    const phan_tu = document.createElement(the);
    if (van_ban) phan_tu.textContent = van_ban;
    if (className) phan_tu.className = className;
    return phan_tu;
  };
  bang_noi_dung.replaceChildren();
  bang_noi_dung.classList.add('student-recipe');
  const hero = n('div', '', 'recipe-hero');
  const anh_dia_chi = lay_anh_mon(
    du_lieu.tenMon || '',
    du_lieu.loaiChayMan || 'MAN',
    du_lieu.loaiMon || '',
    du_lieu.duongDanAnh || '',
  );
  if (anh_dia_chi) {
    const anh_khung = n('div', '', 'recipe-hero-image-wrap');
    const anh = document.createElement('img');
    anh.className = 'recipe-hero-img';
    anh.src = anh_dia_chi;
    anh.alt = du_lieu.tenMon || 'Món ăn';
    anh.loading = 'lazy';
    anh_khung.append(anh);
    hero.append(anh_khung);
  }
  const heroInfo = n('div', '', 'recipe-hero-info');
  const tieu_de_muc = n('div', '', 'recipe-title-row');
  tieu_de_muc.append(
    n('h3', du_lieu.tenMon || 'Món ăn'),
    n(
      'span',
      du_lieu.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn',
      `recipe-diet ${du_lieu.loaiChayMan === 'CHAY' ? 'diet-chay' : 'diet-man'}`,
    ),
  );
  heroInfo.append(tieu_de_muc);
  const goc_van_ban = du_lieu.huongDanCheBien || '';
  let cleanText = goc_van_ban;
  let thoi_gian = '',
    difficulty = '',
    meo = '';
  const mo_ta_khop = cleanText.match(/\[MÔ TẢ:\s*([^\]]+)\]/i);
  if (mo_ta_khop) {
    cleanText = cleanText.replace(mo_ta_khop[0], '').trim();
  }
  const prepCookMatch = cleanText.match(
    /\[(?:CHUẨN BỊ:\s*([^|\]]+))?(?:\s*\|\s*)?(?:NẤU:\s*([^|\]]+))?(?:\s*\|\s*)?(?:ĐỘ KHÓ:\s*([^\]]+))?\]/i,
  );
  if (prepCookMatch && (prepCookMatch[1] || prepCookMatch[2] || prepCookMatch[3])) {
    const cac_phan = [];
    if (prepCookMatch[1]) cac_phan.push(`Chuẩn bị ${prepCookMatch[1].trim()}`);
    if (prepCookMatch[2]) cac_phan.push(`Nấu ${prepCookMatch[2].trim()}`);
    if (cac_phan.length) thoi_gian = cac_phan.join(', ');
    if (prepCookMatch[3]) difficulty = prepCookMatch[3].trim();
    cleanText = cleanText.replace(prepCookMatch[0], '').trim();
  }
  const thoi_gian_chenh_lech_khop = cleanText.match(
    /\[(?:THỜI GIAN:\s*([^|\]]+))?(?:\s*\|\s*)?(?:ĐỘ KHÓ:\s*([^\]]+))?\]/i,
  );
  if (thoi_gian_chenh_lech_khop) {
    if (thoi_gian_chenh_lech_khop[1]) thoi_gian = thoi_gian_chenh_lech_khop[1].trim();
    if (thoi_gian_chenh_lech_khop[2]) difficulty = thoi_gian_chenh_lech_khop[2].trim();
    cleanText = cleanText.replace(thoi_gian_chenh_lech_khop[0], '').trim();
  }
  const meo_khop = cleanText.match(/\[MẸO:\s*([^\]]+)\]/i);
  if (meo_khop) {
    meo = meo_khop[1].trim();
    cleanText = cleanText.replace(meo_khop[0], '').trim();
  }
  if (du_lieu.thoiGianChuanBi != null || du_lieu.thoiGianNau != null) {
    const cac_thoi_luong = [];
    if (du_lieu.thoiGianChuanBi != null)
      cac_thoi_luong.push(`Chuẩn bị ${du_lieu.thoiGianChuanBi} phút`);
    if (du_lieu.thoiGianNau != null) cac_thoi_luong.push(`Nấu ${du_lieu.thoiGianNau} phút`);
    thoi_gian = cac_thoi_luong.join(', ');
  }
  difficulty = du_lieu.doKho ?? difficulty;
  meo = du_lieu.meoNau ?? meo;
  const bua_an_cac_ten = {
    SANG: 'Sáng',
    TRUA: 'Trưa',
    TOI: 'Tối',
  };
  const thong_tin_cac_muc = [];
  if (du_lieu.buaAn?.length) {
    thong_tin_cac_muc.push({
      text: du_lieu.buaAn.map((gia_tri) => bua_an_cac_ten[gia_tri] || gia_tri).join(', '),
    });
  }
  if (thoi_gian)
    thong_tin_cac_muc.push({
      iconName: 'clock',
      text: thoi_gian,
    });
  if (difficulty)
    thong_tin_cac_muc.push({
      iconName: 'gauge',
      text: difficulty,
    });
  if (thong_tin_cac_muc.length) {
    const thong_tin_dong = n('div', '', 'recipe-meta');
    for (const muc of thong_tin_cac_muc) {
      const the_nho = n('span', '', 'recipe-meta-chip');
      if (muc.iconName)
        the_nho.insertAdjacentHTML('beforeend', bieu_tuong(muc.iconName, 'recipe-meta-icon'));
      the_nho.append(document.createTextNode(muc.text));
      thong_tin_dong.append(the_nho);
    }
    heroInfo.append(thong_tin_dong);
  }
  hero.append(heroInfo);
  bang_noi_dung.append(hero);
  const cac_cot = n('div', '', 'student-recipe-columns');
  const facts = n('div', '', 'student-recipe-facts');
  const cac_nguyen_lieu = n('section', '', 'recipe-section-ingredients');
  cac_nguyen_lieu.append(n('h4', 'Nguyên liệu'));
  const danh_sach = n('ul', '', 'recipe-ingredients-list');
  for (const muc of du_lieu.ingredients || []) {
    const dong = n('li', '', 'recipe-ingredient');
    const don_vi_van_ban = muc.donVi || '';
    const ten_van_ban = muc.tenNguyenLieu || muc.name || '';
    const so_luong_van_ban = dinh_dang_so_luong(muc.soLuong, don_vi_van_ban);
    dong.append(n('span', ten_van_ban), n('strong', so_luong_van_ban, 'recipe-quantity'));
    danh_sach.append(dong);
  }
  cac_nguyen_lieu.append(danh_sach);
  const cac_dung_cu = n('section', '', 'recipe-section-tools');
  cac_dung_cu.append(n('h4', 'Dụng cụ'));
  const cac_nhan = n('div', '', 'recipe-tools');
  const dung_cu_danh_sach = (du_lieu.tools || []).length ? du_lieu.tools : du_lieu.dungCu || [];
  for (const dung_cu of dung_cu_danh_sach) {
    const van_ban =
      typeof dung_cu === 'object' ? dung_cu.tenDungCu || dung_cu.name || '' : String(dung_cu);
    if (van_ban) cac_nhan.append(n('span', van_ban));
  }
  if (!cac_nhan.childNodes.length) cac_nhan.append(n('span', 'Không yêu cầu dụng cụ đặc biệt'));
  cac_dung_cu.append(cac_nhan);
  facts.append(cac_nguyen_lieu, cac_dung_cu);
  const phuong_thuc = n('section', '', 'student-recipe-method');
  phuong_thuc.append(n('h4', 'Cách chế biến'));
  if (meo) {
    const meo_khung = n('div', '', 'proposal-recipe-tip');
    meo_khung.insertAdjacentHTML('beforeend', bieu_tuong('lightbulb', 'proposal-recipe-tip-icon'));
    const tipBody = n('div', '', 'proposal-recipe-tip-body');
    tipBody.append(n('strong', 'Mẹo nấu:'), document.createTextNode(` ${meo}`));
    meo_khung.append(tipBody);
    phuong_thuc.append(meo_khung);
  }
  const stepsContainer = n('div', '', 'recipe-steps');
  const paragraphs = cleanText
    .split(/\n+/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (paragraphs.length > 1) {
    paragraphs.forEach((pText, vi_tri) => {
      const stepItem = n('div', '', 'recipe-step-item');
      const nhan = n('span', `Bước ${vi_tri + 1}`, 'step-badge');
      const noi_dung = n('p', pText, 'step-text');
      stepItem.append(nhan, noi_dung);
      stepsContainer.append(stepItem);
    });
  } else if (paragraphs.length === 1) {
    const stepItem = n('div', '', 'recipe-step-item single-step');
    const nhan = n('span', 'Thực hiện', 'step-badge');
    const noi_dung = n('p', paragraphs[0], 'step-text');
    stepItem.append(nhan, noi_dung);
    stepsContainer.append(stepItem);
  } else {
    stepsContainer.append(n('p', 'Chưa có hướng dẫn chế biến.', 'recipe-step-empty'));
  }
  phuong_thuc.append(stepsContainer);
  cac_cot.append(facts, phuong_thuc);
  bang_noi_dung.append(cac_cot);
  bang_noi_dung.append(
    n(
      'p',
      'Công thức và lượng gia vị mang tính tham khảo; bạn có thể nêm nếm theo khẩu vị của mình.',
      'recipe-reference-note',
    ),
  );
}
export { hien_noi_dung_cong_thuc };
