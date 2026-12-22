import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261222-polish';
import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261222-polish';

const GOI_Y_BAN_DAU = [
  'Tủ lạnh hiện tại nấu được món gì?',
  'Có trứng và cà chua nấu được món gì?',
  'Ngân sách tuần này của mình còn bao nhiêu?',
  'Bạn đang ghi nhớ gì về mình?',
];

const TOI_DA_TIN_LUU = 30;

function khoa_luu_tru(ma_tai_khoan) {
  return `comi:ai-chat:${ma_tai_khoan}`;
}

function gio_hien_tai(iso = null) {
  const d = iso ? new Date(iso) : new Date();
  if (!Number.isFinite(d.getTime())) return '';
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function dinh_dang_gia_mon(gia_tri) {
  if (gia_tri === null || gia_tri === undefined || gia_tri === '') return '';
  const so = Number(gia_tri);
  if (!Number.isFinite(so)) return '';
  return `~${Math.round(so).toLocaleString('vi-VN')}đ/phần`;
}

function doc_lich_su_tam(ma_tai_khoan) {
  try {
    const tho = sessionStorage.getItem(khoa_luu_tru(ma_tai_khoan));
    if (!tho) return [];
    const ds = JSON.parse(tho);
    if (!Array.isArray(ds)) return [];
    return ds
      .filter(
        (m) =>
          m &&
          (m.role === 'user' || m.role === 'assistant') &&
          typeof m.content === 'string' &&
          m.content.trim(),
      )
      .slice(-TOI_DA_TIN_LUU);
  } catch {
    return [];
  }
}

function ghi_lich_su_tam(ma_tai_khoan, cac_tin) {
  try {
    sessionStorage.setItem(
      khoa_luu_tru(ma_tai_khoan),
      JSON.stringify(cac_tin.slice(-TOI_DA_TIN_LUU)),
    );
  } catch {
    /* Storage unavailable. */
  }
}

function xoa_lich_su_tam(ma_tai_khoan) {
  try {
    sessionStorage.removeItem(khoa_luu_tru(ma_tai_khoan));
  } catch {
    /* Storage unavailable. */
  }
}

function chen_van_ban_co_in_dam(dich, chuoi) {
  const phan = String(chuoi || '').split(/(\*\*[^*]+\*\*)/g);
  for (const doan of phan) {
    if (!doan) continue;
    if (doan.startsWith('**') && doan.endsWith('**') && doan.length > 4) {
      const dam = document.createElement('strong');
      dam.textContent = doan.slice(2, -2);
      dich.append(dam);
    } else {
      dich.append(document.createTextNode(doan));
    }
  }
}

function tao_noi_dung_dep(van_ban) {
  const boc = document.createElement('div');
  boc.className = 'ai-chat-rich';
  const cac_dong = String(van_ban || '').split('\n');
  let ds_khong_so = null;
  let ds_co_so = null;

  const dong_danh_sach = () => {
    ds_khong_so = null;
    ds_co_so = null;
  };

  for (const dong_tho of cac_dong) {
    const dong = dong_tho.trim();
    if (!dong) {
      dong_danh_sach();
      continue;
    }

    const khop_gach = /^(?:[•\-*])\s+(.+)$/.exec(dong);
    if (khop_gach) {
      ds_co_so = null;
      if (!ds_khong_so) {
        ds_khong_so = document.createElement('ul');
        ds_khong_so.className = 'ai-chat-list';
        boc.append(ds_khong_so);
      }
      const li = document.createElement('li');
      chen_van_ban_co_in_dam(li, khop_gach[1]);
      ds_khong_so.append(li);
      continue;
    }

    const khop_so = /^(\d+)[.)]\s+(.+)$/.exec(dong);
    if (khop_so) {
      ds_khong_so = null;
      if (!ds_co_so) {
        ds_co_so = document.createElement('ol');
        ds_co_so.className = 'ai-chat-steps';
        boc.append(ds_co_so);
      }
      const li = document.createElement('li');
      chen_van_ban_co_in_dam(li, khop_so[2]);
      ds_co_so.append(li);
      continue;
    }

    dong_danh_sach();
    const p = document.createElement('p');
    const khop_nhan = /^(Nguyên liệu|Dụng cụ|Cách nấu|Lưu ý hạn sử dụng|Cảnh báo|Mẹo tối ưu trên Comi):\s*(.*)$/.exec(
      dong,
    );
    if (khop_nhan) {
      const nhan = document.createElement('strong');
      nhan.className = 'ai-chat-lead';
      nhan.textContent = `${khop_nhan[1]}:`;
      p.append(nhan);
      if (khop_nhan[2]) {
        p.append(document.createTextNode(' '));
        chen_van_ban_co_in_dam(p, khop_nhan[2]);
      }
    } else {
      chen_van_ban_co_in_dam(p, dong);
    }
    boc.append(p);
  }

  return boc;
}

