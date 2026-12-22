import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261222-theme-icons';
import {
  xem_cong_thuc_bua,
  che_do_an_bua,
  suy_ra_che_do_an_ngay,
} from '../thuc_don/cong_thuc.js?v=20261222-theme-icons';
import { mo_doi_mon, mo_them_mon } from '../thuc_don/doi_mon.js?v=20261222-theme-icons';
import { luu_an_ngoai_co_xac_nhan } from '../thuc_don/an_ngoai.js?v=20261217-rc1';
import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261217-rc1';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261222-theme-icons';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261222-ui-unify';
const cac_bua_an = {
  SANG: 'Sáng',
  TRUA: 'Trưa',
  TOI: 'Tối',
};
const lam_tron_nghin = (gia_tri) => {
  if (gia_tri === null || gia_tri === undefined || gia_tri === '') return 0n;
  try {
    const [phan_nguyen, phan_le] = String(gia_tri).split('.');
    let goc = BigInt(phan_nguyen || '0');
    if (phan_le && /[1-9]/.test(phan_le)) goc += 1n;
    if (goc <= 0n) return 0n;
    return ((goc + 999n) / 1000n) * 1000n;
  } catch {
    return 0n;
  }
};
const dinh_dang_tien = (gia_tri) =>
  `${new Intl.NumberFormat('vi-VN').format(lam_tron_nghin(gia_tri))} VNĐ`;
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangChu extends TrangCoSo {
  constructor(vung_chua, phien) {
    super(vung_chua, phien);
    this.vung_chua = vung_chua;
    this.phien = phien;
  }
  async khoi_tao() {
    const trang = this;
    trang.thuc_don_thao_tac = trang.vung_chua.querySelector('#home-menu-action');
    trang.hang_ngay = trang.vung_chua.querySelector('#home-daily-budget');
    trang.ngan_sach = trang.vung_chua.querySelector('#home-budget');
    trang.ngan_sach_trang_thai = trang.vung_chua.querySelector('#home-budget-status');
    trang.hom_nay_vung_chua = trang.vung_chua.querySelector('#home-today');
    if (!trang.phien) {
      if (trang.hang_ngay) trang.hang_ngay.textContent = 'Đăng nhập để xem';
      if (trang.ngan_sach) trang.ngan_sach.textContent = 'Đăng nhập để xem';
      if (trang.ngan_sach_trang_thai) trang.ngan_sach_trang_thai.textContent = '';
      trang.hom_nay_vung_chua.textContent = 'Đăng nhập tại Hồ sơ để xem thực đơn đã xác nhận.';
      return;
    }
    trang.da_luu_hang_ngay_ngan_sach = null;
    trang.da_luu_hom_nay_chi_phi = null;
    trang.tuan_an_ngoai_cac_bua_an = [];
    trang.yeu_thich_tap = new Set();
    yeu_cau_du_lieu('/favorites')
      .then((phan_hoi) => {
        if (Array.isArray(phan_hoi?.favorites)) trang.yeu_thich_tap = new Set(phan_hoi.favorites);
      })
      .catch(() => {});
    trang.da_luu_ho_so = null;
    trang.profileInFlight = undefined;
    trang.hom_nay = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Asia/Ho_Chi_Minh',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).format(new Date());
    await Promise.allSettled([trang.tai_ngan_sach(), trang.tai_hom_nay()]);
  }
  hien_thuc_don_thao_tac = (co_ke_hoach) => {
    const trang = this;
    const nhan = co_ke_hoach ? 'Xem thực đơn tuần' : 'Lập thực đơn tuần';
    trang.thuc_don_thao_tac.innerHTML = `<span>${nhan}</span> ${bieu_tuong('arrow')}`;
    trang.thuc_don_thao_tac.setAttribute('aria-label', nhan);
    trang.thuc_don_thao_tac.classList.toggle('home-plan-create', !co_ke_hoach);
    trang.thuc_don_thao_tac.hidden = false;
  };
  cap_nhat_ngan_sach_trang_thai_va_nhan = () => {
    const trang = this;
    const hom_nay_chi_phi_phan_tu = trang.vung_chua.querySelector('#home-today-cost');
    const hom_nay_nhan_phan_tu = trang.vung_chua.querySelector('#home-today-badge');
    if (trang.da_luu_hom_nay_chi_phi !== null) {
      if (hom_nay_chi_phi_phan_tu)
        hom_nay_chi_phi_phan_tu.textContent = dinh_dang_tien(trang.da_luu_hom_nay_chi_phi);
      if (hom_nay_nhan_phan_tu) {
        if (trang.da_luu_hang_ngay_ngan_sach !== null && trang.da_luu_hang_ngay_ngan_sach > 0n) {
          const dispToday = lam_tron_nghin(trang.da_luu_hom_nay_chi_phi);
          const dispBudget = lam_tron_nghin(trang.da_luu_hang_ngay_ngan_sach);
          hom_nay_nhan_phan_tu.hidden = false;
          if (dispToday <= dispBudget) {
            hom_nay_nhan_phan_tu.className = 'home-budget-badge is-safe';
            const con_lai = dispBudget - dispToday;
            hom_nay_nhan_phan_tu.textContent =
              con_lai > 0n ? `Còn dư ${dinh_dang_tien(con_lai)}` : 'Vừa khít hạn mức';
          } else {
            hom_nay_nhan_phan_tu.className = 'home-budget-badge is-warn';
            const over = dispToday - dispBudget;
            hom_nay_nhan_phan_tu.textContent = `Vượt hạn mức ${dinh_dang_tien(over)}`;
          }
        } else {
          hom_nay_nhan_phan_tu.hidden = true;
        }
      }
    } else {
      if (hom_nay_chi_phi_phan_tu) hom_nay_chi_phi_phan_tu.textContent = '—';
      if (hom_nay_nhan_phan_tu) hom_nay_nhan_phan_tu.hidden = true;
    }
  };
  yeu_cau_ho_so = () => {
    const trang = this;
    trang.profileInFlight ??= yeu_cau_du_lieu('/profile').finally(() => {
      trang.profileInFlight = null;
    });
    return trang.profileInFlight;
  };
  cap_nhat_huong_dan = (tuan) => {
    const trang = this;
    const bang_nhac = trang.vung_chua.querySelector('#home-guide-banner');
    if (!bang_nhac || !trang.da_luu_ho_so) return;
    const ngan_sach_bang = trang.vung_chua.querySelector('.home-budget-panel');
    if (ngan_sach_bang) ngan_sach_bang.hidden = !trang.da_luu_ho_so.complete;
    if (tuan?.plan) {
      bang_nhac.hidden = true;
      return;
    }
    bang_nhac.hidden = false;
    bang_nhac.innerHTML = `
      <div class="guide-banner-body">
        <div class="guide-banner-text">
          <h3>Lập thực đơn tuần này</h3>
          <p>${trang.da_luu_ho_so.complete ? 'Xem các món phù hợp với ngân sách bạn đã đặt.' : 'Chọn ngân sách và dụng cụ đang có để xem các món phù hợp.'}</p>
        </div>
        <div class="guide-banner-actions">
          <a class="auth-primary guide-cta" href="#/menu?open=plan">Lập thực đơn tuần này ${bieu_tuong('arrow')}</a>
        </div>
      </div>
    `;
  };
  tai_ngan_sach = async () => {
    const trang = this;
    if (!trang.ngan_sach || !trang.hang_ngay) return;
    trang.ngan_sach.textContent = 'Đang tải…';
    trang.hang_ngay.textContent = 'Đang tải…';
    if (trang.ngan_sach_trang_thai) trang.ngan_sach_trang_thai.replaceChildren();
    try {
      const ho_so = await trang.yeu_cau_ho_so();
      if (!trang.vung_chua.isConnected) return;
      trang.da_luu_ho_so = ho_so;
      trang.ngan_sach.textContent =
        ho_so.nganSachTuan == null ? 'Chưa thiết lập' : dinh_dang_tien(ho_so.nganSachTuan);
      if (ho_so.nganSachTuan != null) {
        const hang_tuan_goc = BigInt(ho_so.nganSachTuan.split('.')[0]);
        const an_ngoai_tong = trang.tuan_an_ngoai_cac_bua_an.reduce(
          (tong, muc) => tong + BigInt(String(muc.chiPhi || 0).split('.')[0]),
          0n,
        );
        const con_lai_hang_tuan =
          hang_tuan_goc > an_ngoai_tong ? hang_tuan_goc - an_ngoai_tong : 0n;
        trang.da_luu_hang_ngay_ngan_sach = con_lai_hang_tuan / 7n;
        trang.hang_ngay.textContent = dinh_dang_tien(trang.da_luu_hang_ngay_ngan_sach.toString());
        if (trang.ngan_sach_trang_thai && an_ngoai_tong === 0n) {
          trang.ngan_sach_trang_thai.textContent = `Mức mỗi ngày áp dụng cho tất cả các bữa tự nấu của ${ho_so.soNguoiAn || 1} người.`;
        }
      } else {
        trang.da_luu_hang_ngay_ngan_sach = null;
        trang.hang_ngay.textContent = 'Chưa thiết lập';
        if (trang.ngan_sach_trang_thai)
          trang.ngan_sach_trang_thai.textContent =
            'Cấu hình ngân sách để xem mức tiền dành cho mỗi ngày.';
      }
      trang.cap_nhat_ngan_sach_trang_thai_va_nhan();
      trang.vung_chua.querySelector('.home-savings-banner')?.remove();
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.hang_ngay.textContent = '—';
      trang.ngan_sach.textContent = 'Chưa tải được ngân sách';
      if (trang.ngan_sach_trang_thai) {
        trang.ngan_sach_trang_thai.textContent = loi.message;
        const thu_lai = document.createElement('button');
        thu_lai.type = 'button';
        thu_lai.className = 'auth-secondary';
        thu_lai.textContent = 'Thử lại ngân sách';
        thu_lai.onclick = trang.tai_ngan_sach;
        trang.ngan_sach_trang_thai.append(thu_lai);
      }
    }
  };
  tai_hom_nay = async () => {
    const trang = this;
    trang.thuc_don_thao_tac.hidden = true;
    trang.hom_nay_vung_chua.textContent = 'Đang tải thực đơn hôm nay…';
    try {
      const [tuan, ho_so] = await Promise.all([
        yeu_cau_du_lieu('/menus/week?start=' + trang.hom_nay),
        trang.da_luu_ho_so
          ? Promise.resolve(trang.da_luu_ho_so)
          : trang.yeu_cau_ho_so().catch(() => null),
      ]);
      if (!trang.vung_chua.isConnected) return;
      if (ho_so) trang.da_luu_ho_so = ho_so;
      trang.tuan_an_ngoai_cac_bua_an = tuan.eatOutMeals || [];
      trang.cap_nhat_huong_dan(tuan);
      trang.hom_nay_vung_chua.replaceChildren();
      if (!tuan.plan) {
        trang.da_luu_hom_nay_chi_phi = null;
        trang.cap_nhat_ngan_sach_trang_thai_va_nhan();
        trang.thuc_don_thao_tac.hidden = true;
        const rong_khung = document.createElement('div');
        rong_khung.className = 'home-empty-plan';
        const showcase = document.createElement('div');
        showcase.className = 'home-dish-showcase';
        const showcaseTitle = document.createElement('h3');
        showcaseTitle.className = 'home-showcase-heading';
        showcaseTitle.innerHTML = '<span>Gợi ý món ngon sinh viên</span>';
        showcase.append(showcaseTitle);
        const grid = document.createElement('div');
        grid.className = 'home-showcase-grid';
        const sampleDishes = [
          {
            name: 'Thịt vai kho tiêu',
            img: '/assets/dishes/thit-kho-tieu.jpg',
          },
          {
            name: 'Đậu phụ sốt cà chua',
            img: '/assets/dishes/dau-sot-ca.jpg',
          },
          {
            name: 'Khổ qua xào trứng',
            img: '/assets/dishes/kho-qua-xao-trung.jpg',
          },
          {
            name: 'Bắp cải luộc chấm nước tương',
            img: '/assets/dishes/bap-cai-luoc.jpg',
          },
        ];
        for (const mon_an of sampleDishes) {
          const the = document.createElement('div');
          the.className = 'home-showcase-card';
          the.innerHTML = `
            <div class="home-showcase-img-wrap">
              <img src="${mon_an.img}" alt="${mon_an.name}" class="home-showcase-img" loading="lazy">
            </div>
            <div class="home-showcase-info">
              <strong>${mon_an.name}</strong>
            </div>
          `;
          grid.append(the);
        }
        showcase.append(grid);
        const guideVisible = !trang.vung_chua.querySelector('#home-guide-banner')?.hidden;
        if (guideVisible) {
          rong_khung.append(showcase);
        } else {
          const intro = document.createElement('div');
          intro.className = 'home-empty-intro';
          intro.innerHTML = `
            <div class="home-empty-text">
              <h3 class="home-empty-message">Bạn chưa có thực đơn cho tuần này</h3>
              <p class="home-empty-sub">Lên thực đơn để Comi tự động cân đối dinh dưỡng và chuẩn bị danh sách đi chợ tiết kiệm nhất cho bạn!</p>
            </div>
            <a href="#/menu?open=plan" class="auth-primary home-empty-create-btn">Tạo thực đơn tuần mới ${bieu_tuong('arrow')}</a>
          `;
          rong_khung.append(showcase, intro);
        }
        trang.hom_nay_vung_chua.replaceChildren(rong_khung);
        return;
      }
      const ngay = tuan.days.find((x) => x.date === trang.hom_nay);
      if (!ngay) throw new Error('Không tìm thấy ngày hiện tại trong thực đơn.');
      trang.hien_thuc_don_thao_tac(true);
      const tinh_hom_nay_chi_phi = () => {
        const selfCook = ngay.meals
          .flatMap((m) => m.dishes)
          .reduce((tong, d) => tong + BigInt(String(d.chiPhiChot || 0).split('.')[0]), 0n);
        let an_ngoai = 0n;
        for (const k of ['SANG', 'TRUA', 'TOI']) {
          if (!ngay.meals.find((x) => x.loaiBua === k)) {
            const dbEat = trang.tuan_an_ngoai_cac_bua_an.find(
              (e) => e.ngayAn === trang.hom_nay && e.loaiBua === k,
            );
            if (dbEat) an_ngoai += BigInt(String(dbEat.chiPhi || 0).split('.')[0]);
          }
        }
        return selfCook + an_ngoai;
      };
      trang.da_luu_hom_nay_chi_phi = tinh_hom_nay_chi_phi();
      trang.cap_nhat_ngan_sach_trang_thai_va_nhan();
      const dishTypeLabels = {
        CANH: 'Món canh',
        KHO: 'Món kho',
        XAO: 'Món xào',
        CHIEN_RAN: 'Chiên/rán',
        LUOC_HAP: 'Luộc/hấp',
        MON_NUOC: 'Món nước',
        MON_TINH_BOT: 'Cơm/bún/mì',
        KHAC: 'Món ăn kèm',
      };
      for (const [kind, nhan] of Object.entries(cac_bua_an)) {
        const bua_an = ngay.meals.find((x) => x.loaiBua === kind);
        const phan = document.createElement('section');
        phan.className = 'home-meal-row';
        const tieu_de_muc = document.createElement('h3');
        const tieu_de_nhom = document.createElement('span');
        tieu_de_nhom.className = 'home-meal-title-group';
        tieu_de_nhom.innerHTML = `${bieu_tuong(kind === 'TOI' ? 'moon' : 'sun')}<span>Bữa ${nhan.toLocaleLowerCase('vi-VN')}</span>`;
        tieu_de_muc.append(tieu_de_nhom);
        phan.append(tieu_de_muc);
        const chi_tiet = document.createElement('div');
        chi_tiet.className = 'home-meal-detail';
        if (bua_an) {
          const che_do_an_van_ban =
            ngay.dayDiet === 'CHAY'
              ? 'Chay'
              : ngay.dayDiet === 'MAN'
                ? 'Mặn'
                : che_do_an_bua(bua_an);
          const dietCls =
            che_do_an_van_ban === 'Chay'
              ? 'is-chay'
              : che_do_an_van_ban === 'Mặn'
                ? 'is-man'
                : 'is-mixed';
          const che_do_an = document.createElement('span');
          che_do_an.className = `meal-diet ${dietCls}`;
          che_do_an.textContent = che_do_an_van_ban;
          tieu_de_muc.append(che_do_an);
          if (trang.phien?.csrfToken) {
            const bo_qua_chi_nut = document.createElement('button');
            bo_qua_chi_nut.type = 'button';
            bo_qua_chi_nut.className = 'meal-skip-link';
            bo_qua_chi_nut.textContent = 'Không nấu';
            bo_qua_chi_nut.title = 'Hủy nấu bữa này (có thể bỏ bữa hoặc nhập ăn ngoài)';
            bo_qua_chi_nut.onclick = async () => {
              bo_qua_chi_nut.disabled = true;
              bo_qua_chi_nut.textContent = 'Đang hủy…';
              try {
                await yeu_cau_du_lieu(`/meals/${bua_an.maBuaAn}/skip`, {
                  method: 'POST',
                  csrf: trang.phien.csrfToken,
                });
                await trang.tai_hom_nay();
                await trang.tai_ngan_sach();
              } catch (loi) {
                bo_qua_chi_nut.disabled = false;
                bo_qua_chi_nut.textContent = 'Không nấu';
              }
            };
            tieu_de_muc.append(bo_qua_chi_nut);
          }
          if (bua_an.dishes && bua_an.dishes.length > 0) {
            for (const mon_an of bua_an.dishes) {
              const dong = document.createElement('div');
              dong.className = 'home-dish';
              const anh = document.createElement('img');
              anh.className = 'home-dish-photo';
              anh.src = lay_anh_mon(
                mon_an.tenMon,
                mon_an.loaiChayMan,
                mon_an.loaiMon,
                mon_an.duongDanAnh || '',
              );
              anh.alt = mon_an.tenMon;
              anh.loading = 'lazy';
              const thong_tin = document.createElement('div');
              thong_tin.className = 'home-dish-info';
              const ten = document.createElement('strong');
              ten.className = 'home-dish-name';
              ten.textContent = mon_an.tenMon;
              const tieu_de = document.createElement('div');
              tieu_de.className = 'home-dish-title';
              tieu_de.append(ten);
              const cac_thao_tac = document.createElement('div');
              cac_thao_tac.className = 'meal-dish-actions';
              if (trang.phien?.csrfToken && mon_an.maPhienBan && !bua_an.daNau) {
                const doi_nut = document.createElement('button');
                doi_nut.type = 'button';
                doi_nut.className = 'meal-swap-btn';
                doi_nut.classList.add('meal-icon-action');
                doi_nut.title = 'Đổi món';
                doi_nut.innerHTML = `<span class="meal-action-label">Đổi món</span>${bieu_tuong('repeat', 'meal-action-icon')}`;
                doi_nut.setAttribute('aria-label', `Đổi món khác thay cho ${mon_an.tenMon}`);
                doi_nut.onclick = (e) => {
                  e.stopPropagation();
                  mo_doi_mon(trang.vung_chua, bua_an, mon_an, trang.phien, async () => {
                    await trang.tai_hom_nay();
                    await trang.tai_ngan_sach();
                  });
                };
                cac_thao_tac.append(doi_nut);
                if (bua_an.dishes.length > 1) {
                  const xoa_nut = document.createElement('button');
                  xoa_nut.type = 'button';
                  xoa_nut.className = 'meal-remove-btn';
                  xoa_nut.classList.add('meal-icon-action');
                  xoa_nut.title = 'Bỏ món';
                  xoa_nut.innerHTML = `<span class="meal-action-label">Bỏ món</span>${bieu_tuong('trash', 'meal-action-icon')}`;
                  xoa_nut.setAttribute('aria-label', `Bỏ ${mon_an.tenMon} khỏi bữa`);
                  xoa_nut.onclick = async (e) => {
                    e.stopPropagation();
                    xoa_nut.disabled = true;
                    try {
                      await yeu_cau_du_lieu(
                        `/meals/${bua_an.maBuaAn}/dishes/${mon_an.maPhienBan}`,
                        {
                          method: 'DELETE',
                          csrf: trang.phien.csrfToken,
                        },
                      );
                      await trang.tai_hom_nay();
                      await trang.tai_ngan_sach();
                    } catch {
                      xoa_nut.disabled = false;
                    }
                  };
                  cac_thao_tac.append(xoa_nut);
                }
              }
              const tao_nut = document.createElement('button');
              tao_nut.type = 'button';
              tao_nut.className = 'auth-secondary home-dish-btn';
              tao_nut.classList.add('meal-icon-action');
              tao_nut.title = 'Công thức';
              tao_nut.setAttribute('aria-label', `Xem công thức: ${mon_an.tenMon}`);
              tao_nut.innerHTML = `<span class="meal-action-label">Công thức</span> ${bieu_tuong('arrow', 'meal-action-label')} ${bieu_tuong('book', 'meal-action-icon')}`;
              tao_nut.setAttribute('aria-label', `Xem công thức: ${mon_an.tenMon}`);
              tao_nut.onclick = (e) => {
                e.stopPropagation();
                xem_cong_thuc_bua(trang.vung_chua, bua_an, mon_an);
              };
              cac_thao_tac.append(tao_nut);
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
                yeu_thich_nut.onclick = async (e) => {
                  e.stopPropagation();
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
                  } catch {
                    /* ignore */
                  } finally {
                    yeu_thich_nut.disabled = false;
                  }
                };
                cac_thao_tac.append(yeu_thich_nut);
              }
              const goc_mon_an_chi_phi = Number(mon_an.chiPhiChot ?? mon_an.giaDuKien ?? 0);
              if (goc_mon_an_chi_phi > 0) {
                const costSpan = document.createElement('span');
                costSpan.className = 'meal-dish-cost';
                costSpan.textContent = dinh_dang_tien(goc_mon_an_chi_phi);
                tieu_de.append(costSpan);
              }
              thong_tin.append(tieu_de, cac_thao_tac);
              dong.append(anh, thong_tin);
              dong.onclick = () => xem_cong_thuc_bua(trang.vung_chua, bua_an, mon_an);
              chi_tiet.append(dong);
            }
          } else {
            const van_ban = document.createElement('p');
            van_ban.className = 'home-meal-empty';
            van_ban.textContent = 'Không tự nấu';
            chi_tiet.append(van_ban);
          }
        } else {
          const dbReused = (tuan.reusedMeals || []).find(
            (r) => r.ngayAn === trang.hom_nay && r.loaiBua === kind,
          );
          const srcRef = dbReused
            ? {
                date: dbReused.sourceDate,
                kind: dbReused.sourceKind,
              }
            : null;
          const srcDayObj = srcRef ? tuan.days.find((d) => d.date === srcRef.date) : null;
          const srcMeal = srcDayObj ? srcDayObj.meals.find((m) => m.loaiBua === srcRef.kind) : null;
          if (srcMeal?.dishes?.length) {
            const dung_lai_nhan = document.createElement('span');
            dung_lai_nhan.className = 'meal-diet is-mixed';
            dung_lai_nhan.textContent = `Ghép bữa từ ${cac_bua_an[srcRef.kind]} ${srcRef.date.slice(8, 10)}/${srcRef.date.slice(5, 7)}`;
            tieu_de_muc.append(dung_lai_nhan);
            for (const mon_an of srcMeal.dishes) {
              const dong = document.createElement('div');
              dong.className = 'home-dish home-dish-reused';
              const anh = document.createElement('img');
              anh.className = 'home-dish-photo';
              anh.src = lay_anh_mon(
                mon_an.tenMon,
                mon_an.loaiChayMan,
                mon_an.loaiMon,
                mon_an.duongDanAnh || '',
              );
              anh.alt = mon_an.tenMon;
              anh.loading = 'lazy';
              const thong_tin = document.createElement('div');
              thong_tin.className = 'home-dish-info';
              const ten = document.createElement('strong');
              ten.className = 'home-dish-name';
              ten.textContent = mon_an.tenMon;
              thong_tin.append(ten);
              const tao_nut = document.createElement('button');
              tao_nut.type = 'button';
              tao_nut.className = 'auth-secondary home-dish-btn';
              tao_nut.classList.add('meal-icon-action');
              tao_nut.title = 'Công thức';
              tao_nut.setAttribute('aria-label', `Xem công thức: ${mon_an.tenMon}`);
              tao_nut.innerHTML = `<span class="meal-action-label">Công thức</span> ${bieu_tuong('arrow', 'meal-action-label')} ${bieu_tuong('book', 'meal-action-icon')}`;
              tao_nut.onclick = (e) => {
                e.stopPropagation();
                xem_cong_thuc_bua(trang.vung_chua, srcMeal, mon_an);
              };
              dong.append(anh, thong_tin, tao_nut);
              dong.onclick = () => xem_cong_thuc_bua(trang.vung_chua, srcMeal, mon_an);
              chi_tiet.append(dong);
            }
          } else {
            const dbEat = trang.tuan_an_ngoai_cac_bua_an.find(
              (e) => e.ngayAn === trang.hom_nay && e.loaiBua === kind,
            );
            const la_an_ngoai = Boolean(dbEat);
            const an_chi_phi = dbEat ? String(dbEat.chiPhi).split('.')[0] : '';
            const an_ghi_chu = dbEat?.ghiChu || '';
            const ngay_che_do_an_van_ban =
              ngay.dayDiet === 'CHAY'
                ? 'Chay'
                : ngay.dayDiet === 'MAN'
                  ? 'Mặn'
                  : suy_ra_che_do_an_ngay(ngay.meals, trang.hom_nay, trang.da_luu_ho_so);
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
              tieu_de_muc.append(che_do_an);
            }
            const trang_thai_nhan = document.createElement('span');
            trang_thai_nhan.className = 'meal-not-cook-tag';
            trang_thai_nhan.textContent = 'Không tự nấu';
            trang_thai_nhan.hidden = la_an_ngoai;
            tieu_de_muc.append(trang_thai_nhan);
            const rong_khung = document.createElement('div');
            rong_khung.className = 'home-eatout-inline';
            let them_nau_nut = null;
            if (trang.phien?.csrfToken && tuan.plan?.maThucDon) {
              them_nau_nut = document.createElement('button');
              them_nau_nut.type = 'button';
              them_nau_nut.className = 'auth-secondary meal-add-dish-btn';
              them_nau_nut.textContent = '+ Chọn món tự nấu';
              them_nau_nut.hidden = la_an_ngoai;
              them_nau_nut.onclick = () =>
                mo_them_mon(
                  trang.vung_chua,
                  tuan.plan.maThucDon,
                  trang.hom_nay,
                  kind,
                  nhan,
                  trang.phien,
                  async () => {
                    await trang.tai_hom_nay();
                    await trang.tai_ngan_sach();
                  },
                );
              rong_khung.append(them_nau_nut);
            }
            if (trang.phien?.csrfToken) {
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
              an_ngoai_gia.textContent = la_an_ngoai ? dinh_dang_tien(an_chi_phi) : '';
              an_ngoai_gia.hidden = !la_an_ngoai;
              const tom_tat_khung = document.createElement('div');
              tom_tat_khung.className = 'home-eatout-summary';
              tom_tat_khung.hidden = !la_an_ngoai;
              const tom_tat_ten = document.createElement('strong');
              tom_tat_ten.textContent = an_ghi_chu || 'Ăn ngoài';
              const editBtn = document.createElement('button');
              editBtn.type = 'button';
              editBtn.className = 'home-eatout-edit-link';
              editBtn.textContent = 'Sửa';
              tom_tat_khung.append(tom_tat_ten, editBtn);
              const tuy_chon_bieu_mau = document.createElement('form');
              tuy_chon_bieu_mau.className = 'home-eatout-custom';
              tuy_chon_bieu_mau.hidden = true;
              editBtn.onclick = () => {
                tom_tat_khung.hidden = true;
                tuy_chon_bieu_mau.hidden = false;
                ghi_chu_o_nhap.focus();
              };
              const ghi_chu_o_nhap = document.createElement('input');
              ghi_chu_o_nhap.type = 'text';
              ghi_chu_o_nhap.className = 'home-eatout-note';
              ghi_chu_o_nhap.placeholder = 'Tên món (vd: Mỳ Quảng)';
              ghi_chu_o_nhap.value = an_ghi_chu;
              ghi_chu_o_nhap.maxLength = 120;
              ghi_chu_o_nhap.setAttribute(
                'aria-label',
                `Tên món ăn ngoài bữa ${nhan.toLocaleLowerCase('vi-VN')}`,
              );
              const chi_phi_o_nhap = document.createElement('input');
              chi_phi_o_nhap.type = 'number';
              chi_phi_o_nhap.min = '0';
              chi_phi_o_nhap.step = '1000';
              chi_phi_o_nhap.className = 'home-eatout-cost';
              chi_phi_o_nhap.placeholder = 'Nhập tiền (đ)';
              chi_phi_o_nhap.value = la_an_ngoai ? an_chi_phi : '';
              chi_phi_o_nhap.setAttribute(
                'aria-label',
                `Chi phí ăn ngoài bữa ${nhan.toLocaleLowerCase('vi-VN')} (VNĐ)`,
              );
              const luu_nut = document.createElement('button');
              luu_nut.type = 'submit';
              luu_nut.className = 'auth-secondary home-eatout-save';
              luu_nut.textContent = 'Lưu';
              tuy_chon_bieu_mau.onsubmit = async (e) => {
                e.preventDefault();
                const chi_phi_gia_tri = Number(chi_phi_o_nhap.value || 0);
                if (!Number.isFinite(chi_phi_gia_tri) || chi_phi_gia_tri < 0) return;
                luu_nut.disabled = true;
                try {
                  const phan_hoi = await luu_an_ngoai_co_xac_nhan(
                    trang.vung_chua,
                    {
                      ngayAn: trang.hom_nay,
                      loaiBua: kind,
                      chiPhi: chi_phi_gia_tri,
                      ghiChu: ghi_chu_o_nhap.value.trim() || null,
                    },
                    trang.phien.csrfToken,
                    an_ngoai_dong,
                  );
                  if (phan_hoi.saved) {
                    await trang.tai_hom_nay();
                    await trang.tai_ngan_sach();
                  }
                } finally {
                  luu_nut.disabled = false;
                }
              };
              an_ngoai_o_danh_dau.onchange = async () => {
                const dang_chon = an_ngoai_o_danh_dau.checked;
                trang_thai_nhan.hidden = dang_chon;
                if (them_nau_nut) them_nau_nut.hidden = dang_chon;
                an_ngoai_gia.hidden = !dang_chon;
                tom_tat_khung.hidden = true;
                tuy_chon_bieu_mau.hidden = !dang_chon;
                an_ngoai_dong.classList.toggle('is-active', dang_chon);
                if (dang_chon) {
                  ghi_chu_o_nhap.focus();
                } else {
                  await yeu_cau_du_lieu(`/eat-out?ngayAn=${trang.hom_nay}&loaiBua=${kind}`, {
                    method: 'DELETE',
                    csrf: trang.phien.csrfToken,
                  });
                  await trang.tai_hom_nay();
                  await trang.tai_ngan_sach();
                }
              };
              an_ngoai_nhan.append(an_ngoai_o_danh_dau, an_ngoai_van_ban);
              an_ngoai_tren.append(an_ngoai_nhan, an_ngoai_gia);
              tuy_chon_bieu_mau.append(ghi_chu_o_nhap, chi_phi_o_nhap, luu_nut);
              an_ngoai_dong.append(an_ngoai_tren, tom_tat_khung, tuy_chon_bieu_mau);
              rong_khung.append(an_ngoai_dong);
            }
            chi_tiet.append(rong_khung);
          }
        }
        phan.append(chi_tiet);
        trang.hom_nay_vung_chua.append(phan);
      }
    } catch (loi) {
      if (!trang.vung_chua.isConnected) return;
      trang.hom_nay_vung_chua.textContent = 'Chưa thể tải thực đơn hôm nay. ' + loi.message;
      const thu_lai = document.createElement('button');
      thu_lai.type = 'button';
      thu_lai.className = 'auth-secondary';
      thu_lai.textContent = 'Thử lại thực đơn';
      thu_lai.onclick = trang.tai_hom_nay;
      trang.hom_nay_vung_chua.append(thu_lai);
    }
  };
}
function khoi_tao_trang_chu(...tham_so) {
  return new TrangChu(...tham_so).khoi_tao();
}
export { khoi_tao_trang_chu };
