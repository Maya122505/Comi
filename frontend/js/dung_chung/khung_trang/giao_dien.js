import { giao_dien_gioi_thieu } from '../../sinh_vien/gioi_thieu/giao_dien.js?v=20261224-hero-contrast-fix';
import { danh_gia_giao_dien } from '../../sinh_vien/danh_gia/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_di_cho } from '../../sinh_vien/di_cho/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_ho_so } from '../../sinh_vien/ho_so/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_kho_mon } from '../../sinh_vien/kho_mon_an/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_kho_nguyen_lieu } from '../../sinh_vien/kho_nguyen_lieu/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_thuc_don } from '../../sinh_vien/thuc_don/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_trang_chu } from '../../sinh_vien/trang_chu/giao_dien.js?v=20261224-hero-contrast-fix';
import { giao_dien_cai_dat } from '../../sinh_vien/cai_dat/giao_dien.js?v=20261224-hero-contrast-fix';
const danh_muc_dieu_huong = [
  {
    id: 'home',
    label: 'Hôm nay',
    symbol: 'home',
  },
  {
    id: 'menu',
    label: 'Thực đơn',
    symbol: 'menu',
  },
  {
    id: 'pantry',
    label: 'Tủ lạnh',
    symbol: 'fridge',
  },
  {
    id: 'shopping',
    label: 'Đi chợ',
    symbol: 'shopping',
  },
  {
    id: 'dishes',
    label: 'Đề xuất món',
    symbol: 'dishes',
  },
  {
    id: 'statistics',
    label: 'Thống kê',
    symbol: 'chart',
  },
  {
    id: 'profile',
    label: 'Hồ sơ',
    symbol: 'profile',
  },
];
const cac_giao_dien = {
  home: giao_dien_trang_chu,
  menu: giao_dien_thuc_don,
  pantry: giao_dien_kho_nguyen_lieu,
  dishes: giao_dien_kho_mon,
  shopping: giao_dien_di_cho,
  profile: giao_dien_ho_so,
  settings: giao_dien_cai_dat,
  feedback: danh_gia_giao_dien,
  about: giao_dien_gioi_thieu,
};

// ─── Dữ liệu Dùng đồ sẵn trong Kho (Đột phá 8) ───
export { danh_muc_dieu_huong, cac_giao_dien };
