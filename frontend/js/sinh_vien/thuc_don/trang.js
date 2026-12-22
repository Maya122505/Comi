import {
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261222-layers-v1';
import { ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261222-layers-v1';
import {
  xem_cong_thuc_bua,
  che_do_an_bua,
  suy_ra_che_do_an_ngay,
} from './cong_thuc.js?v=20261222-layers-v1';
import { mo_doi_mon, mo_them_mon } from './doi_mon.js?v=20261222-layers-v1';
import { luu_an_ngoai_co_xac_nhan } from './an_ngoai.js?v=20261222-layers-v1';
import { khoi_tao_lap_thuc_don } from '../lap_thuc_don/trang.js?v=20261222-layers-v1';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261222-layers-v1';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261222-layers-v1';
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261222-layers-v1';
import { cai_dat_chon_ngay } from '../../dung_chung/bieu_mau/o_chon_ngay.js?v=20261222-layers-v1';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261222-layers-v1';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261222-layers-v1';
const bua_an_cac_ten = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
const ngay_ten = (ngay) =>
  new Intl.DateTimeFormat('vi-VN', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    timeZone: 'UTC',
  }).format(new Date(`${ngay}T00:00:00Z`));
const formatVnd = (v) => {
  const n = Math.ceil(Number(v || 0));
  const da_lam_tron_len = n > 0 ? Math.ceil(n / 1000) * 1000 : 0;
  return `${new Intl.NumberFormat('vi-VN').format(da_lam_tron_len)} VNĐ`;
};
const dau_tuan_viet_nam = () => {
  const hom_nay = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
  const ngay = new Date(`${hom_nay}T00:00:00Z`);
  ngay.setUTCDate(ngay.getUTCDate() - ((ngay.getUTCDay() + 6) % 7));
  return ngay.toISOString().slice(0, 10);
};
const tuan_da_khoa = (start) => Boolean(start && start < dau_tuan_viet_nam());
let thuc_don_thong_bao_noi_bo_hen_gio;
function hien_thuc_don_thong_bao_noi(thong_bao) {
  clearTimeout(thuc_don_thong_bao_noi_bo_hen_gio);
  document.querySelector('.menu-toast')?.remove();
  const thong_bao_noi = document.createElement('div');
  thong_bao_noi.className = 'comi-toast menu-toast';
  thong_bao_noi.setAttribute('role', 'status');
  thong_bao_noi.textContent = thong_bao;
  document.body.append(thong_bao_noi);
  thuc_don_thong_bao_noi_bo_hen_gio = setTimeout(() => thong_bao_noi.remove(), 4000);
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
export class TrangThucDon extends TrangCoSo {
  constructor(
    vung_chua,
    ban_dau_bat_dau = '',
    da_luu_thong_bao = '',
    tham_so = new URLSearchParams(),
    phien_da_xac_minh,
  ) {
    super(vung_chua, phien_da_xac_minh);
    this.ban_dau_bat_dau = ban_dau_bat_dau;
    this.da_luu_thong_bao = da_luu_thong_bao;
    this.tham_so = tham_so;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.phien = undefined;
    trang.du_lieu = undefined;
    trang.ho_so_du_lieu = null;
    trang.yeu_thich_tap = new Set();
    trang.tab = 'day';
    trang.ngay = undefined;
    trang.thu_tu = 0;
    trang.batchNoticeShown = false;
    trang.tuan_da_khoa = false;
    trang.vung_chua.innerHTML = '<p role="status">Đang tải thực đơn…</p>';
    try {
      trang.phien = trang.phien_da_xac_minh ?? (await yeu_cau_xac_thuc('me'));
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.vung_chua.innerHTML =
        '<section class="card"><p role="alert"></p><a class="soft-link" href="#/profile">Đăng nhập tại Hồ sơ</a></section>';
      trang.vung_chua.querySelector('p').textContent = loi.message;
      return;
    }
    if (!trang.vung_chua.isConnected) return;
    trang.dang_cho = ban_nhap('planning').read();
    if (trang.dang_cho?.start && !trang.ban_dau_bat_dau) {
      try {
        const tuan = await yeu_cau_du_lieu(
          `/menus/week?start=${encodeURIComponent(trang.dang_cho.start)}`,
        );
        if (!tuan.plan) {
          return khoi_tao_lap_thuc_don(trang.vung_chua, {
            session: trang.phien,
            start: trang.dang_cho.start,
            onCancel: () => khoi_tao_thuc_don(trang.vung_chua, trang.dang_cho.start),
            onSaved: (s) => khoi_tao_thuc_don(trang.vung_chua, s, 'Lưu thực đơn tuần thành công!'),
          });
        }
        ban_nhap('planning').clear();
        trang.ban_dau_bat_dau = trang.dang_cho.start;
      } catch {
        /* Keep draft; regular loader offers retry. */
      }
    }
    trang.truoc_giao_dien = ban_nhap('menus-view').read();
    if (!trang.ban_dau_bat_dau) trang.ban_dau_bat_dau = trang.truoc_giao_dien?.start || '';
    if (trang.truoc_giao_dien?.tab === 'week') trang.tab = 'week';
    trang.ngay = trang.truoc_giao_dien?.day;
    trang.vung_chua.innerHTML =
      '<section class="card menu-toolbar menu-topbar"><div class="menu-week-controls"><label>Chọn ngày trong tuần<input type="date" id="menu-week"></label><p class="auth-copy" id="menu-period" role="status"></p></div><div class="menu-actions"><button type="button" class="auth-primary" id="menu-create">Tạo thực đơn</button><button type="button" class="auth-secondary" id="menu-community-btn">Mẫu cộng đồng</button><button type="button" class="auth-secondary" id="menu-share-btn" hidden>Chia sẻ</button><a class="soft-link menu-proposal-link" href="#/dishes">Đề xuất món</a></div></section><p id="menu-message" class="workspace-notice" role="status" aria-live="polite"></p><div class="menu-workspace"><section class="card menu-content-panel"><div class="menu-header-card"><div class="menu-content-heading"><h2>Lịch bữa ăn</h2><div class="menu-tabs"><button type="button" class="auth-secondary" data-tab="day">Theo ngày</button><button type="button" class="auth-secondary" data-tab="week">Theo tuần</button></div></div><div class="menu-day-picker" hidden></div></div><div id="menu-body"></div></section></div>';
    trang.bo_chon = trang.vung_chua.querySelector('#menu-week');
    trang.noi_dung = trang.vung_chua.querySelector('#menu-body');
    trang.danh_gia = trang.vung_chua.querySelector('#menu-message');
    trang.tao_nut = trang.vung_chua.querySelector('#menu-create');
    trang.menuTabs = trang.vung_chua.querySelector('.menu-tabs');
    trang.menuTabs.hidden = true;
    trang.tao = () => {
      ++trang.thu_tu;
      khoi_tao_lap_thuc_don(trang.vung_chua, {
        session: trang.phien,
        start: trang.bo_chon.value,
        onCancel: () => khoi_tao_thuc_don(trang.vung_chua, trang.bo_chon.value),
        onSaved: (ngay_bat_dau) =>
          khoi_tao_thuc_don(trang.vung_chua, ngay_bat_dau, 'Lưu thực đơn tuần thành công!'),
      });
    };
    trang.tao_nut.onclick = trang.tao;
    trang.shareBtn = trang.vung_chua.querySelector('#menu-share-btn');
    trang.vung_chua.querySelector('#menu-community-btn').onclick = () =>
      trang.mo_thuc_don_cong_dong();
    trang.shareBtn.onclick = () => trang.mo_chia_se_thuc_don();
    trang.bo_chon.onchange = () => trang.tai(trang.bo_chon.value);
    cai_dat_chon_ngay(trang.bo_chon);
    trang.vung_chua.querySelectorAll('[data-tab]').forEach((tao_nut) => {
      tao_nut.onclick = () => {
        trang.tab = tao_nut.dataset.tab;
        trang.hien_thi();
      };
    });
    await trang.tai(trang.ban_dau_bat_dau);
    if (trang.tham_so.get('open') === 'plan' && trang.du_lieu && !trang.du_lieu.plan) {
      trang.tao();
    }
  }
  hien_rong_kho_nguyen_lieu_hop_thoai = async (bua_an_ma) => {
    const trang = this;
    const endpoint = `/meals/${bua_an_ma}/pantry-items`;
    const { items: cac_muc } = await yeu_cau_du_lieu(endpoint);
    if (!trang.vung_chua.isConnected) return;
    if (!cac_muc.length) {
      trang.danh_gia.textContent = 'Không có nguyên liệu nào trong bữa này cần cập nhật tủ lạnh.';
      return;
    }
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog';
    const bieu_mau = document.createElement('form');
    const tieu_de_muc = document.createElement('h2');
    tieu_de_muc.textContent = 'Cập nhật tủ lạnh';
    const mo_ta = document.createElement('p');
    mo_ta.textContent = 'Chọn nguyên liệu bạn đã dùng hết khi nấu bữa này.';
    const loi = document.createElement('p');
    loi.setAttribute('role', 'alert');
    const cac_truong = document.createElement('fieldset');
    cac_truong.className = 'pantry-empty-fields';
    const legend = document.createElement('legend');
    legend.textContent = 'Nguyên liệu trong bữa này';
    cac_truong.append(legend);
    for (const muc of cac_muc) {
      const nhan = document.createElement('label');
      nhan.className = 'pantry-empty-item';
      const o_nhap = document.createElement('input');
      o_nhap.type = 'checkbox';
      o_nhap.name = 'ingredients';
      o_nhap.value = muc.maNguyenLieu;
      nhan.append(o_nhap, document.createTextNode(muc.tenNguyenLieu));
      cac_truong.append(nhan);
    }
    const cac_thao_tac = document.createElement('div');
    cac_thao_tac.className = 'editor-actions';
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'auth-secondary';
    cancel.textContent = 'Hủy';
    cancel.onclick = () => hop_thoai.close();
    const luu = document.createElement('button');
    luu.type = 'submit';
    luu.className = 'auth-primary';
    luu.textContent = 'Cập nhật tủ lạnh';
    luu.disabled = true;
    cac_truong.onchange = () => {
      luu.disabled = !cac_truong.querySelector('input:checked');
    };
    cac_thao_tac.append(cancel, luu);
    bieu_mau.append(tieu_de_muc, mo_ta, cac_truong, loi, cac_thao_tac);
    hop_thoai.append(bieu_mau);
    trang.vung_chua.append(hop_thoai);
    sap_xep_hop_thoai(hop_thoai);
    hop_thoai.addEventListener('close', () => hop_thoai.remove());
    bieu_mau.onsubmit = async (su_kien) => {
      su_kien.preventDefault();
      const cac_nguyen_lieu = new FormData(bieu_mau).getAll('ingredients');
      if (!cac_nguyen_lieu.length || luu.disabled) return;
      luu.disabled = cancel.disabled = cac_truong.disabled = true;
      loi.textContent = '';
      try {
        const ket_qua = await yeu_cau_du_lieu(`${endpoint}/empty`, {
          method: 'POST',
          body: {
            ingredients: cac_nguyen_lieu,
          },
          csrf: trang.phien.csrfToken,
        });
        hop_thoai.close();
        trang.danh_gia.textContent = ket_qua.message;
      } catch (loi) {
        loi.textContent = loi.message || 'Chưa thể cập nhật tủ lạnh. Vui lòng thử lại.';
        luu.disabled = cancel.disabled = cac_truong.disabled = false;
      }
    };
    hop_thoai.addEventListener('cancel', (su_kien) => {
      if (cac_truong.disabled) su_kien.preventDefault();
    });
    hop_thoai.showModal();
  };
  tai = async (ngay_bat_dau = '') => {
    const trang = this;
    const yeu_cau = ++trang.thu_tu;
    trang.noi_dung.innerHTML = '<p role="status">Đang tải thực đơn…</p>';
    trang.danh_gia.textContent = '';
    trang.du_lieu = null;
    trang.vung_chua.querySelector('#menu-period').textContent = 'Đang tải tuần…';
    trang.tao_nut.disabled = true;
    trang.vung_chua.querySelectorAll('[data-tab]').forEach((tao_nut) => {
      tao_nut.disabled = true;
    });
    try {
      const [tiep_theo, ho_so, yeu_thich_phan_hoi] = await Promise.all([
        yeu_cau_du_lieu(
          `/menus/week${ngay_bat_dau ? `?start=${encodeURIComponent(ngay_bat_dau)}` : ''}`,
        ),
        trang.ho_so_du_lieu
          ? Promise.resolve(trang.ho_so_du_lieu)
          : yeu_cau_du_lieu('/profile').catch(() => null),
        yeu_cau_du_lieu('/favorites').catch(() => null),
      ]);
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      if (ho_so) trang.ho_so_du_lieu = ho_so;
      if (Array.isArray(yeu_thich_phan_hoi?.favorites))
        trang.yeu_thich_tap = new Set(yeu_thich_phan_hoi.favorites);
      trang.du_lieu = tiep_theo;
      trang.tuan_da_khoa = tuan_da_khoa(trang.du_lieu.start);
      trang.bo_chon.value = trang.du_lieu.start;
      trang.tao_nut.disabled = Boolean(trang.du_lieu.plan) || trang.tuan_da_khoa;
      trang.vung_chua.querySelector('#menu-period').textContent =
        `Tuần ${trang.du_lieu.start.split('-').reverse().join('/')} – ${trang.du_lieu.end.split('-').reverse().join('/')}${trang.tuan_da_khoa ? ' · Đã khóa' : ''}`;
      trang.danh_gia.textContent = trang.tuan_da_khoa
        ? 'Tuần đã kết thúc và đang ở chế độ chỉ xem.'
        : '';
      trang.vung_chua.querySelectorAll('[data-tab]').forEach((tao_nut) => {
        tao_nut.disabled = false;
      });
      const hom_nay = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Ho_Chi_Minh',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      }).format(new Date());
      if (!trang.du_lieu.days.some((x) => x.date === trang.ngay))
        trang.ngay = trang.du_lieu.days.some((x) => x.date === hom_nay)
          ? hom_nay
          : trang.du_lieu.start;
      trang.hien_thi();
      if (trang.da_luu_thong_bao) {
        trang.danh_gia.textContent = trang.da_luu_thong_bao;
        trang.da_luu_thong_bao = '';
      }
    } catch (loi) {
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.vung_chua.querySelector('#menu-period').textContent = 'Chưa thể tải tuần đã chọn.';
      trang.noi_dung.innerHTML =
        '<section class="card"><p role="alert">Chưa thể tải thực đơn. Vui lòng thử lại.</p><button type="button" class="auth-secondary">Thử lại</button></section>';
      trang.noi_dung.querySelector('button').onclick = () => trang.tai(ngay_bat_dau);
    }
  };
  hien_thi = () => {
    const trang = this;
    if (!trang.du_lieu) return;
    ban_nhap('menus-view').write({
      start: trang.du_lieu.start,
      tab: trang.tab,
      day: trang.ngay,
    });
    trang.menuTabs.hidden = !trang.du_lieu.plan;
    if (trang.shareBtn) trang.shareBtn.hidden = !trang.du_lieu.plan;
    const noi_dung_bang = trang.vung_chua.querySelector('.menu-content-panel');
    noi_dung_bang?.classList.toggle('card', !trang.du_lieu.plan);
    noi_dung_bang?.classList.toggle('has-plan-cards', Boolean(trang.du_lieu.plan));
    noi_dung_bang?.classList.toggle(
      'is-week-mode',
      Boolean(trang.du_lieu.plan && trang.tab === 'week'),
    );
    noi_dung_bang?.classList.toggle(
      'is-day-mode',
      Boolean(trang.du_lieu.plan && trang.tab === 'day'),
    );
    trang.vung_chua
      .querySelectorAll('[data-tab]')
      .forEach((tao_nut) =>
        tao_nut.setAttribute('aria-pressed', String(tao_nut.dataset.tab === trang.tab)),
      );
    trang.noi_dung.replaceChildren();
    const cac_ngay = trang.vung_chua.querySelector('.menu-day-picker');
    if (cac_ngay) {
      cac_ngay.replaceChildren();
      cac_ngay.hidden = true;
    }
    if (!trang.du_lieu.plan) {
      trang.noi_dung.innerHTML = `<section class="card menu-empty-hero">
        <h2>Chưa có thực đơn tuần này</h2>
        <div class="menu-empty-actions"></div>
      </section>`;
      trang.tao_nut.classList.add('menu-empty-btn');
      trang.noi_dung.querySelector('.menu-empty-actions').append(trang.tao_nut);
      const renderedWeek = trang.du_lieu;
      const dStart = new Date(`${trang.du_lieu.start}T00:00:00Z`);
      dStart.setUTCDate(dStart.getUTCDate() - 7);
      const truoc_bat_dau = dStart.toISOString().slice(0, 10);
      yeu_cau_du_lieu(`/menus/week?start=${encodeURIComponent(truoc_bat_dau)}`)
        .then((truoc_tuan) => {
          if (!trang.vung_chua.isConnected || trang.du_lieu !== renderedWeek || !truoc_tuan?.plan)
            return;
          const cac_thao_tac_khung = trang.noi_dung.querySelector('.menu-empty-actions');
          if (!cac_thao_tac_khung || cac_thao_tac_khung.querySelector('#menu-copy-prev')) return;
          const copyBtn = document.createElement('button');
          copyBtn.type = 'button';
          copyBtn.id = 'menu-copy-prev';
          copyBtn.className = 'auth-secondary menu-empty-btn';
          copyBtn.textContent = 'Dùng lại lịch tuần trước';
          copyBtn.disabled = trang.tuan_da_khoa;
          if (trang.tuan_da_khoa)
            copyBtn.title = 'Tuần đã kết thúc và đang ở chế độ chỉ xem.';
          copyBtn.onclick = () => {
            ++trang.thu_tu;
            khoi_tao_lap_thuc_don(trang.vung_chua, {
              session: trang.phien,
              start: trang.bo_chon.value,
              presetDays: truoc_tuan.days,
              onCancel: () => khoi_tao_thuc_don(trang.vung_chua, trang.bo_chon.value),
              onSaved: (s) =>
                khoi_tao_thuc_don(trang.vung_chua, s, 'Lưu thực đơn tuần thành công!'),
            });
          };
          cac_thao_tac_khung.append(copyBtn);
        })
        .catch(() => {});
      return;
    }
    cac_ngay.hidden = trang.tab === 'week';
    if (trang.phien?.csrfToken && trang.du_lieu.plan) {
      const cloneBar = document.createElement('div');
      cloneBar.className = 'menu-clone-bar';
      const cloneBtn = document.createElement('button');
      cloneBtn.type = 'button';
      cloneBtn.className = 'auth-secondary menu-clone-btn';
      cloneBtn.textContent = 'Dùng lại thực đơn này cho tuần khác';
      cloneBtn.onclick = () => {
        const dNext = new Date(`${trang.du_lieu.start}T00:00:00Z`);
        dNext.setUTCDate(dNext.getUTCDate() + 7);
        const defaultTarget = dNext.toISOString().slice(0, 10);
        const dlg = document.createElement('dialog');
        dlg.className = 'profile-dialog';
        dlg.innerHTML = `<form>
          <h2>Sao chép thực đơn sang tuần khác</h2>
          <p>Toàn bộ bữa ăn của tuần <strong>${trang.du_lieu.start}</strong> sẽ được nhân bản sang tuần bạn chọn (tuần đích phải chưa có thực đơn).</p>
          <label>Chọn ngày thuộc tuần đích<input type="date" name="targetWeekStart" required value="${defaultTarget}"></label>
          <p class="editor-error" role="alert"></p>
          <div class="editor-actions">
            <button type="button" class="auth-secondary" data-close>Đóng</button>
            <button type="submit" class="auth-primary">Sao chép thực đơn</button>
          </div>
        </form>`;
        const f = dlg.querySelector('form');
        const err = f.querySelector('.editor-error');
        f.querySelector('[data-close]').onclick = () => dlg.close();
        f.onsubmit = async (e) => {
          e.preventDefault();
          err.textContent = '';
          try {
            const kq = await yeu_cau_du_lieu('/menus/clone', {
              method: 'POST',
              csrf: trang.phien.csrfToken,
              body: {
                sourceWeekStart: trang.du_lieu.start,
                targetWeekStart: f.targetWeekStart.value,
              },
            });
            dlg.close();
            trang.bo_chon.value = kq.weekStart;
            await trang.tai(kq.weekStart);
            trang.danh_gia.textContent = kq.message || 'Đã sao chép thực đơn sang tuần mới!';
          } catch (loi) {
            err.textContent = loi.message || 'Không thể sao chép thực đơn.';
          }
        };
        document.body.append(dlg);
        dlg.onclose = () => dlg.remove();
        sap_xep_hop_thoai(dlg, { size: 'compact' });
        dlg.showModal();
      };
      cloneBar.append(cloneBtn);
      trang.noi_dung.append(cloneBar);
    }
    for (const mot of trang.du_lieu.days) {
      const tao_nut = document.createElement('button');
      tao_nut.type = 'button';
      tao_nut.className = 'auth-secondary';
      tao_nut.dataset.date = mot.date;
      tao_nut.setAttribute('aria-pressed', String(mot.date === trang.ngay && trang.tab === 'day'));
      tao_nut.setAttribute('aria-label', ngay_ten(mot.date));
      const thu = document.createElement('span'),
        ngay = document.createElement('strong'),
        parsed = new Date(`${mot.date}T00:00:00Z`);
      thu.className = 'day-name';
      ngay.className = 'day-number';
      thu.textContent = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'][parsed.getUTCDay()];
      ngay.textContent = mot.date.slice(8, 10);
      tao_nut.append(thu, ngay);
      tao_nut.onclick = () => {
        trang.ngay = mot.date;
        trang.tab = 'day';
        trang.hien_thi();
      };
      cac_ngay.append(tao_nut);
    }
    const danh_sach = document.createElement('div');
    danh_sach.className = 'menu-day-list';
    danh_sach.dataset.mode = trang.tab;
    trang.noi_dung.append(danh_sach);
    for (const mot of trang.du_lieu.days.filter(
      (x) => trang.tab === 'week' || x.date === trang.ngay,
    )) {
      const phan = document.createElement('section');
      phan.className = 'menu-day';
      const selfCookCost = mot.meals
        .flatMap((m) => m.dishes || [])
        .reduce((s, d) => s + Number(d.chiPhiChot || d.giaDuKien || 0), 0);
      const an_ngoai_chi_phi = (trang.du_lieu.eatOutMeals || [])
        .filter((e) => e.ngayAn === mot.date)
        .reduce((s, e) => s + Number(e.chiPhi || 0), 0);
      const ngay_tong = selfCookCost + an_ngoai_chi_phi;
      const ngay_dau = document.createElement('div');
      ngay_dau.className = 'menu-day-heading';
      const chi_phi_nhan = document.createElement('span');
      chi_phi_nhan.className = 'menu-day-cost';
      chi_phi_nhan.textContent =
        an_ngoai_chi_phi > 0
          ? `Ước tính ngày: ${formatVnd(ngay_tong)} (tự nấu ${formatVnd(selfCookCost)} + ăn ngoài ${formatVnd(an_ngoai_chi_phi)})`
          : `Ước tính ngày (tự nấu): ${formatVnd(ngay_tong)}`;
      if (trang.tab === 'week') {
        const tieu_de_muc = document.createElement('h2');
        tieu_de_muc.textContent = ngay_ten(mot.date);
        ngay_dau.append(tieu_de_muc, chi_phi_nhan);
      } else {
        ngay_dau.append(chi_phi_nhan);
      }
      phan.append(ngay_dau);
      if (mot.nutrition && mot.nutrition.calo > 0) {
        const nut = mot.nutrition;
        const targetCal = trang.du_lieu.mucTieuCaloNgay || null;
        const nutBar = document.createElement('div');
        nutBar.className = 'menu-day-nutrition';
        const pct = targetCal ? Math.min(130, Math.round((nut.calo / targetCal) * 100)) : null;
        const statusCls =
          pct == null
            ? ''
            : pct >= 85 && pct <= 115
              ? 'is-on-target'
              : pct > 115
                ? 'is-over'
                : 'is-under';
        nutBar.innerHTML = `
          <div class="menu-day-nutrition-top">
            <span class="menu-day-cal">${bieu_tuong('flame', 'feature-icon is-accent')} <strong>${nut.calo.toLocaleString('vi-VN')}</strong>${targetCal ? ` / ${targetCal.toLocaleString('vi-VN')}` : ''} kcal <small>(1 người)</small></span>
            <span class="menu-day-macros">Đạm <strong>${nut.dam}g</strong> · Tinh bột <strong>${nut.tinhBot}g</strong> · Béo <strong>${nut.chatBeo}g</strong></span>
          </div>
          ${
            pct != null
              ? `<div class="menu-day-cal-track" aria-label="Đạt ${pct}% mục tiêu calo ngày"><div class="menu-day-cal-fill ${statusCls}" style="width:${Math.min(100, pct)}%"></div></div>`
              : ''
          }
        `;
        phan.append(nutBar);
      }
      for (const [kind, tieu_de] of Object.entries(bua_an_cac_ten)) {
        const the = document.createElement('article');
        the.className = 'card meal-card';
        const bua_an = mot.meals.find((x) => x.loaiBua === kind);
        const tai_khoan_an_ngoai = (trang.du_lieu.eatOutMeals || []).find(
          (e) => e.ngayAn === mot.date && e.loaiBua === kind,
        );
        const dau = document.createElement('div');
        dau.className = 'meal-heading';
        const h3 = document.createElement('h3');
        h3.textContent = tieu_de;
        dau.append(h3);
        if (bua_an?.daNau) {
          dau.classList.add('has-cooked-meal');
          const canUndo = Boolean(trang.phien?.csrfToken && bua_an.maBuaAn);
          const da_nau = document.createElement(canUndo ? 'button' : 'span');
          da_nau.className = 'meal-diet is-chay meal-cooked-badge';
          da_nau.textContent = 'Đã nấu';
          if (canUndo) {
            da_nau.type = 'button';
            da_nau.classList.add('meal-cooked-undo');
            da_nau.title = 'Đánh dấu chưa nấu';
            da_nau.setAttribute(
              'aria-label',
              `Đã nấu. Đánh dấu bữa ${tieu_de.toLowerCase()} là chưa nấu`,
            );
            da_nau.onclick = async () => {
              da_nau.disabled = true;
              try {
                await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/cooked`, {
                  method: 'PUT',
                  body: {
                    daNau: false,
                  },
                  csrf: trang.phien.csrfToken,
                });
                await trang.tai(trang.bo_chon.value);
              } catch (loi) {
                trang.danh_gia.textContent = loi.message || 'Chưa thể đổi trạng thái bữa ăn.';
              } finally {
                da_nau.disabled = false;
              }
            };
          }
          dau.append(da_nau);
        }
        the.append(dau);
        const hien_tai_he_so = bua_an ? bua_an.heSoNauGop || 1 : 1;
        const dbReused = (trang.du_lieu.reusedMeals || []).find(
          (r) => r.ngayAn === mot.date && r.loaiBua === kind,
        );
        const targetSrcRef = dbReused
          ? {
              date: dbReused.sourceDate,
              kind: dbReused.sourceKind,
            }
          : null;
        const srcDayObj = targetSrcRef
          ? trang.du_lieu.days.find((d) => d.date === targetSrcRef.date)
          : null;
        const srcMealObj = srcDayObj
          ? srcDayObj.meals.find((m) => m.loaiBua === targetSrcRef.kind)
          : null;
        if (!bua_an) {
          if (srcMealObj?.dishes?.length) {
            const dung_lai_nhan = document.createElement('span');
            dung_lai_nhan.className = 'menu-dish-badge badge-batch';
            dung_lai_nhan.innerHTML = `${bieu_tuong('repeat')} Ăn lại món bữa ${bua_an_cac_ten[targetSrcRef.kind]} ${targetSrcRef.date.slice(8, 10)}/${targetSrcRef.date.slice(5, 7)}`;
            dau.append(dung_lai_nhan);
            for (const mon_an of srcMealObj.dishes) {
              const dong = document.createElement('div');
              dong.className = 'menu-dish';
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
              const ten = document.createElement('strong');
              ten.textContent = mon_an.tenMon;
              const cong_thuc = document.createElement('button');
              cong_thuc.type = 'button';
              cong_thuc.className = 'auth-secondary';
              cong_thuc.classList.add('meal-icon-action');
              cong_thuc.title = 'Công thức';
              cong_thuc.innerHTML = `<span class="meal-action-label">Công thức</span> ${bieu_tuong('arrow', 'meal-action-label')} ${bieu_tuong('book', 'meal-action-icon')}`;
              cong_thuc.setAttribute('aria-label', `Xem công thức: ${mon_an.tenMon}`);
              cong_thuc.onclick = () => xem_cong_thuc_bua(trang.vung_chua, srcMealObj, mon_an);
              dong.append(anh, ten, cong_thuc);
              the.append(dong);
            }
          } else {
            const dbEat = tai_khoan_an_ngoai;
            const la_an_ngoai = Boolean(dbEat);
            if (!la_an_ngoai) the.classList.add('meal-empty');
            if (targetSrcRef) {
              const p = document.createElement('p');
              p.className = 'meal-reused-note';
              p.innerHTML = `${bieu_tuong('repeat')} Dùng lại món từ ${bua_an_cac_ten[targetSrcRef.kind]} ${targetSrcRef.date.slice(8, 10)}/${targetSrcRef.date.slice(5, 7)} (đã ghép bữa)`;
              the.append(p);
            } else {
              const ngay_che_do_an_van_ban =
                mot.dayDiet === 'CHAY'
                  ? 'Chay'
                  : mot.dayDiet === 'MAN'
                    ? 'Mặn'
                    : suy_ra_che_do_an_ngay(mot.meals, mot.date, trang.ho_so_du_lieu);
              if (ngay_che_do_an_van_ban) {
                const dietCls =
                  ngay_che_do_an_van_ban === 'Chay'
                    ? 'is-chay'
                    : ngay_che_do_an_van_ban === 'Mặn'
                      ? 'is-man'
                      : 'is-mixed';
                const che_do_an = document.createElement('span');
                che_do_an.className = `meal-diet ${dietCls}`;
                che_do_an.textContent = ngay_che_do_an_van_ban;
                dau.append(che_do_an);
              }
              const trang_thai_nhan = document.createElement('span');
              trang_thai_nhan.className = 'meal-not-cook-tag';
              trang_thai_nhan.textContent = 'Không tự nấu';
              trang_thai_nhan.hidden = la_an_ngoai;
              dau.append(trang_thai_nhan);
              if (!la_an_ngoai) {
                if (trang.phien?.csrfToken && trang.du_lieu.plan?.maThucDon) {
                  const them_nau_nut = document.createElement('button');
                  them_nau_nut.type = 'button';
                  them_nau_nut.className = 'auth-secondary meal-add-dish-btn';
                  them_nau_nut.textContent = '+ Chọn món tự nấu';
                  them_nau_nut.onclick = () =>
                    mo_them_mon(
                      trang.vung_chua,
                      trang.du_lieu.plan.maThucDon,
                      mot.date,
                      kind,
                      tieu_de,
                      trang.phien,
                      () => trang.tai(trang.bo_chon.value),
                    );
                  the.append(them_nau_nut);
                }
              }
              const an_ngoai_dong = document.createElement('div');
              an_ngoai_dong.className = 'meal-eatout-row' + (la_an_ngoai ? ' is-active' : '');
              const an_ngoai_tren = document.createElement('div');
              an_ngoai_tren.className = 'meal-eatout-top';
              const an_ngoai_nhan = document.createElement('label');
              an_ngoai_nhan.className = 'meal-eatout-label';
              const an_ngoai_o_danh_dau = document.createElement('input');
              an_ngoai_o_danh_dau.type = 'checkbox';
              an_ngoai_o_danh_dau.className = 'meal-eatout-check';
              an_ngoai_o_danh_dau.checked = la_an_ngoai;
              const an_ngoai_van_ban = document.createElement('span');
              an_ngoai_van_ban.className = 'meal-eatout-text';
              an_ngoai_van_ban.textContent = 'Ăn ngoài';
              const an_ngoai_gia = document.createElement('span');
              an_ngoai_gia.className = 'home-eatout-price';
              an_ngoai_gia.textContent = la_an_ngoai ? formatVnd(dbEat.chiPhi) : '';
              an_ngoai_gia.hidden = !la_an_ngoai;
              const tom_tat_khung = document.createElement('div');
              tom_tat_khung.className = 'home-eatout-summary';
              tom_tat_khung.hidden = !la_an_ngoai;
              const tom_tat_ten = document.createElement('strong');
              tom_tat_ten.textContent = dbEat?.ghiChu || 'Ăn ngoài';
              const eatoutEdit = document.createElement('button');
              eatoutEdit.type = 'button';
              eatoutEdit.className = 'home-eatout-edit-link';
              eatoutEdit.textContent = 'Sửa';
              tom_tat_khung.append(tom_tat_ten, eatoutEdit);
              const an_ngoai_ghi_chu = document.createElement('input');
              an_ngoai_ghi_chu.type = 'text';
              an_ngoai_ghi_chu.maxLength = 120;
              an_ngoai_ghi_chu.placeholder =
                kind === 'SANG' ? 'Tên món (vd: Mỳ Quảng)' : 'Tên món (vd: Cơm tiệm)';
              an_ngoai_ghi_chu.className = 'meal-eatout-note';
              an_ngoai_ghi_chu.value = dbEat?.ghiChu || '';
              an_ngoai_ghi_chu.setAttribute('aria-label', `Tên món ăn ngoài ${tieu_de}`);
              an_ngoai_ghi_chu.hidden = true;
              const an_ngoai_o_nhap = document.createElement('input');
              an_ngoai_o_nhap.type = 'number';
              an_ngoai_o_nhap.min = '0';
              an_ngoai_o_nhap.step = '1000';
              an_ngoai_o_nhap.placeholder = 'Nhập tiền (đ)';
              an_ngoai_o_nhap.className = 'meal-eatout-input';
              an_ngoai_o_nhap.value = dbEat ? String(dbEat.chiPhi).split('.')[0] : '';
              an_ngoai_o_nhap.setAttribute('aria-label', `Chi phí ăn ngoài ${tieu_de} (VNĐ)`);
              an_ngoai_o_nhap.hidden = true;
              const an_ngoai_luu = document.createElement('button');
              an_ngoai_luu.type = 'button';
              an_ngoai_luu.className = 'auth-secondary home-eatout-save';
              an_ngoai_luu.textContent = 'Lưu';
              an_ngoai_luu.hidden = true;
              eatoutEdit.onclick = () => {
                tom_tat_khung.hidden = true;
                an_ngoai_ghi_chu.hidden = false;
                an_ngoai_o_nhap.hidden = false;
                an_ngoai_luu.hidden = false;
                an_ngoai_ghi_chu.focus();
              };
              const luu_an_ngoai = async (dang_chon) => {
                if (!trang.phien?.csrfToken) return;
                try {
                  if (dang_chon) {
                    const phan_hoi = await luu_an_ngoai_co_xac_nhan(
                      trang.vung_chua,
                      {
                        ngayAn: mot.date,
                        loaiBua: kind,
                        chiPhi: Number(an_ngoai_o_nhap.value || 0),
                        ghiChu: an_ngoai_ghi_chu.value.trim() || null,
                      },
                      trang.phien.csrfToken,
                      an_ngoai_dong,
                    );
                    if (phan_hoi.saved) {
                      await trang.tai(trang.bo_chon.value);
                    } else if (dbEat) {
                      an_ngoai_o_nhap.value = String(dbEat.chiPhi).split('.')[0];
                      an_ngoai_ghi_chu.value = dbEat.ghiChu || '';
                    }
                  } else {
                    await yeu_cau_du_lieu(`/eat-out?ngayAn=${mot.date}&loaiBua=${kind}`, {
                      method: 'DELETE',
                      csrf: trang.phien.csrfToken,
                    });
                    await trang.tai(trang.bo_chon.value);
                  }
                } catch (loi) {
                  trang.danh_gia.textContent = loi.message;
                }
              };
              an_ngoai_o_danh_dau.onchange = async () => {
                the.classList.toggle('meal-empty', !an_ngoai_o_danh_dau.checked);
                trang_thai_nhan.hidden = an_ngoai_o_danh_dau.checked;
                an_ngoai_gia.hidden = !an_ngoai_o_danh_dau.checked;
                tom_tat_khung.hidden = true;
                an_ngoai_ghi_chu.hidden = !an_ngoai_o_danh_dau.checked;
                an_ngoai_o_nhap.hidden = !an_ngoai_o_danh_dau.checked;
                an_ngoai_luu.hidden = !an_ngoai_o_danh_dau.checked;
                an_ngoai_dong.classList.toggle('is-active', an_ngoai_o_danh_dau.checked);
                if (an_ngoai_o_danh_dau.checked) {
                  an_ngoai_ghi_chu.focus();
                } else {
                  await luu_an_ngoai(false);
                }
              };
              an_ngoai_luu.onclick = async () => {
                if (!an_ngoai_o_danh_dau.checked) return;
                an_ngoai_luu.disabled = true;
                try {
                  await luu_an_ngoai(true);
                } finally {
                  an_ngoai_luu.disabled = false;
                }
              };
              an_ngoai_nhan.append(an_ngoai_o_danh_dau, an_ngoai_van_ban);
              an_ngoai_tren.append(an_ngoai_nhan, an_ngoai_gia);
              an_ngoai_dong.append(
                an_ngoai_tren,
                tom_tat_khung,
                an_ngoai_ghi_chu,
                an_ngoai_o_nhap,
                an_ngoai_luu,
              );
              the.append(an_ngoai_dong);
            }
          }
        } else {
          const che_do_an_van_ban =
            mot.dayDiet === 'CHAY' ? 'Chay' : mot.dayDiet === 'MAN' ? 'Mặn' : che_do_an_bua(bua_an);
          const dietCls =
            che_do_an_van_ban === 'Chay'
              ? 'is-chay'
              : che_do_an_van_ban === 'Mặn'
                ? 'is-man'
                : 'is-mixed';
          const che_do_an = document.createElement('span');
          che_do_an.className = `meal-diet ${dietCls}`;
          che_do_an.textContent = che_do_an_van_ban;
          dau.append(che_do_an);
          if (hien_tai_he_so > 1) {
            const dot_nhan = document.createElement('span');
            dot_nhan.className = 'menu-dish-badge badge-batch';
            dot_nhan.innerHTML = `${bieu_tuong('repeat')} Nấu cho ${hien_tai_he_so} bữa`;
            dau.append(dot_nhan);
          }
          let kho_nguyen_lieu_thao_tac;
          const cac_thao_tac_chan = document.createElement('div');
          cac_thao_tac_chan.className = 'meal-card-actions';
          if ((kind === 'SANG' || kind === 'TRUA' || kind === 'TOI') && trang.phien?.csrfToken) {
            const batchSel = document.createElement('select');
            batchSel.className = 'meal-batch-inline-select';
            batchSel.setAttribute('aria-label', `Ghép bữa ${tieu_de} ${ngay_ten(mot.date)}`);
            const cac_lua_chon =
              kind === 'SANG'
                ? [
                    ['1', 'Nấu 1 bữa'],
                    ['2', 'Gộp Trưa nay (×2)'],
                    ['3', 'Gộp đến Tối nay (×3)'],
                  ]
                : kind === 'TRUA'
                  ? [
                      ['1', 'Nấu 1 bữa'],
                      ['2', 'Gộp Tối nay (×2)'],
                      ['3', 'Gộp đến Trưa mai (×3)'],
                      ['4', 'Gộp 2 ngày (×4)'],
                    ]
                  : [
                      ['1', 'Nấu 1 bữa'],
                      ['2', 'Để Trưa mai (×2)'],
                      ['3', 'Để Trưa+Tối mai (×3)'],
                      ['4', 'Gộp 2 ngày (×4)'],
                    ];
            for (const [v, t] of cac_lua_chon) batchSel.add(new Option(t, v));
            const lon_nhat_he_so = kind === 'SANG' ? 3 : 4;
            batchSel.value = String(
              hien_tai_he_so >= 1 && hien_tai_he_so <= lon_nhat_he_so ? hien_tai_he_so : 1,
            );
            if (bua_an.daNau) {
              batchSel.disabled = true;
              batchSel.title = 'Bữa đã nấu nên không thể đổi số bữa nấu gộp.';
            }
            batchSel.onchange = async () => {
              const tiep_theo_he_so = Number(batchSel.value);
              const releasedMeals =
                tiep_theo_he_so === 1 && hien_tai_he_so > 1
                  ? (trang.du_lieu.reusedMeals || []).filter(
                      (muc) => muc.sourceDate === mot.date && muc.sourceKind === kind,
                    )
                  : [];
              batchSel.disabled = true;
              try {
                await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/batch-dinner`, {
                  method: 'POST',
                  body: {
                    multiplier: tiep_theo_he_so,
                    previousMultiplier: hien_tai_he_so,
                  },
                  csrf: trang.phien.csrfToken,
                });
                await trang.tai(trang.bo_chon.value);
                if (!trang.vung_chua.isConnected || !trang.du_lieu?.plan || !releasedMeals.length)
                  return;
                trang.danh_gia.textContent = 'Đã chuyển sang nấu một bữa. Các bữa sau sẽ trống.';
                for (const dich of releasedMeals) {
                  const bua_an_ten = bua_an_cac_ten[dich.loaiBua];
                  const tao_nut = document.createElement('button');
                  tao_nut.type = 'button';
                  tao_nut.className = 'auth-secondary';
                  tao_nut.textContent = `Chọn món · ${bua_an_ten} ${ngay_ten(dich.ngayAn)}`;
                  tao_nut.onclick = async () => {
                    const dich_ngay = dich.ngayAn;
                    const targetKind = dich.loaiBua;
                    const reload = () => trang.tai(trang.bo_chon.value);
                    if (!trang.du_lieu.days.some((muc) => muc.date === dich_ngay)) {
                      trang.ngay = dich_ngay;
                      trang.tab = 'day';
                      await trang.tai(dich_ngay);
                    }
                    if (!trang.vung_chua.isConnected || !trang.du_lieu) return;
                    const cac_ngay = trang.vung_chua.querySelector('.menu-day-picker');
                    if (cac_ngay) {
                      cac_ngay.replaceChildren();
                      cac_ngay.hidden = true;
                    }
                    if (!trang.du_lieu.plan) {
                      trang.danh_gia.textContent = 'Hãy tạo thực đơn cho tuần này để chọn món.';
                      return;
                    }
                    mo_them_mon(
                      trang.vung_chua,
                      trang.du_lieu.plan.maThucDon,
                      dich_ngay,
                      targetKind,
                      bua_an_ten,
                      trang.phien,
                      reload,
                    );
                  };
                  trang.danh_gia.append(document.createElement('br'), tao_nut);
                }
                trang.danh_gia.scrollIntoView({
                  block: 'nearest',
                });
              } catch (loi) {
                batchSel.disabled = false;
                batchSel.value = String(hien_tai_he_so);
                hien_thuc_don_thong_bao_noi(loi.message || 'Không đổi được chế độ nấu gộp.');
              }
            };
            cac_thao_tac_chan.append(batchSel);
          }
          if (trang.phien?.csrfToken) {
            const bo_qua_chi_nut = document.createElement('button');
            bo_qua_chi_nut.type = 'button';
            bo_qua_chi_nut.className = 'meal-skip-link';
            bo_qua_chi_nut.textContent = 'Không nấu';
            bo_qua_chi_nut.disabled = Boolean(bua_an.daNau || bua_an.daMuaNguyenLieu);
            bo_qua_chi_nut.title = bua_an.daNau
              ? 'Bữa đã nấu, hãy đánh dấu chưa nấu trước khi hủy bữa'
              : bua_an.daMuaNguyenLieu
                ? 'Bữa ăn thuộc đợt mua đã có nguyên liệu Đã mua, không thể hủy bữa'
                : 'Hủy nấu bữa này (có thể bỏ bữa hoặc tích Ăn ngoài)';
            bo_qua_chi_nut.onclick = async () => {
              bo_qua_chi_nut.disabled = true;
              bo_qua_chi_nut.textContent = 'Đang hủy…';
              try {
                await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/skip`, {
                  method: 'POST',
                  csrf: trang.phien.csrfToken,
                });
                await trang.tai(trang.bo_chon.value);
              } catch (loi) {
                bo_qua_chi_nut.disabled = false;
                bo_qua_chi_nut.textContent = 'Không nấu';
                trang.danh_gia.textContent = loi.message || 'Không hủy được bữa ăn.';
              }
            };
            cac_thao_tac_chan.append(bo_qua_chi_nut);
          }
          if (trang.phien?.csrfToken && bua_an.maBuaAn && bua_an.dishes?.length) {
            const da_nau_nut = document.createElement('button');
            da_nau_nut.type = 'button';
            da_nau_nut.className = `meal-consume-btn${bua_an.daNau ? ' is-cooked' : ''}`;
            da_nau_nut.textContent = bua_an.daNau ? 'Trừ tủ lạnh' : 'Nấu xong';
            da_nau_nut.onclick = async () => {
              da_nau_nut.disabled = true;
              try {
                if (bua_an.daNau) {
                  await trang.hien_rong_kho_nguyen_lieu_hop_thoai(bua_an.maBuaAn);
                } else {
                  const kq = await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/cook-and-consume`, {
                    method: 'POST',
                    csrf: trang.phien.csrfToken,
                  });
                  await trang.tai(trang.bo_chon.value);
                  trang.danh_gia.textContent = kq.message || 'Đã đánh dấu bữa đã nấu.';
                }
              } catch (loi) {
                trang.danh_gia.textContent =
                  loi.message || 'Chưa thể cập nhật bữa ăn. Vui lòng thử lại.';
              } finally {
                da_nau_nut.disabled = false;
              }
            };
            kho_nguyen_lieu_thao_tac = da_nau_nut;
          }
          for (const mon_an of bua_an.dishes) {
            const dong = document.createElement('div');
            dong.className = 'menu-dish';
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
            const bodyCol = document.createElement('div');
            bodyCol.className = 'menu-dish-body';
            const ten = document.createElement('strong');
            ten.textContent = mon_an.tenMon;
            const mon_an_cac_thao_tac = document.createElement('div');
            mon_an_cac_thao_tac.className = 'meal-dish-actions';
            if (
              trang.phien?.csrfToken &&
              mon_an.maPhienBan &&
              !bua_an.daNau &&
              !bua_an.daMuaNguyenLieu
            ) {
              const doi_nut = document.createElement('button');
              doi_nut.type = 'button';
              doi_nut.className = 'meal-swap-btn';
              doi_nut.classList.add('meal-icon-action');
              doi_nut.title = 'Đổi món';
              doi_nut.innerHTML = `<span class="meal-action-label">Đổi món</span>${bieu_tuong('repeat', 'meal-action-icon')}`;
              doi_nut.setAttribute('aria-label', `Đổi món khác thay cho ${mon_an.tenMon}`);
              doi_nut.onclick = () =>
                mo_doi_mon(trang.vung_chua, bua_an, mon_an, trang.phien, () =>
                  trang.tai(trang.bo_chon.value),
                );
              mon_an_cac_thao_tac.append(doi_nut);
              if (bua_an.dishes.length > 1) {
                const xoa_nut = document.createElement('button');
                xoa_nut.type = 'button';
                xoa_nut.className = 'meal-remove-btn';
                xoa_nut.classList.add('meal-icon-action');
                xoa_nut.title = 'Bỏ món';
                xoa_nut.innerHTML = `<span class="meal-action-label">Bỏ món</span>${bieu_tuong('trash', 'meal-action-icon')}`;
                xoa_nut.setAttribute('aria-label', `Bỏ ${mon_an.tenMon} khỏi bữa`);
                xoa_nut.onclick = async () => {
                  xoa_nut.disabled = true;
                  try {
                    await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/dishes/${mon_an.maPhienBan}`, {
                      method: 'DELETE',
                      csrf: trang.phien.csrfToken,
                    });
                    await trang.tai(trang.bo_chon.value);
                  } catch (loi) {
                    xoa_nut.disabled = false;
                    trang.danh_gia.textContent = loi.message || 'Không bỏ được món.';
                  }
                };
                mon_an_cac_thao_tac.append(xoa_nut);
              }
            }
            const cong_thuc = document.createElement('button');
            cong_thuc.type = 'button';
            cong_thuc.className = 'auth-secondary';
            cong_thuc.classList.add('meal-icon-action');
            cong_thuc.title = 'Công thức';
            cong_thuc.innerHTML = `<span class="meal-action-label">Công thức</span> ${bieu_tuong('arrow', 'meal-action-label')} ${bieu_tuong('book', 'meal-action-icon')}`;
            cong_thuc.setAttribute('aria-label', `Xem công thức: ${mon_an.tenMon}`);
            cong_thuc.onclick = () => xem_cong_thuc_bua(trang.vung_chua, bua_an, mon_an);
            mon_an_cac_thao_tac.append(cong_thuc);
            if (trang.phien?.csrfToken && mon_an.maMon) {
              const yeu_thich_nut = document.createElement('button');
              yeu_thich_nut.type = 'button';
              const la_yeu_thich = trang.yeu_thich_tap.has(mon_an.maMon);
              yeu_thich_nut.className = 'dish-fav-inline' + (la_yeu_thich ? ' is-fav' : '');
              yeu_thich_nut.innerHTML = bieu_tuong('heart', 'feature-icon');
              yeu_thich_nut.setAttribute('aria-pressed', String(la_yeu_thich));
              yeu_thich_nut.setAttribute(
                'aria-label',
                la_yeu_thich ? `Bỏ yêu thích ${mon_an.tenMon}` : `Yêu thích ${mon_an.tenMon}`,
              );
              yeu_thich_nut.onclick = async () => {
                yeu_thich_nut.disabled = true;
                try {
                  const phan_hoi = await yeu_cau_du_lieu(`/favorites/${mon_an.maMon}/toggle`, {
                    method: 'POST',
                    csrf: trang.phien.csrfToken,
                  });
                  trang.yeu_thich_tap = new Set(phan_hoi.favorites || []);
                  const hien_tai_yeu_thich = trang.yeu_thich_tap.has(mon_an.maMon);
                  yeu_thich_nut.classList.toggle('is-fav', hien_tai_yeu_thich);
                  yeu_thich_nut.setAttribute('aria-label', hien_tai_yeu_thich ? `Bỏ yêu thích ${mon_an.tenMon}` : `Yêu thích ${mon_an.tenMon}`);
                  yeu_thich_nut.setAttribute('aria-pressed', String(hien_tai_yeu_thich));
                  trang.danh_gia.textContent = phan_hoi.message || '';
                } catch {
                  /* ignore */
                } finally {
                  yeu_thich_nut.disabled = false;
                }
              };
              mon_an_cac_thao_tac.append(yeu_thich_nut);
            }
            const mon_an_dau = document.createElement('div');
            mon_an_dau.className = 'menu-dish-head';
            mon_an_dau.append(ten);
            const goc_mon_an_chi_phi = Number(mon_an.chiPhiChot ?? mon_an.giaDuKien ?? 0);
            if (goc_mon_an_chi_phi > 0) {
              const costSpan = document.createElement('span');
              costSpan.className = 'meal-dish-cost';
              costSpan.textContent = formatVnd(goc_mon_an_chi_phi);
              mon_an_dau.append(costSpan);
            }
            bodyCol.append(mon_an_dau, mon_an_cac_thao_tac);
            dong.append(anh, bodyCol);
            the.append(dong);
          }
          if (kho_nguyen_lieu_thao_tac || cac_thao_tac_chan.childElementCount > 0) {
            const the_chan = document.createElement('div');
            the_chan.className = 'meal-card-footer';
            if (kho_nguyen_lieu_thao_tac) the_chan.append(kho_nguyen_lieu_thao_tac);
            if (cac_thao_tac_chan.childElementCount > 0) {
              const them_chi_tiet = document.createElement('details');
              them_chi_tiet.className = 'meal-more-menu';
              const them_tom_tat = document.createElement('summary');
              them_tom_tat.className = 'meal-more-trigger';
              them_tom_tat.textContent = '⋯ Tùy chọn';
      them_tom_tat.setAttribute('aria-label', 'Tùy chọn bữa');
              const them_bang = document.createElement('div');
              them_bang.className = 'meal-more-panel';
              while (cac_thao_tac_chan.firstChild) them_bang.append(cac_thao_tac_chan.firstChild);
              them_chi_tiet.append(them_tom_tat, them_bang);
              the_chan.append(them_chi_tiet);
            }
            the.append(the_chan);
          }
        }
        phan.append(the);
      }
      danh_sach.append(phan);
    }
    if (trang.tuan_da_khoa) {
      trang.noi_dung
        .querySelectorAll(
          '.meal-cooked-undo, .meal-add-dish-btn, .meal-eatout-check, .home-eatout-edit-link, .meal-eatout-note, .meal-eatout-input, .home-eatout-save, .meal-batch-inline-select, .meal-skip-link, .meal-consume-btn, .meal-swap-btn, .meal-remove-btn',
        )
        .forEach((nut) => {
          nut.disabled = true;
          nut.title = 'Tuần đã kết thúc và đang ở chế độ chỉ xem.';
        });
    }
  };
  mo_chia_se_thuc_don = () => {
    const trang = this;
    if (!trang.du_lieu?.plan) return;
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog';
    dlg.innerHTML = `<form>
      <h2>Chia sẻ thực đơn tuần mẫu</h2>
      <p class="auth-copy">Chia sẻ thực đơn tuần này để các bạn sinh viên khác có thể áp dụng 1 chạm.</p>
      <label>Tiêu đề thực đơn mẫu
        <input name="tieuDe" required maxlength="150" placeholder="Ví dụ: Tuần 280k tiết kiệm cho sinh viên bận">
      </label>
      <label>Mục tiêu (tùy chọn)
        <select name="mucTieu">
          <option value="">Chung</option>
          <option value="CAN_BANG">Cân bằng</option>
          <option value="GIAM_CAN">Giảm cân</option>
          <option value="HEALTHY">Healthy</option>
          <option value="TANG_CAN">Tăng cân</option>
        </select>
      </label>
      <label>Mô tả ngắn (tùy chọn)
        <textarea name="moTa" rows="2" maxlength="400" placeholder="Ưu tiên món nhanh gọn dưới 20 phút…"></textarea>
      </label>
      <p role="alert" class="editor-error"></p>
      <div class="profile-dialog-actions">
        <button type="button" class="auth-secondary" data-close>Đóng</button>
        <button type="submit" class="auth-primary">Chia sẻ ngay</button>
      </div>
    </form>`;
    trang.vung_chua.append(dlg);
    dlg.onclose = () => dlg.remove();
    dlg.querySelector('[data-close]').onclick = () => dlg.close();
    sap_xep_hop_thoai(dlg, { size: 'compact' });
    const form = dlg.querySelector('form');
    form.onsubmit = async (e) => {
      e.preventDefault();
      const submitBtn = form.querySelector('button[type="submit"]');
      const errEl = form.querySelector('[role="alert"]');
      errEl.textContent = '';
      if (submitBtn) submitBtn.disabled = true;
      try {
        const res = await yeu_cau_du_lieu('/menus/community/share', {
          method: 'POST',
          csrf: trang.phien.csrfToken,
          body: {
            maThucDon: trang.du_lieu.plan.maThucDon,
            tieuDe: form.tieuDe.value.trim(),
            moTa: form.moTa.value.trim() || null,
            mucTieu: form.mucTieu.value || null,
          },
        });
        if (!dlg.isConnected) return;
        dlg.close();
        trang.danh_gia.textContent = res.message;
      } catch (err) {
        if (errEl.isConnected) errEl.textContent = err.message;
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    };
    dlg.showModal();
  };
  mo_thuc_don_cong_dong = async () => {
    const trang = this;
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog';
    dlg.innerHTML = `
      <h2>${bieu_tuong('star', 'feature-icon is-accent')} Thực đơn tuần cộng đồng</h2>
      <p id="cm-status" class="auth-copy" role="status">Đang tải…</p>
      <div id="cm-list" class="personal-price-list"></div>
      <div class="profile-dialog-actions">
        <button type="button" class="auth-secondary" data-close>Đóng</button>
      </div>
    `;
    trang.vung_chua.append(dlg);
    dlg.onclose = () => dlg.remove();
    dlg.querySelector('[data-close]').onclick = () => dlg.close();
    sap_xep_hop_thoai(dlg);
    const statusEl = dlg.querySelector('#cm-status');
    const listEl = dlg.querySelector('#cm-list');
    const fmt = (v) => `${new Intl.NumberFormat('vi-VN').format(Number(v || 0))} VNĐ`;
    dlg.showModal();
    try {
      const data = await yeu_cau_du_lieu('/menus/community');
      if (!dlg.isConnected) return;
      const items = data.items || [];
      statusEl.textContent = items.length
        ? `Có ${items.length} thực đơn tuần mẫu từ cộng đồng. Bấm áp dụng cho tuần đang chọn (${trang.bo_chon.value || 'hiện tại'}).`
        : 'Chưa có thực đơn cộng đồng nào. Bạn hãy là người đầu tiên chia sẻ thực đơn tuần của mình!';
      for (const it of items) {
        const card = document.createElement('div');
        card.className = 'personal-price-row';
        card.innerHTML = `
          <div class="pp-info">
            <strong>${thoat_html(it.tieuDe)}</strong>
            <span class="auth-copy">${thoat_html(it.soBuaNau)} bữa · Dự toán: <strong>${thoat_html(fmt(it.tongDuToan))}</strong> · Bởi ${thoat_html(it.tacGia)} · ${thoat_html(it.luotApDung)} lượt dùng</span>
            ${it.previewDishes?.length ? `<span class="auth-copy">Món nổi bật: ${thoat_html(it.previewDishes.join(', '))}</span>` : ''}
          </div>
          <div class="pp-controls">
            <button type="button" class="auth-primary" data-apply="${thoat_html(it.maMau)}">Áp dụng 1 chạm</button>
          </div>
        `;
        card.querySelector('[data-apply]').onclick = async (ev) => {
          const btn = ev.currentTarget;
          btn.disabled = true;
          try {
            const targetDate = trang.bo_chon.value || new Date().toISOString().slice(0, 10);
            const res = await yeu_cau_du_lieu(`/menus/community/${it.maMau}/apply`, {
              method: 'POST',
              csrf: trang.phien.csrfToken,
              body: { targetWeekStart: targetDate },
            });
            if (!dlg.isConnected) return;
            dlg.close();
            await trang.tai(res.weekStart);
            trang.danh_gia.textContent = res.message;
          } catch (err) {
            if (statusEl.isConnected) statusEl.textContent = err.message;
            btn.disabled = false;
          }
        };
        listEl.append(card);
      }
    } catch (err) {
      if (statusEl.isConnected) statusEl.textContent = err.message;
    }
  };
}
function khoi_tao_thuc_don(...tham_so) {
  return new TrangThucDon(...tham_so).khoi_tao();
}
export { khoi_tao_thuc_don };