class HopThoaiTroLyAI {
  constructor(phien) {
    this.phien = phien;
    this.maTaiKhoan = phien.account.maTaiKhoan;
    this.dangGui = false;
    this.daHuy = false;
    this.daTaiMayChu = false;
    this.moRong = false;
    this.cheDo = 'local';
    this.cacTin = doc_lich_su_tam(this.maTaiKhoan);
    this.cacGhiNho = [];
    this.hienGhiNho = false;
    this.thongBaoGhiNho = '';
    this.goiYHienTai = [...GOI_Y_BAN_DAU];
    this._onKeyDown = (su_kien) => {
      if (su_kien.key === 'Escape' && this.khung && !this.khung.hidden) {
        this.dong();
        this.nutMo?.focus();
      }
    };
    this._onPointerDown = (su_kien) => {
      if (
        window.innerWidth < 1024 &&
        this.khung &&
        !this.khung.hidden &&
        this.boc &&
        !this.boc.contains(su_kien.target)
      ) {
        this.dong();
      }
    };
    this.khoi_tao();
  }

  khoi_tao() {
    document.querySelector('#comi-ai-widget')?.remove();

    const boc = document.createElement('div');
    boc.id = 'comi-ai-widget';
    boc.className = 'ai-chat-widget';

    const nutMo = document.createElement('button');
    nutMo.id = 'comi-ai-fab';
    nutMo.type = 'button';
    nutMo.className = 'ai-chat-fab';
    nutMo.setAttribute('aria-label', 'Mở Trợ lý AI Comi');
    nutMo.title = 'Trợ lý AI';
    nutMo.setAttribute('aria-expanded', 'false');
    nutMo.setAttribute('aria-controls', 'comi-ai-panel');
    nutMo.innerHTML = `<span class="ai-chat-fab-icon">${bieu_tuong('message')}</span>`;

    const khung = document.createElement('section');
    khung.id = 'comi-ai-panel';
    khung.className = 'ai-chat-panel';
    khung.hidden = true;
    khung.setAttribute('role', 'dialog');
    khung.setAttribute('aria-labelledby', 'comi-ai-title');

    const dau = document.createElement('header');
    dau.className = 'ai-chat-head';

    const dauTrai = document.createElement('div');
    dauTrai.className = 'ai-chat-head-left';

    const avatar = document.createElement('div');
    avatar.className = 'ai-chat-avatar';
    avatar.setAttribute('aria-hidden', 'true');
    avatar.innerHTML = `${bieu_tuong('message')}<span class="ai-chat-online-dot"></span>`;

    const tieuDeNhom = document.createElement('div');
    tieuDeNhom.className = 'ai-chat-title-group';
    const tieuDe = document.createElement('h2');
    tieuDe.id = 'comi-ai-title';
    tieuDe.textContent = 'Trợ lý Comi';
    const nhanCheDo = document.createElement('span');
    nhanCheDo.className = 'ai-chat-mode-badge';
    nhanCheDo.textContent = 'Trợ lý nội bộ';
    tieuDeNhom.append(tieuDe, nhanCheDo);
    dauTrai.append(avatar, tieuDeNhom);

    const nutNhom = document.createElement('div');
    nutNhom.className = 'ai-chat-head-actions';

    const nutGhiNho = document.createElement('button');
    nutGhiNho.type = 'button';
    nutGhiNho.className = 'ai-chat-head-btn';
    nutGhiNho.setAttribute('aria-expanded', 'false');
    nutGhiNho.title = 'Xem ghi nhớ dài hạn';
    nutGhiNho.textContent = 'Nhớ (0)';

    const nutMoRong = document.createElement('button');
    nutMoRong.type = 'button';
    nutMoRong.className = 'ai-chat-head-btn ai-chat-expand-btn';
    nutMoRong.setAttribute('aria-label', 'Phóng to khung chat');
    nutMoRong.setAttribute('aria-pressed', 'false');
    nutMoRong.title = 'Phóng to / Thu nhỏ';
    nutMoRong.innerHTML = bieu_tuong('expand', 'feature-icon');

    const nutXoa = document.createElement('button');
    nutXoa.type = 'button';
    nutXoa.className = 'ai-chat-head-btn';
    nutXoa.setAttribute('aria-label', 'Xóa hội thoại');
    nutXoa.title = 'Bắt đầu hội thoại mới';
    nutXoa.textContent = 'Mới';

    const nutDong = document.createElement('button');
    nutDong.type = 'button';
    nutDong.className = 'ai-chat-head-btn ai-chat-close-btn';
    nutDong.setAttribute('aria-label', 'Đóng Trợ lý AI');
    nutDong.innerHTML = bieu_tuong('close', 'feature-icon');

    nutNhom.append(nutGhiNho, nutMoRong, nutXoa, nutDong);
    dau.append(dauTrai, nutNhom);

    const vungGhiNho = document.createElement('div');
    vungGhiNho.className = 'ai-chat-memory-bar';
    vungGhiNho.hidden = true;

    const danhSach = document.createElement('div');
    danhSach.className = 'ai-chat-messages';
    danhSach.setAttribute('role', 'log');
    danhSach.setAttribute('aria-live', 'polite');

    const vungGoiY = document.createElement('div');
    vungGoiY.className = 'ai-chat-suggestions';

    const bieuMau = document.createElement('form');
    bieuMau.className = 'ai-chat-form';

    const oNhap = document.createElement('input');
    oNhap.id = 'comi-ai-input';
    oNhap.type = 'text';
    oNhap.className = 'ai-chat-input';
    oNhap.maxLength = 600;
    oNhap.autocomplete = 'off';
    oNhap.placeholder = 'Hỏi cách nấu, nguyên liệu, ngân sách…';
    oNhap.setAttribute('aria-label', 'Nhập câu hỏi cho Trợ lý Comi');

    const nutGui = document.createElement('button');
    nutGui.type = 'submit';
    nutGui.className = 'auth-primary ai-chat-send';
    nutGui.innerHTML = `<span>Gửi</span>${bieu_tuong('arrow')}`;

    bieuMau.append(oNhap, nutGui);
    khung.append(dau, vungGhiNho, danhSach, vungGoiY, bieuMau);
    boc.append(khung, nutMo);
    document.body.append(boc);

    this.boc = boc;
    this.nutMo = nutMo;
    this.khung = khung;
    this.nhanCheDo = nhanCheDo;
    this.nutGhiNho = nutGhiNho;
    this.nutMoRong = nutMoRong;
    this.vungGhiNho = vungGhiNho;
    this.danhSach = danhSach;
    this.vungGoiY = vungGoiY;
    this.oNhap = oNhap;
    this.nutGui = nutGui;

    nutMo.addEventListener('click', () => {
      if (this.khung.hidden) this.mo();
      else this.dong();
    });
    nutDong.addEventListener('click', () => {
      this.dong();
      this.nutMo.focus();
    });
    nutMoRong.addEventListener('click', () => {
      this.moRong = !this.moRong;
      this.khung.classList.toggle('is-expanded', this.moRong);
      nutMoRong.setAttribute('aria-pressed', String(this.moRong));
      nutMoRong.innerHTML = bieu_tuong(this.moRong ? 'collapse' : 'expand', 'feature-icon');
      nutMoRong.setAttribute('aria-label', this.moRong ? 'Thu nhỏ khung chat' : 'Phóng to khung chat');
      this.cuon_xuong_cuoi();
    });
    nutGhiNho.addEventListener('click', () => {
      this.hienGhiNho = !this.hienGhiNho;
      this.vungGhiNho.hidden = !this.hienGhiNho;
      this.nutGhiNho.setAttribute('aria-expanded', String(this.hienGhiNho));
    });
    nutXoa.addEventListener('click', async () => {
      if (this.dangGui) return;
      this.cacTin = [];
      this.goiYHienTai = [...GOI_Y_BAN_DAU];
      xoa_lich_su_tam(this.maTaiKhoan);
      this.ve_lai();
      this.oNhap.focus();
      try {
        await yeu_cau_du_lieu('/ai-chat/history', {
          method: 'DELETE',
          csrf: this.phien.csrfToken,
        });
      } catch {
        /* Giữ trạng thái đã xóa trên giao diện nếu server chưa migrate. */
      }
    });
    bieuMau.addEventListener('submit', (su_kien) => {
      su_kien.preventDefault();
      const van_ban = this.oNhap.value.trim();
      if (!van_ban || this.dangGui) return;
      this.oNhap.value = '';
      this.gui_tin_nhan(van_ban);
    });
    document.addEventListener('keydown', this._onKeyDown);
    document.addEventListener('pointerdown', this._onPointerDown);

    this.ve_lai();
  }

