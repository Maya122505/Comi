import {
  xac_nhan_quan_tri,
  bieu_mau_quan_tri,
  sap_xep_hop_thoai,
  thong_bao_quan_tri,
  cai_dat_lua_chon,
  phan_trang_quan_tri,
} from '../dung_chung/giao_dien.js?v=20261224-hero-contrast-fix';
import {
  gui_kem_phien,
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { ban_nhap, gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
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
import { hien_noi_dung_cong_thuc } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { mo_nhap_excel } from '../dung_chung/nhap_tep.js?v=20261224-hero-contrast-fix';
import { doc_huong_dan_nau } from '../../sinh_vien/de_xuat_mon/trang.js?v=20261224-hero-contrast-fix';
import { luu_anh } from '../../dung_chung/hinh_anh/tai_anh.js?v=20261224-hero-contrast-fix';
import { tao_phan_tu } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const bua_an_cac_ten = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
function tao_nut(van_ban, hanh_dong, primary = false) {
  const phan_tu = tao_phan_tu('button', van_ban, primary ? 'auth-primary' : 'auth-secondary');
  phan_tu.type = 'button';
  phan_tu.onclick = hanh_dong;
  return phan_tu;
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
function tao_truong(van_ban, the, ten, gia_tri = '', bat_buoc = true) {
  const nhan = tao_phan_tu('label', van_ban);
  const phan_tu = document.createElement(the);
  phan_tu.name = ten;
  phan_tu.required = Boolean(bat_buoc);
  if (the === 'input') phan_tu.type = 'text';
  phan_tu.value = gia_tri;
  nhan.append(phan_tu);
  return [nhan, phan_tu];
}
function dinh_dang_luong_goc(gia_tri) {
  const khop = /^(\d+)(?:\.(\d+))?$/u.exec(String(gia_tri).trim());
  if (!khop) return String(gia_tri);
  const phan_le = (khop[2] || '').replace(/0+$/u, '');
  return phan_le ? `${khop[1]},${phan_le}` : khop[1];
}
export { dinh_dang_luong_goc };
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangDuyetDeXuat extends TrangCoSo {
  constructor(vung_chua, phien_da_xac_minh) {
    super(vung_chua, phien_da_xac_minh);
    this.vung_chua = vung_chua;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.phien = undefined;
    trang.danh_muc = undefined;
    trang.nguyen_lieu_thong_tin = {
      groups: [],
      units: [],
    };
    trang.thu_tu = 0;
    trang.vung_chua.textContent = 'Đang kiểm tra quyền quản trị…';
    try {
      trang.phien = trang.phien_da_xac_minh ?? (await yeu_cau_xac_thuc('me'));
      if (trang.phien.account.vaiTro !== 'QUAN_TRI_VIEN')
        throw new Error('Chức năng này dành cho Quản trị viên.');
      [trang.danh_muc, trang.nguyen_lieu_thong_tin] = await Promise.all([
        yeu_cau_du_lieu('/admin/options'),
        yeu_cau_du_lieu('/admin/ingredients/meta').catch(() => ({
          groups: [],
          units: [],
        })),
      ]);
    } catch (loi) {
      if (trang.vung_chua.isConnected) {
        trang.vung_chua.replaceChildren(tao_phan_tu('p', loi.message));
        const lien_ket = tao_phan_tu('a', 'Đến Hồ sơ để đăng nhập', 'soft-link');
        lien_ket.href = '#/profile';
        trang.vung_chua.append(lien_ket);
      }
      return;
    }
    if (!trang.vung_chua.isConnected) return;
    trang.api = (duong_dan, phuong_thuc = 'GET', noi_dung) =>
      yeu_cau_du_lieu(`/admin${duong_dan}`, {
        method: phuong_thuc,
        body: noi_dung,
        csrf: trang.phien.csrfToken,
      });
    const hashQuery = window.location.hash.includes('?')
      ? new URLSearchParams(window.location.hash.split('?', 2)[1])
      : new URLSearchParams();
    trang.trang_thai_hien_tai = hashQuery.get('state') === 'TU_CHOI' ? 'TU_CHOI' : 'CHO_DUYET';
    await trang.danh_sach();
    trang.dang_cho = ban_nhap('moderation-editor').read();
    if (trang.trang_thai_hien_tai === 'CHO_DUYET' && trang.dang_cho?.meta?.identity)
      await trang.chinh_sua(trang.dang_cho.meta.identity);
  }
  tao_thanh_tab = () => {
    const trang = this;
    const thanh = tao_phan_tu('div', undefined, 'moderation-tabs');
    thanh.setAttribute('role', 'tablist');
    thanh.setAttribute('aria-label', 'Lọc trạng thái đề xuất');
    for (const [ma_tt, nhan] of [
      ['CHO_DUYET', 'Chờ duyệt'],
      ['TU_CHOI', 'Đã từ chối'],
    ]) {
      const dang_chon = trang.trang_thai_hien_tai === ma_tt;
      const nut = tao_phan_tu(
        'button',
        nhan,
        dang_chon ? 'moderation-tab is-active' : 'moderation-tab',
      );
      nut.type = 'button';
      nut.setAttribute('role', 'tab');
      nut.setAttribute('aria-selected', dang_chon ? 'true' : 'false');
      nut.onclick = () => {
        if (trang.trang_thai_hien_tai === ma_tt) return;
        trang.trang_thai_hien_tai = ma_tt;
        const nextHash = ma_tt === 'TU_CHOI' ? '#/admin/proposals?state=TU_CHOI' : '#/admin/proposals';
        if (window.location.hash !== nextHash) history.replaceState(history.state, '', nextHash);
        trang.danh_sach();
      };
      thanh.append(nut);
    }
    return thanh;
  };
  danh_sach = async () => {
    const trang = this;
    const yeu_cau = ++trang.thu_tu;
    const la_tu_choi = trang.trang_thai_hien_tai === 'TU_CHOI';
    trang.vung_chua.textContent = la_tu_choi
      ? 'Đang tải lịch sử đề xuất bị từ chối…'
      : 'Đang tải đề xuất chờ duyệt…';
    try {
      const cac_dong = await trang.api(
        la_tu_choi ? '/proposals?state=TU_CHOI' : '/proposals',
      );
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.vung_chua.replaceChildren();
      const topBar = tao_phan_tu('div', undefined, 'moderation-topbar');
      topBar.append(trang.tao_thanh_tab());
      if (!la_tu_choi) {
        const excelToolbar = tao_phan_tu('div', undefined, 'moderation-excel-toolbar');
        const downloadButton = tao_nut('Xuất đề xuất', async () => {
          downloadButton.disabled = true;
          try {
            const phan_hoi = await gui_kem_phien('/api/admin/proposals/excel', {
              credentials: 'same-origin',
              cache: 'no-store',
              headers: {
                Accept: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
              },
            });
            if (!phan_hoi.ok) {
              const du_lieu = await phan_hoi.json().catch(() => null);
              throw new Error(
                du_lieu?.error?.message || `Chưa thể tải file Excel (HTTP ${phan_hoi.status}).`,
              );
            }
            const dia_chi = URL.createObjectURL(await phan_hoi.blob());
            const lien_ket = document.createElement('a');
            lien_ket.href = dia_chi;
            lien_ket.download = 'comi-de-xuat.xlsx';
            lien_ket.click();
            setTimeout(() => URL.revokeObjectURL(dia_chi), 1000);
          } catch (loi) {
            thong_bao_quan_tri(loi.message);
          } finally {
            downloadButton.disabled = false;
          }
        });
        const tai_len_nut = tao_nut(
          'Nhập bản cập nhật',
          () => {
            mo_nhap_excel({
              root: trang.vung_chua,
              title: 'Nhập duyệt đề xuất',
              label: 'Chọn file Excel (.xlsx)',
              onSubmit: async (tep) => {
                const phan_hoi = await gui_kem_phien('/api/admin/proposals/excel', {
                  method: 'POST',
                  credentials: 'same-origin',
                  cache: 'no-store',
                  headers: {
                    Accept: 'application/json',
                    'Content-Type':
                      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    'X-CSRF-Token': trang.phien.csrfToken,
                  },
                  body: tep,
                });
                const du_lieu = await phan_hoi.json().catch(() => null);
                if (!phan_hoi.ok)
                  throw new Error(
                    du_lieu?.error?.message || `Chưa thể xử lý file Excel (HTTP ${phan_hoi.status}).`,
                  );
                await trang.danh_sach();
                if (!(du_lieu.failed > 0)) {
                  thong_bao_quan_tri(
                    `Đã xử lý: duyệt ${du_lieu.approved}, từ chối ${du_lieu.rejected}, bỏ qua ${du_lieu.skipped}.`,
                  );
                }
                return du_lieu;
              },
            });
          },
          true,
        );
        excelToolbar.append(downloadButton, tai_len_nut);
        topBar.append(excelToolbar);
      }
      trang.vung_chua.append(topBar);
      if (!cac_dong.length) {
        trang.vung_chua.append(
          tao_phan_tu(
            'p',
            la_tu_choi ? 'Chưa có đề xuất nào bị từ chối.' : 'Không có đề xuất đang chờ duyệt.',
            'card shopping-card',
          ),
        );
      } else {
        const danh_sach_phan_tu = tao_phan_tu('div', undefined, 'moderation-grid');
        danh_sach_phan_tu.id = 'moderation-list';
        trang.vung_chua.append(danh_sach_phan_tu);
        phan_trang_quan_tri(
          danh_sach_phan_tu,
          cac_dong,
          (dong) => {
            const the = tao_phan_tu(
              'section',
              undefined,
              la_tu_choi
                ? 'card catalog-dish admin-proposal-card is-rejected-card'
                : 'card catalog-dish admin-proposal-card',
            );
            const anh_khung = tao_phan_tu(
              'div',
              undefined,
              'dish-photo-wrap admin-dish-photo-wrap',
            );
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
            tieu_de_dong.append(tao_phan_tu('h2', dong.tenMon));
            if (la_tu_choi) {
              tieu_de_dong.append(tao_phan_tu('span', 'Đã từ chối', 'report-badge state-rejected'));
            }
            const senderP = tao_phan_tu('p', `Người gửi: ${dong.nguoiGui}`, 'proposal-sender');
            noi_dung.append(tieu_de_dong, senderP);
            if (la_tu_choi) {
              if (dong.nguoiDuyet) {
                noi_dung.append(
                  tao_phan_tu('p', `Người duyệt: ${dong.nguoiDuyet}`, 'proposal-reviewer'),
                );
              }
              const hop_ly_do = tao_phan_tu('div', undefined, 'proposal-rejection-box');
              hop_ly_do.append(
                tao_phan_tu('strong', 'Lý do từ chối: '),
                tao_phan_tu('span', dong.lyDoTuChoi || 'Không ghi nhận lý do.'),
              );
              const xem_nut = tao_nut('Xem chi tiết', () => trang.xem_tu_choi(dong.maDeXuat));
              xem_nut.className = 'auth-secondary catalog-view-btn';
              noi_dung.append(hop_ly_do, xem_nut);
            } else {
              const thao_tac_nut = tao_nut(
                'Xem xét đề xuất',
                () => trang.chinh_sua(dong.maDeXuat),
                true,
              );
              thao_tac_nut.className = 'auth-primary catalog-view-btn';
              noi_dung.append(thao_tac_nut);
            }
            the.append(anh_khung, noi_dung);
            danh_sach_phan_tu.append(the);
          },
          21,
        );
      }
    } catch (loi) {
      if (trang.vung_chua.isConnected && yeu_cau === trang.thu_tu)
        trang.vung_chua.replaceChildren(
          tao_phan_tu('p', loi.message),
          tao_nut('Thử lại', () => trang.danh_sach()),
        );
    }
  };
  xem_tu_choi = async (ma) => {
    const trang = this;
    const yeu_cau = ++trang.thu_tu;
    trang.vung_chua.textContent = 'Đang tải chi tiết đề xuất đã từ chối…';
    let du_lieu;
    try {
      du_lieu = await trang.api(`/proposals/${ma}?allowRejected=true`);
    } catch (loi) {
      if (trang.vung_chua.isConnected)
        trang.vung_chua.replaceChildren(
          tao_phan_tu('p', loi.message),
          tao_nut('Về danh sách', () => trang.danh_sach()),
        );
      return;
    }
    if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
    trang.vung_chua.replaceChildren();
    const khung = tao_phan_tu('section', undefined, 'card shopping-card proposal-rejected-detail');
    const hero = tao_phan_tu('div', undefined, 'recipe-hero admin-proposal-hero');
    const anh_wrap = tao_phan_tu('div', undefined, 'recipe-hero-image-wrap');
    const anh = document.createElement('img');
    anh.className = 'recipe-hero-img';
    anh.src = lay_anh_mon(
      du_lieu.tenMon,
      du_lieu.loaiChayMan || 'MAN',
      du_lieu.loaiMon || '',
      du_lieu.duongDanAnh || '',
    );
    anh.alt = du_lieu.tenMon;
    anh_wrap.append(anh);
    const hero_info = tao_phan_tu('div', undefined, 'recipe-hero-info');
    hero_info.append(
      tao_phan_tu('h2', du_lieu.tenMon),
      tao_phan_tu('p', `Người gửi: ${du_lieu.nguoiGui || 'Không rõ'}`, 'proposal-sender'),
    );
    if (du_lieu.nguoiDuyet) {
      hero_info.append(tao_phan_tu('p', `Người từ chối: ${du_lieu.nguoiDuyet}`, 'proposal-reviewer'));
    }
    hero.append(anh_wrap, hero_info);
    const hop_ly_do = tao_phan_tu('div', undefined, 'proposal-rejection-box is-detail');
    hop_ly_do.append(
      tao_phan_tu('strong', 'Lý do từ chối: '),
      tao_phan_tu('span', du_lieu.lyDoTuChoi || 'Không ghi nhận lý do.'),
    );
    khung.append(hero, hop_ly_do);
    const nl_tieu_de = tao_phan_tu('h3', 'Nguyên liệu sinh viên đề xuất');
    const nl_ds = tao_phan_tu('ul', undefined, 'rejected-ingredient-list');
    for (const tp of du_lieu.ingredients || []) {
      const dong = tao_phan_tu(
        'li',
        `${tp.tenNguyenLieuDeXuat}: ${dinh_dang_luong_goc(tp.soLuong)} ${tp.donViDeXuat}`,
      );
      nl_ds.append(dong);
    }
    khung.append(nl_tieu_de, nl_ds);
    const noi_dung_ct = tao_phan_tu('div', undefined, 'rejected-recipe-content');
    hien_noi_dung_cong_thuc(noi_dung_ct, du_lieu);
    khung.append(noi_dung_ct);
    const quay_lai = tao_nut('Quay lại danh sách đã từ chối', () => trang.danh_sach());
    const thanh_nut = tao_phan_tu('div', undefined, 'editor-actions');
    thanh_nut.append(quay_lai);
    khung.append(thanh_nut);
    trang.vung_chua.append(khung);
  };
  chinh_sua = async (ma) => {
    const trang = this;
    const dang_cho = ban_nhap('moderation-editor').read();
    if (dang_cho && dang_cho.meta.identity !== ma) ban_nhap('moderation-editor').clear();
    const yeu_cau = ++trang.thu_tu;
    trang.vung_chua.textContent = 'Đang tải chi tiết…';
    let du_lieu;
    try {
      du_lieu = await trang.api(`/proposals/${ma}`);
    } catch (loi) {
      if (trang.vung_chua.isConnected)
        trang.vung_chua.replaceChildren(
          tao_phan_tu('p', loi.message),
          tao_nut('Về danh sách', () => trang.danh_sach()),
        );
      return;
    }
    if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
    let dirty = false,
      quoteSequence = 0,
      bo_hen_gio,
      da_luu_ban_nhap;
    const cac_anh_xa = [],
      da_chuan_hoa = new Map(
        dang_cho?.meta?.identity === ma ? dang_cho.extra?.normalized || [] : [],
      );
    trang.vung_chua.replaceChildren();
    const bieu_mau = tao_phan_tu('form', undefined, 'card shopping-card proposal-form');
    trang.vung_chua.append(bieu_mau);
    cai_dat_kiem_tra_truong(bieu_mau);
    const parsed = doc_huong_dan_nau(du_lieu);
    // Ảnh đã lưu trong đề xuất là nguồn duy nhất cho cả thẻ danh sách và form chi tiết.
    // Khi QTV đổi tên/phân loại, vẫn giữ ảnh này; chỉ quay về ảnh mặc định nếu ảnh bị bỏ.
    let anh_uu_tien =
      typeof du_lieu?.duongDanAnh === 'string' ? du_lieu.duongDanAnh.trim() : '';
    const anh_mac_dinh = lay_anh_mon(
      du_lieu.tenMon,
      du_lieu.loaiChayMan || 'MAN',
      du_lieu.loaiMon || '',
      '',
    );
    const anh_dia_chi = anh_uu_tien || anh_mac_dinh;

    // 0. Hero Header Card with Dish Photo & Info
    const hero = tao_phan_tu('div', undefined, 'recipe-hero admin-proposal-hero');
    const anh_khung = tao_phan_tu('div', undefined, 'recipe-hero-image-wrap');
    const anh = document.createElement('img');
    anh.className = 'recipe-hero-img';
    anh.src = anh_dia_chi;
    anh.alt = du_lieu.tenMon;
    anh_khung.append(anh);
    const heroInfo = tao_phan_tu('div', undefined, 'recipe-hero-info');
    const tieu_de_dong = tao_phan_tu('div', undefined, 'recipe-title-row');
    const isChay = du_lieu.loaiChayMan === 'CHAY';
    const che_do_an_nhan = tao_phan_tu(
      'span',
      isChay ? 'Chay' : 'Mặn',
      `recipe-diet ${isChay ? 'diet-chay' : 'diet-man'}`,
    );
    tieu_de_dong.append(tao_phan_tu('h2', `Xét duyệt: ${du_lieu.tenMon}`), che_do_an_nhan);
    const timeStr = du_lieu.thoiGianTao
      ? new Date(du_lieu.thoiGianTao).toLocaleString('vi-VN', {
          timeZone: 'Asia/Ho_Chi_Minh',
        })
      : new Date().toLocaleString('vi-VN', {
          timeZone: 'Asia/Ho_Chi_Minh',
        });
    const submitted = tao_phan_tu(
      'p',
      `Người gửi: ${du_lieu.nguoiGui} — Thời điểm gửi: ${timeStr} (Giờ Việt Nam)`,
      'proposal-sender-info',
    );
    submitted.id = 'moderation-submitted';
    const summaryPills = tao_phan_tu('div', undefined, 'admin-proposal-summary-pills');
    if (parsed.prepTime)
      summaryPills.append(tao_phan_tu('span', `Chuẩn bị: ${parsed.prepTime} phút`, 'summary-pill'));
    if (parsed.cookTime)
      summaryPills.append(tao_phan_tu('span', `Nấu: ${parsed.cookTime} phút`, 'summary-pill'));
    if (parsed.difficulty)
      summaryPills.append(tao_phan_tu('span', parsed.difficulty, 'summary-pill'));
    heroInfo.append(tieu_de_dong, submitted);
    if (summaryPills.hasChildNodes()) heroInfo.append(summaryPills);
    hero.append(anh_khung, heroInfo);

    // Section 1: Thông tin cơ bản & Phân loại
    const [ten_khung, ten] = tao_truong(
      'Tên món chuẩn hóa',
      'input',
      'tenMon',
      du_lieu.tenMon,
      true,
    );
    ten.maxLength = 200;
    const [che_do_an_khung, che_do_an] = tao_truong(
      'Chay/mặn',
      'select',
      'loaiChayMan',
      du_lieu.loaiChayMan,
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
    che_do_an.value = du_lieu.loaiChayMan;
    cai_dat_lua_chon(che_do_an);
    const [loai_khung, loai] = tao_truong(
      'Loại món',
      'select',
      'loaiMon',
      du_lieu.loaiMon || '',
      false,
    );
    for (const [gia_tri, nhan] of [
      ['', 'Chưa phân loại'],
      ['CANH', 'Canh'],
      ['KHO', 'Kho'],
      ['XAO', 'Xào'],
      ['CHIEN_RAN', 'Chiên/rán'],
      ['LUOC_HAP', 'Luộc/hấp'],
      ['MON_NUOC', 'Món nước'],
      ['MON_TINH_BOT', 'Cơm/bún/mì'],
      ['KHAC', 'Khác'],
    ]) {
      const o = tao_phan_tu('option', nhan);
      o.value = gia_tri;
      loai.append(o);
    }
    loai.value = du_lieu.loaiMon || '';
    cai_dat_lua_chon(loai);
    function cap_nhat_anh_chinh() {
      anh.src = lay_anh_mon(
        ten.value.trim() || du_lieu.tenMon,
        che_do_an.value,
        loai.value,
        anh_uu_tien,
      );
      const isChayNow = che_do_an.value === 'CHAY';
      che_do_an_nhan.textContent = isChayNow ? 'Chay' : 'Mặn';
      che_do_an_nhan.className = `recipe-diet ${isChayNow ? 'diet-chay' : 'diet-man'}`;
    }
    ten.addEventListener('input', cap_nhat_anh_chinh);
    che_do_an.addEventListener('change', cap_nhat_anh_chinh);
    loai.addEventListener('change', cap_nhat_anh_chinh);
    const cac_bua_an = tao_phan_tu('fieldset', undefined, 'proposal-fieldset');
    cac_bua_an.append(tao_phan_tu('legend', 'Bữa ăn phù hợp *'));
    const bua_an_cac_the_nho = tao_phan_tu('div', undefined, 'proposal-chips-group');
    for (const [gia_tri, van_ban] of Object.entries(bua_an_cac_ten)) {
      const nhan = tao_phan_tu('label', undefined, 'proposal-chip');
      const khung = document.createElement('input');
      khung.type = 'checkbox';
      khung.name = 'buaAn';
      khung.value = gia_tri;
      khung.checked = du_lieu.buaAn.includes(gia_tri);
      const span = tao_phan_tu('span', van_ban, 'chip-text');
      nhan.append(khung, span);
      bua_an_cac_the_nho.append(nhan);
    }
    cac_bua_an.append(bua_an_cac_the_nho);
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
    const sourceArea = tao_phan_tu('fieldset');
    sourceArea.append(tao_phan_tu('legend', 'Dữ liệu gốc và liên kết nguyên liệu'));
    const normalizedArea = tao_phan_tu('fieldset');
    normalizedArea.append(tao_phan_tu('legend', 'Công thức cuối cho một người'));
    async function mo_nhanh_them_nguyen_lieu(mac_dinh_ten = '', dich_anh_xa = null) {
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
      const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog quick-ingredient-dialog');
      hop_thoai.setAttribute('aria-label', 'Thêm nhanh nguyên liệu');
      const khung = document.createElement('form');
      khung.className = 'quick-ingredient-form';
      const tieu_de = tao_phan_tu('h2', 'Thêm nhanh nguyên liệu vào kho');
      const intro = tao_phan_tu(
        'p',
        'Thêm trực tiếp vào danh mục để liên kết ngay với đề xuất này mà không cần rời trang.',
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
      const dich_don_vi_ky_hieu = (dich_anh_xa?.source?.donViDeXuat || '').toLowerCase().trim();
      const da_khop_don_vi = trang.nguyen_lieu_thong_tin.units?.find(
        (u) => u.kyHieu.toLowerCase().trim() === dich_don_vi_ky_hieu,
      );
      if (da_khop_don_vi) {
        don_vi_truong.value = String(da_khop_don_vi.maDonVi);
      } else {
        const defaultG = trang.nguyen_lieu_thong_tin.units?.find(
          (u) => u.kyHieu.toLowerCase() === 'g',
        );
        if (defaultG) don_vi_truong.value = String(defaultG.maDonVi);
      }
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
        const da_chon_lua_chon = don_vi_truong.selectedOptions[0]?.textContent?.split(' ')[0] || '';
        gia_khung.firstChild.textContent = `Giá cho 1 ${da_chon_lua_chon || 'đơn vị'} (VNĐ) *`;
      }
      don_vi_truong.addEventListener('change', dong_bo_gia_nhan);
      dong_bo_gia_nhan();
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
            duongDanAnh: dich_anh_xa?.source?.duongDanAnh || null,
            tenNguyenLieu: ten_truong.value.trim(),
            maNhom: Number(nhom_truong.value),
            maDonViChuan: Number(don_vi_truong.value),
            maDonViTinhGia: Number(don_vi_truong.value),
            giaThamChieu: gia_truong.value.trim(),
            factors: [],
          };
          const created = await trang.api('/ingredients', 'POST', noi_dung);
          trang.danh_muc = await yeu_cau_du_lieu('/admin/options');
          for (const m of cac_anh_xa) {
            const hien_tai_gia_tri = m.select.value;
            m.select.replaceChildren(new Option('Chọn nguyên liệu đang sử dụng', ''));
            for (const nguyen_lieu of trang.danh_muc.ingredients) {
              m.select.add(new Option(nguyen_lieu.tenNguyenLieu, nguyen_lieu.maNguyenLieu));
            }
            m.select.value = hien_tai_gia_tri;
            m.populateDatalist?.();
          }
          if (dich_anh_xa) {
            dich_anh_xa.select.value = String(created.maNguyenLieu);
            dich_anh_xa.input.value = created.tenNguyenLieu;
          }
          dirty = true;
          da_luu_ban_nhap?.save?.();
          hien_thi_da_chuan_hoa();
          lich();
          hop_thoai.close();
          thong_bao_quan_tri(`Đã thêm nguyên liệu "${created.tenNguyenLieu}" và tự động liên kết.`);
        } catch (loi) {
          loi_canh_bao.textContent = loi.message;
        } finally {
          gui_nut.disabled = false;
          cancelBtn.disabled = false;
          gui_nut.textContent = 'Lưu';
        }
      };
    }
    for (const nguon of du_lieu.ingredients) {
      const dong = tao_phan_tu('section', undefined, 'proposal-row');
      const la_moi_de_xuat = !nguon.maNguyenLieuGoiY;
      const nhan_van_ban = la_moi_de_xuat
        ? `Nguyên liệu đề xuất mới: ${nguon.tenNguyenLieuDeXuat}`
        : nguon.tenNguyenLieuDeXuat;
      const p = tao_phan_tu('p');
      p.append(
        tao_phan_tu('strong', nhan_van_ban),
        document.createTextNode(`: ${dinh_dang_luong_goc(nguon.soLuong)} ${nguon.donViDeXuat}`),
      );
      if (!la_moi_de_xuat) {
        p.append(tao_phan_tu('span', '✓ Khớp tự động từ sinh viên', 'admin-auto-mapped-badge'));
      }
      dong.append(p);
      const [khung, o_chon] = tao_truong(
        'Chọn nguyên liệu danh mục tương ứng',
        'select',
        'mapping',
      );
      o_chon.className = 'admin-visually-hidden-select';
      const rong = tao_phan_tu('option', 'Chọn nguyên liệu đang sử dụng');
      rong.value = '';
      o_chon.append(rong);
      for (const nguyen_lieu of trang.danh_muc.ingredients) {
        const o = tao_phan_tu('option', nguyen_lieu.tenNguyenLieu);
        o.value = nguyen_lieu.maNguyenLieu;
        o_chon.append(o);
      }
      o_chon.value = String(nguon.maNguyenLieuGoiY ?? '');
      const datalistId = `mapping-dl-${Math.random().toString(36).slice(2, 9)}`;
      const o_nhap = document.createElement('input');
      o_nhap.type = 'text';
      o_nhap.className = 'mapping-input';
      o_nhap.placeholder = 'Chọn nguyên liệu đang sử dụng';
      o_nhap.setAttribute('list', datalistId);
      o_nhap.autocomplete = 'off';
      const anh_goc =
        typeof nguon.duongDanAnh === 'string' ? nguon.duongDanAnh.trim() : '';
      const anh_nho = document.createElement('img');
      anh_nho.className = 'row-ingredient-thumb';
      anh_nho.src =
        anh_goc || lay_anh_nguyen_lieu(nguon.tenNguyenLieuDeXuat);
      anh_nho.alt = nguon.tenNguyenLieuDeXuat;
      anh_nho.loading = 'lazy';
      const anh_nho_khung = tao_phan_tu('div', undefined, 'ingredient-input-thumb-box');
      anh_nho_khung.append(anh_nho, o_nhap);
      function cap_nhat_anh_nho() {
        const gia_tri = o_nhap.value.trim();
        const khop = trang.danh_muc.ingredients.find(
          (i) => String(i.maNguyenLieu) === o_chon.value || khoa(i.tenNguyenLieu) === khoa(gia_tri),
        );
        // Ảnh sinh viên gửi là bằng chứng gốc, không thay bằng ảnh catalog khi liên kết.
        // Nếu đề xuất không có ảnh gốc thì mới dùng ảnh catalog đã lưu hoặc ảnh fallback.
        anh_nho.src =
          anh_goc ||
          (khop
            ? lay_anh_nguyen_lieu(khop.tenNguyenLieu, '', khop.duongDanAnh || '')
            : gia_tri
              ? lay_anh_nguyen_lieu(gia_tri)
              : lay_anh_nguyen_lieu(nguon.tenNguyenLieuDeXuat));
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
          (i) => String(i.maNguyenLieu) === o_chon.value,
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
          o_chon.value = String(khop.maNguyenLieu);
        } else if (!gia_tri) {
          o_chon.value = '';
        }
        cap_nhat_anh_nho();
        dirty = true;
        da_luu_ban_nhap?.save?.();
        hien_thi_da_chuan_hoa();
        lich();
      }
      o_nhap.addEventListener('input', xu_ly_o_nhap);
      o_nhap.addEventListener('change', () => {
        const gia_tri = o_nhap.value.trim();
        const khop = trang.danh_muc.ingredients.find(
          (i) => khoa(i.tenNguyenLieu) === khoa(gia_tri),
        );
        if (khop) {
          o_chon.value = String(khop.maNguyenLieu);
          o_nhap.value = khop.tenNguyenLieu;
        } else if (!gia_tri) {
          o_chon.value = '';
          o_nhap.value = '';
        }
        cap_nhat_anh_nho();
        dirty = true;
        da_luu_ban_nhap?.save?.();
        hien_thi_da_chuan_hoa();
        lich();
      });
      o_nhap.addEventListener('focus', () => {
        dien_danh_sach_goi_y('');
      });
      o_chon.addEventListener('change', () => {
        dong_bo_tu_o_chon();
        dirty = true;
        hien_thi_da_chuan_hoa();
        lich();
      });
      dong_bo_tu_o_chon();
      khung.append(anh_nho_khung, datalist);
      dong.append(khung);
      const anh_xa_muc = {
        source: nguon,
        select: o_chon,
        input: o_nhap,
        populateDatalist: dien_danh_sach_goi_y,
        syncFromSelect: dong_bo_tu_o_chon,
      };
      cac_anh_xa.push(anh_xa_muc);
      if (la_moi_de_xuat) {
        const nhanh_them_nut = tao_phan_tu(
          'button',
          `+ Thêm nhanh "${nguon.tenNguyenLieuDeXuat}" vào kho`,
          'proposal-quick-add-btn',
        );
        nhanh_them_nut.type = 'button';
        nhanh_them_nut.onclick = () =>
          mo_nhanh_them_nguyen_lieu(nguon.tenNguyenLieuDeXuat, anh_xa_muc);
        dong.append(nhanh_them_nut);
      }
      sourceArea.append(dong);
    }
    function hien_thi_da_chuan_hoa() {
      const cac_nhom = new Map();
      for (const muc of cac_anh_xa) {
        if (muc.select.value) {
          const ma = muc.select.value;
          if (!cac_nhom.has(ma)) cac_nhom.set(ma, []);
          cac_nhom.get(ma).push(muc.source);
        }
      }
      normalizedArea.querySelectorAll('section').forEach((phan_tu) => phan_tu.remove());
      for (const [ma, cac_nguon] of cac_nhom) {
        const nguyen_lieu = trang.danh_muc.ingredients.find((x) => String(x.maNguyenLieu) === ma);
        const signature = cac_nguon.map((nguon) => nguon.soDong).join(',');
        let trang_thai = da_chuan_hoa.get(ma);
        if (trang_thai?.signature !== signature) {
          const nguon = cac_nguon.length === 1 ? cac_nguon[0] : null;
          const don_vi =
            nguon &&
            nguyen_lieu.units.find((choice) =>
              String(nguon.maNguyenLieuGoiY) === ma
                ? String(choice.maDonVi) === String(nguon.maDonViGoiY)
                : choice.kyHieu === nguon.donViDeXuat,
            );
          trang_thai = {
            quantity: nguon ? String(nguon.soLuong) : '',
            unit: don_vi ? String(don_vi.maDonVi) : '',
            signature,
          };
          da_chuan_hoa.set(ma, trang_thai);
        }
        const dong = tao_phan_tu('section', undefined, 'proposal-row');
        dong.append(tao_phan_tu('strong', nguyen_lieu.tenNguyenLieu));
        if (cac_nguon.length > 1)
          dong.append(
            tao_phan_tu(
              'p',
              'Có nhiều nguồn liên kết. Nhập tổng lượng chuẩn hóa phù hợp; không tự cộng các đơn vị khác nhau.',
            ),
          );
        const [so_luong_khung, so_luong] = tao_truong(
          'Định lượng cuối',
          'input',
          'finalQuantity',
          trang_thai.quantity,
        );
        so_luong.type = 'number';
        so_luong.min = '.001';
        so_luong.step = '.001';
        const [don_vi_khung, don_vi] = tao_truong('Đơn vị cuối', 'select', 'finalUnit');
        const blank = tao_phan_tu('option', 'Chọn đơn vị');
        blank.value = '';
        don_vi.append(blank);
        for (const choice of nguyen_lieu.units) {
          const o = tao_phan_tu('option', choice.kyHieu);
          o.value = choice.maDonVi;
          don_vi.append(o);
        }
        don_vi.value = trang_thai.unit;
        cai_dat_lua_chon(don_vi);
        so_luong.oninput = () => {
          trang_thai.quantity = so_luong.value;
          lich();
        };
        don_vi.onchange = () => {
          trang_thai.unit = don_vi.value;
          lich();
        };
        dong.append(so_luong_khung, don_vi_khung);
        normalizedArea.append(dong);
      }
    }
    const cac_dung_cu = tao_phan_tu('fieldset', undefined, 'proposal-fieldset');
    cac_dung_cu.append(tao_phan_tu('legend', 'Dụng cụ cần có *'));
    const dung_cu_cac_the_nho = tao_phan_tu(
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
      khung.checked = du_lieu.dungCu.includes(dung_cu.maDungCu);
      const span = tao_phan_tu('span', dung_cu.tenDungCu, 'chip-text');
      nhan.append(khung, span);
      dung_cu_cac_the_nho.append(nhan);
    }
    cac_dung_cu.append(dung_cu_cac_the_nho);
    const dung_cu_cac_anh_xa = new Map();
    const toolChecks = new Map(
      [...cac_dung_cu.querySelectorAll('input')].map((khung) => [Number(khung.value), khung]),
    );
    for (const de_xuat of du_lieu.dungCuMoi || []) {
      const [nhan, o_chon] = tao_truong(`Liên kết dụng cụ: ${de_xuat}`, 'select', 'toolMapping');
      o_chon.append(new Option('Chọn dụng cụ trong danh mục', ''));
      for (const dung_cu of trang.danh_muc.tools)
        o_chon.append(new Option(dung_cu.tenDungCu, dung_cu.maDungCu));
      cai_dat_lua_chon(o_chon);
      dung_cu_cac_anh_xa.set(de_xuat, o_chon);
      cac_dung_cu.append(nhan);
    }
    if (dung_cu_cac_anh_xa.size) {
      for (const [de_xuat, o_chon] of dung_cu_cac_anh_xa) {
        cac_dung_cu.append(
          tao_nut(`Thêm vào danh mục: ${de_xuat}`, async (su_kien) => {
            const them = su_kien.currentTarget;
            them.disabled = true;
            danh_gia.textContent = '';
            try {
              const dung_cu = await trang.api('/dishes/tools', 'POST', {
                tenDungCu: de_xuat,
              });
              if (!bieu_mau.isConnected) return;
              trang.danh_muc.tools.push(dung_cu);
              for (const tao_truong of dung_cu_cac_anh_xa.values()) {
                tao_truong.append(new Option(dung_cu.tenDungCu, dung_cu.maDungCu));
              }
              o_chon.value = String(dung_cu.maDungCu);
              dirty = true;
              da_luu_ban_nhap.save();
              lich();
            } catch (loi) {
              danh_gia.textContent = loi.message;
            } finally {
              them.disabled = false;
            }
          }),
        );
      }
    }
    function da_chon_cac_dung_cu() {
      return [
        ...new Set([
          ...[...toolChecks].filter(([, khung]) => khung.checked).map(([ma]) => ma),
          ...[...dung_cu_cac_anh_xa.values()]
            .filter((o_chon) => o_chon.value)
            .map((o_chon) => Number(o_chon.value)),
        ]),
      ];
    }
    const kiem_tra_cac_bua_an = nhom_bat_buoc(cac_bua_an, 'bữa ăn phù hợp'),
      kiem_tra_cac_dung_cu = nhom_bat_buoc(cac_dung_cu, 'dụng cụ');

    // Section 3: Thời gian, Độ khó & Cách chế biến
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
      'Các bước nấu chi tiết',
      'textarea',
      'huongDanCheBien',
      parsed.instructions || du_lieu.huongDanCheBien || '',
      true,
    );
    huong_dan.rows = 6;
    huong_dan.placeholder =
      'Ví dụ:\n1. Sơ chế nguyên liệu...\n2. Bắt chảo xào chín, nêm nếm vừa ăn...\n3. Trình bày ra đĩa thưởng thức.';
    function cong_thuc_chi_tiet() {
      return {
        huongDanCheBien: huong_dan.value.trim(),
        moTaNgan: shortDesc.value.trim(),
        thoiGianChuanBi: prepTime.value.trim() === '' ? null : Number(prepTime.value),
        thoiGianNau: nau_thoi_gian.value.trim() === '' ? null : Number(nau_thoi_gian.value),
        doKho: difficulty.value,
        meoNau: nau_nuong_meo.value.trim(),
      };
    }
    const quote = tao_phan_tu('p', 'Hoàn thiện nguyên liệu chuẩn hóa để xem dự toán.');
    quote.id = 'admin-quote';
    const danh_gia = tao_phan_tu('p');
    danh_gia.id = 'admin-error';
    danh_gia.setAttribute('role', 'alert');
    function xem_truoc_cong_thuc() {
      const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog recipe-dialog');
      hop_thoai.setAttribute('aria-label', 'Xem trước công thức');
      const bang_noi_dung = tao_phan_tu('div', undefined, 'student-recipe');
      const dong = tao_phan_tu('button', 'Đóng', 'auth-secondary');
      dong.type = 'button';
      dong.onclick = () => hop_thoai.close();
      hop_thoai.append(tao_phan_tu('h2', 'Xem trước giao diện công thức'), bang_noi_dung, dong);
      trang.vung_chua.append(hop_thoai);
      hop_thoai.onclose = () => hop_thoai.remove();
      sap_xep_hop_thoai(hop_thoai, {
        size: 'wide',
      });
      const xem_truoc_du_lieu = {
        tenMon: ten.value || du_lieu.tenMon,
        loaiChayMan: che_do_an.value,
        loaiMon: loai.value || '',
        ...cong_thuc_chi_tiet(),
        buaAn: [...cac_bua_an.querySelectorAll('input:checked')].map((x) => x.value),
        tools: da_chon_cac_dung_cu().map((ma) => {
          const t = trang.danh_muc.tools.find((x) => x.maDungCu === ma);
          return t ? t.tenDungCu : `Dụng cụ #${ma}`;
        }),
        ingredients: du_lieu.ingredients.map((nguyen_lieu) => ({
          tenNguyenLieu: nguyen_lieu.tenNguyenLieuDeXuat,
          soLuong: dinh_dang_luong_goc(nguyen_lieu.soLuong),
          donVi: nguyen_lieu.donViDeXuat,
        })),
      };
      hien_noi_dung_cong_thuc(bang_noi_dung, xem_truoc_du_lieu);
      hop_thoai.showModal();
    }
    const cancel = tao_nut('Hủy', async () => {
      if (!dirty || (await xac_nhan_quan_tri('Bỏ các thay đổi chưa lưu?'))) {
        da_luu_ban_nhap.clear();
        ban_nhap('moderation-rejection').clear();
        clearTimeout(bo_hen_gio);
        ++quoteSequence;
        trang.danh_sach();
      }
    });
    const tu_choi = tao_nut('Từ chối', tu_choi_hop_thoai);
    const xem_truoc_nut = tao_nut('Xem trước', xem_truoc_cong_thuc);
    xem_truoc_nut.setAttribute('aria-label', 'Xem trước công thức');
    const duyet = tao_phan_tu('button', 'Duyệt', 'auth-primary');
    duyet.type = 'submit';
    duyet.setAttribute('aria-label', 'Duyệt và công khai');
    const cac_thao_tac = tao_phan_tu('div', undefined, 'editor-actions');
    cac_thao_tac.append(cancel, tu_choi, xem_truoc_nut, duyet);
    const overview = tao_phan_tu('section', undefined, 'moderation-section');
    const facts = tao_phan_tu('div', undefined, 'moderation-facts');
    facts.append(ten_khung, che_do_an_khung, loai_khung);
    overview.append(tao_phan_tu('h3', '1. Thông tin cơ bản'), facts, cac_bua_an);
    const cac_nguyen_lieu = tao_phan_tu('section', undefined, 'moderation-section');
    cac_nguyen_lieu.append(
      tao_phan_tu('h3', '2. Dụng cụ & Đối chiếu nguyên liệu'),
      tao_phan_tu(
        'p',
        'Nếu danh mục chưa có nguyên liệu, hãy bổ sung và dùng giá tham chiếu trước khi duyệt.',
        'workflow-note',
      ),
      cac_dung_cu,
      sourceArea,
      normalizedArea,
      quote,
    );
    const nau_nuong = tao_phan_tu('section', undefined, 'moderation-section');
    nau_nuong.append(tao_phan_tu('h3', '3. Cách nấu món ăn *'), huong_dan_khung);
    const modPhotoUploader = tao_o_tai_anh_nguyen_lieu({
      labelText: 'Ảnh món ăn',
      subText: 'Tải ảnh chụp thực tế hoặc giữ nguyên ảnh đề xuất',
      initialUrl: du_lieu?.duongDanAnh || null,
      fallbackUrl: anh_mac_dinh,
      getName: () => ten.value.trim(),
      compact: true,
      onPhotoChange: () => {
        const tuy_chon = modPhotoUploader.isCustom() ? modPhotoUploader.getDataUrl() : null;
        anh_uu_tien = tuy_chon || '';
        anh.src = lay_anh_mon(
          ten.value.trim() || du_lieu.tenMon,
          che_do_an.value,
          loai.value,
          anh_uu_tien,
        );
        dirty = true;
      },
    });
    const chi_tiet_phan = tao_phan_tu('section', undefined, 'moderation-section');
    chi_tiet_phan.append(
      tao_phan_tu('h3', '4. Thêm chi tiết'),
      modPhotoUploader.element,
      nau_nuong_thong_tin,
      mo_ta_khung,
      meo_khung,
    );
    bieu_mau.append(
      hero,
      overview,
      cac_nguyen_lieu,
      nau_nuong,
      chi_tiet_phan,
      danh_gia,
      cac_thao_tac,
    );
    function noi_dung_gui() {
      const anh_xa = cac_anh_xa.map((muc) => {
        if (!muc.select.value) throw new Error('Vui lòng liên kết tất cả nguyên liệu nguồn.');
        return {
          soDong: muc.source.soDong,
          maNguyenLieu: muc.select.value,
        };
      });
      const cac_ma = [...new Set(anh_xa.map((x) => x.maNguyenLieu))];
      const cac_nguyen_lieu = cac_ma.map((ma) => {
        const trang_thai = da_chuan_hoa.get(ma);
        if (!trang_thai?.quantity || !trang_thai.unit)
          throw new Error('Vui lòng nhập lượng và đơn vị cuối.');
        return {
          maNguyenLieu: ma,
          maDonVi: Number(trang_thai.unit),
          soLuong: trang_thai.quantity,
        };
      });
      const anh_gia_tri = modPhotoUploader.getImageValue();
      return {
        tenMon: ten.value,
        loaiChayMan: che_do_an.value,
        loaiMon: loai.value || null,
        ...cong_thuc_chi_tiet(),
        duongDanAnh: anh_gia_tri || null,
        buaAn: [...cac_bua_an.querySelectorAll('input:checked')].map((x) => x.value),
        dungCu: da_chon_cac_dung_cu(),
        toolMapping: Object.fromEntries(
          [...dung_cu_cac_anh_xa].map(([khoa, o_chon]) => {
            if (!o_chon.value) throw new Error('Vui lòng liên kết tất cả dụng cụ mới.');
            return [khoa, Number(o_chon.value)];
          }),
        ),
        ingredients: cac_nguyen_lieu,
        mapping: anh_xa,
      };
    }
    function lich() {
      dirty = true;
      clearTimeout(bo_hen_gio);
      ++quoteSequence;
      quote.textContent = 'Đang cập nhật dự toán…';
      bo_hen_gio = setTimeout(async () => {
        if (!bieu_mau.isConnected) return;
        const thu_tu = ++quoteSequence;
        try {
          const ket_qua = await trang.api('/quote', 'POST', {
            ...noi_dung_gui(),
            duongDanAnh: null,
          });
          if (!bieu_mau.isConnected || thu_tu !== quoteSequence) return;
          quote.textContent = ket_qua.complete
            ? `Dự toán chuẩn hóa: ${new Intl.NumberFormat('vi-VN').format(BigInt(ket_qua.tongDuKien))} VNĐ`
            : ket_qua.message;
        } catch (loi) {
          if (bieu_mau.isConnected && thu_tu === quoteSequence)
            quote.textContent = `Chưa tính được dự toán: ${loi.message}`;
        }
      }, 300);
    }
    async function xu_ly(hanh_dong, noi_dung, hop_thoai) {
      clearTimeout(bo_hen_gio);
      ++quoteSequence;
      const cac_o_nhap = [...bieu_mau.querySelectorAll('input,textarea,select,button')];
      cac_o_nhap.forEach((phan_tu) => {
        phan_tu.disabled = true;
      });
      danh_gia.textContent = '';
      if (hop_thoai)
        hop_thoai.querySelectorAll('button,input,textarea').forEach((phan_tu) => {
          phan_tu.disabled = true;
        });
      try {
        if (hanh_dong === 'approve')
          noi_dung.duongDanAnh = await luu_anh(noi_dung.duongDanAnh, trang.phien.csrfToken);
        const ket_qua = await trang.api(`/proposals/${ma}/${hanh_dong}`, 'POST', noi_dung);
        da_luu_ban_nhap.clear();
        ban_nhap('moderation-rejection').clear();
        if (hop_thoai) hop_thoai.close();
        thong_bao_quan_tri(ket_qua.message);
        trang.danh_sach(
          ket_qua.notificationSaved ? '' : 'Chưa lưu được thông báo; kết quả xử lý đã được giữ.',
        );
      } catch (loi) {
        const thong_bao =
          loi.status === 0 || loi.status >= 500
            ? 'Chưa thể lưu kết quả xử lý. Vui lòng thử lại'
            : loi.message;
        danh_gia.textContent = thong_bao;
        if (hop_thoai) hop_thoai.querySelector('[role=alert]').textContent = thong_bao;
      } finally {
        cac_o_nhap.forEach((phan_tu) => {
          phan_tu.disabled = false;
        });
        if (hop_thoai)
          hop_thoai.querySelectorAll('button,input,textarea').forEach((phan_tu) => {
            phan_tu.disabled = false;
          });
      }
    }
    function tu_choi_hop_thoai() {
      const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog'),
        con = document.createElement('form'),
        [khung, ly_do] = tao_truong('Lý do từ chối', 'textarea', 'lyDo');
      ly_do.addEventListener('invalid', () =>
        ly_do.setCustomValidity('Vui lòng nhập lý do từ chối'),
      );
      ly_do.addEventListener('input', () => ly_do.setCustomValidity(''));
      con.append(tao_phan_tu('h2', 'Từ chối đề xuất'), khung);
      const loi = tao_phan_tu('p');
      loi.setAttribute('role', 'alert');
      const xac_nhan = tao_phan_tu('button', 'Xác nhận từ chối', 'auth-primary');
      xac_nhan.type = 'submit';
      con.append(
        loi,
        tao_nut('Hủy', async () => hop_thoai.close()),
        xac_nhan,
      );
      hop_thoai.append(con);
      trang.vung_chua.append(hop_thoai);
      const con_ban_nhap = gan_ban_nhap(con, 'moderation-rejection');
      hop_thoai.onclose = () => {
        con_ban_nhap.clear();
        hop_thoai.remove();
      };
      hop_thoai.oncancel = (e) => {
        if (xac_nhan.disabled) e.preventDefault();
      };
      con.onsubmit = (e) => {
        e.preventDefault();
        if (!ly_do.value.trim()) {
          loi.textContent = 'Vui lòng nhập lý do từ chối.';
          return;
        }
        xu_ly(
          'reject',
          {
            lyDo: ly_do.value,
          },
          hop_thoai,
        );
      };
      sap_xep_hop_thoai(hop_thoai, {
        size: 'compact',
      });
      hop_thoai.showModal();
    }
    bieu_mau_quan_tri(bieu_mau);
    bieu_mau.onsubmit = (e) => {
      e.preventDefault();
      const cac_nhom_hop_le = [
        kiem_tra_cac_bua_an(cac_bua_an.querySelectorAll('input:checked').length),
        kiem_tra_cac_dung_cu(da_chon_cac_dung_cu().length),
      ].every(Boolean);
      if (!kiem_tra_truong(bieu_mau) || !cac_nhom_hop_le) return;
      try {
        xu_ly('approve', noi_dung_gui());
      } catch (loi) {
        danh_gia.textContent = loi.message;
      }
    };
    bieu_mau.addEventListener('input', () => {
      dirty = true;
      lich();
    });
    bieu_mau.addEventListener('change', () => {
      dirty = true;
      lich();
    });
    hien_thi_da_chuan_hoa();
    lich();
    dirty = false;
    da_luu_ban_nhap = gan_ban_nhap(bieu_mau, 'moderation-editor', {
      meta: {
        identity: ma,
      },
      extra: () => ({
        normalized: [...da_chuan_hoa],
      }),
    });
    for (const m of cac_anh_xa) {
      m.syncFromSelect?.();
    }
    if (ban_nhap('moderation-rejection').read()) tu_choi_hop_thoai();
  };
}
function khoi_tao_duyet_de_xuat(...tham_so) {
  return new TrangDuyetDeXuat(...tham_so).khoi_tao();
}
export { khoi_tao_duyet_de_xuat };
