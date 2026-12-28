import { lay_anh_mon } from '../hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
let tiep_theo_hop_thoai_ma = 0;

// Shared presentation for existing student dialogs; native modal/focus behavior stays intact.
function sap_xep_hop_thoai(hop_thoai, { size: kich_thuoc = 'regular' } = {}) {
  if (hop_thoai.dataset.arranged) return hop_thoai.querySelector('.student-dialog-body');
  hop_thoai.dataset.arranged = 'true';
  hop_thoai.dataset.size = kich_thuoc;
  const khung = hop_thoai.querySelector(':scope > form') || hop_thoai;
  khung.classList.add('student-dialog-frame');
  const tieu_de = khung.querySelector(':scope > h2');
  let chan =
    khung.querySelector(':scope > .editor-actions') ||
    khung.querySelector(':scope > .profile-dialog-actions');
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
  dong.innerHTML = bieu_tuong('close', 'feature-icon');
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
  return (don_vi || '').trim();
}
function dinh_dang_so_luong(goc, don_vi = '') {
  if (goc === null || goc === undefined || goc === '') return '';
  const u = rut_gon_don_vi_hien_thi(don_vi);
  const gia_tri = parseFloat(String(goc));
  if (isNaN(gia_tri) || gia_tri <= 0) return `${goc} ${u}`.trim();
  const uLower = u.toLowerCase();

  // Grams / Milliliters: round decimals cleanly without verbose prefixes
  if (uLower === 'g' || uLower === 'ml') {
    if (Math.abs(gia_tri - Math.round(gia_tri)) < 0.01) {
      return `${Math.round(gia_tri)} ${u}`;
    }
    const da_lam_tron = Math.max(1, Math.round(gia_tri / 5) * 5);
    return `${da_lam_tron} ${u}`;
  }

  // Exact integers
  if (Math.abs(gia_tri - Math.round(gia_tri)) < 0.02) {
    return `${Math.round(gia_tri)} ${u}`.trim();
  }
  const phan_nguyen = Math.floor(gia_tri);
  const phan_le = gia_tri - phan_nguyen;

  // Compact friendly fractions (e.g. 1/2 quả, 1/4 mcf, 1,5 mc)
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
  } else if (phan_le >= 0.88) {
    return `${phan_nguyen + 1} ${u}`.trim();
  } else if (phan_le <= 0.06) {
    return `${phan_nguyen || 1} ${u}`.trim();
  }
  if (phan_le_van_ban) {
    if (phan_nguyen === 0) {
      return `${phan_le_van_ban} ${u}`.trim();
    }
    if (phan_le_van_ban === '1/2') {
      return `${phan_nguyen},5 ${u}`.trim();
    }
    return `${phan_nguyen} ${phan_le_van_ban} ${u}`.trim();
  }
  const clean = String(Math.round(gia_tri * 10) / 10)
    .replace(/(\.\d*?[1-9])0+$|\.0+$/, '$1')
    .replace('.', ',');
  return `${clean} ${u}`.trim();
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
  const muc_tieu_cac_ten = {
    GIAM_CAN: 'Giảm cân',
    TANG_CAN: 'Tăng cân',
    CAN_BANG: 'Cân bằng',
    HEALTHY: 'Healthy',
  };
  const dinh_duong_cac_muc = [];
  if (du_lieu.calo != null) dinh_duong_cac_muc.push(`${du_lieu.calo} kcal`);
  if (du_lieu.dam != null) dinh_duong_cac_muc.push(`Đạm ${Number(du_lieu.dam)}g`);
  if (du_lieu.tinhBot != null) dinh_duong_cac_muc.push(`Tinh bột ${Number(du_lieu.tinhBot)}g`);
  if (du_lieu.chatBeo != null) dinh_duong_cac_muc.push(`Béo ${Number(du_lieu.chatBeo)}g`);
  if (du_lieu.mucTieuDinhDuong) {
    dinh_duong_cac_muc.push(
      `Mục tiêu: ${muc_tieu_cac_ten[du_lieu.mucTieuDinhDuong] || du_lieu.mucTieuDinhDuong}`,
    );
  }
  if (dinh_duong_cac_muc.length) {
    thong_tin_cac_muc.push({
      text: dinh_duong_cac_muc.join(' · '),
    });
  }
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
  if (du_lieu.coNguyenLieuCanTranh) {
    const warn = n(
      'div',
      `Món này có ${du_lieu.soNguyenLieuCanTranh || 1} nguyên liệu nằm trong danh sách Cần tránh của bạn. Hãy xem đánh dấu và gợi ý thay thế bên dưới.`,
      'recipe-avoid-banner',
    );
    warn.insertAdjacentHTML('afterbegin', bieu_tuong('warning', 'feature-icon is-warning') + ' ');
    warn.setAttribute('role', 'alert');
    bang_noi_dung.append(warn);
  }
  const cac_cot = n('div', '', 'student-recipe-columns');
  const facts = n('div', '', 'student-recipe-facts');
  const cac_nguyen_lieu = n('section', '', 'recipe-section-ingredients');
  const nl_head = n('div', '', 'recipe-ing-header');
  nl_head.append(n('h4', 'Nguyên liệu'));
  const cost_pill = n('span', '', 'recipe-cost-pill');
  const base_dish_cost = Number(du_lieu.chiPhiDuKien || 0);
  if (base_dish_cost > 0) {
    nl_head.append(cost_pill);
  }
  let khau_phan = 1;
  const scaler = n('div', '', 'recipe-serving-scaler');
  const btn_giam = n('button', '−', 'scaler-btn');
  btn_giam.type = 'button';
  btn_giam.setAttribute('aria-label', 'Giảm khẩu phần');
  const nhan_kp = n('span', '1 người', 'scaler-label');
  const btn_tang = n('button', '+', 'scaler-btn');
  btn_tang.type = 'button';
  btn_tang.setAttribute('aria-label', 'Tăng khẩu phần');
  scaler.append(btn_giam, nhan_kp, btn_tang);
  nl_head.append(scaler);
  cac_nguyen_lieu.append(nl_head);

  const danh_sach = n('ul', '', 'recipe-ingredients-list');
  const selectedSubs = new Map();
  const calc_line_cost = (muc, sub) => {
    const base_cost = Number(muc.thanhTienDuKien || 0);
    if (!sub) return base_cost;
    const orig_p = Number(muc.giaHieuLuc || muc.giaThamChieu || 0);
    const sub_p = Number(sub.giaHieuLuc || 0);
    if (base_cost > 0 && orig_p > 0 && sub_p > 0) {
      return Math.round((base_cost * sub_p) / orig_p);
    }
    return base_cost;
  };
  const render_nguyen_lieu = () => {
    danh_sach.replaceChildren();
    nhan_kp.textContent = `${khau_phan} người`;
    btn_giam.disabled = khau_phan <= 1;
    btn_tang.disabled = khau_phan >= 6;
    let live_total = 0;
    for (const muc of du_lieu.ingredients || []) {
      const activeSub = selectedSubs.get(muc.maNguyenLieu) || null;
      const eff_cost = calc_line_cost(muc, activeSub);
      live_total += eff_cost;
      const eff_avoid = activeSub ? Boolean(activeSub.canTranh) : Boolean(muc.canTranh);
      const dong = n('li', '', `recipe-ingredient${eff_avoid ? ' is-avoided' : ''}${activeSub ? ' is-substituted' : ''}`);
      const main_row = n('div', '', 'recipe-ing-main');
      const left_wrap = n('span', '', 'recipe-ing-name-wrap');
      const don_vi_van_ban = muc.donVi || '';
      const ten_van_ban = activeSub ? activeSub.tenNguyenLieu : muc.tenNguyenLieu || muc.name || '';
      left_wrap.append(n('span', ten_van_ban));
      if (activeSub) {
        left_wrap.append(n('span', `Thay cho ${muc.tenNguyenLieu}`, 'recipe-sub-active-badge'));
        const undoBtn = n('button', 'Hoàn tác', 'recipe-sub-undo-btn');
        undoBtn.type = 'button';
        undoBtn.onclick = () => {
          selectedSubs.delete(muc.maNguyenLieu);
          render_nguyen_lieu();
        };
        left_wrap.append(undoBtn);
      } else if (muc.canTranh) {
        const badge_text = muc.loaiCanTranh === 'DI_UNG' ? 'Dị ứng' : 'Không muốn ăn';
        const badge = n('span', badge_text, 'recipe-avoid-badge');
        badge.insertAdjacentHTML('afterbegin', bieu_tuong('warning', 'feature-icon') + ' ');
        left_wrap.append(badge);
      }
      if (!activeSub && muc.daTuyChinhGia) {
        left_wrap.append(n('span', 'Giá riêng', 'recipe-own-price-badge'));
      }
      const right_wrap = n('span', '', 'recipe-ing-right');
      const base_num = parseFloat(String(muc.soLuong ?? ''));
      const scaled = Number.isFinite(base_num) ? base_num * khau_phan : muc.soLuong;
      const so_luong_van_ban = dinh_dang_so_luong(scaled, don_vi_van_ban);
      right_wrap.append(n('strong', so_luong_van_ban, 'recipe-quantity'));
      if (eff_cost > 0) {
        const line_cost = Math.round(eff_cost * khau_phan);
        right_wrap.append(
          n('span', `~${new Intl.NumberFormat('vi-VN').format(line_cost)}đ`, 'recipe-line-cost'),
        );
      }
      main_row.append(left_wrap, right_wrap);
      dong.append(main_row);
      if (muc.thayThe?.length) {
        const sub_row = n('div', '', 'recipe-sub-row');
        sub_row.append(n('span', 'Đổi nhanh:', 'recipe-sub-label'));
        for (const sub of muc.thayThe) {
          const isPicked = activeSub?.maNguyenLieu === sub.maNguyenLieu;
          const price_txt =
            sub.giaHieuLuc != null
              ? ` (${new Intl.NumberFormat('vi-VN').format(Number(sub.giaHieuLuc))}đ/${sub.donViTinhGia || 'đv'})`
              : '';
          const chip = n(
            'button',
            `${sub.tenNguyenLieu}${price_txt}`,
            `recipe-sub-chip${sub.canTranh ? ' is-avoided' : ''}${isPicked ? ' is-selected' : ''}`,
          );
          chip.type = 'button';
          chip.title = sub.canTranh
            ? 'Nguyên liệu này cũng nằm trong danh sách Cần tránh'
            : 'Bấm để thay thế nguyên liệu này và tính lại chi phí';
          chip.onclick = () => {
            if (isPicked) selectedSubs.delete(muc.maNguyenLieu);
            else selectedSubs.set(muc.maNguyenLieu, sub);
            render_nguyen_lieu();
          };
          sub_row.append(chip);
        }
        dong.append(sub_row);
      }
      danh_sach.append(dong);
    }
    if (base_dish_cost > 0 || live_total > 0) {
      const shown = live_total > 0 ? live_total : base_dish_cost;
      cost_pill.textContent = `~${new Intl.NumberFormat('vi-VN').format(Math.round(shown * khau_phan))}đ / ${khau_phan} người${selectedSubs.size ? ' (đã đổi)' : ''}`;
    }
  };
  btn_giam.onclick = () => {
    if (khau_phan > 1) {
      khau_phan -= 1;
      render_nguyen_lieu();
    }
  };
  btn_tang.onclick = () => {
    if (khau_phan < 6) {
      khau_phan += 1;
      render_nguyen_lieu();
    }
  };
  render_nguyen_lieu();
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
  const method_head = n('div', '', 'recipe-method-header');
  method_head.append(n('h4', 'Cách chế biến'));
  const paragraphs = cleanText
    .split(/\n+/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (paragraphs.length) {
    const cookBtn = n('button', 'Chế độ nấu & Hẹn giờ', 'auth-secondary cooking-mode-btn');
    cookBtn.type = 'button';
    cookBtn.onclick = () => mo_che_do_nau(du_lieu.tenMon || 'Món ăn', paragraphs, du_lieu.thoiGianNau);
    method_head.append(cookBtn);
  }
  phuong_thuc.append(method_head);
  if (meo) {
    const meo_khung = n('div', '', 'proposal-recipe-tip');
    meo_khung.insertAdjacentHTML('beforeend', bieu_tuong('lightbulb', 'proposal-recipe-tip-icon'));
    const tipBody = n('div', '', 'proposal-recipe-tip-body');
    tipBody.append(n('strong', 'Mẹo nấu:'), document.createTextNode(` ${meo}`));
    meo_khung.append(tipBody);
    phuong_thuc.append(meo_khung);
  }
  const stepsContainer = n('div', '', 'recipe-steps');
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

function phat_chuong_hen_gio() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    [0, 0.25, 0.5].forEach((delay) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.18, ctx.currentTime + delay);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + delay + 0.2);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + delay);
      osc.stop(ctx.currentTime + delay + 0.22);
    });
  } catch {}
}

