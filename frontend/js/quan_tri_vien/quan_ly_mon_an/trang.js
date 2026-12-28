import {
  xac_nhan_quan_tri,
  bieu_mau_quan_tri,
  phan_trang_quan_tri,
  tieu_de_quan_tri,
  thong_bao_quan_tri,
  cai_dat_lua_chon,
} from '../dung_chung/giao_dien.js?v=20261224-hero-contrast-fix';
import {
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { ban_nhap, gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import { mo_nhap_hang_loat } from '../dung_chung/nhap_tep.js?v=20261224-hero-contrast-fix';
import {
  cai_dat_kiem_tra_truong,
  kiem_tra_truong,
  nhom_bat_buoc,
} from '../../dung_chung/bieu_mau/kiem_tra.js?v=20261224-hero-contrast-fix';
import {
  lay_anh_mon,
  lay_anh_nguyen_lieu,
} from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { tao_o_tai_anh_nguyen_lieu } from '../../dung_chung/hinh_anh/o_tai_anh.js?v=20261224-hero-contrast-fix';
import { luu_anh } from '../../dung_chung/hinh_anh/tai_anh.js?v=20261224-hero-contrast-fix';
import {
  sap_xep_hop_thoai,
  hien_noi_dung_cong_thuc,
} from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { doc_huong_dan_nau } from '../../sinh_vien/de_xuat_mon/trang.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { tao_phan_tu } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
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
const cac_bua_an = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
function tao_nut(van_ban, hanh_dong) {
  const phan_tu = tao_phan_tu('button', van_ban, 'auth-secondary');
  phan_tu.type = 'button';
  phan_tu.onclick = async () => {
    phan_tu.disabled = true;
    try {
      await hanh_dong();
    } finally {
      if (phan_tu.isConnected) phan_tu.disabled = false;
    }
  };
  return phan_tu;
}
function tao_truong(van_ban, the, ten, gia_tri = '', bat_buoc = true) {
  const nhan = tao_phan_tu('label', van_ban),
    phan_tu = document.createElement(the);
  phan_tu.name = ten;
  phan_tu.required = Boolean(bat_buoc);
  phan_tu.value = gia_tri;
  if (the === 'input') phan_tu.type = 'text';
  nhan.append(phan_tu);
  return [nhan, phan_tu];
}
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
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangQuanLyMonAn extends TrangCoSo {
  constructor(vung_chua, phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.vung_chua = vung_chua;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.phien = undefined;
    trang.danh_muc = undefined;
    trang.ticket = 0;
    trang.dirty = false;
    trang.nguyen_lieu_thong_tin = null;
    trang.vung_chua.innerHTML = `
    <section class="card catalog-toolbar admin-catalog-toolbar">
      <header class="admin-page-header admin-page-title-wrap">
        <h1>Quản lý món ăn</h1>
      </header>
      <div class="admin-toolbar-controls">
        <form id="dish-search" class="admin-catalog-search">
          <div class="search-input-box">
            <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7"></circle>
              <path d="m21 21-4.35-4.35"></path>
            </svg>
            <input name="q" type="search" placeholder="Tìm món ăn…" aria-label="Tìm tên món">
            <button type="submit" class="catalog-search-btn">
              <svg class="btn-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <circle cx="11" cy="11" r="7"></circle>
                <path d="m21 21-4.35-4.35"></path>
              </svg>
              <span>Tìm kiếm</span>
            </button>
          </div>
          <div class="admin-filter-wrap">
            <select name="state" aria-label="Trạng thái" class="admin-state-select">
              <option value="">Tất cả trạng thái</option>
              <option value="CONG_KHAI">Công khai</option>
              <option value="NGUNG_PHUC_VU">Ngừng phục vụ</option>
            </select>
          </div>
        </form>
        <button type="button" id="dish-create" class="auth-primary">Thêm món ăn</button>
      </div>
      <div class="admin-bulk-bar">
        <a id="dish-export" class="auth-secondary" href="/api/admin/dishes/export" title="Tải danh sách món ăn dạng Excel" download="mon-an-comi.xlsx">Xuất món ăn</a>
        <button type="button" id="dish-bulk-import" class="auth-secondary">Nhập bản cập nhật</button>
      </div>
      <p id="dish-status" role="status"></p>
      <div id="dish-list"></div>
    </section>
    <div id="dish-editor"></div>
  `;
    trang.trang_thai = trang.vung_chua.querySelector('#dish-status');
    trang.danh_sach = trang.vung_chua.querySelector('#dish-list');
    trang.bo_soan_thao = trang.vung_chua.querySelector('#dish-editor');
    const o_loc_trang_thai = trang.vung_chua.querySelector('select[name=state]');
    const tham_so_tuyen = new URLSearchParams(
      (window.location.hash.split('?')[1] || '').split('#')[0],
    );
    const trang_thai_tu_tuyen = tham_so_tuyen.get('state');
    if (['CONG_KHAI', 'NGUNG_PHUC_VU'].includes(trang_thai_tu_tuyen))
      o_loc_trang_thai.value = trang_thai_tu_tuyen;
    cai_dat_lua_chon(o_loc_trang_thai);
    trang.api = (duong_dan, phuong_thuc = 'GET', noi_dung) =>
      yeu_cau_du_lieu('/admin/dishes' + duong_dan, {
        method: phuong_thuc,
        body: noi_dung,
        csrf: trang.phien?.csrfToken,
      });
    trang.vung_chua.querySelector('#dish-search').onsubmit = (su_kien) => {
      su_kien.preventDefault();
      trang.tai();
    };
    trang.vung_chua.querySelector('#dish-search select[name=state]').onchange = () => trang.tai();
    trang.vung_chua.querySelector('#dish-create').onclick = () => trang.chinh_sua();
    trang.vung_chua.querySelector('#dish-bulk-import').onclick = () =>
      mo_nhap_hang_loat({
        root: trang.vung_chua,
        title: 'Nhập món ăn từ Excel / CSV',
        hint: 'Có Mã món: cập nhật món cũ. Để trống Mã món: thêm món mới (các dòng nguyên liệu cùng món để chung Tên món).',
        csrf: trang.phien?.csrfToken,
        mapRow: (r) => {
          const goc_ma = String(r.maMon || '').trim();
          if (goc_ma) {
            const ma = Number(goc_ma);
            if (!Number.isInteger(ma) || ma <= 0) return null;
            return {
              maMon: ma,
              tenMon: r.tenMon || undefined,
              loaiMon: r.loaiMon || undefined,
              loaiChayMan: r.loaiChayMan || undefined,
              trangThai: r.trangThai || undefined,
              moTaNgan: r.moTaNgan || undefined,
              thoiGianChuanBi: r.thoiGianChuanBi || undefined,
              thoiGianNau: r.thoiGianNau || undefined,
              doKho: r.doKho || undefined,
              huongDanCheBien: r.huongDanCheBien || undefined,
              meoNau: r.meoNau || undefined,
              duongDanAnh: r.duongDanAnh || undefined,
              dungCu: r.dungCu || undefined,
              buaPhuHop: r.buaPhuHop || undefined,
              tenNguyenLieu: r.tenNguyenLieu || undefined,
              soLuong: r.soLuong || undefined,
              donVi: r.donVi || undefined,
            };
          }
          const ten = String(r.tenMon || '').trim();
          if (!ten) return null;
          return {
            maMon: null,
            tenMon: ten,
            loaiMon: r.loaiMon || undefined,
            loaiChayMan: r.loaiChayMan || undefined,
            trangThai: r.trangThai || undefined,
            moTaNgan: r.moTaNgan || undefined,
            thoiGianChuanBi: r.thoiGianChuanBi || undefined,
            thoiGianNau: r.thoiGianNau || undefined,
            doKho: r.doKho || undefined,
            huongDanCheBien: r.huongDanCheBien || undefined,
            meoNau: r.meoNau || undefined,
            duongDanAnh: r.duongDanAnh || undefined,
            dungCu: r.dungCu || undefined,
            buaPhuHop: r.buaPhuHop || undefined,
            tenNguyenLieu: r.tenNguyenLieu || undefined,
            soLuong: r.soLuong || undefined,
            donVi: r.donVi || undefined,
          };
        },
        onSubmit: async (cac_dong, cap_nhat_tien_do) => {
          const cap_nhat_groups = new Map();
          const them_moi = [];
          for (const dong of cac_dong) {
            if (dong.maMon != null) {
              if (!cap_nhat_groups.has(dong.maMon)) cap_nhat_groups.set(dong.maMon, []);
              cap_nhat_groups.get(dong.maMon).push(dong);
            } else {
              them_moi.push(dong);
            }
          }
          const dishGroups = [...cap_nhat_groups.values()];
          let totalUpdated = 0;
          let totalCreated = 0;
          let totalSkipped = 0;
          const batchSize = 5;
          for (let i = 0; i < dishGroups.length; i += batchSize) {
            const batchGroups = dishGroups.slice(i, i + batchSize);
            const batchRows = batchGroups.flat();
            cap_nhat_tien_do?.(
              `Đang kiểm tra & cập nhật ${Math.min(i + batchGroups.length, dishGroups.length)} / ${dishGroups.length} món…`,
            );
            const phan_hoi = await yeu_cau_du_lieu('/admin/dishes/bulk-import', {
              method: 'POST',
              body: { rows: batchRows },
              csrf: trang.phien.csrfToken,
            });
            totalUpdated += phan_hoi.updated || 0;
            totalSkipped += phan_hoi.skipped || 0;
          }
          if (them_moi.length) {
            cap_nhat_tien_do?.(`Đang thêm món mới (${them_moi.length} dòng)…`);
            const phan_hoi = await yeu_cau_du_lieu('/admin/dishes/bulk-import', {
              method: 'POST',
              body: { rows: them_moi },
              csrf: trang.phien.csrfToken,
            });
            totalCreated += phan_hoi.created || 0;
            totalSkipped += phan_hoi.skipped || 0;
          }
          await trang.tai();
          const msg =
            totalCreated && totalUpdated
              ? `Đã thêm ${totalCreated} món mới, cập nhật ${totalUpdated} món ăn (bỏ qua ${totalSkipped} mục).`
              : totalCreated
                ? `Đã thêm ${totalCreated} món ăn mới vào kho.`
                : `Đã cập nhật ${totalUpdated} món ăn (bỏ qua ${totalSkipped} mục).`;
          thong_bao_quan_tri(msg);
        },
      });
    try {
      trang.phien = trang.phien_da_xac_minh ?? (await yeu_cau_xac_thuc('me'));
      gan_ban_nhap(trang.vung_chua.querySelector('#dish-search'), 'admin-dish-search');
      if (['CONG_KHAI', 'NGUNG_PHUC_VU'].includes(trang_thai_tu_tuyen)) {
        const o_tim = trang.vung_chua.querySelector('#dish-search input[name=q]');
        if (o_tim) o_tim.value = '';
        o_loc_trang_thai.value = trang_thai_tu_tuyen;
        o_loc_trang_thai.dispatchEvent(new Event('change', { bubbles: true }));
      } else {
        await trang.tai();
      }
      const dang_cho = ban_nhap('admin-dish-editor').read();
      if (dang_cho && !trang.bo_soan_thao.querySelector('form'))
        await trang.chinh_sua(dang_cho.meta.id || undefined);
    } catch (loi) {
      trang.trang_thai.textContent = loi.message;
    }
  }
  chi_tiet = async (ma) => {
    const trang = this;
    const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog recipe-dialog');
    hop_thoai.setAttribute('aria-label', 'Công thức món ăn');
    const bang_noi_dung = tao_phan_tu('div', 'Đang tải công thức…');
    bang_noi_dung.setAttribute('role', 'status');
    const dong = tao_phan_tu('button', 'Đóng', 'auth-secondary');
    dong.type = 'button';
    dong.onclick = () => hop_thoai.close();
    hop_thoai.append(tao_phan_tu('h2', 'Công thức món ăn'), bang_noi_dung, dong);
    trang.vung_chua.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    sap_xep_hop_thoai(hop_thoai, {
      size: 'wide',
    });
    hop_thoai.showModal();
    async function tai_chi_tiet() {
      bang_noi_dung.textContent = 'Đang tải công thức…';
      try {
        const du_lieu = await trang.api(`/${ma}`);
        if (!hop_thoai.isConnected) return;
        hien_noi_dung_cong_thuc(bang_noi_dung, du_lieu);
      } catch (loi) {
        if (!hop_thoai.isConnected) return;
        bang_noi_dung.textContent = loi.message;
        const thu_lai = tao_phan_tu('button', 'Thử lại công thức', 'auth-secondary');
        thu_lai.type = 'button';
        thu_lai.onclick = tai_chi_tiet;
        bang_noi_dung.append(thu_lai);
      }
    }
    tai_chi_tiet();
  };
  tai = async () => {
    const trang = this;
    const yeu_cau = ++trang.ticket;
    trang.trang_thai.textContent = 'Đang tải…';
    trang.danh_sach.replaceChildren();
    try {
      const tham_so = new URLSearchParams(
        new FormData(trang.vung_chua.querySelector('#dish-search')),
      );
      for (const [k, v] of [...tham_so]) if (!v) tham_so.delete(k);
      const du_lieu = await trang.api('?' + tham_so);
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.ticket) return;
      trang.danh_sach.replaceChildren();
      trang.trang_thai.textContent = du_lieu.length
        ? `${du_lieu.length} món ăn`
        : 'Không có món phù hợp.';
      phan_trang_quan_tri(trang.danh_sach, du_lieu, (dong) => {
        const the = tao_phan_tu('section', undefined, 'card catalog-dish admin-dish-card');
        const anh_khung = tao_phan_tu('div', undefined, 'dish-photo-wrap admin-dish-photo-wrap');
        const anh = document.createElement('img');
        anh.className = 'dish-photo admin-dish-photo';
        anh.src = lay_anh_mon(
          dong.tenMon,
          dong.loaiChayMan || 'MAN',
          dong.loaiMon || '',
          dong.duongDanAnh || '',
        );
        anh.alt = dong.tenMon;
        anh.loading = 'lazy';
        const isChay = dong.loaiChayMan === 'CHAY';
        const loai_nhan = tao_phan_tu(
          'span',
          isChay ? 'Chay' : 'Mặn',
          'dish-type ' + (isChay ? 'is-chay' : 'is-man'),
        );
        anh_khung.append(anh, loai_nhan);
        const noi_dung = tao_phan_tu('div', undefined, 'dish-card-body admin-dish-info');
        const tieu_de_dong = tao_phan_tu('div', undefined, 'dish-title-row');
        const tieu_de_phan_tu = tao_phan_tu('h2', dong.tenMon);
        tieu_de_phan_tu.title = dong.tenMon;
        const trang_thai_nhan = tao_phan_tu(
          'span',
          dong.trangThai === 'CONG_KHAI' ? 'Công khai' : 'Ngừng phục vụ',
          'admin-state ' + (dong.trangThai === 'CONG_KHAI' ? 'state-active' : 'state-stopped'),
        );
        tieu_de_dong.append(tieu_de_phan_tu, trang_thai_nhan);
        const giao_dien = tao_phan_tu(
          'button',
          undefined,
          'auth-secondary catalog-view-btn admin-dish-view-btn',
        );
        giao_dien.type = 'button';
        giao_dien.innerHTML =
          '<svg class="recipe-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path></svg><span>Xem công thức</span>';
        giao_dien.onclick = () => trang.chi_tiet(dong.maMon);
        const cac_thao_tac = tao_phan_tu('div', undefined, 'admin-card-actions');
        cac_thao_tac.append(
          tao_nut('Chỉnh sửa', () => trang.chinh_sua(dong.maMon)),
          tao_nut(dong.trangThai === 'CONG_KHAI' ? 'Ngừng phục vụ' : 'Kích hoạt', () =>
            trang.doi_trang_thai_su_dung(dong.maMon, dong.trangThai !== 'CONG_KHAI'),
          ),
        );
        noi_dung.append(tieu_de_dong, giao_dien, cac_thao_tac);
        the.append(anh_khung, noi_dung);
        trang.danh_sach.append(the);
      });
    } catch (loi) {
      if (yeu_cau === trang.ticket) trang.trang_thai.textContent = loi.message;
    }
  };
  doi_trang_thai_su_dung = async (ma, activate) => {
    const trang = this;
    try {
      const dong = await trang.api(`/${ma}`);
      if (!trang.vung_chua.isConnected) return;
      if (
        !(await xac_nhan_quan_tri(
          activate
            ? `Bạn có muốn công khai lại món ${dong.tenMon}?`
            : `Bạn có chắc chắn muốn ngừng phục vụ món ${dong.tenMon}? Món ăn sẽ không được sử dụng cho các lượt đề xuất mới. Thông tin trong thực đơn đã xác nhận vẫn được giữ nguyên.`,
        ))
      )
        return;
      if (!trang.vung_chua.isConnected) return;
      const ket_qua = await trang.api(`/${ma}/${activate ? 'activate' : 'stop'}`, 'POST', {
        expectedToken: dong.token,
      });
      await trang.tai();
      thong_bao_quan_tri(ket_qua.message);
    } catch (loi) {
      trang.trang_thai.textContent = loi.message;
    }
  };
  chinh_sua = async (ma) => {
    const trang = this;
    if (trang.dirty && !(await xac_nhan_quan_tri('Bỏ các thay đổi chưa lưu?'))) return;
    try {
      const prior = ban_nhap('admin-dish-editor').read(),
        dang_cho = prior?.meta?.id === (ma || null) ? prior : null;
      if (!dang_cho) ban_nhap('admin-dish-editor').clear();
      const [du_lieu, tuy_chon, thong_tin] = await Promise.all([
        ma ? trang.api(`/${ma}`) : null,
        yeu_cau_du_lieu('/admin/options'),
        trang.nguyen_lieu_thong_tin
          ? Promise.resolve(trang.nguyen_lieu_thong_tin)
          : yeu_cau_du_lieu('/admin/ingredients/meta').catch(() => ({
              groups: [],
              units: [],
            })),
      ]);
      trang.danh_muc = tuy_chon;
      if (thong_tin) trang.nguyen_lieu_thong_tin = thong_tin;
      if (!trang.vung_chua.isConnected) return;
      trang.bo_soan_thao.replaceChildren();
      const bieu_mau = tao_phan_tu(
        'form',
        undefined,
        'card shopping-card admin-editor-form proposal-form',
      );
      trang.bo_soan_thao.append(bieu_mau);
      cai_dat_kiem_tra_truong(bieu_mau);
      const parsed = doc_huong_dan_nau(du_lieu || '');
      const anh_dia_chi = lay_anh_mon(
        du_lieu?.tenMon || '',
        du_lieu?.loaiChayMan || 'MAN',
        du_lieu?.loaiMon || '',
      );

      // 0. Hero Header Card with Dish Photo & Info
      const hero = tao_phan_tu('div', undefined, 'recipe-hero admin-proposal-hero');
      const anh_khung = tao_phan_tu('div', undefined, 'recipe-hero-image-wrap');
      const anh = document.createElement('img');
      anh.className = 'recipe-hero-img';
      anh.src = anh_dia_chi;
      anh.alt = du_lieu ? du_lieu.tenMon : 'Món ăn mới';
      anh_khung.append(anh);
      const heroInfo = tao_phan_tu('div', undefined, 'recipe-hero-info');
      const tieu_de_dong = tao_phan_tu('div', undefined, 'recipe-title-row');
      const isChay = (du_lieu?.loaiChayMan ?? 'MAN') === 'CHAY';
      const che_do_an_nhan = tao_phan_tu(
        'span',
        isChay ? 'Chay' : 'Mặn',
        `recipe-diet ${isChay ? 'diet-chay' : 'diet-man'}`,
      );
      const heroTitle = tao_phan_tu(
        'h2',
        du_lieu ? `Chỉnh sửa: ${du_lieu.tenMon}` : 'Thêm món ăn mới',
      );
      tieu_de_dong.append(heroTitle, che_do_an_nhan);
      const tieu_de_phu = tao_phan_tu(
        'p',
        'Công thức cho một người, dự toán theo giá tham chiếu hiện hành',
        'proposal-sender-info',
      );
      heroInfo.append(tieu_de_dong, tieu_de_phu);
      hero.append(anh_khung, heroInfo);

      // Section 1: Thông tin cơ bản & Phân loại
      const overview = tao_phan_tu('section', undefined, 'moderation-section');
      const facts = tao_phan_tu('div', undefined, 'moderation-facts');
      const [nw, ten] = tao_truong('Tên món ăn', 'input', 'tenMon', du_lieu?.tenMon ?? '', true);
      ten.maxLength = 200;
      ten.placeholder = 'Ví dụ: Đậu hũ sốt cà chua';
      const [dw, che_do_an] = tao_truong(
        'Phân loại chay/mặn',
        'select',
        'loaiChayMan',
        du_lieu?.loaiChayMan ?? 'MAN',
        true,
      );
      che_do_an.add(new Option('Mặn', 'MAN'));
      che_do_an.add(new Option('Chay', 'CHAY'));
      che_do_an.value = du_lieu?.loaiChayMan ?? 'MAN';
      cai_dat_lua_chon(che_do_an);
      const [tw, loai] = tao_truong(
        'Loại món chính',
        'select',
        'loaiMon',
        du_lieu?.loaiMon || '',
        false,
      );
      loai.add(new Option('Chưa phân loại', ''));
      for (const [code, nhan] of Object.entries(mon_an_cac_loai)) loai.add(new Option(nhan, code));
      loai.value = du_lieu?.loaiMon || '';
      cai_dat_lua_chon(loai);
      facts.append(nw, dw, tw);
      const bua_an_khung = tao_phan_tu('fieldset', undefined, 'proposal-fieldset');
      bua_an_khung.append(tao_phan_tu('legend', 'Bữa ăn phù hợp (ít nhất một) *'));
      const bua_an_cac_the_nho = tao_phan_tu('div', undefined, 'proposal-chips-group');
      for (const [gia_tri, van_ban] of Object.entries(cac_bua_an)) {
        const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
        const khung = document.createElement('input');
        khung.type = 'checkbox';
        khung.name = 'buaAn';
        khung.value = gia_tri;
        khung.checked = du_lieu?.buaAn.includes(gia_tri) ?? false;
        const span = tao_phan_tu('span', van_ban, 'chip-text');
        nhan.append(khung, span);
        bua_an_cac_the_nho.append(nhan);
      }
      bua_an_khung.append(bua_an_cac_the_nho);
      const [mo_ta_khung, shortDesc] = tao_truong(
        'Giới thiệu món ăn (mô tả ngắn)',
        'textarea',
        'moTaNgan',
        parsed.description || '',
        false,
      );
      shortDesc.rows = 2;
      shortDesc.placeholder =
        'Ví dụ: Món canh thanh mát giải nhiệt, đậm đà bắt cơm, nguyên liệu dễ tìm cho sinh viên…';
      let mon_an_anh_bo_tai_anh = null;
      mon_an_anh_bo_tai_anh = tao_o_tai_anh_nguyen_lieu({
        labelText: 'Ảnh món ăn',
        subText: 'Tải ảnh chụp thực tế hoặc để trống để dùng ảnh theo tên món',
        initialUrl: du_lieu?.duongDanAnh || null,
        getName: () => ten.value.trim(),
        compact: true,
        onPhotoChange: () => {
          cap_nhat_anh_chinh();
          trang.dirty = true;
          lich();
        },
      });
      function cap_nhat_anh_chinh() {
        const tuy_chon = mon_an_anh_bo_tai_anh?.isCustom()
          ? mon_an_anh_bo_tai_anh.getDataUrl()
          : null;
        anh.src =
          tuy_chon ||
          du_lieu?.duongDanAnh ||
          lay_anh_mon(ten.value.trim() || du_lieu?.tenMon || '', che_do_an.value, loai.value);
        const isChayNow = che_do_an.value === 'CHAY';
        che_do_an_nhan.textContent = isChayNow ? 'Chay' : 'Mặn';
        che_do_an_nhan.className = `recipe-diet ${isChayNow ? 'diet-chay' : 'diet-man'}`;
        heroTitle.textContent = ten.value.trim()
          ? du_lieu
            ? `Chỉnh sửa: ${ten.value.trim()}`
            : ten.value.trim()
          : du_lieu
            ? 'Chỉnh sửa món ăn'
            : 'Thêm món ăn mới';
      }
      ten.addEventListener('input', cap_nhat_anh_chinh);
      che_do_an.addEventListener('change', cap_nhat_anh_chinh);
      loai.addEventListener('change', cap_nhat_anh_chinh);
      overview.append(tao_phan_tu('h3', '1. Thông tin cơ bản'), facts, bua_an_khung);

      // Section 2: Dụng cụ & Nguyên liệu
      const cac_nguyen_lieu_phan = tao_phan_tu('section', undefined, 'moderation-section');
      const dung_cu_khung = tao_phan_tu('fieldset', undefined, 'proposal-fieldset');
      dung_cu_khung.append(tao_phan_tu('legend', 'Dụng cụ cần có (ít nhất một) *'));
      const dung_cu_cac_the_nho = tao_phan_tu('div', undefined, 'proposal-chips-group');
      for (const dung_cu of trang.danh_muc.tools) {
        const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
        const khung = document.createElement('input');
        khung.type = 'checkbox';
        khung.name = 'dungCu';
        khung.value = dung_cu.maDungCu;
        khung.checked = du_lieu?.dungCu.includes(dung_cu.maDungCu) ?? false;
        nhan.append(khung, tao_phan_tu('span', dung_cu.tenDungCu, 'chip-text'));
        dung_cu_cac_the_nho.append(nhan);
      }
      for (const ma of du_lieu?.dungCu ?? []) {
        if (!trang.danh_muc.tools.some((t) => t.maDungCu === ma)) {
          const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
          const khung = document.createElement('input');
          khung.type = 'checkbox';
          khung.name = 'dungCu';
          khung.value = ma;
          khung.checked = true;
          nhan.append(khung, tao_phan_tu('span', 'Dụng cụ cũ #' + ma, 'chip-text'));
          dung_cu_cac_the_nho.append(nhan);
        }
      }
      dung_cu_khung.append(dung_cu_cac_the_nho);
      const toolCreator = tao_phan_tu('div', undefined, 'inline-tool-create');
      const dung_cu_nhan = tao_phan_tu('label', 'Tên dụng cụ mới');
      const dung_cu_ten = document.createElement('input');
      dung_cu_ten.type = 'text';
      dung_cu_ten.maxLength = 200;
      dung_cu_ten.placeholder = 'Ví dụ: Nồi áp suất';
      dung_cu_ten.setAttribute('aria-label', 'Tên dụng cụ mới');
      dung_cu_nhan.append(dung_cu_ten);
      const dung_cu_thong_bao = tao_phan_tu('p');
      dung_cu_thong_bao.setAttribute('role', 'status');
      const them_dung_cu = tao_nut('Thêm dụng cụ', async () => {
        const gia_tri = dung_cu_ten.value.trim();
        if (!gia_tri) {
          dung_cu_thong_bao.textContent = 'Vui lòng nhập tên dụng cụ.';
          dung_cu_ten.focus();
          return;
        }
        dung_cu_ten.disabled = true;
        gui.disabled = true;
        dung_cu_thong_bao.textContent = 'Đang thêm dụng cụ…';
        try {
          const dung_cu = await trang.api('/tools', 'POST', {
            tenDungCu: gia_tri,
          });
          if (!bieu_mau.isConnected) return;
          trang.danh_muc.tools.push(dung_cu);
          const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
          const khung = document.createElement('input');
          khung.type = 'checkbox';
          khung.name = 'dungCu';
          khung.value = dung_cu.maDungCu;
          khung.checked = true;
          nhan.append(khung, tao_phan_tu('span', dung_cu.tenDungCu, 'chip-text'));
          dung_cu_cac_the_nho.append(nhan);
          dung_cu_ten.value = '';
          dung_cu_thong_bao.textContent = 'Đã thêm dụng cụ và chọn cho món này.';
          trang.dirty = true;
          lich();
        } catch (loi) {
          if (bieu_mau.isConnected) dung_cu_thong_bao.textContent = loi.message;
        } finally {
          dung_cu_ten.disabled = false;
          gui.disabled = false;
        }
      });
      toolCreator.append(dung_cu_nhan, them_dung_cu, dung_cu_thong_bao);
      dung_cu_khung.append(toolCreator);
      const ingredientArea = tao_phan_tu('div', undefined, 'proposal-ingredients-list');
      const cac_dong = [];
      const quote = tao_phan_tu('p', 'Nhập đủ công thức để xem dự toán.', 'dish-quote-box');
      quote.id = 'dish-quote';
      quote.setAttribute('role', 'status');
      async function mo_nhanh_them_nguyen_lieu(mac_dinh_ten = '', dich_dong = null) {
        if (
          !trang.nguyen_lieu_thong_tin?.groups?.length ||
          !trang.nguyen_lieu_thong_tin?.units?.length
        ) {
          try {
            trang.nguyen_lieu_thong_tin = await yeu_cau_du_lieu('/admin/ingredients/meta');
          } catch {
            trang.nguyen_lieu_thong_tin = {
              groups: [],
              units: [],
            };
          }
        }
        const hop_thoai = tao_phan_tu(
          'dialog',
          undefined,
          'profile-dialog quick-ingredient-dialog',
        );
        hop_thoai.setAttribute('aria-label', 'Thêm nhanh nguyên liệu');
        const khung = document.createElement('form');
        khung.className = 'quick-ingredient-form';
        const tieu_de = tao_phan_tu('h2', 'Thêm nhanh nguyên liệu vào kho');
        const intro = tao_phan_tu(
          'p',
          'Thêm trực tiếp vào danh mục để liên kết ngay với món ăn này mà không cần rời trang.',
          'workflow-note',
        );
        const [ten_khung, ten_truong] = tao_truong(
          'Tên nguyên liệu',
          'input',
          'tenNguyenLieu',
          mac_dinh_ten.trim(),
          true,
        );
        ten_truong.maxLength = 200;
        ten_truong.placeholder = 'Ví dụ: Dầu hào chay, Đậu hũ…';
        const [nhom_khung, nhom_truong] = tao_truong(
          'Nhóm nguyên liệu',
          'select',
          'maNhom',
          '',
          true,
        );
        for (const g of trang.nguyen_lieu_thong_tin.groups || []) {
          const lua_chon = tao_phan_tu('option', g.tenNhom);
          lua_chon.value = g.maNhom;
          nhom_truong.append(lua_chon);
        }
        const lowerName = mac_dinh_ten.toLowerCase();
        if (/hào|nước mắm|mắm|muối|đường|tiêu|hạt nêm|gia vị|dầu|xì dầu|tương/u.test(lowerName)) {
          const tim_thay = trang.nguyen_lieu_thong_tin.groups?.find((g) =>
            /gia vị/iu.test(g.tenNhom),
          );
          if (tim_thay) nhom_truong.value = String(tim_thay.maNhom);
        } else if (/rau|cải|hành|ngò|nấm|ớt|tỏi|cà chua|dưa|bầu|bí/u.test(lowerName)) {
          const tim_thay = trang.nguyen_lieu_thong_tin.groups?.find((g) => /rau/iu.test(g.tenNhom));
          if (tim_thay) nhom_truong.value = String(tim_thay.maNhom);
        } else if (/thịt|cá|tôm|trứng|bò|heo|gà/u.test(lowerName)) {
          const tim_thay = trang.nguyen_lieu_thong_tin.groups?.find((g) =>
            /thịt|thực phẩm/iu.test(g.tenNhom),
          );
          if (tim_thay) nhom_truong.value = String(tim_thay.maNhom);
        }
        cai_dat_lua_chon(nhom_truong);
        const [don_vi_khung, don_vi_truong] = tao_truong(
          'Đơn vị tính',
          'select',
          'maDonVi',
          '',
          true,
        );
        for (const u of trang.nguyen_lieu_thong_tin.units || []) {
          const lua_chon = tao_phan_tu('option', `${u.kyHieu} (${u.tenDonVi})`);
          lua_chon.value = u.maDonVi;
          don_vi_truong.append(lua_chon);
        }
        const defaultG = trang.nguyen_lieu_thong_tin.units?.find(
          (u) => u.kyHieu.toLowerCase() === 'g',
        );
        if (defaultG) don_vi_truong.value = String(defaultG.maDonVi);
        cai_dat_lua_chon(don_vi_truong);
        const [gia_khung, gia_truong] = tao_truong(
          'Giá tham chiếu (VNĐ)',
          'input',
          'giaThamChieu',
          '',
          true,
        );
        gia_truong.type = 'number';
        gia_truong.min = '0.01';
        gia_truong.step = '0.01';
        gia_truong.placeholder = 'Ví dụ: 15000';
        function dong_bo_gia_nhan() {
          const da_chon_lua_chon =
            don_vi_truong.selectedOptions[0]?.textContent?.split(' ')[0] || '';
          gia_khung.firstChild.textContent = `Giá cho 1 ${da_chon_lua_chon || 'đơn vị'} (VNĐ) *`;
        }
        don_vi_truong.addEventListener('change', dong_bo_gia_nhan);
        dong_bo_gia_nhan();
        const anh_bo_tai_anh = tao_o_tai_anh_nguyen_lieu({
          labelText: 'Ảnh nguyên liệu',
          subText: 'Tải ảnh thực tế hoặc hiển thị theo kho ảnh Comi',
          initialUrl: mac_dinh_ten ? lay_anh_nguyen_lieu(mac_dinh_ten) : null,
          getName: () => ten_truong.value.trim(),
          getGroup: () => nhom_truong.selectedOptions[0]?.textContent || '',
          compact: true,
        });
        ten_truong.addEventListener('input', () => anh_bo_tai_anh.syncFromCatalog());
        nhom_truong.addEventListener('change', () => anh_bo_tai_anh.syncFromCatalog());
        const ghi_chu = tao_phan_tu(
          'p',
          'Đơn vị chuẩn và tính giá sẽ dùng chung đơn vị này. Quy đổi khác có thể bổ sung sau tại trang Nguyên liệu.',
          'auth-copy',
        );
        const loi_canh_bao = tao_phan_tu('p');
        loi_canh_bao.setAttribute('role', 'alert');
        loi_canh_bao.className = 'planning-error';
        const cac_thao_tac = tao_phan_tu('div', undefined, 'editor-actions');
        const cancelBtn = tao_nut('Hủy', () => hop_thoai.close());
        const gui_nut = tao_phan_tu('button', 'Lưu', 'auth-primary');
        gui_nut.type = 'submit';
        cac_thao_tac.append(cancelBtn, gui_nut);
        khung.append(
          tieu_de,
          intro,
          anh_bo_tai_anh.element,
          ten_khung,
          nhom_khung,
          don_vi_khung,
          gia_khung,
          ghi_chu,
          loi_canh_bao,
          cac_thao_tac,
        );
        hop_thoai.append(khung);
        trang.vung_chua.append(hop_thoai);
        hop_thoai.onclose = () => hop_thoai.remove();
        sap_xep_hop_thoai(hop_thoai, {
          size: 'compact',
        });
        hop_thoai.showModal();
        khung.onsubmit = async (e) => {
          e.preventDefault();
          loi_canh_bao.textContent = '';
          if (!ten_truong.value.trim()) {
            loi_canh_bao.textContent = 'Vui lòng nhập tên nguyên liệu.';
            return;
          }
          if (!gia_truong.value.trim() || Number(gia_truong.value) <= 0) {
            loi_canh_bao.textContent = 'Vui lòng nhập giá tham chiếu hợp lệ lớn hơn 0.';
            return;
          }
          gui_nut.disabled = true;
          cancelBtn.disabled = true;
          gui_nut.textContent = 'Đang lưu…';
          try {
            const noi_dung = {
              tenNguyenLieu: ten_truong.value.trim(),
              maNhom: Number(nhom_truong.value),
              maDonViChuan: Number(don_vi_truong.value),
              maDonViTinhGia: Number(don_vi_truong.value),
              giaThamChieu: gia_truong.value.trim(),
              factors: [],
            };
            noi_dung.duongDanAnh = await luu_anh(
              anh_bo_tai_anh.getDataUrl(),
              trang.phien.csrfToken,
            );
            const created = await yeu_cau_du_lieu('/admin/ingredients', {
              method: 'POST',
              body: noi_dung,
              csrf: trang.phien?.csrfToken,
            });
            trang.danh_muc = await yeu_cau_du_lieu('/admin/options');
            for (const r of cac_dong) {
              if (r.el.isConnected) {
                r.choices();
                r.units();
              }
            }
            if (dich_dong && dich_dong.el.isConnected) {
              dich_dong.ingredient.value = String(created.maNguyenLieu);
              dich_dong.syncFromSelect();
              dich_dong.units();
              dich_dong.unit.value = String(created.maDonViChuan || don_vi_truong.value);
            }
            trang.dirty = true;
            lich();
            hop_thoai.close();
            thong_bao_quan_tri(
              `Đã thêm nguyên liệu "${created.tenNguyenLieu}" và tự động liên kết.`,
            );
          } catch (loi) {
            loi_canh_bao.textContent = loi.message;
          } finally {
            gui_nut.disabled = false;
            cancelBtn.disabled = false;
            gui_nut.textContent = 'Lưu';
          }
        };
      }
      function them_dong(gia_tri) {
        const phan_tu = tao_phan_tu('section', undefined, 'proposal-row');
        const [aw, nguyen_lieu] = tao_truong('Nguyên liệu *', 'select', 'ingredient', '', true);
        aw.className = 'mapping-field-wrap';
        nguyen_lieu.className = 'admin-visually-hidden-select';
        const datalistId = `dish-dl-${Math.random().toString(36).slice(2, 9)}`;
        const o_nhap = document.createElement('input');
        o_nhap.type = 'text';
        o_nhap.className = 'mapping-input';
        o_nhap.placeholder = 'Chọn hoặc gõ tìm nguyên liệu…';
        o_nhap.setAttribute('list', datalistId);
        o_nhap.autocomplete = 'off';
        const anh_nho = document.createElement('img');
        anh_nho.className = 'row-ingredient-thumb';
        anh_nho.src = '/assets/ingredients/default-ingredient.jpg';
        anh_nho.alt = 'Ảnh nguyên liệu';
        anh_nho.loading = 'lazy';
        const anh_nho_khung = document.createElement('div');
        anh_nho_khung.className = 'ingredient-input-thumb-box';
        anh_nho_khung.append(anh_nho, o_nhap);
        function cap_nhat_anh_nho() {
          const gia_tri = o_nhap.value.trim();
          const khop = trang.danh_muc.ingredients.find(
            (i) =>
              String(i.maNguyenLieu) === nguyen_lieu.value ||
              khoa(i.tenNguyenLieu) === khoa(gia_tri),
          );
          anh_nho.src = khop
            ? lay_anh_nguyen_lieu(khop.tenNguyenLieu)
            : gia_tri
              ? lay_anh_nguyen_lieu(gia_tri)
              : '/assets/ingredients/default-ingredient.jpg';
        }
        const datalist = document.createElement('datalist');
        datalist.id = datalistId;
        function dien_danh_sach_goi_y(loc_truy_van = '') {
          datalist.replaceChildren();
          const qFold = fold(loc_truy_van);
          const filtered = qFold
            ? trang.danh_muc.ingredients.filter((nguyen_lieu) =>
                fold(nguyen_lieu.tenNguyenLieu).includes(qFold),
              )
            : trang.danh_muc.ingredients;
          for (const nguyen_lieu of filtered) {
            const lua_chon = document.createElement('option');
            lua_chon.value = nguyen_lieu.tenNguyenLieu;
            datalist.append(lua_chon);
          }
        }
        dien_danh_sach_goi_y();
        function dong_bo_tu_o_chon() {
          const khop = trang.danh_muc.ingredients.find(
            (i) => String(i.maNguyenLieu) === nguyen_lieu.value,
          );
          o_nhap.value = khop ? khop.tenNguyenLieu : '';
          cap_nhat_anh_nho();
        }
        function xu_ly_o_nhap() {
          const gia_tri = o_nhap.value.trim();
          dien_danh_sach_goi_y(gia_tri);
          const khop = trang.danh_muc.ingredients.find(
            (i) => khoa(i.tenNguyenLieu) === khoa(gia_tri),
          );
          if (khop) {
            if (nguyen_lieu.value !== String(khop.maNguyenLieu)) {
              nguyen_lieu.value = String(khop.maNguyenLieu);
              cac_don_vi();
              trang.dirty = true;
              lich();
            }
          } else if (!gia_tri) {
            if (nguyen_lieu.value !== '') {
              nguyen_lieu.value = '';
              cac_don_vi();
              trang.dirty = true;
              lich();
            }
          }
          cap_nhat_anh_nho();
        }
        o_nhap.addEventListener('input', xu_ly_o_nhap);
        o_nhap.addEventListener('change', () => {
          const gia_tri = o_nhap.value.trim();
          const khop = trang.danh_muc.ingredients.find(
            (i) => khoa(i.tenNguyenLieu) === khoa(gia_tri),
          );
          if (khop) {
            nguyen_lieu.value = String(khop.maNguyenLieu);
            o_nhap.value = khop.tenNguyenLieu;
          } else if (!gia_tri) {
            nguyen_lieu.value = '';
            o_nhap.value = '';
          } else {
            dong_bo_tu_o_chon();
          }
          cac_don_vi();
          trang.dirty = true;
          lich();
          cap_nhat_anh_nho();
        });
        o_nhap.addEventListener('focus', () => {
          dien_danh_sach_goi_y('');
        });
        aw.append(anh_nho_khung, datalist);
        const [uw, don_vi] = tao_truong('Đơn vị *', 'select', 'unit', '', true);
        const [qw, so_luong] = tao_truong(
          'Định lượng cho một người *',
          'input',
          'soLuong',
          gia_tri?.soLuong ?? '',
          true,
        );
        so_luong.type = 'number';
        so_luong.min = '.001';
        so_luong.step = '.001';
        so_luong.placeholder = 'Ví dụ: 100';
        const rowObj = {
          el: phan_tu,
          input: o_nhap,
          ingredient: nguyen_lieu,
          unit: don_vi,
          quantity: so_luong,
          choices: tao_lua_chon,
          units: cac_don_vi,
          syncFromSelect: dong_bo_tu_o_chon,
        };
        function tao_lua_chon() {
          const da_chon = nguyen_lieu.value || String(gia_tri?.maNguyenLieu ?? '');
          nguyen_lieu.replaceChildren(new Option('Chọn nguyên liệu', ''));
          for (const muc of trang.danh_muc.ingredients) {
            nguyen_lieu.add(new Option(muc.tenNguyenLieu, muc.maNguyenLieu));
          }
          if (
            gia_tri &&
            !trang.danh_muc.ingredients.some((x) => x.maNguyenLieu === gia_tri.maNguyenLieu)
          ) {
            nguyen_lieu.add(
              new Option('Nguyên liệu không còn sử dụng — chọn thay thế', gia_tri.maNguyenLieu),
            );
          }
          nguyen_lieu.value = da_chon;
          dien_danh_sach_goi_y(o_nhap.value.trim());
          dong_bo_tu_o_chon();
        }
        function cac_don_vi() {
          const truoc_do = don_vi.value || String(gia_tri?.maDonVi ?? '');
          don_vi.replaceChildren(new Option('Chọn đơn vị', ''));
          const san_co_cac_don_vi =
            trang.danh_muc.ingredients.find((x) => String(x.maNguyenLieu) === nguyen_lieu.value)
              ?.units ?? [];
          for (const u of san_co_cac_don_vi) {
            don_vi.add(new Option(u.kyHieu, u.maDonVi));
          }
          if (truoc_do && san_co_cac_don_vi.some((u) => String(u.maDonVi) === truoc_do)) {
            don_vi.value = truoc_do;
          } else if (san_co_cac_don_vi.length === 1) {
            don_vi.value = String(san_co_cac_don_vi[0].maDonVi);
          } else {
            don_vi.value = '';
          }
        }
        nguyen_lieu.onchange = () => {
          gia_tri = null;
          don_vi.value = '';
          cac_don_vi();
          dong_bo_tu_o_chon();
          lich();
        };
        so_luong.oninput = lich;
        don_vi.onchange = lich;
        tao_lua_chon();
        cac_don_vi();
        cai_dat_lua_chon(don_vi);
        const xoa_nut = tao_nut('Bỏ nguyên liệu', () => {
          phan_tu.remove();
          trang.dirty = true;
          lich();
        });
        xoa_nut.className = 'auth-secondary proposal-remove-btn';
        phan_tu.append(aw, uw, qw, xoa_nut);
        ingredientArea.append(phan_tu);
        cac_dong.push(rowObj);
      }
      const them_nguyen_lieu_nut = tao_nut('Thêm nguyên liệu', () => {
        them_dong();
        trang.dirty = true;
        lich();
      });
      them_nguyen_lieu_nut.className = 'auth-secondary proposal-add-row-btn';
      const nhanh_them_nut = tao_nut('+ Thêm nguyên liệu vào kho', () => {
        const cuoi_dong = cac_dong.filter((r) => r.el.isConnected).slice(-1)[0];
        const gia_tri =
          cuoi_dong && !cuoi_dong.ingredient.value ? cuoi_dong.input.value.trim() : '';
        mo_nhanh_them_nguyen_lieu(
          gia_tri,
          cuoi_dong && !cuoi_dong.ingredient.value ? cuoi_dong : null,
        );
      });
      nhanh_them_nut.className = 'auth-secondary proposal-quick-add-warehouse-btn';
      const nguyen_lieu_cac_thao_tac = tao_phan_tu('div', undefined, 'proposal-ingredient-actions');
      nguyen_lieu_cac_thao_tac.append(them_nguyen_lieu_nut, nhanh_them_nut);
      cac_nguyen_lieu_phan.append(
        tao_phan_tu('h3', '2. Dụng cụ & Nguyên liệu *'),
        tao_phan_tu(
          'p',
          'Chọn dụng cụ cần có và định lượng nguyên liệu cho một người.',
          'workflow-note',
        ),
        dung_cu_khung,
        ingredientArea,
        nguyen_lieu_cac_thao_tac,
        quote,
      );

      // Section 3: Thời gian, Độ khó & Cách chế biến
      const nau_nuong = tao_phan_tu('section', undefined, 'moderation-section');
      const nau_nuong_thong_tin = tao_phan_tu('div', undefined, 'proposal-cooking-meta');
      const [prepWrap, prepTime] = tao_truong(
        'Chuẩn bị (phút)',
        'input',
        'thoiGianChuanBi',
        parsed.prepTime || '',
        false,
      );
      prepTime.type = 'number';
      prepTime.min = '1';
      prepTime.placeholder = 'Ví dụ: 10';
      const [nau_khung, nau_thoi_gian] = tao_truong(
        'Nấu (phút)',
        'input',
        'thoiGianNau',
        parsed.cookTime || '',
        false,
      );
      nau_thoi_gian.type = 'number';
      nau_thoi_gian.min = '1';
      nau_thoi_gian.placeholder = 'Ví dụ: 15';
      const [chenh_lech_khung, difficulty] = tao_truong(
        'Độ khó',
        'select',
        'doKho',
        parsed.difficulty || '',
        false,
      );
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
      difficulty.value = parsed.difficulty || '';
      cai_dat_lua_chon(difficulty);
      nau_nuong_thong_tin.append(prepWrap, nau_khung, chenh_lech_khung);
      const dinh_duong_nhom = tao_phan_tu('div', undefined, 'dish-nutrition-fields');
      const [calo_khung, calo_o] = tao_truong(
        'Calo / khẩu phần (kcal)',
        'input',
        'calo',
        du_lieu?.calo != null ? String(du_lieu.calo) : '',
        false,
      );
      calo_o.type = 'number';
      calo_o.min = '0';
      calo_o.max = '10000';
      calo_o.step = '1';
      const [dam_khung, dam_o] = tao_truong(
        'Đạm (g)',
        'input',
        'dam',
        du_lieu?.dam != null ? String(du_lieu.dam) : '',
        false,
      );
      dam_o.type = 'number';
      dam_o.min = '0';
      dam_o.step = '0.1';
      const [tb_khung, tb_o] = tao_truong(
        'Tinh bột (g)',
        'input',
        'tinhBot',
        du_lieu?.tinhBot != null ? String(du_lieu.tinhBot) : '',
        false,
      );
      tb_o.type = 'number';
      tb_o.min = '0';
      tb_o.step = '0.1';
      const [beo_khung, beo_o] = tao_truong(
        'Chất béo (g)',
        'input',
        'chatBeo',
        du_lieu?.chatBeo != null ? String(du_lieu.chatBeo) : '',
        false,
      );
      beo_o.type = 'number';
      beo_o.min = '0';
      beo_o.step = '0.1';
      const [muc_tieu_khung, muc_tieu_o] = tao_truong(
        'Mục tiêu dinh dưỡng',
        'select',
        'mucTieuDinhDuong',
        du_lieu?.mucTieuDinhDuong || '',
        false,
      );
      for (const [gt, nh] of [
        ['', 'Chưa phân loại'],
        ['GIAM_CAN', 'Giảm cân'],
        ['TANG_CAN', 'Tăng cân'],
        ['CAN_BANG', 'Cân bằng'],
        ['HEALTHY', 'Healthy'],
      ]) {
        const opt = tao_phan_tu('option', nh);
        opt.value = gt;
        muc_tieu_o.append(opt);
      }
      muc_tieu_o.value = du_lieu?.mucTieuDinhDuong || '';
      cai_dat_lua_chon(muc_tieu_o);
      dinh_duong_nhom.append(calo_khung, dam_khung, tb_khung, beo_khung, muc_tieu_khung);
      const [meo_khung, nau_nuong_meo] = tao_truong(
        'Mẹo nấu ngon',
        'textarea',
        'meoNau',
        parsed.tip || '',
        false,
      );
      nau_nuong_meo.rows = 2;
      nau_nuong_meo.placeholder =
        'Ví dụ: Phi thơm tỏi trước khi cho rau vào, xào lửa lớn để giữ màu xanh…';
      const [huong_dan_khung, huong_dan] = tao_truong(
        'Các bước nấu chi tiết *',
        'textarea',
        'huongDanCheBien',
        parsed.instructions || du_lieu?.huongDanCheBien || '',
        true,
      );
      huong_dan.rows = 6;
      huong_dan.placeholder =
        'Ví dụ:\n1. Sơ chế nguyên liệu...\n2. Bắt chảo xào chín, nêm nếm vừa ăn...\n3. Trình bày ra đĩa thưởng thức.';
      nau_nuong.append(tao_phan_tu('h3', '3. Cách nấu món ăn *'), huong_dan_khung);

      // Section 4: Thêm chi tiết
      const chi_tiet_phan = tao_phan_tu('section', undefined, 'moderation-section');
      chi_tiet_phan.append(
        tao_phan_tu('h3', '4. Thêm chi tiết'),
        mon_an_anh_bo_tai_anh.element,
        nau_nuong_thong_tin,
        dinh_duong_nhom,
        mo_ta_khung,
        meo_khung,
      );
      let quoteTicket = 0,
        bo_hen_gio;
      function noi_dung_gui() {
        const anh_gia_tri = mon_an_anh_bo_tai_anh?.getImageValue();
        return {
          loaiMon: loai.value || null,
          tenMon: ten.value.trim(),
          loaiChayMan: che_do_an.value,
          huongDanCheBien: huong_dan.value.trim(),
          moTaNgan: shortDesc.value.trim(),
          thoiGianChuanBi: prepTime.value.trim() === '' ? null : Number(prepTime.value),
          thoiGianNau: nau_thoi_gian.value.trim() === '' ? null : Number(nau_thoi_gian.value),
          doKho: difficulty.value,
          meoNau: nau_nuong_meo.value.trim(),
          calo: calo_o.value.trim() === '' ? null : Number(calo_o.value),
          dam: dam_o.value.trim() === '' ? null : dam_o.value.trim(),
          tinhBot: tb_o.value.trim() === '' ? null : tb_o.value.trim(),
          chatBeo: beo_o.value.trim() === '' ? null : beo_o.value.trim(),
          mucTieuDinhDuong: muc_tieu_o.value || null,
          duongDanAnh: anh_gia_tri || null,
          buaAn: [...bua_an_khung.querySelectorAll('input:checked')].map((x) => x.value),
          dungCu: [...dung_cu_khung.querySelectorAll('input:checked')].map((x) => Number(x.value)),
          ingredients: cac_dong
            .filter((r) => r.el.isConnected)
            .map((r) => ({
              maNguyenLieu: r.ingredient.value,
              maDonVi: Number(r.unit.value),
              soLuong: r.quantity.value,
            })),
        };
      }
      function lich() {
        clearTimeout(bo_hen_gio);
        const thu_tu = ++quoteTicket;
        quote.textContent = 'Đang cập nhật dự toán…';
        bo_hen_gio = setTimeout(async () => {
          if (!bieu_mau.isConnected || thu_tu !== quoteTicket) return;
          const payload = noi_dung_gui();
          if (
            !payload.ingredients.length ||
            payload.ingredients.some(
              (i) => !i.maNguyenLieu || !i.maDonVi || !(Number(i.soLuong) > 0),
            )
          ) {
            quote.textContent = 'Nhập đủ nguyên liệu, đơn vị và số lượng để xem dự toán.';
            return;
          }
          try {
            const ket_qua = await trang.api('/quote', 'POST', {
              ...payload,
              duongDanAnh: null,
            });
            if (bieu_mau.isConnected && thu_tu === quoteTicket) {
              quote.textContent = `Dự toán: ${new Intl.NumberFormat('vi-VN').format(BigInt(ket_qua.tongDuKien))} VNĐ`;
            }
          } catch (loi) {
            if (bieu_mau.isConnected && thu_tu === quoteTicket) quote.textContent = loi.message;
          }
        }, 300);
      }
      const kiem_tra_cac_bua_an = nhom_bat_buoc(bua_an_khung, 'bữa ăn phù hợp'),
        kiem_tra_cac_dung_cu = nhom_bat_buoc(dung_cu_khung, 'dụng cụ'),
        kiem_tra_cac_nguyen_lieu = nhom_bat_buoc(ingredientArea, 'nguyên liệu');
      const cac_thao_tac = tao_phan_tu('div', undefined, 'editor-actions admin-form-actions flow-wizard-footer is-single-cta');
      const cancel = tao_nut('Hủy', async () => {
        if (!trang.dirty || (await xac_nhan_quan_tri('Bỏ các thay đổi chưa lưu?'))) {
          clearTimeout(bo_hen_gio);
          ++quoteTicket;
          da_luu_ban_nhap.clear();
          trang.dirty = false;
          trang.bo_soan_thao.replaceChildren();
        }
      });
      const gui = tao_phan_tu('button', 'Lưu món ăn', 'auth-primary');
      gui.type = 'submit';
      gui.hidden = true;
      const adminNext = tao_phan_tu('button', 'Tiếp tục', 'auth-primary');
      adminNext.type = 'button';
      cac_thao_tac.append(adminNext, gui);
      const danh_gia = tao_phan_tu('p');
      danh_gia.id = 'dish-error';
      danh_gia.setAttribute('role', 'alert');
      bieu_mau.classList.add('flow-wizard');
      const adminTopbar = tao_phan_tu('div', undefined, 'flow-wizard-topbar');
      adminTopbar.innerHTML = `<button type="button" class="wizard-icon-btn flow-back-icon" aria-label="Quay lại bước trước" hidden>←</button><div class="flow-wizard-track" role="progressbar" aria-valuemin="1" aria-valuemax="3" aria-valuenow="1" style="flex:1;height:12px;border-radius:999px;background:#e2e8f0;overflow:hidden;"><span class="flow-wizard-fill" style="display:block;width:33%;height:12px;border-radius:999px;background:linear-gradient(90deg,#e11d48,#cc010a);">&nbsp;</span></div><span class="flow-wizard-counter">Bước 1 / 3</span><button type="button" class="wizard-icon-btn flow-close-icon" aria-label="Đóng">×</button>`;
      const adminBack = adminTopbar.querySelector('.flow-back-icon');
      const adminClose = adminTopbar.querySelector('.flow-close-icon');
      adminClose.onclick = () => cancel.click();
      const adminStep3 = tao_phan_tu('div', undefined, 'flow-step');
      adminStep3.append(nau_nuong, chi_tiet_phan);
      const adminSteps = [overview, cac_nguyen_lieu_phan, adminStep3];
      const adminFill = adminTopbar.querySelector('.flow-wizard-fill');
      const adminTrack = adminTopbar.querySelector('.flow-wizard-track');
      const adminCounter = adminTopbar.querySelector('.flow-wizard-counter');
      let adminCurStep = 1;
      const setAdminStep = (idx, dir = 'next') => {
        adminCurStep = idx;
        danh_gia.textContent = '';
        adminSteps.forEach((sec, i) => {
          const on = i + 1 === adminCurStep;
          sec.hidden = !on;
          sec.classList.add('flow-step');
          sec.classList.remove('is-active', 'anim-next', 'anim-prev');
          if (on) sec.classList.add('is-active', dir === 'prev' ? 'anim-prev' : 'anim-next');
        });
        adminFill.style.width = `${Math.round((adminCurStep / adminSteps.length) * 100)}%`;
        adminTrack.setAttribute('aria-valuenow', String(adminCurStep));
        adminCounter.textContent = `Bước ${adminCurStep} / ${adminSteps.length}`;
        adminBack.hidden = adminCurStep === 1;
        adminNext.hidden = adminCurStep === adminSteps.length;
        gui.hidden = adminCurStep !== adminSteps.length;
      };
      adminBack.onclick = () => setAdminStep(Math.max(1, adminCurStep - 1), 'prev');
      adminNext.onclick = () => {
        if (adminCurStep === 1 && !ten.value.trim()) {
          danh_gia.textContent = 'Vui lòng nhập tên món ăn trước khi tiếp tục.';
          ten.focus();
          return;
        }
        setAdminStep(Math.min(adminSteps.length, adminCurStep + 1), 'next');
      };
      setAdminStep(1, 'next');
      bieu_mau.append(
        hero,
        adminTopbar,
        overview,
        cac_nguyen_lieu_phan,
        adminStep3,
        danh_gia,
        cac_thao_tac,
      );
      if (dang_cho?.extra?.rows !== undefined) {
        for (let i = 0; i < dang_cho.extra.rows; i++) them_dong(du_lieu?.ingredients[i]);
      } else if (du_lieu) {
        du_lieu.ingredients.forEach(them_dong);
      } else {
        them_dong();
      }
      bieu_mau_quan_tri(bieu_mau);
      bieu_mau.oninput = () => {
        trang.dirty = true;
        lich();
      };
      bieu_mau.onchange = () => {
        trang.dirty = true;
        lich();
      };
      trang.dirty = false;
      lich();
      if (du_lieu && dang_cho?.meta?.token) {
        if (du_lieu.token !== dang_cho.meta.token)
          danh_gia.textContent =
            'Dữ liệu đã thay đổi trong lúc bạn chỉnh sửa. Hệ thống sẽ kiểm tra lại khi lưu.';
        du_lieu.token = dang_cho.meta.token;
      }
      const da_luu_ban_nhap = gan_ban_nhap(bieu_mau, 'admin-dish-editor', {
        meta: {
          id: ma || null,
          token: du_lieu?.token || null,
        },
        extra: () => ({
          rows: cac_dong.filter((r) => r.el.isConnected).length,
        }),
      });
      bieu_mau.onsubmit = async (su_kien) => {
        su_kien.preventDefault();
        clearTimeout(bo_hen_gio);
        ++quoteTicket;
        const noi_dung = noi_dung_gui();
        if (du_lieu) noi_dung.expectedToken = du_lieu.token;
        const cac_nhom_hop_le = [
          kiem_tra_cac_bua_an(noi_dung.buaAn.length),
          kiem_tra_cac_dung_cu(noi_dung.dungCu.length),
          kiem_tra_cac_nguyen_lieu(noi_dung.ingredients.length),
        ].every(Boolean);
        if (!kiem_tra_truong(bieu_mau) || !cac_nhom_hop_le) return;
        const cac_o_nhap = [...bieu_mau.querySelectorAll('input,select,textarea,button')];
        cac_o_nhap.forEach((x) => {
          x.disabled = true;
        });
        gui.textContent = 'Đang lưu…';
        try {
          noi_dung.duongDanAnh = await luu_anh(noi_dung.duongDanAnh, trang.phien.csrfToken);
          const ket_qua = await trang.api(ma ? `/${ma}` : '', ma ? 'PUT' : 'POST', noi_dung);
          if (!bieu_mau.isConnected) return;
          da_luu_ban_nhap.clear();
          trang.dirty = false;
          trang.bo_soan_thao.replaceChildren();
          await trang.tai();
          thong_bao_quan_tri(ket_qua.message);
        } catch (loi) {
          if (bieu_mau.isConnected)
            danh_gia.textContent =
              loi.status === 0 || loi.status >= 500
                ? ma
                  ? 'Chưa thể lưu thay đổi. Vui lòng thử lại'
                  : 'Chưa thể lưu món ăn. Vui lòng thử lại.'
                : loi.message;
        } finally {
          cac_o_nhap.forEach((x) => {
            x.disabled = false;
          });
          gui.textContent = 'Lưu món ăn';
        }
      };
      trang.bo_soan_thao.scrollIntoView({
        block: 'start',
      });
      ten.focus();
    } catch (loi) {
      trang.trang_thai.textContent = loi.message;
    }
  };
}
function khoi_tao_quan_ly_mon_an(...tham_so) {
  return new TrangQuanLyMonAn(...tham_so).khoi_tao();
}
export { khoi_tao_quan_ly_mon_an };
