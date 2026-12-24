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
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import {
  cai_dat_kiem_tra_truong,
  kiem_tra_truong,
} from '../../dung_chung/bieu_mau/kiem_tra.js?v=20261224-hero-contrast-fix';
import { lay_anh_nguyen_lieu } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { tao_o_tai_anh_nguyen_lieu } from '../../dung_chung/hinh_anh/o_tai_anh.js?v=20261224-hero-contrast-fix';
import { luu_anh } from '../../dung_chung/hinh_anh/tai_anh.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
function gia_van_ban(gia_tri) {
  const [phan_nguyen, phan_le] = String(gia_tri).split('.');
  const tail = (phan_le || '').replace(/0+$/, '');
  return new Intl.NumberFormat('vi-VN').format(BigInt(phan_nguyen)) + (tail ? ',' + tail : '');
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangQuanLyNguyenLieu extends TrangCoSo {
  constructor(vung_chua, phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.vung_chua = vung_chua;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.vung_chua.innerHTML = `
    <section class="card catalog-toolbar admin-catalog-toolbar">
      <header class="admin-page-header admin-page-title-wrap">
        <h1>Quản lý nguyên liệu</h1>
      </header>
      <div class="admin-toolbar-controls">
        <form id="ingredient-search" class="admin-catalog-search">
          <div class="search-input-box">
            <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7"></circle>
              <path d="m21 21-4.35-4.35"></path>
            </svg>
            <input name="q" type="search" placeholder="Tìm nguyên liệu…" aria-label="Tìm tên nguyên liệu">
            <button type="submit" class="catalog-search-btn">
              <svg class="btn-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <circle cx="11" cy="11" r="7"></circle>
                <path d="m21 21-4.35-4.35"></path>
              </svg>
              <span>Tìm kiếm</span>
            </button>
          </div>
          <div class="admin-filter-wrap">
            <select name="group" aria-label="Nhóm nguyên liệu" class="admin-state-select">
              <option value="">Tất cả nhóm</option>
            </select>
            <select name="state" aria-label="Trạng thái" class="admin-state-select">
              <option value="">Tất cả trạng thái</option>
              <option value="DANG_SU_DUNG">Đang sử dụng</option>
              <option value="NGUNG_SU_DUNG">Ngừng sử dụng</option>
            </select>
          </div>
        </form>
        <button type="button" id="ingredient-create" class="auth-primary">Thêm nguyên liệu</button>
      </div>
      <div class="admin-bulk-bar">
        <a id="ingredient-export" class="auth-secondary" href="/api/admin/ingredients/export" title="Tải danh sách nguyên liệu dạng Excel" download="nguyen-lieu-comi.xlsx">Xuất nguyên liệu</a>
        <button type="button" id="ingredient-bulk-import" class="auth-secondary">Nhập bản cập nhật</button>
        <button type="button" id="ingredient-bulk-price" class="auth-secondary">Điều chỉnh giá (%)</button>
        <button type="button" id="ingredient-price-reports" class="auth-secondary">Báo giá chợ từ SV</button>
      </div>
      <p role="status" id="ingredient-status"></p>
      <div id="ingredient-list"></div>
    </section>
    <div id="ingredient-editor"></div>
  `;
    trang.trang_thai = trang.vung_chua.querySelector('#ingredient-status');
    cai_dat_lua_chon(trang.vung_chua.querySelector('select[name=group]'));
    cai_dat_lua_chon(trang.vung_chua.querySelector('select[name=state]'));
    trang.danh_sach = trang.vung_chua.querySelector('#ingredient-list');
    trang.bo_soan_thao = trang.vung_chua.querySelector('#ingredient-editor');
    trang.thong_tin = undefined;
    trang.phien = undefined;
    trang.tim_kiem_thu_tu = 0;
    trang.bo_soan_thao_thu_tu = 0;
    trang.dirty = false;
    trang.saving = false;
    trang.tuy_chon = (o_chon, cac_dong, khoa, nhan, da_chon) => {
      for (const dong of cac_dong) {
        const o = new Option(dong[nhan], dong[khoa]);
        o.selected = dong[khoa] === da_chon;
        o_chon.add(o);
      }
    };
    trang.tao_nut = (cha, van_ban, fn) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'auth-secondary';
      b.textContent = van_ban;
      b.onclick = fn;
      cha.append(b);
      return b;
    };
    trang.vung_chua.querySelector('#ingredient-bulk-price').onclick = () =>
      trang.mo_dieu_chinh_gia_hang_loat();
    trang.vung_chua.querySelector('#ingredient-price-reports').onclick = () =>
      trang.mo_bao_gia_thi_truong();
    trang.vung_chua.querySelector('#ingredient-search').onsubmit = (su_kien) => {
      su_kien.preventDefault();
      trang.tai();
    };
    trang.vung_chua.querySelector('#ingredient-create').onclick = () => trang.chinh_sua();
    trang.vung_chua.querySelector('#ingredient-bulk-import').onclick = () =>
      mo_nhap_hang_loat({
        root: trang.vung_chua,
        title: 'Nhập nguyên liệu từ Excel / CSV',
        hint: 'Có Mã nguyên liệu: cập nhật nguyên liệu cũ. Để trống Mã nguyên liệu: thêm nguyên liệu mới (các dòng quy đổi cùng loại để chung Tên nguyên liệu).',
        csrf: trang.phien?.csrfToken,
        mapRow: (r) => {
          const goc_ma = String(r.maNguyenLieu || '').trim();
          if (goc_ma) {
            return {
              maNguyenLieu: goc_ma,
              tenNguyenLieu: r.tenNguyenLieu || undefined,
              maNhom: r.maNhom ? Number(r.maNhom) : undefined,
              tenNhom: r.tenNhom || undefined,
              maDonViChuan: r.maDonViChuan ? Number(r.maDonViChuan) : undefined,
              donViChuan: r.donViChuan || undefined,
              maDonViTinhGia: r.maDonViTinhGia ? Number(r.maDonViTinhGia) : undefined,
              donViTinhGia: r.donViTinhGia || undefined,
              giaThamChieu: r.giaThamChieu !== '' ? r.giaThamChieu : undefined,
              trangThai: r.trangThai || undefined,
              quyDoi_maDonVi: r.quyDoi_maDonVi ? Number(r.quyDoi_maDonVi) : undefined,
              quyDoi_kyHieu: r.quyDoi_kyHieu || undefined,
              quyDoi_heSo: r.quyDoi_heSo !== '' ? r.quyDoi_heSo : undefined,
            };
          }
          const ten = String(r.tenNguyenLieu || '').trim();
          if (!ten) return null;
          return {
            maNguyenLieu: null,
            tenNguyenLieu: ten,
            maNhom: r.maNhom ? Number(r.maNhom) : undefined,
            tenNhom: r.tenNhom || undefined,
            maDonViChuan: r.maDonViChuan ? Number(r.maDonViChuan) : undefined,
            donViChuan: r.donViChuan || undefined,
            maDonViTinhGia: r.maDonViTinhGia ? Number(r.maDonViTinhGia) : undefined,
            donViTinhGia: r.donViTinhGia || undefined,
            giaThamChieu: r.giaThamChieu !== '' ? r.giaThamChieu : undefined,
            trangThai: r.trangThai || undefined,
            quyDoi_maDonVi: r.quyDoi_maDonVi ? Number(r.quyDoi_maDonVi) : undefined,
            quyDoi_kyHieu: r.quyDoi_kyHieu || undefined,
            quyDoi_heSo: r.quyDoi_heSo !== '' ? r.quyDoi_heSo : undefined,
          };
        },
        onSubmit: async (cac_dong, cap_nhat_tien_do) => {
          const cac_ma = [
            ...new Set(
              cac_dong
                .filter((dong) => dong.maNguyenLieu && dong.trangThai === 'NGUNG_SU_DUNG')
                .map((dong) => dong.maNguyenLieu),
            ),
          ];
          const impacts = [];
          for (let offset = 0; offset < cac_ma.length; offset += 8) {
            const cac_ket_qua = await Promise.all(
              cac_ma
                .slice(offset, offset + 8)
                .map((ma) =>
                  yeu_cau_du_lieu(`/admin/ingredients/${encodeURIComponent(ma)}/impact`),
                ),
            );
            impacts.push(
              ...cac_ket_qua.filter((ket_qua) => ket_qua.ingredient.trangThai === 'DANG_SU_DUNG'),
            );
          }
          if (impacts.length) {
            const cac_cong_thuc = new Map();
            for (const impact of impacts) {
              for (const cong_thuc of impact.recipes) {
                if (
                  cong_thuc.trangThai === 'CONG_KHAI' &&
                  cong_thuc.trangThaiPhienBan === 'HIEU_LUC'
                ) {
                  cac_cong_thuc.set(cong_thuc.maMon, cong_thuc.tenMon);
                }
              }
            }
            const sample = [...cac_cong_thuc.values()].slice(0, 8);
            const tom_tat = cac_cong_thuc.size
              ? `${cac_cong_thuc.size} món công khai có công thức đang dùng các nguyên liệu này và có thể không còn được đề xuất.`
              : 'Các nguyên liệu này chưa được dùng trong công thức hiện hành của món công khai.';
            const accepted = await xac_nhan_quan_tri(
              [
                `File CSV yêu cầu ngừng sử dụng ${impacts.length} nguyên liệu.`,
                tom_tat,
                ...sample,
                ...(cac_cong_thuc.size > sample.length
                  ? [`Và ${cac_cong_thuc.size - sample.length} món khác.`]
                  : []),
              ].join('\n'),
              {
                title: 'Kiểm tra ảnh hưởng trước khi cập nhật',
                accept: 'Xác nhận cập nhật CSV',
              },
            );
            if (!accepted) return false;
          }
          if (!trang.vung_chua.isConnected) return false;
          const cap_nhat_groups = new Map();
          const them_moi = [];
          for (const dong of cac_dong) {
            if (dong.maNguyenLieu) {
              if (!cap_nhat_groups.has(dong.maNguyenLieu))
                cap_nhat_groups.set(dong.maNguyenLieu, []);
              cap_nhat_groups.get(dong.maNguyenLieu).push(dong);
            } else {
              them_moi.push(dong);
            }
          }
          const ingGroups = [...cap_nhat_groups.values()];
          let totalUpdated = 0;
          let totalCreated = 0;
          let totalSkipped = 0;
          for (let i = 0; i < ingGroups.length; i += 50) {
            const batchGroups = ingGroups.slice(i, i + 50);
            const batchRows = batchGroups.flat();
            cap_nhat_tien_do?.(
              `Đang kiểm tra & cập nhật ${Math.min(i + batchGroups.length, ingGroups.length)} / ${ingGroups.length} nguyên liệu…`,
            );
            const phan_hoi = await yeu_cau_du_lieu('/admin/ingredients/bulk-import', {
              method: 'POST',
              body: { rows: batchRows },
              csrf: trang.phien.csrfToken,
            });
            totalUpdated += phan_hoi.updated || 0;
            totalSkipped += phan_hoi.skipped || 0;
          }
          if (them_moi.length) {
            const phan_hoi = await yeu_cau_du_lieu('/admin/ingredients/bulk-import', {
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
              ? `Đã thêm ${totalCreated} nguyên liệu mới, cập nhật ${totalUpdated} nguyên liệu (bỏ qua ${totalSkipped} mục).`
              : totalCreated
                ? `Đã thêm ${totalCreated} nguyên liệu mới vào kho.`
                : `Đã cập nhật ${totalUpdated} nguyên liệu (bỏ qua ${totalSkipped} mục).`;
          thong_bao_quan_tri(msg);
        },
      });
    try {
      [trang.thong_tin, trang.phien] = await Promise.all([
        yeu_cau_du_lieu('/admin/ingredients/meta'),
        trang.phien_da_xac_minh ?? yeu_cau_xac_thuc('me'),
      ]);
      if (!trang.vung_chua.isConnected) return;
      trang.tuy_chon(
        trang.vung_chua.querySelector('[name="group"]'),
        trang.thong_tin.groups,
        'maNhom',
        'tenNhom',
      );
      gan_ban_nhap(trang.vung_chua.querySelector('#ingredient-search'), 'admin-ingredient-search');
      await trang.tai();
      const dang_cho = ban_nhap('admin-ingredient-editor').read();
      if (dang_cho && !trang.bo_soan_thao.querySelector('form'))
        await trang.chinh_sua(dang_cho.meta.id || undefined);
    } catch (e) {
      trang.trang_thai.textContent = e.message;
      trang.tao_nut(trang.vung_chua, 'Thử lại', () =>
        khoi_tao_quan_ly_nguyen_lieu(trang.vung_chua),
      );
    }
  }
  tai = async () => {
    const trang = this;
    const ticket = ++trang.tim_kiem_thu_tu;
    trang.trang_thai.textContent = 'Đang tải…';
    trang.danh_sach.replaceChildren();
    try {
      const tham_so = new URLSearchParams(
        new FormData(trang.vung_chua.querySelector('#ingredient-search')),
      );
      for (const [k, v] of [...tham_so]) if (!v) tham_so.delete(k);
      const cac_dong = await yeu_cau_du_lieu('/admin/ingredients?' + tham_so);
      if (!trang.vung_chua.isConnected || ticket !== trang.tim_kiem_thu_tu) return;
      trang.danh_sach.replaceChildren();
      trang.trang_thai.textContent = cac_dong.length
        ? `${cac_dong.length} nguyên liệu`
        : 'Không có nguyên liệu phù hợp.';
      phan_trang_quan_tri(trang.danh_sach, cac_dong, (dong) => {
        const the = document.createElement('section');
        the.className = 'card catalog-dish admin-dish-card admin-ingredient-card';
        const groupObj = trang.thong_tin.groups.find((g) => g.maNhom === dong.maNhom);
        const nhom_ten = groupObj?.tenNhom ?? 'Nguyên liệu';
        const anh_dia_chi = lay_anh_nguyen_lieu(
          dong.tenNguyenLieu,
          nhom_ten,
          dong.duongDanAnh || '',
        );
        const don_vi = (ma) => trang.thong_tin.units.find((u) => u.maDonVi === ma)?.kyHieu ?? '';
        const chuan_don_vi = don_vi(dong.maDonViChuan) || 'g';
        const tinh_gia_don_vi = don_vi(dong.maDonViTinhGia) || chuan_don_vi;
        const priceDisplay =
          dong.giaThamChieu === null
            ? 'Chưa có'
            : `${gia_van_ban(dong.giaThamChieu)} VNĐ/${tinh_gia_don_vi}`;
        const la_dang_chon = dong.trangThai === 'DANG_SU_DUNG';

        // 1. Photo Wrap with Real Raw Ingredient Image & Clean Status Badge
        const anh_khung = document.createElement('div');
        anh_khung.className = 'dish-photo-wrap admin-dish-photo-wrap ingredient-photo-wrap';
        const anh = document.createElement('img');
        anh.className = 'dish-photo admin-dish-photo ingredient-photo';
        anh.src = anh_dia_chi;
        anh.alt = dong.tenNguyenLieu;
        anh.loading = 'lazy';
        const trang_thai_nhan = document.createElement('span');
        trang_thai_nhan.className = `admin-state ingredient-status-badge ${la_dang_chon ? 'state-active is-active' : 'state-stopped is-stopped'}`;
        trang_thai_nhan.textContent = la_dang_chon ? 'Đang sử dụng' : 'Ngừng sử dụng';
        anh_khung.append(anh, trang_thai_nhan);

        // 2. Card Body (Cohesive Comi Admin Design)
        const noi_dung = document.createElement('div');
        noi_dung.className = 'dish-card-body admin-dish-info ingredient-card-body';
        const tieu_de_dong = document.createElement('div');
        tieu_de_dong.className = 'dish-title-row ingredient-title-row';
        const ten_phan_tu = document.createElement('h2');
        ten_phan_tu.className = 'ingredient-name';
        const capitalizedName =
          dong.tenNguyenLieu.charAt(0).toUpperCase() + dong.tenNguyenLieu.slice(1);
        ten_phan_tu.textContent = capitalizedName;
        ten_phan_tu.title = capitalizedName;
        const codeEl = document.createElement('span');
        codeEl.className = 'ingredient-code';
        codeEl.textContent = dong.maNguyenLieu;
        tieu_de_dong.append(ten_phan_tu, codeEl);
        const nhom_dong = document.createElement('div');
        nhom_dong.className = 'ingredient-meta-row';
        nhom_dong.innerHTML = `Nhóm: <span class="ingredient-group-badge">${thoat_html(nhom_ten)}</span>`;
        const don_vi_dong = document.createElement('div');
        don_vi_dong.className = 'ingredient-meta-row';
        don_vi_dong.innerHTML = `Đơn vị chuẩn: <strong>${thoat_html(chuan_don_vi)}</strong>`;
        const gia_dong = document.createElement('div');
        gia_dong.className = 'ingredient-price-row';
        gia_dong.innerHTML = `Giá tham chiếu: <span class="ingredient-fact-value price">${thoat_html(priceDisplay)}</span>`;
        const cac_thao_tac = document.createElement('div');
        cac_thao_tac.className = 'admin-card-actions ingredient-actions';
        const editBtn = trang.tao_nut(cac_thao_tac, 'Cập nhật', () =>
          trang.chinh_sua(dong.maNguyenLieu),
        );
        editBtn.className = 'auth-secondary ingredient-edit-btn';
        if (la_dang_chon) {
          const stopBtn = trang.tao_nut(cac_thao_tac, 'Ngừng sử dụng', () =>
            trang.ngung_su_dung(dong.maNguyenLieu),
          );
          stopBtn.className = 'auth-secondary ingredient-stop-btn';
        }
        noi_dung.append(tieu_de_dong, nhom_dong, don_vi_dong, gia_dong, cac_thao_tac);
        the.append(anh_khung, noi_dung);
        trang.danh_sach.append(the);
      });
    } catch (e) {
      if (ticket === trang.tim_kiem_thu_tu) trang.trang_thai.textContent = e.message;
    }
  };
  chinh_sua = async (ma) => {
    const trang = this;
    if (trang.saving) return;
    const yeu_cau = ++trang.bo_soan_thao_thu_tu;
    if (trang.dirty && !(await xac_nhan_quan_tri('Bỏ các thay đổi chưa lưu?'))) return;
    if (!trang.vung_chua.isConnected || yeu_cau !== trang.bo_soan_thao_thu_tu || trang.saving)
      return;
    try {
      const prior = ban_nhap('admin-ingredient-editor').read(),
        dang_cho = prior?.meta?.id === (ma || null) ? prior : null;
      if (!dang_cho) ban_nhap('admin-ingredient-editor').clear();
      const dong = ma ? await yeu_cau_du_lieu(`/admin/ingredients/${ma}`) : null;
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.bo_soan_thao_thu_tu || trang.saving)
        return;
      trang.bo_soan_thao.innerHTML =
        '<h2></h2><form class="proposal-form"><label>Tên nguyên liệu<input name="tenNguyenLieu" required maxlength="200"></label><label>Nhóm<select name="maNhom" required></select></label><label>Đơn vị chuẩn để quy đổi<select name="maDonViChuan" required></select></label><label>Đơn vị tính giá<select name="maDonViTinhGia" required></select></label><label>Giá tham chiếu (VND)<input name="giaThamChieu" type="number" min="0.01" step="0.01" required></label><p class="workflow-note"><strong>Quy đổi theo từng nguyên liệu.</strong> Nhập số đơn vị chuẩn tương đương. Ví dụ, nếu riêng nguyên liệu này có 1 bó ≈ 300 g, chọn bó và nhập 300.</p><div id="ingredient-factors"></div><button type="button" id="add-factor" class="auth-secondary">Thêm quy đổi</button><p role="alert"></p><button class="auth-primary">Lưu nguyên liệu</button><button type="button" id="cancel-ingredient" class="auth-secondary">Hủy</button></form>';
      trang.bo_soan_thao.querySelector('h2').textContent = dong
        ? `Cập nhật ${dong.maNguyenLieu}`
        : 'Thêm nguyên liệu';
      const bieu_mau = trang.bo_soan_thao.querySelector('form');
      cai_dat_kiem_tra_truong(bieu_mau);
      const nhom_ten = dong?.maNhom
        ? trang.thong_tin.groups.find((g) => g.maNhom === dong.maNhom)?.tenNhom
        : '';
      const legacyPhoto = dong ? lay_anh_nguyen_lieu(dong.tenNguyenLieu, nhom_ten) : null;
      const anh_bo_tai_anh = tao_o_tai_anh_nguyen_lieu({
        labelText: 'Ảnh nguyên liệu',
        subText: 'Tải ảnh thực tế của nguyên liệu hoặc hiển thị theo kho ảnh Comi',
        initialUrl: legacyPhoto?.startsWith('data:')
          ? legacyPhoto
          : dong?.duongDanAnh || legacyPhoto,
        getName: () => bieu_mau.elements.tenNguyenLieu?.value || '',
        getGroup: () => bieu_mau.elements.maNhom?.selectedOptions[0]?.textContent || '',
        onPhotoChange: () => {
          trang.dirty = true;
        },
      });
      bieu_mau.prepend(anh_bo_tai_anh.element);
      bieu_mau.elements.tenNguyenLieu.addEventListener('input', () =>
        anh_bo_tai_anh.syncFromCatalog(),
      );
      bieu_mau.elements.maNhom.addEventListener('change', () => anh_bo_tai_anh.syncFromCatalog());
      trang.tuy_chon(
        bieu_mau.elements.maNhom,
        trang.thong_tin.groups,
        'maNhom',
        'tenNhom',
        dong?.maNhom,
      );
      for (const k of ['maDonViChuan', 'maDonViTinhGia'])
        trang.tuy_chon(bieu_mau.elements[k], trang.thong_tin.units, 'maDonVi', 'kyHieu', dong?.[k]);
      cai_dat_lua_chon(bieu_mau.elements.maNhom);
      cai_dat_lua_chon(bieu_mau.elements.maDonViChuan);
      cai_dat_lua_chon(bieu_mau.elements.maDonViTinhGia);
      for (const k of ['tenNguyenLieu', 'giaThamChieu'])
        bieu_mau.elements[k].value = dong?.[k] ?? '';
      const gia_nhan = bieu_mau.elements.giaThamChieu.closest('label');
      const gia_goi_y = document.createElement('small');
      gia_goi_y.className = 'auth-copy';
      gia_nhan.append(gia_goi_y);
      function dong_bo_goi_y_don_vi() {
        const base = bieu_mau.elements.maDonViChuan.selectedOptions[0]?.textContent || '';
        const priced = bieu_mau.elements.maDonViTinhGia.selectedOptions[0]?.textContent || '';
        gia_nhan.firstChild.textContent = `Giá cho 1 ${priced} (VNĐ)`;
        gia_goi_y.textContent = `Nhập số tiền cho 1 ${priced}.`;
        bieu_mau.querySelectorAll('.ingredient-factor-base').forEach((phan_tu) => {
          phan_tu.textContent = base;
        });
      }
      bieu_mau.addEventListener('change', dong_bo_goi_y_don_vi);
      bieu_mau.addEventListener('input', dong_bo_goi_y_don_vi);
      function them_he_so(gia_tri) {
        const line = document.createElement('div');
        line.className = 'ingredient-factor ingredient-equation';
        const mot = document.createElement('span');
        mot.textContent = '1';
        const don_vi = document.createElement('select');
        don_vi.title = 'Đơn vị cần quy đổi';
        trang.tuy_chon(don_vi, trang.thong_tin.units, 'maDonVi', 'kyHieu', gia_tri?.maDonVi);
        cai_dat_lua_chon(don_vi);
        const he_so = document.createElement('input');
        he_so.type = 'number';
        he_so.min = '0.000001';
        he_so.step = '0.000001';
        he_so.required = true;
        he_so.setAttribute('aria-label', 'Hệ số quy đổi');
        he_so.value = gia_tri?.heSoQuyDoi ?? '';
        const equals = document.createElement('span');
        equals.textContent = '≈';
        const base = document.createElement('span');
        base.className = 'ingredient-factor-base';
        line.append(mot, don_vi, equals, he_so, base);
        trang.bo_soan_thao.querySelector('#ingredient-factors').append(line);
        dong_bo_goi_y_don_vi();
      }
      if (dang_cho?.extra?.rows !== undefined) {
        for (let i = 0; i < dang_cho.extra.rows; i++) them_he_so(dong?.factors[i]);
      } else dong?.factors.forEach(them_he_so);
      trang.bo_soan_thao.querySelector('#add-factor').onclick = () => {
        them_he_so();
        trang.dirty = true;
      };
      dong_bo_goi_y_don_vi();
      bieu_mau_quan_tri(bieu_mau);
      trang.dirty = false;
      bieu_mau.oninput = () => {
        trang.dirty = true;
      };
      if (dong && dang_cho?.meta?.token) dong.token = dang_cho.meta.token;
      const da_luu_ban_nhap = gan_ban_nhap(bieu_mau, 'admin-ingredient-editor', {
        meta: {
          id: ma || null,
          token: dong?.token || null,
        },
        extra: () => ({
          rows: bieu_mau.querySelectorAll('.ingredient-factor').length,
        }),
      });
      trang.bo_soan_thao.querySelector('#cancel-ingredient').onclick = async () => {
        if (!trang.dirty || (await xac_nhan_quan_tri('Bỏ các thay đổi chưa lưu?'))) {
          da_luu_ban_nhap.clear();
          trang.bo_soan_thao.replaceChildren();
          ++trang.bo_soan_thao_thu_tu;
          trang.dirty = false;
        }
      };
      bieu_mau.onsubmit = async (su_kien) => {
        su_kien.preventDefault();
        if (trang.saving || !kiem_tra_truong(bieu_mau)) return;
        trang.saving = true;
        ++trang.bo_soan_thao_thu_tu;
        const gui = bieu_mau.querySelector('button.auth-primary');
        const cac_o_nhap = [...bieu_mau.querySelectorAll('input,select,button')];
        const noi_dung = Object.fromEntries(new FormData(bieu_mau));
        cac_o_nhap.forEach((phan_tu) => {
          phan_tu.disabled = true;
        });
        gui.textContent = 'Đang lưu…';
        for (const k of ['maNhom', 'maDonViChuan', 'maDonViTinhGia'])
          noi_dung[k] = Number(noi_dung[k]);
        noi_dung.factors = [...bieu_mau.querySelectorAll('.ingredient-factor')].map((line) => ({
          maDonVi: Number(line.querySelector('select').value),
          heSoQuyDoi: line.querySelector('input').value,
        }));
        if (dong) noi_dung.expectedToken = dong.token;
        try {
          const anh = anh_bo_tai_anh.getImageValue();
          noi_dung.duongDanAnh = await luu_anh(anh, trang.phien.csrfToken);
          await yeu_cau_du_lieu('/admin/ingredients' + (ma ? `/${ma}` : ''), {
            method: ma ? 'PUT' : 'POST',
            body: noi_dung,
            csrf: trang.phien.csrfToken,
          });
          da_luu_ban_nhap.clear();
          trang.dirty = false;
          trang.bo_soan_thao.replaceChildren();
          await trang.tai();
          const thong_bao = ma ? 'Cập nhật nguyên liệu thành công' : 'Thêm nguyên liệu thành công';
          thong_bao_quan_tri(thong_bao);
        } catch (e) {
          bieu_mau.querySelector('[role="alert"]').textContent =
            e.status === 0 || e.status >= 500
              ? 'Chưa thể lưu thay đổi. Vui lòng thử lại'
              : e.message;
        } finally {
          trang.saving = false;
          cac_o_nhap.forEach((phan_tu) => {
            phan_tu.disabled = false;
          });
          gui.textContent = 'Lưu nguyên liệu';
        }
      };
      trang.bo_soan_thao.scrollIntoView({
        block: 'start',
      });
      bieu_mau.elements.tenNguyenLieu.focus();
    } catch (e) {
      if (trang.vung_chua.isConnected && yeu_cau === trang.bo_soan_thao_thu_tu)
        trang.trang_thai.textContent = e.message;
    }
  };
  ngung_su_dung = async (ma) => {
    const trang = this;
    try {
      const impact = await yeu_cau_du_lieu(`/admin/ingredients/${ma}/impact`);
      const cac_cong_thuc = impact.recipes.map((r) => `${r.tenMon}`).join('\n');
      if (
        !(await xac_nhan_quan_tri(
          `Ngừng sử dụng ${impact.ingredient.maNguyenLieu}?\nCác món chứa nguyên liệu này sẽ không được đề xuất cho đến khi cập nhật công thức.\n${cac_cong_thuc || 'Chưa được sử dụng trong công thức.'}`,
        ))
      )
        return;
      await yeu_cau_du_lieu(`/admin/ingredients/${ma}/stop`, {
        method: 'POST',
        body: {
          expectedToken: impact.ingredient.token,
        },
        csrf: trang.phien.csrfToken,
      });
      await trang.tai();
      thong_bao_quan_tri('Ngừng sử dụng nguyên liệu thành công');
    } catch (e) {
      trang.trang_thai.textContent = e.message;
    }
  };
  mo_dieu_chinh_gia_hang_loat = () => {
    const trang = this;
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog';
    const groups = trang.thong_tin?.groups || [];
    dlg.innerHTML = `<form>
      <h2>Điều chỉnh giá hàng loạt (%)</h2>
      <p class="auth-copy">Tăng hoặc giảm nhanh giá tham chiếu theo nhóm nguyên liệu (mọi thay đổi đều lưu vào lịch sử giá).</p>
      <label>Nhóm nguyên liệu
        <select name="maNhom">
          <option value="">Tất cả nguyên liệu đang sử dụng</option>
          ${groups.map((g) => `<option value="${thoat_html(g.maNhom)}">${thoat_html(g.tenNhom)}</option>`).join('')}
        </select>
      </label>
      <label>Phần trăm điều chỉnh (-50 đến +100, vd: 10 hoặc -15)
        <input type="number" name="phanTram" min="-50" max="100" step="1" required placeholder="10">
      </label>
      <label>Lý do (tùy chọn)
        <input type="text" name="lyDo" maxlength="200" placeholder="Ví dụ: Giá rau củ tăng mùa mưa">
      </label>
      <p role="alert" class="editor-error"></p>
      <div class="profile-dialog-actions">
        <button type="button" class="auth-secondary" data-close>Hủy</button>
        <button type="submit" class="auth-primary">Áp dụng điều chỉnh</button>
      </div>
    </form>`;
    trang.vung_chua.append(dlg);
    dlg.onclose = () => dlg.remove();
    dlg.querySelector('[data-close]').onclick = () => dlg.close();
    sap_xep_hop_thoai(dlg, { size: 'compact' });
    const form = dlg.querySelector('form');
    form.onsubmit = async (e) => {
      e.preventDefault();
      const errEl = form.querySelector('[role="alert"]');
      const submitBtn = form.querySelector('button[type="submit"]');
      errEl.textContent = '';
      if (submitBtn) submitBtn.disabled = true;
      try {
        const res = await yeu_cau_du_lieu('/admin/ingredients/bulk-price', {
          method: 'POST',
          csrf: trang.phien.csrfToken,
          body: {
            phanTram: Number(form.phanTram.value),
            maNhom: form.maNhom.value ? Number(form.maNhom.value) : null,
            lyDo: form.lyDo.value.trim() || null,
          },
        });
        if (!dlg.isConnected) return;
        dlg.close();
        await trang.tai();
        thong_bao_quan_tri(res.message);
      } catch (err) {
        if (errEl.isConnected) errEl.textContent = err.message;
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    };
    dlg.showModal();
  };
  mo_bao_gia_thi_truong = async () => {
    const trang = this;
    const dlg = document.createElement('dialog');
    dlg.className = 'profile-dialog';
    dlg.innerHTML = `
      <h2>Báo giá chợ thực tế từ sinh viên</h2>
      <p id="pr-status" class="auth-copy" role="status">Đang tải…</p>
      <div id="pr-list" class="personal-price-list"></div>
      <div class="profile-dialog-actions">
        <button type="button" class="auth-secondary" data-close>Đóng</button>
      </div>
    `;
    trang.vung_chua.append(dlg);
    dlg.onclose = () => dlg.remove();
    dlg.querySelector('[data-close]').onclick = () => dlg.close();
    sap_xep_hop_thoai(dlg);
    const statusEl = dlg.querySelector('#pr-status');
    const listEl = dlg.querySelector('#pr-list');
    const fmt = (v) => new Intl.NumberFormat('vi-VN').format(Number(v || 0));
    const loadReports = async () => {
      try {
        const data = await yeu_cau_du_lieu('/admin/ingredients/price-reports?state=CHO_DUYET');
        if (!dlg.isConnected) return;
        const items = data.items || [];
        statusEl.textContent = items.length
          ? `Có ${items.length} báo giá đang chờ duyệt.`
          : 'Hiện chưa có báo giá chợ nào đang chờ duyệt.';
        listEl.replaceChildren();
        for (const r of items) {
          const row = document.createElement('div');
          row.className = 'personal-price-row';
          row.innerHTML = `
            <div class="pp-info">
              <strong>${thoat_html(r.tenNguyenLieu)}</strong>
              <span class="auth-copy">Hiện tại: ${thoat_html(fmt(r.giaHienTai))}đ/${thoat_html(r.donViTinhGia)} → Đề xuất: <strong>${thoat_html(fmt(r.giaDeXuat))}đ/${thoat_html(r.donViTinhGia)}</strong></span>
              <span class="auth-copy">Người gửi: ${thoat_html(r.nguoiGui)}${r.khuVuc ? ` · Khu vực: ${thoat_html(r.khuVuc)}` : ''}</span>
            </div>
            <div class="pp-controls">
              <button type="button" class="auth-primary" data-ok>Duyệt &amp; Cập nhật</button>
              <button type="button" class="auth-secondary" data-no>Từ chối</button>
            </div>
          `;
          const okBtn = row.querySelector('[data-ok]');
          const noBtn = row.querySelector('[data-no]');
          const review = async (ok) => {
            okBtn.disabled = true;
            noBtn.disabled = true;
            try {
              const res = await yeu_cau_du_lieu(
                `/admin/ingredients/price-reports/${r.maBaoGia}/review`,
                {
                  method: 'POST',
                  csrf: trang.phien.csrfToken,
                  body: { chapNhan: ok },
                },
              );
              thong_bao_quan_tri(res.message);
              await loadReports();
              if (ok) await trang.tai();
            } catch (err) {
              if (statusEl.isConnected) statusEl.textContent = err.message;
              okBtn.disabled = false;
              noBtn.disabled = false;
            }
          };
          okBtn.onclick = () => review(true);
          noBtn.onclick = () => review(false);
          listEl.append(row);
        }
      } catch (err) {
        statusEl.textContent = err.message;
      }
    };
    dlg.showModal();
    await loadReports();
  };
}
function khoi_tao_quan_ly_nguyen_lieu(...tham_so) {
  return new TrangQuanLyNguyenLieu(...tham_so).khoi_tao();
}
export { khoi_tao_quan_ly_nguyen_lieu };