function mo_che_do_nau(tenMon, cacBuoc, thoiGianNauMacDinh) {
  const dlg = document.createElement('dialog');
  dlg.className = 'profile-dialog cooking-mode-dialog';
  dlg.setAttribute('aria-label', `Chế độ nấu: ${tenMon}`);
  let idx = 0;
  let remaining = Math.max(1, Number(thoiGianNauMacDinh) || 10) * 60;
  let timerId = null;
  let wakeLock = null;
  if (navigator.wakeLock?.request) {
    navigator.wakeLock.request('screen').then((wl) => {
      wakeLock = wl;
    }).catch(() => {});
  }
  const fmt = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  };
  dlg.innerHTML = `
    <h2 data-cooking-title></h2>
    <div class="cooking-mode-wrap">
      <div class="cooking-step-box">
        <span class="step-badge" data-step-label></span>
        <p class="cooking-step-text" data-step-text></p>
        <div class="cooking-step-nav">
          <button type="button" class="auth-secondary" data-prev>← Bước trước</button>
          <button type="button" class="auth-primary" data-next>Bước tiếp →</button>
        </div>
      </div>
      <section class="cooking-timer-box">
        <h3>Hẹn giờ nấu</h3>
        <div class="cooking-timer-display" data-timer>${fmt(remaining)}</div>
        <div class="cooking-timer-presets">
          <button type="button" class="auth-secondary" data-min="5">5 phút</button>
          <button type="button" class="auth-secondary" data-min="10">10 phút</button>
          <button type="button" class="auth-secondary" data-min="15">15 phút</button>
          <button type="button" class="auth-secondary" data-min="20">20 phút</button>
        </div>
        <div class="cooking-timer-actions">
          <button type="button" class="auth-primary" data-start>Bắt đầu</button>
          <button type="button" class="auth-secondary" data-reset>Đặt lại</button>
        </div>
        <p class="cooking-timer-status" role="status" data-status></p>
      </section>
    </div>
  `;
  dlg.querySelector('[data-cooking-title]').textContent = String(tenMon || '');
  const stepLabel = dlg.querySelector('[data-step-label]');
  const stepText = dlg.querySelector('[data-step-text]');
  const prevBtn = dlg.querySelector('[data-prev]');
  const nextBtn = dlg.querySelector('[data-next]');
  const timerEl = dlg.querySelector('[data-timer]');
  const startBtn = dlg.querySelector('[data-start]');
  const statusEl = dlg.querySelector('[data-status]');
  let defaultSec = remaining;

  const renderStep = () => {
    stepLabel.textContent = `Bước ${idx + 1} / ${cacBuoc.length}`;
    stepText.textContent = cacBuoc[idx];
    prevBtn.disabled = idx === 0;
    nextBtn.disabled = idx >= cacBuoc.length - 1;
  };
  prevBtn.onclick = () => {
    if (idx > 0) {
      idx -= 1;
      renderStep();
    }
  };
  nextBtn.onclick = () => {
    if (idx < cacBuoc.length - 1) {
      idx += 1;
      renderStep();
    }
  };
  const stopTimer = () => {
    if (timerId) {
      clearInterval(timerId);
      timerId = null;
    }
    startBtn.textContent = 'Bắt đầu';
  };
  dlg.querySelectorAll('[data-min]').forEach((b) => {
    b.onclick = () => {
      stopTimer();
      defaultSec = Number(b.dataset.min) * 60;
      remaining = defaultSec;
      timerEl.textContent = fmt(remaining);
      statusEl.textContent = '';
    };
  });
  startBtn.onclick = () => {
    if (timerId) {
      stopTimer();
      return;
    }
    if (remaining <= 0) remaining = defaultSec;
    statusEl.textContent = 'Đang đếm ngược…';
    startBtn.textContent = 'Tạm dừng';
    timerId = setInterval(() => {
      remaining -= 1;
      timerEl.textContent = fmt(Math.max(0, remaining));
      if (remaining <= 0) {
        stopTimer();
        statusEl.textContent = 'Hết giờ nấu rồi!';
        phat_chuong_hen_gio();
      }
    }, 1000);
  };
  dlg.querySelector('[data-reset]').onclick = () => {
    stopTimer();
    remaining = defaultSec;
    timerEl.textContent = fmt(remaining);
    statusEl.textContent = '';
  };
  const closeOnRoute = () => {
    if (dlg.open) dlg.close();
  };
  window.addEventListener('hashchange', closeOnRoute);
  dlg.onclose = () => {
    window.removeEventListener('hashchange', closeOnRoute);
    stopTimer();
    wakeLock?.release?.().catch(() => {});
    dlg.remove();
  };
  renderStep();
  document.body.append(dlg);
  sap_xep_hop_thoai(dlg, { size: 'wide' });
  dlg.showModal();
}
function xac_nhan_hop_thoai({
  title = 'Xác nhận',
  message = '',
  confirmText = 'Xác nhận',
  cancelText = 'Hủy',
} = {}) {
  return new Promise((resolve) => {
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog';
    const heading = document.createElement('h2');
    heading.textContent = title;
    const body = document.createElement('p');
    body.className = 'auth-copy';
    body.textContent = message;
    const actions = document.createElement('div');
    actions.className = 'editor-actions';
    const cancelBtn = document.createElement('button');
    cancelBtn.type = 'button';
    cancelBtn.className = 'auth-secondary';
    cancelBtn.textContent = cancelText;
    const okBtn = document.createElement('button');
    okBtn.type = 'button';
    okBtn.className = 'auth-primary';
    okBtn.textContent = confirmText;
    let settled = false;
    const finish = (val) => {
      if (settled) return;
      settled = true;
      dlg.close();
      dlg.remove();
      resolve(val);
    };
    cancelBtn.onclick = () => finish(false);
    okBtn.onclick = () => finish(true);
    dlg.addEventListener('cancel', (e) => {
      e.preventDefault();
      finish(false);
    });
    dlg.addEventListener('close', () => {
      if (!settled) {
        settled = true;
        dlg.remove();
        resolve(false);
      }
    });
    actions.append(cancelBtn, okBtn);
    dlg.append(heading, body, actions);
    document.body.append(dlg);
    sap_xep_hop_thoai(dlg, { size: 'compact' });
    dlg.showModal();
  });
}
export { hien_noi_dung_cong_thuc, xac_nhan_hop_thoai };
