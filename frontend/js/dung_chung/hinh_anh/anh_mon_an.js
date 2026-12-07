// Local real food photography mapping for Comi dishes
// Served directly from 'self' (/assets/dishes/) to comply 100% with Content-Security-Policy.

const LOCAL_DISH_PHOTOS = {
  // 1. Bắp cải luộc chấm nước tương (CHAY - luộc)
  'bắp cải luộc chấm nước tương': '/assets/dishes/bap-cai-luoc.jpg',
  // 2. Lạc rang muối (CHAY - rang)
  'lạc rang muối': '/assets/dishes/lac-rang-muoi.jpg',
  // 3. Đậu rán chấm nước tương tỏi ớt (CHAY - chiên)
  'đậu rán chấm nước tương tỏi ớt': '/assets/dishes/dau-ran.jpg',
  // 4. Bắp cải xào tỏi (MẶN - xào)
  'bắp cải xào tỏi': '/assets/dishes/bap-cai-xao.jpg',
  // 5. Thịt vai kho tiêu (MẶN - kho)
  'thịt vai kho tiêu': '/assets/dishes/thit-kho-tieu.jpg',
  // 6. Canh bí đỏ thịt bằm (MẶN - canh)
  'canh bí đỏ thịt bằm': '/assets/dishes/canh-bi-do.jpg',
  // 7. Canh cà chua trứng (MẶN - canh)
  'canh cà chua trứng': '/assets/dishes/canh-ca-chua-trung.jpg',
  // 8. Đậu phụ sốt cà chua / Đậu phụ sốt cà chua (mặn) (MẶN)
  'đậu phụ sốt cà chua': '/assets/dishes/dau-sot-ca.jpg',
  'đậu phụ sốt cà chua (mặn)': '/assets/dishes/dau-sot-ca.jpg',
  // 9. Cải ngồng xào tỏi (MẶN - xào)
  'cải ngồng xào tỏi': '/assets/dishes/cai-ngong-xao.jpg',
  // 10. Khoai tây xào tỏi (MẶN - xào)
  'khoai tây xào tỏi': '/assets/dishes/khoai-tay-xao.jpg',
  // 11. Rau lang luộc chấm nước tương (CHAY - luộc)
  'rau lang luộc chấm nước tương': '/assets/dishes/rau-lang-luoc.jpg',
  // 12. Canh nấm rơm đậu hũ (MẶN - canh)
  'canh nấm rơm đậu hũ': '/assets/dishes/canh-nam-rom.jpg',
  // 13. Mướp xào nấm (MẶN - xào)
  'mướp xào nấm': '/assets/dishes/muop-xao-nam.jpg',
  // 14. Canh cải ngọt thịt bằm (MẶN - canh)
  'canh cải ngọt thịt bằm': '/assets/dishes/canh-cai-ngot.jpg',
  // 15. Canh rau ngót thịt bằm (MẶN - canh)
  'canh rau ngót thịt bằm': '/assets/dishes/canh-rau-ngot.jpg',
  // 16. Su su luộc chấm nước tương tỏi ớt (CHAY - luộc)
  'su su luộc chấm nước tương tỏi ớt': '/assets/dishes/su-su-luoc.jpg',
  // 17. Cải thảo xào tỏi (CHAY - xào)
  'cải thảo xào tỏi': '/assets/dishes/cai-thao-xao.jpg',
  // 18. Khổ qua xào trứng (MẶN - xào)
  'khổ qua xào trứng': '/assets/dishes/kho-qua-xao-trung.jpg',
  // 19. Nấm rơm kho tiêu (CHAY - kho)
  'nấm rơm kho tiêu': '/assets/dishes/nam-rom-kho.jpg',
  // 20. Đậu hũ kho tiêu (CHAY - kho)
  'đậu hũ kho tiêu': '/assets/dishes/dau-hu-kho.jpg',
  // 21. Cà tím kho nước tương (CHAY - kho)
  'cà tím kho nước tương': '/assets/dishes/ca-tim-kho.jpg',
  // 22. Bún đậu hũ trộn dưa leo chay (CHAY - bún)
  'bún đậu hũ trộn dưa leo chay': '/assets/dishes/bun-chay.jpg',
  // 23. Cháo đậu xanh cà vỏ (CHAY - cháo)
  'cháo đậu xanh cà vỏ': '/assets/dishes/chao-dau-xanh.jpg',
  // Cơm trắng
  'cơm trắng': '/assets/dishes/com-trang.jpg',
  // Món bổ sung
  'canh bí đao đậu hũ nấm rơm': '/assets/dishes/canh-bi-dao.jpg',
  'canh cải thảo nấm rơm': '/assets/dishes/canh-cai-thao.jpg',
  'canh cải thảo đậu hũ chay': '/assets/dishes/canh-cai-thao.jpg',
  'canh bí đỏ đậu phộng chay': '/assets/dishes/canh-bi-do.jpg',
  'canh cà chua nấm rơm đậu hũ': '/assets/dishes/canh-nam-rom.jpg',
  'canh ức gà su su cà rốt': '/assets/dishes/canh-bi-dao.jpg',
  'đậu hũ áp chảo sốt cà chua chay': '/assets/dishes/dau-sot-ca.jpg',
  'cà tím kho nấm rơm': '/assets/dishes/ca-tim-kho.jpg',
  'cải thảo xào nấm rơm chay': '/assets/dishes/cai-thao-xao.jpg',
  'cải thảo xào thịt bằm': '/assets/dishes/cai-thao-xao.jpg',
  'bắp cải xào cà chua trứng gà': '/assets/dishes/bap-cai-xao.jpg',
  'bắp cải xào ức gà': '/assets/dishes/bap-cai-xao.jpg',
  'bí đao kho chay': '/assets/dishes/bi-dao-kho.jpg',
  'ức gà kho gừng': '/assets/dishes/ga-kho-gung.jpg',
  'trứng chiên nấm rơm': '/assets/dishes/trung-chien-nam.jpg',
  'trứng hấp sốt thịt heo bằm': '/assets/dishes/trung-chien-nam.jpg',
  'xôi đậu xanh nồi cơm điện': '/assets/dishes/xoi-dau-xanh.jpg',
  'nui xào cà rốt nấm rơm đậu hũ': '/assets/dishes/nui-xao.jpg',
  'nui sốt cà chua thịt heo xay': '/assets/dishes/nui-xao.jpg',
  'bánh mì trứng ốp la dưa leo': '/assets/dishes/banh-mi-trung.jpg',
  'bánh mì đậu hũ áp chảo cà chua': '/assets/dishes/banh-mi-trung.jpg',
  'bánh mì thịt bằm sốt cà chua': '/assets/dishes/banh-mi-trung.jpg',
  'bánh mì nấm rơm áp chảo dưa leo': '/assets/dishes/banh-mi-trung.jpg',
  'bánh mì chấm xíu mại sốt cà chua': '/assets/dishes/banh-mi-trung.jpg',
  'su su cà rốt xào nấm rơm': '/assets/dishes/muop-xao-nam.jpg',
  'đậu hũ hấp tương gừng': '/assets/dishes/dau-hu-kho.jpg',
};
const CATEGORY_FALLBACKS = {
  CHAY: '/assets/dishes/bap-cai-luoc.jpg',
  CANH: '/assets/dishes/canh-rau-ngot.jpg',
  KHO: '/assets/dishes/thit-kho-tieu.jpg',
  XAO: '/assets/dishes/bap-cai-xao.jpg',
  CHIEN_RAN: '/assets/dishes/dau-ran.jpg',
  LUOC_HAP: '/assets/dishes/bap-cai-luoc.jpg',
  DEFAULT_MAN: '/assets/dishes/default-dish.jpg',
};
const PHOTO_VERSION = '20261207-photos-v3';
function withPhotoVersion(url) {
  if (!url || typeof url !== 'string') return url;
  const trimmed = url.trim();
  if (
    (trimmed.startsWith('/assets/dishes/') || trimmed.startsWith('/assets/ingredients/')) &&
    !trimmed.includes('?')
  ) {
    return `${trimmed}?v=${PHOTO_VERSION}`;
  }
  return trimmed;
}
function lay_anh_mon(mon_an_ten = '', loaiChayMan = 'MAN', loaiMon = '', dbUrl = '') {
  return withPhotoVersion(_lay_anh_mon_raw(mon_an_ten, loaiChayMan, loaiMon, dbUrl));
}
function _lay_anh_mon_raw(mon_an_ten = '', loaiChayMan = 'MAN', loaiMon = '', dbUrl = '') {
  if (dbUrl && typeof dbUrl === 'string' && dbUrl.trim()) {
    return dbUrl.trim();
  }
  const khoa = mon_an_ten.trim().toLowerCase();
  if (LOCAL_DISH_PHOTOS[khoa]) {
    return LOCAL_DISH_PHOTOS[khoa];
  }
  if (khoa.includes('cơm')) return '/assets/dishes/com-trang.jpg';
  if (khoa.includes('bánh mì')) return '/assets/dishes/banh-mi-trung.jpg';
  if (khoa.includes('nui')) return '/assets/dishes/nui-xao.jpg';
  if (khoa.includes('xôi')) return '/assets/dishes/xoi-dau-xanh.jpg';
  if (khoa.includes('bún') || khoa.includes('miến') || khoa.includes('phở'))
    return '/assets/dishes/bun-chay.jpg';
  if (khoa.includes('cháo')) return '/assets/dishes/chao-dau-xanh.jpg';
  if (khoa.includes('canh') || khoa.includes('súp')) {
    if (khoa.includes('bí đỏ')) return '/assets/dishes/canh-bi-do.jpg';
    if (khoa.includes('bí đao')) return '/assets/dishes/canh-bi-dao.jpg';
    if (khoa.includes('cải thảo')) return '/assets/dishes/canh-cai-thao.jpg';
    if (khoa.includes('nấm')) return '/assets/dishes/canh-nam-rom.jpg';
    if (khoa.includes('cà chua')) return '/assets/dishes/canh-ca-chua-trung.jpg';
    return '/assets/dishes/canh-rau-ngot.jpg';
  }
  if (loaiChayMan === 'CHAY') {
    if (khoa.includes('bí đao') && khoa.includes('kho')) return '/assets/dishes/bi-dao-kho.jpg';
    if (khoa.includes('cà tím')) return '/assets/dishes/ca-tim-kho.jpg';
    if (khoa.includes('cải thảo')) return '/assets/dishes/cai-thao-xao.jpg';
    if (khoa.includes('đậu') && khoa.includes('sốt cà')) return '/assets/dishes/dau-sot-ca.jpg';
    if (khoa.includes('đậu') && khoa.includes('kho')) return '/assets/dishes/dau-hu-kho.jpg';
    if (khoa.includes('đậu') || khoa.includes('tofu')) return '/assets/dishes/dau-ran.jpg';
    if (khoa.includes('nấm')) return '/assets/dishes/nam-rom-kho.jpg';
    if (khoa.includes('lạc') || khoa.includes('đậu phộng'))
      return '/assets/dishes/lac-rang-muoi.jpg';
    return CATEGORY_FALLBACKS.CHAY;
  }
  if (khoa.includes('gà') && khoa.includes('kho')) return '/assets/dishes/ga-kho-gung.jpg';
  if (khoa.includes('kho') || khoa.includes('rim')) return '/assets/dishes/thit-kho-tieu.jpg';
  if (khoa.includes('trứng')) return '/assets/dishes/trung-chien-nam.jpg';
  if (khoa.includes('bắp cải') && khoa.includes('xào')) return '/assets/dishes/bap-cai-xao.jpg';
  if (khoa.includes('cải thảo') && khoa.includes('xào')) return '/assets/dishes/cai-thao-xao.jpg';
  if (
    khoa.includes('xào') ||
    khoa.includes('cải') ||
    khoa.includes('muống') ||
    khoa.includes('mướp')
  )
    return '/assets/dishes/cai-ngong-xao.jpg';
  if (loaiMon && CATEGORY_FALLBACKS[loaiMon]) {
    return CATEGORY_FALLBACKS[loaiMon];
  }
  return CATEGORY_FALLBACKS.DEFAULT_MAN;
}
export { lay_anh_mon };
const tuy_chon_cac_anh_khoa = 'comi_custom_ingredient_photos';
function lay_anh_nguyen_lieu_rieng(ten_hoac_ma = '') {
  try {
    const goc = localStorage.getItem(tuy_chon_cac_anh_khoa);
    if (!goc) return null;
    const bang_anh_xa = JSON.parse(goc);
    const khoa = (ten_hoac_ma || '').trim().toLowerCase();
    return bang_anh_xa[khoa] || null;
  } catch {
    return null;
  }
}
export { lay_anh_nguyen_lieu_rieng };
function lay_anh_nguyen_lieu(ten = '', nhom_ten = '', dbUrl = '') {
  return withPhotoVersion(_lay_anh_nguyen_lieu_raw(ten, nhom_ten, dbUrl));
}
function _lay_anh_nguyen_lieu_raw(ten = '', nhom_ten = '', dbUrl = '') {
  if (dbUrl && typeof dbUrl === 'string' && dbUrl.trim()) {
    return dbUrl.trim();
  }
  const k = (ten || '').trim().toLowerCase();
  const tuy_chon = lay_anh_nguyen_lieu_rieng(k);
  if (tuy_chon) return tuy_chon;
  const g = (nhom_ten || '').trim().toLowerCase();

  // 1. By specific ingredient name
  if (k.includes('cà chua')) return '/assets/ingredients/ca-chua.jpg';
  if (k.includes('thịt bò') || k.includes('bò')) return '/assets/ingredients/thit-bo.jpg';
  if (k.includes('đậu rồng')) return '/assets/ingredients/dau-rong.jpg';
  if (k.includes('cà rốt')) return '/assets/ingredients/ca-rot.jpg';
  if (k.includes('khoai tây') || k.includes('khoai lang') || k.includes('khoai'))
    return '/assets/ingredients/khoai-tay.jpg';
  if (
    k.includes('thịt heo') ||
    k.includes('thịt lợn') ||
    k.includes('thịt nạc') ||
    k.includes('thịt bằm') ||
    k.includes('thịt vai') ||
    k.includes('sườn')
  )
    return '/assets/ingredients/thit-heo.jpg';
  if (k.includes('thịt gà') || k.includes('gà')) return '/assets/ingredients/thit-ga.jpg';
  if (k.includes('đậu cô ve') || k.includes('đậu cove') || k.includes('đậu đũa'))
    return '/assets/ingredients/dau-rong.jpg';
  if (k.includes('đậu hũ') || k.includes('đậu phụ') || k.includes('tofu'))
    return '/assets/ingredients/dau-hu.jpg';
  if (
    k.includes('cá') ||
    k.includes('tôm') ||
    k.includes('mực') ||
    k.includes('hải sản') ||
    k.includes('cua')
  )
    return '/assets/ingredients/hai-san.jpg';
  if (k.includes('nấm') || k.includes('mộc nhĩ')) return '/assets/ingredients/nam.jpg';
  if (k.includes('trứng')) return '/assets/ingredients/trung.jpg';
  if (k.includes('dưa leo') || k.includes('dưa chuột')) return '/assets/ingredients/dua-leo.jpg';
  if (k.includes('bắp') || k.includes('ngô')) return '/assets/ingredients/bap.jpg';
  if (k.includes('hành lá')) return '/assets/ingredients/hanh-la.jpg';
  if (
    k.includes('hành') ||
    k.includes('tỏi') ||
    k.includes('ớt') ||
    k.includes('gừng') ||
    k.includes('sả')
  )
    return '/assets/ingredients/hanh-toi-ot.jpg';
  if (
    k.includes('tiêu') ||
    k.includes('muối') ||
    k.includes('đường') ||
    k.includes('nước mắm') ||
    k.includes('dầu hào') ||
    k.includes('nước tương') ||
    k.includes('xì dầu') ||
    k.includes('dầu ăn') ||
    k.includes('giấm') ||
    k.includes('sa tế')
  )
    return '/assets/ingredients/gia-vi.jpg';
  if (
    k.includes('gạo') ||
    k.includes('cơm') ||
    k.includes('bột') ||
    k.includes('bún') ||
    k.includes('mì') ||
    k.includes('phở') ||
    k.includes('miến') ||
    k.includes('đậu xanh') ||
    k.includes('đậu đen') ||
    k.includes('lạc') ||
    k.includes('đậu phộng')
  )
    return '/assets/ingredients/gao-ngu-coc.jpg';
  if (
    k.includes('rau') ||
    k.includes('cải') ||
    k.includes('muống') ||
    k.includes('ngót') ||
    k.includes('mồng tơi') ||
    k.includes('bắp cải') ||
    k.includes('su su') ||
    k.includes('mướp') ||
    k.includes('bí') ||
    k.includes('bầu') ||
    k.includes('xà lách')
  )
    return '/assets/ingredients/rau-xanh.jpg';

  // 2. By group match
  if (g.includes('thịt')) return '/assets/ingredients/thit-heo.jpg';
  if (g.includes('rau') || g.includes('củ') || g.includes('quả') || g.includes('nấm'))
    return '/assets/ingredients/rau-xanh.jpg';
  if (g.includes('thủy') || g.includes('hải sản') || g.includes('cá'))
    return '/assets/ingredients/hai-san.jpg';
  if (g.includes('trứng')) return '/assets/ingredients/trung.jpg';
  if (g.includes('đậu')) return '/assets/ingredients/dau-hu.jpg';
  if (g.includes('gia vị') || g.includes('dầu')) return '/assets/ingredients/gia-vi.jpg';
  if (g.includes('ngũ cốc') || g.includes('gạo') || g.includes('tinh bột'))
    return '/assets/ingredients/gao-ngu-coc.jpg';
  return '/assets/ingredients/default-ingredient.jpg';
}
export { lay_anh_nguyen_lieu };
function lay_bieu_tuong_nhom(nhom_ten = '') {
  const g = (nhom_ten || '').trim().toLowerCase();
  if (g.includes('thịt')) return '🥩';
  if (g.includes('thủy') || g.includes('hải sản') || g.includes('cá')) return '🐟';
  if (g.includes('rau') || g.includes('củ') || g.includes('nấm')) return '🥦';
  if (g.includes('trứng')) return '🥚';
  if (g.includes('đậu') || g.includes('hạt')) return '🫘';
  if (g.includes('ngũ cốc') || g.includes('gạo') || g.includes('tinh bột')) return '🌾';
  if (g.includes('gia vị') || g.includes('dầu')) return '🧂';
  if (g.includes('sữa')) return '🥛';
  return '🥕';
}
export { lay_bieu_tuong_nhom };