  async nap_lich_su_may_chu() {
    if (this.daTaiMayChu) return;
    this.daTaiMayChu = true;
    try {
      const du_lieu = await yeu_cau_du_lieu('/ai-chat/history');
      if (this.daHuy || !du_lieu) return;
      if (Array.isArray(du_lieu.memories)) {
        this.cacGhiNho = du_lieu.memories;
      }
      if (du_lieu.memoryAvailable && Array.isArray(du_lieu.messages)) {
        this.cacTin = du_lieu.messages.map((m) => ({
          role: m.role,
          content: m.content,
          time: m.createdAt ? gio_hien_tai(m.createdAt) : '',
        }));
        const tinCuoi = [...du_lieu.messages].reverse().find((m) => m.mode);
        if (tinCuoi?.mode) this.cheDo = tinCuoi.mode;
        ghi_lich_su_tam(this.maTaiKhoan, this.cacTin);
      }
      this.ve_lai();
    } catch {
      /* Giữ fallback sessionStorage nếu chưa tải được lịch sử server. */
    }
  }

  mo() {
    this.khung.hidden = false;
    this.khung.classList.add('is-opening');
    this.nutMo.setAttribute('aria-expanded', 'true');
    this.nutMo.classList.add('is-open');
    this.nap_lich_su_may_chu();
    this.cuon_xuong_cuoi();
    this.oNhap.focus();
  }

