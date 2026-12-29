import { yeu_cau_du_lieu } from '../ket_noi/yeu_cau_api.js?v=20261228-audit-fix-v1';
import { bieu_tuong } from '../hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { thoat_html } from '../van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import {
  mo_lich_su_de_xuat,
  mo_sua_de_xuat,
} from '../../sinh_vien/de_xuat_mon/trang.js?v=20261228-audit-fix-v1';
function doc_thong_bao(van_ban) {
  const la_bi_tu_choi = /từ chối/i.test(van_ban);
  const la_da_duyet = /được duyệt|phê duyệt/i.test(van_ban);
  const khop_ten = van_ban.match(/[“"']([^”"']+)[”"']/);
  const mon_an_ten = khop_ten ? khop_ten[1] : '';
  const khop_ly_do = van_ban.match(/Lý do:\s*([^.]+.*)$/i);
  const ly_do = khop_ly_do ? khop_ly_do[1].trim() : '';
  return {
    isRejected: la_bi_tu_choi,
    isApproved: la_da_duyet,
    dishName: mon_an_ten,
    reason: ly_do,
    raw: van_ban,
  };
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class DanhSachThongBao {
  constructor(vung_chua, phien) {
    this.vung_chua = vung_chua;
    this.phien = phien;
  }
  khoi_tao() {
    const trang = this;
    trang.la_quan_tri = trang.phien?.account?.vaiTro === 'QUAN_TRI_VIEN';
    trang.disposed = false;
    trang.thu_tu = 0;
    trang.cac_dong = null;
    trang.host = document.createElement('div');
    trang.host.className = 'notification-menu';

    // 1. Toggle button in header
    trang.trigger = document.createElement('button');
    trang.trigger.type = 'button';
    trang.trigger.id = 'notifications-toggle';
    trang.trigger.className = 'notification-toggle';
    trang.trigger.setAttribute('aria-expanded', 'false');
    trang.trigger.setAttribute('aria-controls', 'notifications-panel');
    trang.trigger.innerHTML = bieu_tuong('bell');
    trang.nhan = document.createElement('span');
    trang.nhan.className = 'notification-badge';
    trang.nhan.hidden = true;
    trang.nhan.setAttribute('aria-hidden', 'true');
    trang.trigger.append(trang.nhan);

    // 2. Dropdown popover panel
    trang.bang_noi_dung = document.createElement('section');
    trang.bang_noi_dung.id = 'notifications-panel';
    trang.bang_noi_dung.className = 'notification-panel';
    trang.bang_noi_dung.hidden = true;
    trang.bang_noi_dung.setAttribute('aria-labelledby', 'notifications-title');

    // 3. Panel Header
    trang.tren = document.createElement('div');
    trang.tren.className = 'notification-heading';
    trang.tieu_de_trai = document.createElement('div');
    trang.tieu_de_trai.className = 'notification-heading-left';
    trang.tieu_de = document.createElement('h2');
    trang.tieu_de.id = 'notifications-title';
    trang.tieu_de.tabIndex = -1;
    trang.tieu_de.textContent = 'Thông báo';
    trang.so_luong_the_nho = document.createElement('span');
    trang.so_luong_the_nho.className = 'notification-count-chip';
    trang.so_luong_the_nho.hidden = true;
    trang.tieu_de_trai.append(trang.tieu_de, trang.so_luong_the_nho);
    trang.tom_tat = document.createElement('p');
    trang.tom_tat.className = 'notification-summary';
    trang.tom_tat.hidden = true;
    trang.tieu_de_phai = document.createElement('div');
    trang.tieu_de_phai.className = 'notification-heading-right';
    trang.markAllBtn = document.createElement('button');
    trang.markAllBtn.type = 'button';
    trang.markAllBtn.className = 'notification-mark-all';
    trang.markAllBtn.textContent = 'Đọc tất cả';
    trang.dong = document.createElement('button');
    trang.dong.type = 'button';
    trang.dong.className = 'notification-close';
    trang.dong.textContent = 'Đóng';
    trang.tieu_de_phai.append(trang.markAllBtn, trang.dong);
    trang.tren.append(trang.tieu_de_trai, trang.tom_tat, trang.tieu_de_phai);

    // 4. Panel List Body
    trang.noi_dung = document.createElement('div');
    trang.noi_dung.id = 'notifications-list';
    trang.noi_dung.setAttribute('aria-live', 'polite');
    trang.bang_noi_dung.append(trang.tren, trang.noi_dung);
    trang.host.append(trang.trigger, trang.bang_noi_dung);
    trang.vung_chua.append(trang.host);
    trang.markAllBtn.onclick = async () => {
      const unreadRows = trang.cac_dong?.filter((r) => !r.daDoc) || [];
      if (!unreadRows.length) return;
      trang.markAllBtn.disabled = true;
      trang.markAllBtn.textContent = 'Đang lưu…';
      try {
        await Promise.all(
          unreadRows.map((r) =>
            yeu_cau_du_lieu(`/notifications/${r.maThongBao}/read`, {
              method: 'POST',
              csrf: trang.phien.csrfToken,
            }),
          ),
        );
        if (trang.disposed) return;
        unreadRows.forEach((r) => {
          r.daDoc = true;
        });
        trang.hien_thi();
      } catch {
        // Keep state
      } finally {
        if (!trang.disposed) {
          trang.markAllBtn.disabled = false;
          trang.markAllBtn.textContent = 'Đọc tất cả';
        }
      }
    };
    trang.cuoi_lam_moi = 0;
    trang.trigger.onclick = () => {
      if (!trang.bang_noi_dung.hidden) trang.an();
      else {
        trang.bang_noi_dung.hidden = false;
        trang.trigger.setAttribute('aria-expanded', 'true');
        trang.tieu_de.focus();
        trang.tai();
      }
    };
    trang.dong.onclick = () => trang.an(true);
    trang.outside = (su_kien) => {
      if (!trang.host.contains(su_kien.target)) trang.an();
    };
    trang.thoat_ky_tu = (su_kien) => {
      if (su_kien.key === 'Escape' && !trang.bang_noi_dung.hidden) {
        su_kien.preventDefault();
        trang.an(true);
      }
    };
    document.addEventListener('click', trang.outside);
    document.addEventListener('keydown', trang.thoat_ky_tu);
    document.addEventListener('focusin', trang.outside);
    trang.so_luong();
    trang.tai();
    return {
      dispose: trang.don_dep,
      onNavigate: trang.khi_chuyen_trang,
    };
  }
  so_luong = () => {
    const trang = this;
    const unread = trang.cac_dong?.filter((dong) => !dong.daDoc).length || 0;
    trang.tom_tat.textContent =
      trang.cac_dong === null ? 'Kết quả đề xuất món ăn' : `${unread} thông báo chưa đọc`;
    trang.nhan.hidden = !unread;
    trang.nhan.textContent = unread > 99 ? '99+' : String(unread);
    trang.trigger.setAttribute(
      'aria-label',
      trang.cac_dong === null ? 'Thông báo' : `Thông báo, ${unread} chưa đọc`,
    );
    if (trang.cac_dong === null || !trang.cac_dong.length) {
      trang.so_luong_the_nho.hidden = true;
      trang.markAllBtn.hidden = true;
    } else if (unread > 0) {
      trang.so_luong_the_nho.hidden = false;
      trang.so_luong_the_nho.className = 'notification-count-chip unread';
      trang.so_luong_the_nho.textContent = trang.la_quan_tri
        ? `${unread} chờ duyệt`
        : `${unread} mới`;
      trang.markAllBtn.hidden = trang.la_quan_tri;
    } else {
      trang.so_luong_the_nho.hidden = false;
      trang.so_luong_the_nho.className = 'notification-count-chip all-read';
      trang.so_luong_the_nho.textContent = 'Đã đọc hết';
      trang.markAllBtn.hidden = true;
    }
  };
  an = (dat_con_tro = false) => {
    const trang = this;
    trang.bang_noi_dung.hidden = true;
    trang.trigger.setAttribute('aria-expanded', 'false');
    if (dat_con_tro && !trang.disposed) trang.trigger.focus();
  };
  danh_dau_da_doc = async (dong, article, trang_thai_phan_tu, doc_nut) => {
    const trang = this;
    if (dong.daDoc) return;
    try {
      await yeu_cau_du_lieu(`/notifications/${dong.maThongBao}/read`, {
        method: 'POST',
        csrf: trang.phien.csrfToken,
      });
      if (trang.disposed) return;
      dong.daDoc = true;
      const hien_tai_dong = trang.cac_dong?.find((muc) => muc.maThongBao === dong.maThongBao);
      if (hien_tai_dong) hien_tai_dong.daDoc = true;
      if (article && article.isConnected) {
        article.dataset.unread = 'false';
        if (trang_thai_phan_tu) {
          trang_thai_phan_tu.textContent = 'Đã đọc';
          trang_thai_phan_tu.className = 'notification-state read';
        }
        if (doc_nut) doc_nut.remove();
        const unreadDot = article.querySelector('.notif-unread-dot');
        if (unreadDot) unreadDot.remove();
      }
      trang.so_luong();
    } catch (loi) {
      throw loi;
    }
  };
  hien_thi = () => {
    const trang = this;
    trang.noi_dung.replaceChildren();
    trang.so_luong();
    if (!trang.cac_dong.length) {
      const rong = document.createElement('div');
      rong.className = 'notification-empty-box';
      rong.innerHTML = trang.la_quan_tri
        ? `
          <div class="empty-notif-icon">${bieu_tuong('bell')}</div>
          <p class="notification-empty">Không có đề xuất mới chờ duyệt.</p>
          <span class="empty-notif-sub">Khi sinh viên gửi đề xuất món ăn mới, thông báo sẽ hiển thị tại đây.</span>
        `
        : `
          <div class="empty-notif-icon">${bieu_tuong('bell')}</div>
          <p class="notification-empty">Bạn chưa có thông báo kết quả đề xuất.</p>
          <span class="empty-notif-sub">Khi người quản trị duyệt hoặc phản hồi đề xuất món ăn của bạn, kết quả sẽ xuất hiện tại đây.</span>
        `;
      trang.noi_dung.append(rong);
      return;
    }
    if (trang.la_quan_tri) {
      const da_sap_xep_cac_dong = [...trang.cac_dong].sort(
        (a, b) => Number(b.maDeXuat || 0) - Number(a.maDeXuat || 0),
      );
      for (const dong of da_sap_xep_cac_dong) {
        const article = document.createElement('article');
        article.className = 'notification-item admin-notif-item';
        article.dataset.unread = 'true';
        article.tabIndex = 0;
        article.setAttribute('role', 'button');
        article.setAttribute(
          'aria-label',
          `Đề xuất ${dong.tenMon} từ ${dong.nguoiGui}. Nhấn để xét duyệt.`,
        );
        const mainBox = document.createElement('div');
        mainBox.className = 'notif-main-box';
        const headerLine = document.createElement('div');
        headerLine.className = 'notif-header-line';
        const mon_an_tieu_de = document.createElement('span');
        mon_an_tieu_de.className = 'notif-dish-name';
        mon_an_tieu_de.textContent = dong.tenMon;
        const trang_thai_nhan = document.createElement('span');
        trang_thai_nhan.className = `notification-state ${dong.loaiChayMan === 'CHAY' ? 'is-chay' : 'is-man'}`;
        trang_thai_nhan.textContent = dong.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn';
        headerLine.append(mon_an_tieu_de, trang_thai_nhan);
        const sender = document.createElement('p');
        sender.className = 'notif-reason-text';
        sender.textContent = `${dong.nguoiGui} đã gửi đề xuất`;
        mainBox.append(headerLine, sender);
        article.append(mainBox);
        article.onclick = () => {
          trang.an(false);
          window.location.hash = '#/admin/proposals';
        };
        article.onkeydown = (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            article.click();
          }
        };
        trang.noi_dung.append(article);
      }
      return;
    }
    for (const dong of trang.cac_dong) {
      const parsed = doc_thong_bao(dong.noiDung);
      const article = document.createElement('article');
      article.className = 'notification-item';
      article.dataset.unread = String(!dong.daDoc);
      article.tabIndex = 0;
      article.setAttribute('role', 'button');
      article.setAttribute(
        'aria-label',
        `Thông báo: ${dong.noiDung}. Nhấn để xem trong Đề xuất của tôi.`,
      );

      const isProposal = Boolean(dong.maDeXuat);
      // Left Icon Avatar
      const avatar = document.createElement('div');
      avatar.className = `notif-avatar ${!isProposal ? 'avatar-info' : parsed.isApproved ? 'avatar-approved' : 'avatar-rejected'}`;
      avatar.innerHTML = parsed.isApproved
        ? `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`
        : `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
      article.append(avatar);

      // Main Content Box
      const mainBox = document.createElement('div');
      mainBox.className = 'notif-main-box';

      // Header line inside item: Status title + State pills / actions
      const headerLine = document.createElement('div');
      headerLine.className = 'notif-header-line';
      const kindTitle = document.createElement('strong');
      kindTitle.className = `notif-kind-title ${!isProposal ? 'info' : parsed.isApproved ? 'approved' : 'rejected'}`;
      kindTitle.textContent = !isProposal
        ? 'Thông báo hệ thống'
        : parsed.isApproved
          ? 'Đề xuất đã được duyệt'
          : 'Đề xuất chưa được duyệt';
      const cac_thao_tac_khung = document.createElement('div');
      cac_thao_tac_khung.className = 'notif-state-actions';
      const trang_thai = document.createElement('span');
      trang_thai.className = `notification-state ${dong.daDoc ? 'read' : 'unread'}`;
      trang_thai.textContent = dong.daDoc ? 'Đã đọc' : 'Chưa đọc';
      let unreadDot = null;
      if (!dong.daDoc) {
        unreadDot = document.createElement('span');
        unreadDot.className = 'notif-unread-dot';
        unreadDot.setAttribute('aria-hidden', 'true');
      }
      cac_thao_tac_khung.append(trang_thai);
      if (unreadDot) cac_thao_tac_khung.append(unreadDot);
      const danh_gia = document.createElement('p');
      danh_gia.className = 'notification-feedback';
      danh_gia.setAttribute('role', 'status');
      let doc = null;
      if (!dong.daDoc) {
        doc = document.createElement('button');
        doc.type = 'button';
        doc.className = 'auth-secondary notification-read';
        doc.textContent = 'Đánh dấu đã đọc';
        doc.onclick = async (e) => {
          e.stopPropagation();
          doc.disabled = true;
          try {
            await trang.danh_dau_da_doc(dong, article, trang_thai, doc);
            if (document.activeElement === doc) trang.tieu_de.focus();
            danh_gia.textContent = '';
          } catch (loi) {
            if (!trang.disposed) {
              danh_gia.textContent = loi.message;
              doc.disabled = false;
            }
          }
        };
      }
      headerLine.append(kindTitle, cac_thao_tac_khung);
      mainBox.append(headerLine);

      // Friendly prose message
      const prose = document.createElement('p');
      prose.className = 'notif-prose';
      if (parsed.dishName) {
        const safeDish = thoat_html(parsed.dishName);
        prose.innerHTML = parsed.isApproved
          ? `Món <strong>“${safeDish}”</strong> của bạn đã được công khai vào kho món.`
          : `Món <strong>“${safeDish}”</strong> cần bổ sung trước khi công khai.`;
      } else {
        prose.textContent = dong.noiDung;
      }
      mainBox.append(prose);

      // Rejection reason as an elegant quote
      if (parsed.isRejected && parsed.reason) {
        const quote = document.createElement('div');
        quote.className = 'notif-quote-reason';
        quote.textContent = `Lý do: ${parsed.reason}`;
        mainBox.append(quote);
      }

      // Action hint link and footer
      const footerLine = document.createElement('div');
      footerLine.className = 'notif-card-footer';
      if (isProposal) {
        const thao_tac_goi_y = document.createElement('div');
        thao_tac_goi_y.className = 'notif-action-hint';
        thao_tac_goi_y.innerHTML = `<span>Xem công thức</span> <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"/></svg>`;
        footerLine.append(thao_tac_goi_y);
      }
      if (doc) {
        footerLine.append(doc);
      }
      mainBox.append(footerLine);
      if (danh_gia) mainBox.append(danh_gia);

      // Raw message container for test assertions
      const thong_bao = document.createElement('p');
      thong_bao.className = 'notif-full-message sr-only';
      thong_bao.textContent = dong.noiDung;
      mainBox.append(thong_bao);
      article.append(mainBox);

      // CLICK HANDLER: Open directly into proposal editor
      article.onclick = async (e) => {
        if (e.target.closest('.notification-read')) return;
        if (!dong.daDoc) {
          trang.danh_dau_da_doc(dong, article, trang_thai, doc).catch(() => {});
        }
        trang.an();
        if (location.hash.startsWith('#/dishes')) {
          try {
            const du_lieu = await yeu_cau_du_lieu('/proposals');
            const clean = (parsed.dishName || '').trim().toLowerCase();
            const da_khop = du_lieu.items.find((it) =>
              (it.tenMon || '').toLowerCase().includes(clean),
            );
            if (da_khop) {
              mo_sua_de_xuat(da_khop, da_khop.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
              return;
            }
          } catch {
            // Fallback
          }
          const vung_chua_dich =
            document.querySelector('#proposals') ||
            document.querySelector('#catalog-proposals') ||
            document.body;
          mo_lich_su_de_xuat(vung_chua_dich, undefined, true, parsed.dishName);
        } else {
          location.hash = parsed.dishName
            ? `#/dishes?open_proposal=${encodeURIComponent(parsed.dishName)}`
            : '#/dishes?history=open';
        }
      };
      article.onkeydown = (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          article.click();
        }
      };
      trang.noi_dung.append(article);
    }
  };
  tai = async () => {
    const trang = this;
    trang.cuoi_lam_moi = Date.now();
    const hien_tai = ++trang.thu_tu;
    trang.noi_dung.textContent = 'Đang tải thông báo…';
    try {
      const tiep_theo = trang.la_quan_tri
        ? (await yeu_cau_du_lieu('/admin/proposals')).map((p) => ({
            ...p,
            daDoc: false,
          }))
        : await yeu_cau_du_lieu('/notifications');
      if (trang.disposed || hien_tai !== trang.thu_tu) return;
      trang.cac_dong = tiep_theo;
      trang.hien_thi();
    } catch (loi) {
      if (trang.disposed || hien_tai !== trang.thu_tu) return;
      trang.cac_dong = null;
      trang.so_luong();
      trang.noi_dung.replaceChildren();
      const van_ban = document.createElement('p');
      van_ban.setAttribute('role', 'alert');
      van_ban.textContent = loi.message;
      const thu_lai = document.createElement('button');
      thu_lai.type = 'button';
      thu_lai.className = 'auth-secondary';
      thu_lai.textContent = 'Thử lại';
      thu_lai.onclick = trang.tai;
      trang.noi_dung.append(van_ban, thu_lai);
    }
  };
  don_dep = () => {
    const trang = this;
    trang.disposed = true;
    ++trang.thu_tu;
    document.removeEventListener('click', trang.outside);
    document.removeEventListener('keydown', trang.thoat_ky_tu);
    document.removeEventListener('focusin', trang.outside);
    trang.host.remove();
  };
  khi_chuyen_trang = () => {
    const trang = this;
    trang.an();
    if (Date.now() - trang.cuoi_lam_moi >= 60000) trang.tai();
  };
}
function khoi_tao_thong_bao(...tham_so) {
  return new DanhSachThongBao(...tham_so).khoi_tao();
}
export { khoi_tao_thong_bao };
