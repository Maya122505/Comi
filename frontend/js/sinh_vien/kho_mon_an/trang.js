import {
  sap_xep_hop_thoai,
  hien_noi_dung_cong_thuc,
} from '../../dung_chung/hop_thoai/noi_dung.js?v=20261207-unit-abbr-v1';
import {
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
  thay_duong_dan,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261204-oop-v1';
import { gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261204-oop-v1';
import {
  khoi_tao_de_xuat,
  mo_lich_su_de_xuat,
  mo_sua_de_xuat,
} from '../de_xuat_mon/trang.js?v=20261204-oop-v1';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261207-photos-v3';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261204-oop-v1';
const cac_bua_an = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
function tao_phan_tu(the, van_ban, lop_css) {
  const phan_tu = document.createElement(the);
  if (van_ban !== undefined) phan_tu.textContent = van_ban;
  if (lop_css) phan_tu.className = lop_css;
  return phan_tu;
}
function de_xuat_thao_tac_noi_dung(nhan, ky_hieu) {
  return `${bieu_tuong(ky_hieu, 'catalog-action-icon')}<span class="catalog-action-label">${nhan}</span>`;
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangKhoMonAn {
  constructor(vung_chua, tham_so = new URLSearchParams(), phien_da_xac_minh) {
    this.vung_chua = vung_chua;
    this.tham_so = tham_so;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.vung_chua.innerHTML = `<section class="card catalog-toolbar"><div class="catalog-heading"><h2>Kho món ăn</h2><div class="catalog-header-actions" aria-busy="true"><button type="button" class="auth-primary" aria-label="Đề xuất món ăn" disabled>${de_xuat_thao_tac_noi_dung('Đề xuất món ăn', 'plus')}</button></div></div><form id="student-catalog-search"><label class="catalog-search-field"><div class="search-input-box"><input name="q" type="search" placeholder="Nhập tên món ăn cần tìm…" aria-label="Tìm tên món"><button type="submit" class="catalog-search-btn"><span>Tìm món</span></button></div></label></form><div class="catalog-filter-controls" role="group" aria-label="Lọc kho món">
    <select id="catalog-dish-type" aria-label="Loại món">
      <option value="">Tất cả loại món</option><option value="CANH">Canh</option><option value="KHO">Kho</option>
      <option value="XAO">Xào</option><option value="CHIEN_RAN">Chiên/rán</option><option value="LUOC_HAP">Luộc/hấp</option>
      <option value="MON_NUOC">Món nước</option><option value="MON_TINH_BOT">Cơm/bún/mì</option><option value="KHAC">Khác</option>
    </select>
    <button type="button" class="catalog-filter-chip" id="catalog-favorite-filter" aria-pressed="false"><span class="catalog-favorite-heart" aria-hidden="true">♥</span> Yêu thích</button>
  </div><p id="student-catalog-status" role="status"></p></section><div id="catalog-proposals" data-loading="true"></div><div id="student-catalog-list"></div><nav id="student-catalog-pagination" aria-label="Phân trang kho món"></nav>`;
    trang.trang_thai = trang.vung_chua.querySelector('#student-catalog-status');
    trang.danh_sach = trang.vung_chua.querySelector('#student-catalog-list');
    trang.pagination = trang.vung_chua.querySelector('#student-catalog-pagination');
    trang.thu_tu = 0;
    trang.trang = 1;
    trang.yeu_thich_tap = new Set();
    trang.csrf_ma_xac_thuc = null;
    trang.phien_yeu_cau = trang.phien_da_xac_minh
      ? Promise.resolve(trang.phien_da_xac_minh)
      : yeu_cau_xac_thuc('me');
    Promise.all([
      trang.phien_yeu_cau.catch(() => null),
      yeu_cau_du_lieu('/favorites').catch(() => ({
        favorites: [],
      })),
    ]).then(([me, yeu_thich_phan_hoi]) => {
      if (me?.csrfToken) trang.csrf_ma_xac_thuc = me.csrfToken;
      if (Array.isArray(yeu_thich_phan_hoi?.favorites)) {
        trang.yeu_thich_tap = new Set(yeu_thich_phan_hoi.favorites);
        if (trang.chi_yeu_thich) trang.tai();
        trang.vung_chua.querySelectorAll('.dish-fav-btn').forEach((nut) => {
          const la_yeu_thich = trang.yeu_thich_tap.has(Number(nut.dataset.dishId));
          nut.classList.toggle('is-fav', la_yeu_thich);
          nut.setAttribute('aria-pressed', String(la_yeu_thich));
        });
      }
    });
    trang.ban_dau_yeu_thich =
      trang.tham_so?.get('fav') === '1' || trang.tham_so?.get('type') === 'FAVORITE';
    trang.chi_yeu_thich = trang.ban_dau_yeu_thich;
    trang.dang_chon_loai = '';
    trang.loai_loc = trang.vung_chua.querySelector('#catalog-dish-type');
    trang.yeu_thich_loc = trang.vung_chua.querySelector('#catalog-favorite-filter');
    if (trang.chi_yeu_thich) {
      trang.yeu_thich_loc.setAttribute('aria-pressed', 'true');
      trang.yeu_thich_loc.classList.add('is-active');
    }
    trang.loai_loc.onchange = () => {
      trang.dang_chon_loai = trang.loai_loc.value;
      trang.trang = 1;
      trang.tai();
    };
    trang.yeu_thich_loc.onclick = () => {
      trang.chi_yeu_thich = !trang.chi_yeu_thich;
      trang.yeu_thich_loc.setAttribute('aria-pressed', String(trang.chi_yeu_thich));
      trang.yeu_thich_loc.classList.toggle('is-active', trang.chi_yeu_thich);
      trang.trang = 1;
      trang.tai();
    };
    trang.vung_chua.querySelector('#student-catalog-search').onsubmit = (su_kien) => {
      su_kien.preventDefault();
      trang.trang = 1;
      trang.tai();
    };
    try {
      const phien = await trang.phien_yeu_cau;
      if (!trang.vung_chua.isConnected) return;
      const cac_de_xuat_vung_chua = trang.vung_chua.querySelector('#catalog-proposals');
      const cac_thao_tac = trang.vung_chua.querySelector('.catalog-header-actions');
      const historyBtn = tao_phan_tu('button', 'Đề xuất của tôi', 'auth-secondary');
      historyBtn.type = 'button';
      historyBtn.setAttribute('aria-label', 'Đề xuất của tôi');
      historyBtn.title = 'Đề xuất của tôi';
      historyBtn.innerHTML = de_xuat_thao_tac_noi_dung('Đề xuất của tôi', 'menu');
      historyBtn.onclick = () => mo_lich_su_de_xuat(trang.vung_chua);
      cac_thao_tac.prepend(historyBtn);
      const chuan_bi_cac_de_xuat = khoi_tao_de_xuat(
        cac_de_xuat_vung_chua,
        (mo, phan) => {
          if (!trang.vung_chua.isConnected) return;
          mo.setAttribute('aria-label', 'Đề xuất món ăn');
          mo.title = 'Đề xuất món ăn';
          mo.innerHTML = de_xuat_thao_tac_noi_dung('Đề xuất món ăn', 'plus');
          cac_thao_tac.replaceChildren(historyBtn, mo);
          phan.className = 'catalog-feedback';
          phan.querySelector('h2').remove();
        },
        phien,
      ).finally(() => {
        if (!trang.vung_chua.isConnected) return;
        cac_thao_tac.setAttribute('aria-busy', 'false');
        cac_de_xuat_vung_chua.dataset.loading = 'false';
        if (!cac_thao_tac.querySelector('#proposal-open')) cac_thao_tac.replaceChildren(historyBtn);
      });
      gan_ban_nhap(
        trang.vung_chua.querySelector('#student-catalog-search'),
        'student-catalog-search',
      );
      await Promise.allSettled([trang.tai(), chuan_bi_cac_de_xuat]);
      if (trang.tham_so?.get('open_proposal') || location.hash.includes('open_proposal=')) {
        const dich_mon_an =
          trang.tham_so?.get('open_proposal') ||
          new URLSearchParams(location.hash.split('?')[1] || '').get('open_proposal') ||
          '';
        try {
          const du_lieu = await yeu_cau_du_lieu('/proposals');
          const clean = (dich_mon_an || '').trim().toLowerCase();
          const da_khop = du_lieu.items.find((it) =>
            (it.tenMon || '').toLowerCase().includes(clean),
          );
          if (da_khop) {
            mo_sua_de_xuat(da_khop, da_khop.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
          } else {
            mo_lich_su_de_xuat(trang.vung_chua, undefined, true, dich_mon_an);
          }
        } catch {
          mo_lich_su_de_xuat(trang.vung_chua, undefined, true, dich_mon_an);
        }
        thay_duong_dan('#/dishes');
      } else if (
        trang.tham_so?.get('history') === 'open' ||
        location.hash.includes('history=open')
      ) {
        const dich_mon_an =
          trang.tham_so?.get('dish') ||
          new URLSearchParams(location.hash.split('?')[1] || '').get('dish') ||
          '';
        mo_lich_su_de_xuat(trang.vung_chua, undefined, true, dich_mon_an);
        if (location.hash.includes('history=open')) {
          thay_duong_dan('#/dishes');
        }
      }
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.trang_thai.textContent = loi.message;
      const lien_ket = tao_phan_tu('a', 'Đăng nhập tại Hồ sơ', 'soft-link');
      lien_ket.href = '#/profile';
      trang.trang_thai.append(lien_ket);
    }
  }
  o_chon_loc = (loai) => {
    const trang = this;
    trang.dang_chon_loai = loai;
    const cac_mon_yeu_thich = loai === 'FAVORITE';
    trang.yeu_thich_loc.setAttribute('aria-pressed', String(cac_mon_yeu_thich));
    trang.yeu_thich_loc.classList.toggle('is-active', cac_mon_yeu_thich);
    trang.trang = 1;
    trang.tai();
  };
  chi_tiet = async (ma) => {
    const trang = this;
    const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog recipe-dialog');
    hop_thoai.setAttribute('aria-label', 'Công thức hiện hành');
    const bang_noi_dung = tao_phan_tu('div', 'Đang tải công thức…');
    bang_noi_dung.setAttribute('role', 'status');
    const dong = tao_phan_tu('button', 'Đóng', 'auth-secondary');
    dong.type = 'button';
    dong.onclick = () => hop_thoai.close();
    hop_thoai.append(tao_phan_tu('h2', 'Công thức hiện hành'), bang_noi_dung, dong);
    trang.vung_chua.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    sap_xep_hop_thoai(hop_thoai, {
      size: 'wide',
    });
    hop_thoai.showModal();
    async function tai_chi_tiet() {
      bang_noi_dung.textContent = 'Đang tải công thức…';
      try {
        const du_lieu = await yeu_cau_du_lieu('/catalog/dishes/' + ma);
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
    const yeu_cau = ++trang.thu_tu;
    trang.danh_sach.replaceChildren();
    trang.pagination.replaceChildren();
    trang.trang_thai.textContent = 'Đang tải kho món…';
    try {
      const q = trang.vung_chua.querySelector('[name=q]').value;
      let du_lieu;
      if (trang.chi_yeu_thich || trang.dang_chon_loai) {
        const dau = await yeu_cau_du_lieu(`/catalog/dishes?q=${encodeURIComponent(q)}&page=1`);
        if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
        const lon_nhat_cac_trang = dau.totalPages || 1;
        const rest =
          lon_nhat_cac_trang > 1
            ? await Promise.all(
                Array.from(
                  {
                    length: lon_nhat_cac_trang - 1,
                  },
                  (_, i) =>
                    yeu_cau_du_lieu(`/catalog/dishes?q=${encodeURIComponent(q)}&page=${i + 2}`),
                ),
              )
            : [];
        if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
        const tat_ca_cac_muc = [...dau.items, ...rest.flatMap((r) => r.items)].filter(
          (dong) =>
            (!trang.chi_yeu_thich || trang.yeu_thich_tap.has(dong.maMon)) &&
            (!trang.dang_chon_loai || dong.loaiMon === trang.dang_chon_loai),
        );
        const trang_kich_thuoc = 21;
        const tong_cac_trang = Math.max(1, Math.ceil(tat_ca_cac_muc.length / trang_kich_thuoc));
        if (trang.trang > tong_cac_trang) trang.trang = tong_cac_trang;
        const slice = tat_ca_cac_muc.slice(
          (trang.trang - 1) * trang_kich_thuoc,
          trang.trang * trang_kich_thuoc,
        );
        du_lieu = {
          items: slice,
          total: tat_ca_cac_muc.length,
          totalPages: tong_cac_trang,
          pageSize: trang_kich_thuoc,
          hasMore: trang.trang < tong_cac_trang,
        };
      } else {
        du_lieu = await yeu_cau_du_lieu(
          `/catalog/dishes?q=${encodeURIComponent(q)}&page=${trang.trang}`,
        );
      }
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.danh_sach.replaceChildren();
      trang.pagination.replaceChildren();
      trang.trang_thai.textContent = du_lieu.items.length ? '' : 'Không tìm thấy món phù hợp.';
      for (const dong of du_lieu.items) {
        const the = tao_phan_tu('section', undefined, 'card catalog-dish');
        const anh_khung = tao_phan_tu('div', undefined, 'dish-photo-wrap');
        const anh = document.createElement('img');
        anh.className = 'dish-photo';
        anh.src = lay_anh_mon(
          dong.tenMon,
          dong.loaiChayMan,
          dong.loaiMon,
          dong.duongDanAnh || '',
        );
        anh.alt = dong.tenMon;
        anh.loading = 'lazy';
        const isChay = dong.loaiChayMan === 'CHAY';
        const la_rieng = dong.trangThai === 'RIENG_TU';
        const nhan = (isChay ? 'Chay' : 'Mặn') + (la_rieng ? ' / Món riêng' : '');
        const loai_nhan = tao_phan_tu(
          'span',
          nhan,
          'dish-type ' + (isChay ? 'is-chay' : 'is-man') + (la_rieng ? ' is-private' : ''),
        );
        anh_khung.append(anh);
        const noi_dung = tao_phan_tu('div', undefined, 'dish-card-body');
        const tieu_de_dong = tao_phan_tu('div', undefined, 'dish-title-row');
        const tieu_de_phan_tu = tao_phan_tu('h3', dong.tenMon);
        tieu_de_phan_tu.title = dong.tenMon;
        tieu_de_dong.append(tieu_de_phan_tu, loai_nhan);
        const giao_dien = tao_phan_tu('button', undefined, 'auth-secondary catalog-view-btn');
        giao_dien.type = 'button';
        giao_dien.innerHTML =
          '<svg class="recipe-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path></svg><span>Xem công thức</span>';
        giao_dien.onclick = () => trang.chi_tiet(dong.maMon);
        const yeu_thich_nut = tao_phan_tu(
          'button',
          undefined,
          'dish-fav-btn' + (trang.yeu_thich_tap.has(dong.maMon) ? ' is-fav' : ''),
        );
        yeu_thich_nut.innerHTML =
          '<svg class="dish-fav-heart" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21 2.9 12a5.3 5.3 0 0 1 7.5-7.5L12 6.1l1.6-1.6a5.3 5.3 0 0 1 7.5 7.5z"/></svg>';
        yeu_thich_nut.type = 'button';
        yeu_thich_nut.dataset.dishId = String(dong.maMon);
        yeu_thich_nut.setAttribute('aria-pressed', String(trang.yeu_thich_tap.has(dong.maMon)));
        yeu_thich_nut.setAttribute('aria-label', `Yêu thích ${dong.tenMon}`);
        yeu_thich_nut.title = 'Yêu thích';
        yeu_thich_nut.onclick = async () => {
          if (!trang.csrf_ma_xac_thuc) return;
          yeu_thich_nut.disabled = true;
          try {
            const phan_hoi = await yeu_cau_du_lieu(`/favorites/${dong.maMon}/toggle`, {
              method: 'POST',
              csrf: trang.csrf_ma_xac_thuc,
            });
            trang.yeu_thich_tap = new Set(phan_hoi.favorites || []);
            const hien_tai_yeu_thich = trang.yeu_thich_tap.has(dong.maMon);
            yeu_thich_nut.classList.toggle('is-fav', hien_tai_yeu_thich);
            yeu_thich_nut.setAttribute('aria-pressed', String(hien_tai_yeu_thich));
            if (trang.dang_chon_loai === 'FAVORITE' && !hien_tai_yeu_thich) trang.tai();
          } finally {
            yeu_thich_nut.disabled = false;
          }
        };
        const cac_thao_tac_dong = tao_phan_tu('div', undefined, 'dish-card-actions');
        cac_thao_tac_dong.append(giao_dien, yeu_thich_nut);
        noi_dung.append(tieu_de_dong, cac_thao_tac_dong);
        the.append(anh_khung, noi_dung);
        trang.danh_sach.append(the);
      }
      const tong_cac_trang =
        du_lieu.totalPages ||
        (du_lieu.total
          ? Math.ceil(du_lieu.total / (du_lieu.pageSize || 21))
          : du_lieu.hasMore
            ? trang.trang + 1
            : trang.trang);
      const truoc_do = tao_phan_tu('button', '‹', 'catalog-page-arrow');
      truoc_do.setAttribute('aria-label', 'Trang trước');
      truoc_do.type = 'button';
      truoc_do.disabled = trang.trang === 1;
      truoc_do.onclick = () => {
        if (trang.trang > 1) {
          trang.trang -= 1;
          trang.tai();
        }
      };
      trang.pagination.append(truoc_do);
      function them_trang_nut(p) {
        if (p === trang.trang) {
          const hien_tai = tao_phan_tu('span', String(p), 'catalog-page-current');
          hien_tai.setAttribute('aria-label', `Trang ${p}`);
          hien_tai.setAttribute('aria-current', 'page');
          trang.pagination.append(hien_tai);
        } else {
          const so_nut = tao_phan_tu('button', String(p), 'catalog-page-num');
          so_nut.type = 'button';
          so_nut.setAttribute('aria-label', `Đến trang ${p}`);
          so_nut.onclick = () => {
            trang.trang = p;
            trang.tai();
          };
          trang.pagination.append(so_nut);
        }
      }
      function them_dau_ba_cham() {
        const phan_tu = tao_phan_tu('span', '…', 'catalog-page-ellipsis');
        phan_tu.setAttribute('aria-hidden', 'true');
        trang.pagination.append(phan_tu);
      }
      if (tong_cac_trang <= 7) {
        for (let p = 1; p <= tong_cac_trang; p++) them_trang_nut(p);
      } else {
        them_trang_nut(1);
        if (trang.trang > 3) them_dau_ba_cham();
        const ngay_bat_dau = Math.max(2, trang.trang - 1);
        const ket_thuc = Math.min(tong_cac_trang - 1, trang.trang + 1);
        for (let p = ngay_bat_dau; p <= ket_thuc; p++) them_trang_nut(p);
        if (trang.trang < tong_cac_trang - 2) them_dau_ba_cham();
        them_trang_nut(tong_cac_trang);
      }
      const tiep_theo = tao_phan_tu('button', '›', 'catalog-page-arrow');
      tiep_theo.setAttribute('aria-label', 'Trang sau');
      tiep_theo.type = 'button';
      tiep_theo.disabled = trang.trang >= tong_cac_trang || !du_lieu.hasMore;
      tiep_theo.onclick = () => {
        if (trang.trang < tong_cac_trang && du_lieu.hasMore) {
          trang.trang += 1;
          trang.tai();
        }
      };
      trang.pagination.append(tiep_theo);
    } catch (loi) {
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.thu_tu) return;
      trang.trang_thai.textContent = 'Chưa thể tải kho món. ' + loi.message;
      const thu_lai = tao_phan_tu('button', 'Thử lại kho món', 'auth-secondary');
      thu_lai.type = 'button';
      thu_lai.onclick = trang.tai;
      trang.trang_thai.append(thu_lai);
    }
  };
}
function khoi_tao_kho_mon_an(...tham_so) {
  return new TrangKhoMonAn(...tham_so).khoi_tao();
}
export { khoi_tao_kho_mon_an };