  dong() {
    this.khung.hidden = true;
    this.khung.classList.remove('is-opening');
    this.nutMo.setAttribute('aria-expanded', 'false');
    this.nutMo.classList.remove('is-open');
  }

  cuon_xuong_cuoi() {
    requestAnimationFrame(() => {
      if (this.danhSach) this.danhSach.scrollTop = this.danhSach.scrollHeight;
    });
  }

  ve_vung_ghi_nho() {
    this.nutGhiNho.textContent = `Nhớ (${this.cacGhiNho.length})`;
    this.vungGhiNho.replaceChildren();

    const tieu = document.createElement('p');
    tieu.className = 'ai-chat-memory-hint';
    tieu.textContent = this.cacGhiNho.length
      ? 'Ghi nhớ dài hạn (lưu xuyên phiên):'
      : 'Lưu sở thích ăn uống xuyên phiên (VD: không ăn cay, thích món dưới 20 phút):';
    this.vungGhiNho.append(tieu);

    const formNho = document.createElement('form');
    formNho.className = 'ai-chat-memory-form';
    const oNho = document.createElement('input');
    oNho.type = 'text';
    oNho.className = 'ai-chat-memory-input';
    oNho.maxLength = 300;
    oNho.placeholder = 'Thêm ghi nhớ nhanh…';
    oNho.setAttribute('aria-label', 'Thêm ghi nhớ dài hạn');
    const nutLuu = document.createElement('button');
    nutLuu.type = 'submit';
    nutLuu.className = 'auth-secondary ai-chat-memory-add';
    nutLuu.textContent = 'Lưu';
    formNho.append(oNho, nutLuu);
    formNho.addEventListener('submit', async (su_kien) => {
      su_kien.preventDefault();
      const noi_dung = oNho.value.trim();
      if (!noi_dung) return;
      nutLuu.disabled = true;
      try {
        const kq = await yeu_cau_du_lieu('/ai-chat/memories', {
          method: 'POST',
          csrf: this.phien.csrfToken,
          body: { noiDung: noi_dung },
        });
        if (this.daHuy) return;
        if (kq?.saved) {
          if (Array.isArray(kq.memories)) this.cacGhiNho = kq.memories;
          this.thongBaoGhiNho = kq.duplicate ? 'Ghi nhớ này đã có sẵn.' : 'Đã lưu ghi nhớ!';
          oNho.value = '';
          this.ve_vung_ghi_nho();
        } else {
          this.thongBaoGhiNho =
            kq?.message || 'Chưa thể lưu ghi nhớ vào CSDL (cần chạy migration 20261214_0024).';
          nutLuu.disabled = false;
          this.ve_vung_ghi_nho();
        }
      } catch (loi) {
        if (!this.daHuy) {
          this.thongBaoGhiNho = loi?.message || 'Chưa thể lưu ghi nhớ. Vui lòng thử lại.';
          nutLuu.disabled = false;
          this.ve_vung_ghi_nho();
        }
      }
    });
    this.vungGhiNho.append(formNho);

    if (this.thongBaoGhiNho) {
      const tb = document.createElement('p');
      tb.className = 'ai-chat-memory-status';
      tb.setAttribute('role', 'status');
      tb.textContent = this.thongBaoGhiNho;
      this.vungGhiNho.append(tb);
    }

    if (!this.cacGhiNho.length) return;
    const ds = document.createElement('ul');
    ds.className = 'ai-chat-memory-list';
    for (const muc of this.cacGhiNho) {
      const li = document.createElement('li');
      const chu = document.createElement('span');
      chu.textContent = muc.noiDung;
      const nutXoa = document.createElement('button');
      nutXoa.type = 'button';
      nutXoa.className = 'ai-chat-memory-del';
      nutXoa.setAttribute('aria-label', `Xóa ghi nhớ: ${muc.noiDung}`);
      nutXoa.textContent = '×';
      nutXoa.addEventListener('click', async () => {
        nutXoa.disabled = true;
        try {
          const kq = await yeu_cau_du_lieu(`/ai-chat/memories/${muc.maGhiNho}`, {
            method: 'DELETE',
            csrf: this.phien.csrfToken,
          });
          if (!this.daHuy && Array.isArray(kq?.memories)) {
            this.cacGhiNho = kq.memories;
            this.ve_vung_ghi_nho();
          }
        } catch {
          nutXoa.disabled = false;
        }
      });
      li.append(chu, nutXoa);
      ds.append(li);
    }
    this.vungGhiNho.append(ds);
  }

