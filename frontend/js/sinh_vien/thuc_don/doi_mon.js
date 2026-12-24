import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
const formatVnd = (v) => {
  const n = Math.round(Number(v || 0));
  return `${new Intl.NumberFormat('vi-VN').format(n > 0 ? n : 0)} VNĐ`;
};
async function mo_doi_mon(vung_chua, bua_an, mon_an, phien, khi_da_doi) {
  if (!phien?.csrfToken || !bua_an?.maBuaAn || !mon_an?.maPhienBan) return;
  return mo_mon_an_bo_chon_hop_thoai(vung_chua, {
    eyebrow: 'Đổi món ăn',
    title: `Thay cho: ${mon_an.tenMon}`,
    fetchUrl: `/meals/${bua_an.maBuaAn}/dishes/${mon_an.maPhienBan}/alternatives`,
    onPick: async (alt) => {
      await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/dishes/${mon_an.maPhienBan}/swap`, {
        method: 'POST',
        body: {
          maPhienBan: alt.maPhienBan,
        },
        csrf: phien.csrfToken,
      });
    },
    onDone: khi_da_doi,
  });
}
export { mo_doi_mon };
async function mo_them_mon(vung_chua, ke_hoach_ma, ngay, kind, nhan, phien, onAdded) {
  if (!phien?.csrfToken || !ke_hoach_ma) return;
  return mo_mon_an_bo_chon_hop_thoai(vung_chua, {
    eyebrow: 'Thêm món tự nấu',
    title: `Chọn món cho bữa ${nhan.toLocaleLowerCase('vi-VN')}`,
    fetchUrl: `/plans/${ke_hoach_ma}/eligible-dishes?ngayAn=${encodeURIComponent(ngay)}&loaiBua=${encodeURIComponent(kind)}`,
    onPick: async (alt) => {
      await yeu_cau_du_lieu(`/plans/${ke_hoach_ma}/meals/add-dish`, {
        method: 'POST',
        body: {
          ngayAn: ngay,
          loaiBua: kind,
          maPhienBan: alt.maPhienBan,
        },
        csrf: phien.csrfToken,
      });
    },
    onDone: onAdded,
  });
}
export { mo_them_mon };
async function mo_mon_an_bo_chon_hop_thoai(
  vung_chua,
  { eyebrow, title: tieu_de, fetchUrl: tai_dia_chi, onPick, onDone },
) {
  document.querySelector('#meal-swap-dialog')?.remove();
  const hop_thoai = document.createElement('dialog');
  hop_thoai.id = 'meal-swap-dialog';
  hop_thoai.className = 'profile-dialog meal-swap-dialog';
  hop_thoai.innerHTML = `
    <h2></h2>
    <p class="eyebrow"></p>
    <input type="search" name="q" class="meal-swap-search" placeholder="Tìm nhanh tên món…" aria-label="Tìm món">
    <div class="meal-swap-status" role="status">Đang tìm món phù hợp…</div>
    <div class="meal-swap-list"></div>
    <div class="editor-actions">
      <button type="button" class="auth-secondary meal-swap-close">Đóng</button>
    </div>
  `;
  hop_thoai.querySelector('.eyebrow').textContent = eyebrow;
  hop_thoai.querySelector('h2').textContent = tieu_de;
  const dong_hop_thoai = () => {
    hop_thoai.close();
    hop_thoai.remove();
  };
  hop_thoai.querySelector('.meal-swap-close').onclick = dong_hop_thoai;
  hop_thoai.addEventListener('cancel', (e) => {
    e.preventDefault();
    dong_hop_thoai();
  });
  hop_thoai.addEventListener('click', (e) => {
    if (e.target === hop_thoai) dong_hop_thoai();
  });
  (vung_chua.closest('main') || document.body).append(hop_thoai);
  sap_xep_hop_thoai(hop_thoai);
  hop_thoai.showModal();
  const trang_thai_phan_tu = hop_thoai.querySelector('.meal-swap-status');
  const danh_sach_phan_tu = hop_thoai.querySelector('.meal-swap-list');
  const tim_kiem_phan_tu = hop_thoai.querySelector('.meal-swap-search');
  let cac_muc = [];
  const hien_thi_danh_sach = () => {
    const q = tim_kiem_phan_tu.value.trim().toLocaleLowerCase('vi-VN');
    const filtered = q
      ? cac_muc.filter((x) => x.tenMon.toLocaleLowerCase('vi-VN').includes(q))
      : cac_muc;
    danh_sach_phan_tu.replaceChildren();
    if (!filtered.length) {
      trang_thai_phan_tu.hidden = false;
      trang_thai_phan_tu.textContent = cac_muc.length
        ? 'Không có món khớp từ khóa.'
        : 'Không có món phù hợp hồ sơ hiện tại.';
      return;
    }
    trang_thai_phan_tu.hidden = true;
    for (const alt of filtered) {
      const dong = document.createElement('div');
      dong.className = 'meal-swap-item';
      const anh = document.createElement('img');
      anh.className = 'menu-dish-photo';
      anh.src = lay_anh_mon(alt.tenMon, alt.loaiChayMan, alt.loaiMon, alt.duongDanAnh || '');
      anh.alt = alt.tenMon;
      anh.loading = 'lazy';
      const thong_tin = document.createElement('div');
      thong_tin.className = 'meal-swap-info';
      const ten = document.createElement('strong');
      ten.textContent = alt.tenMon;
      const meta = document.createElement('span');
      const che_do_an_nhan = alt.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn';
      meta.textContent = `${che_do_an_nhan} - ~${formatVnd(alt.cost)}`;
      thong_tin.append(ten, meta);
      const chon_nut = document.createElement('button');
      chon_nut.type = 'button';
      chon_nut.className = 'auth-primary meal-swap-pick';
      chon_nut.textContent = 'Chọn';
      chon_nut.onclick = async () => {
        chon_nut.disabled = true;
        chon_nut.textContent = 'Đang lưu…';
        try {
          await onPick(alt);
          dong_hop_thoai();
          if (onDone) await onDone();
        } catch (loi) {
          chon_nut.disabled = false;
          chon_nut.textContent = 'Chọn';
          trang_thai_phan_tu.hidden = false;
          trang_thai_phan_tu.textContent = loi.message || 'Không lưu được món.';
        }
      };
      dong.append(anh, thong_tin, chon_nut);
      danh_sach_phan_tu.append(dong);
    }
  };
  tim_kiem_phan_tu.oninput = hien_thi_danh_sach;
  try {
    const phan_hoi = await yeu_cau_du_lieu(tai_dia_chi);
    cac_muc = phan_hoi.items || [];
    hien_thi_danh_sach();
  } catch (loi) {
    trang_thai_phan_tu.hidden = false;
    trang_thai_phan_tu.textContent = loi.message || 'Không tải được danh sách món.';
  }
}