  tao_bong_chat(tin) {
    const muc = document.createElement('article');
    muc.className = `ai-chat-msg is-${tin.role}${tin.isError ? ' is-error' : ''}`;

    const noiDung = document.createElement('div');
    noiDung.className = 'ai-chat-bubble';
    if (tin.role === 'assistant') {
      noiDung.append(tao_noi_dung_dep(tin.content));
    } else {
      const p = document.createElement('p');
      p.textContent = String(tin.content || '');
      noiDung.append(p);
    }
    muc.append(noiDung);

    if (Array.isArray(tin.dishes) && tin.dishes.length) {
      const dsThe = document.createElement('div');
      dsThe.className = 'ai-chat-dishes';
      for (const mon of tin.dishes.slice(0, 4)) {
        if (!mon?.maMon || !mon?.tenMon) continue;
        const the = document.createElement('div');
        the.className = 'ai-chat-dish-card';

        const thongTin = document.createElement('div');
        thongTin.className = 'ai-chat-dish-info';
        const ten = document.createElement('strong');
        ten.textContent = mon.tenMon;
        const chiTiet = document.createElement('span');
        const parts = [mon.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'];
        const gia = dinh_dang_gia_mon(mon.giaUocTinh);
        if (gia) parts.push(gia);
        if (mon.thoiGianNauPhut) parts.push(`~${mon.thoiGianNauPhut} phút`);
        chiTiet.textContent = parts.join(' • ');
        thongTin.append(ten, chiTiet);

        const nutHang = document.createElement('div');
        nutHang.className = 'ai-chat-dish-actions';

        const nutCongThuc = document.createElement('button');
        nutCongThuc.type = 'button';
        nutCongThuc.className = 'ai-chat-dish-btn';
        nutCongThuc.textContent = 'Xem công thức';
        nutCongThuc.addEventListener('click', () => {
          if (!this.dangGui) this.gui_tin_nhan(`Cách nấu món ${mon.tenMon}`);
        });

        const nutThich = document.createElement('button');
        nutThich.type = 'button';
        nutThich.className = `ai-chat-dish-btn ai-chat-fav-btn${mon.yeuThich ? ' is-fav' : ''}`;
        nutThich.setAttribute('aria-pressed', String(Boolean(mon.yeuThich)));
        nutThich.innerHTML = `${bieu_tuong('heart', 'feature-icon')} ${mon.yeuThich ? 'Đã thích' : 'Yêu thích'}`;
        nutThich.addEventListener('click', async () => {
          nutThich.disabled = true;
          try {
            const kq = await yeu_cau_du_lieu(`/favorites/${mon.maMon}/toggle`, {
              method: 'POST',
              csrf: this.phien.csrfToken,
            });
            mon.yeuThich = Boolean(kq?.favorite);
            nutThich.classList.toggle('is-fav', mon.yeuThich);
            nutThich.setAttribute('aria-pressed', String(mon.yeuThich));
            nutThich.innerHTML = `${bieu_tuong('heart', 'feature-icon')} ${mon.yeuThich ? 'Đã thích' : 'Yêu thích'}`;
            ghi_lich_su_tam(this.maTaiKhoan, this.cacTin);
          } catch {
            /* Giữ nguyên trạng thái nếu không kết nối được. */
          } finally {
            nutThich.disabled = false;
          }
        });

        nutHang.append(nutCongThuc, nutThich);
        the.append(thongTin, nutHang);
        dsThe.append(the);
      }
      if (dsThe.childElementCount) muc.append(dsThe);
    }

    if (Array.isArray(tin.links) && tin.links.length) {
      const nhomLienKet = document.createElement('div');
      nhomLienKet.className = 'ai-chat-links';
      for (const lk of tin.links) {
        if (!lk || typeof lk.href !== 'string' || !lk.href.startsWith('#/')) continue;
        const the = document.createElement('a');
        the.className = 'soft-link ai-chat-link';
        the.href = lk.href;
        the.textContent = lk.label || 'Mở trang';
        the.addEventListener('click', () => {
          if (window.innerWidth < 768) this.dong();
        });
        nhomLienKet.append(the);
      }
      if (nhomLienKet.childElementCount) muc.append(nhomLienKet);
    }

    if (tin.time || (tin.role === 'assistant' && !tin.isError && !tin.isWelcome)) {
      const chan = document.createElement('div');
      chan.className = 'ai-chat-meta';
      if (tin.time) {
        const gio = document.createElement('span');
        gio.className = 'ai-chat-time';
        gio.textContent = tin.time;
        chan.append(gio);
      }
      if (tin.role === 'assistant' && !tin.isError && !tin.isWelcome && navigator.clipboard) {
        const nutChep = document.createElement('button');
        nutChep.type = 'button';
        nutChep.className = 'ai-chat-copy-btn';
        nutChep.textContent = 'Sao chép';
        nutChep.addEventListener('click', async () => {
          try {
            await navigator.clipboard.writeText(String(tin.content || ''));
            nutChep.innerHTML = `${bieu_tuong('check', 'feature-icon is-positive')} Đã chép`;
            setTimeout(() => {
              if (nutChep.isConnected) nutChep.textContent = 'Sao chép';
            }, 1800);
          } catch {
            /* Clipboard unavailable. */
          }
        });
        chan.append(nutChep);
      }
      if (chan.childElementCount) muc.append(chan);
    }

    return muc;
  }

  ve_lai() {
    this.ve_vung_ghi_nho();
    this.danhSach.replaceChildren();
    if (!this.cacTin.length) {
      const hoTen = this.phien.account?.hoTen;
      this.danhSach.append(
        this.tao_bong_chat({
          role: 'assistant',
          isWelcome: true,
          content:
            `${hoTen ? `Chào **${hoTen}**!` : 'Chào bạn!'} Mình là **Trợ lý Comi**.\n` +
            '• Hỏi cách nấu bất kỳ món nào trong Comi\n' +
            '• Gõ tên nguyên liệu sẵn có để tìm món phù hợp\n' +
            '• Kiểm tra ngân sách, thực đơn tuần hoặc nhắn **Ghi nhớ: ...** để lưu thói quen ăn uống',
        }),
      );
    } else {
      for (const tin of this.cacTin) {
        this.danhSach.append(this.tao_bong_chat(tin));
      }
    }

    if (this.dangGui) {
      const dangGo = document.createElement('div');
      dangGo.className = 'ai-chat-msg is-assistant is-typing';
      const bong = document.createElement('div');
      bong.className = 'ai-chat-bubble';
      bong.setAttribute('aria-label', 'Trợ lý Comi đang trả lời');
      bong.innerHTML =
        '<span class="ai-chat-typing-dots"><span></span><span></span><span></span></span>';
      dangGo.append(bong);
      this.danhSach.append(dangGo);
    }

    this.nhanCheDo.textContent = this.cheDo === 'gemini' ? 'Gemini AI' : 'Trợ lý nội bộ';

    this.vungGoiY.replaceChildren();
    if (!this.dangGui && this.goiYHienTai.length) {
      for (const cau of this.goiYHienTai.slice(0, 4)) {
        const nut = document.createElement('button');
        nut.type = 'button';
        nut.className = 'ai-chat-chip';
        nut.textContent = cau;
        nut.addEventListener('click', () => {
          if (!this.dangGui) this.gui_tin_nhan(cau);
        });
        this.vungGoiY.append(nut);
      }
    }

    this.oNhap.disabled = this.dangGui;
    this.nutGui.disabled = this.dangGui;
    this.cuon_xuong_cuoi();
  }

  async gui_tin_nhan(van_ban) {
    const lich_su_gui = this.cacTin
      .filter((t) => !t.isError)
      .slice(-8)
      .map((t) => ({ role: t.role, content: String(t.content || '').slice(0, 1200) }))
      .filter((t) => t.content.trim());

    this.cacTin.push({ role: 'user', content: van_ban, time: gio_hien_tai() });
    ghi_lich_su_tam(this.maTaiKhoan, this.cacTin);
    this.dangGui = true;
    this.ve_lai();

    try {
      const ket_qua = await yeu_cau_du_lieu('/ai-chat', {
        method: 'POST',
        csrf: this.phien.csrfToken,
        timeoutMs: 30000,
        body: {
          message: van_ban,
          history: lich_su_gui,
        },
      });
      if (this.daHuy) return;
      this.cheDo = ket_qua.mode === 'gemini' ? 'gemini' : 'local';
      this.cacTin.push({
        role: 'assistant',
        content: ket_qua.reply || 'Mình chưa có câu trả lời phù hợp, bạn thử hỏi lại nhé.',
        links: Array.isArray(ket_qua.links) ? ket_qua.links : [],
        dishes: Array.isArray(ket_qua.dishes) ? ket_qua.dishes : [],
        time: gio_hien_tai(),
      });
      if (Array.isArray(ket_qua.suggestions) && ket_qua.suggestions.length) {
        this.goiYHienTai = ket_qua.suggestions;
      }
      if (Array.isArray(ket_qua.memories)) {
        this.cacGhiNho = ket_qua.memories;
      }
      ghi_lich_su_tam(this.maTaiKhoan, this.cacTin);
    } catch (loi) {
      if (this.daHuy) return;
      this.cacTin.push({
        role: 'assistant',
        content: loi?.message || 'Chưa thể kết nối Trợ lý Comi. Bạn thử lại sau ít giây nhé.',
        isError: true,
        time: gio_hien_tai(),
      });
    } finally {
      if (!this.daHuy) {
        this.dangGui = false;
        this.ve_lai();
        this.oNhap.focus();
      }
    }
  }

  dispose() {
    this.daHuy = true;
    document.removeEventListener('keydown', this._onKeyDown);
    document.removeEventListener('pointerdown', this._onPointerDown);
    this.boc?.remove();
  }
}

export function khoi_tao_tro_ly_ai(phien) {
  if (!phien || phien.account?.vaiTro !== 'SINH_VIEN') return null;
  return new HopThoaiTroLyAI(phien);
}
