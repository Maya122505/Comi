import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { cai_dat_lua_chon } from '../../dung_chung/bieu_mau/o_lua_chon.js?v=20261224-hero-contrast-fix';
import { hien_goi_y } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { hien_noi_dung_cong_thuc } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { lay_anh_mon } from '../../dung_chung/hinh_anh/anh_mon_an.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import { yeu_cau_du_lieu } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const kho_nguyen_lieu_cac_tu_khoa = [
  'Trứng',
  'Đậu phụ',
  'Thịt',
  'Cá',
  'Gà',
  'Tôm',
  'Cà chua',
  'Rau muống',
  'Bắp cải',
  'Cải',
  'Cà rốt',
  'Khoai tây',
  'Bí đỏ',
  'Khổ qua',
  'Nấm',
];
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
class TrangKhoNguyenLieu extends TrangCoSo {
  constructor(vung_chua, phien = null, tham_so = new URLSearchParams()) {
    super(vung_chua, phien);
    this.tham_so = tham_so;
  }
  khoi_tao() {
    const trang = this;
    trang.kho_nguyen_lieu_hop_thoai = trang.vung_chua.querySelector('#pantry-dialog');
    trang.kho_nguyen_lieu_mo = trang.vung_chua.querySelector('#pantry-open');
    trang.kho_nguyen_lieu_dong_nut = trang.vung_chua.querySelector('#pantry-close');
    trang.kho_nguyen_lieu_o_nhap = trang.vung_chua.querySelector('#pantry-input');
    trang.kho_nguyen_lieu_cac_the_nho = trang.vung_chua.querySelector('#pantry-chips');
    trang.kho_nguyen_lieu_them_tuy_chon = trang.vung_chua.querySelector('#pantry-add-custom');
    trang.kho_nguyen_lieu_tim_kiem = trang.vung_chua.querySelector('#pantry-search');
    trang.kho_nguyen_lieu_cac_ket_qua_phan_tu = trang.vung_chua.querySelector('#pantry-results');
    trang.kho_nguyen_lieu_cac_ket_qua_danh_sach =
      trang.vung_chua.querySelector('#pantry-results-list');
    trang.kho_nguyen_lieu_cac_ket_qua_dong = trang.vung_chua.querySelector('#pantry-results-close');
    if (trang.kho_nguyen_lieu_cac_ket_qua_dong && trang.kho_nguyen_lieu_cac_ket_qua_phan_tu) {
      trang.kho_nguyen_lieu_cac_ket_qua_dong.onclick = () => {
        trang.kho_nguyen_lieu_cac_ket_qua_phan_tu.hidden = true;
      };
    }
    trang.kho_nguyen_lieu_da_luu_cac_the_nho = trang.vung_chua.querySelector('#pantry-saved-chips');
    trang.kho_nguyen_lieu_da_luu_so_luong = trang.vung_chua.querySelector('#pantry-saved-count');
    trang.kho_nguyen_lieu_danh_muc_o_nhap = trang.vung_chua.querySelector('#pantry-catalog-input');
    trang.kho_nguyen_lieu_danh_muc_cac_ket_qua =
      trang.vung_chua.querySelector('#pantry-catalog-results');
    trang.pantryCardBody = trang.vung_chua.querySelector('#pantry-open .home-feature-body span');
    trang.da_chon = new Set();
    trang.da_luu_kho_nguyen_lieu = [];
    trang.mo_kho_nguyen_lieu_cac_nhom = new Set();
    trang.thiet_lap_che_do =
      trang.tham_so.get('setup') === '1' &&
      Boolean(trang.vung_chua.querySelector('.pantry-page-card'));
    trang.thiet_lap_dang_cho = 0;
    trang.setupLoaded = false;
    trang.thiet_lap_trang_thai = undefined;
    trang.setupContinue = undefined;
    if (trang.thiet_lap_che_do) {
      const the = trang.vung_chua.querySelector('.pantry-page-card');
      the.classList.add('is-setup');
      the.querySelector('.pantry-suggestions-card').hidden = true;
      const tieu_de_muc = trang.vung_chua.querySelector('.page-heading h1');
      if (tieu_de_muc) tieu_de_muc.textContent = 'Thêm nguyên liệu sẵn có';
      const intro = document.createElement('p');
      intro.className = 'card pantry-setup-intro';
      intro.textContent =
        'Tìm và lưu những nguyên liệu bạn đang có. Không cần nhập số lượng; Comi sẽ coi là đủ khi tính tiền cần mua thêm.';
      the.prepend(intro);
      const chan = document.createElement('div');
      chan.className = 'card pantry-setup-footer';
      chan.innerHTML =
        '<p role="status" aria-live="polite"></p><button type="button" class="auth-primary" disabled>Xong, lập thực đơn</button>';
      trang.thiet_lap_trang_thai = chan.querySelector('p');
      trang.setupContinue = chan.querySelector('button');
      trang.thiet_lap_trang_thai.textContent = 'Đang tải Kho…';
      trang.setupContinue.onclick = () => {
        if (trang.setupLoaded && !trang.thiet_lap_dang_cho)
          window.location.hash = '#/menu?open=plan';
      };
      the.append(chan);
    }
    trang.tai_da_luu_kho_nguyen_lieu();
    if (!trang.thiet_lap_che_do) {
      const zwCard = document.createElement('section');
      zwCard.className = 'card pantry-zero-waste-card';
      zwCard.innerHTML = `
        <div class="room-shopping-head">
          <h2>${bieu_tuong('fridge', 'feature-icon is-accent')} Tủ lạnh có gì nấu nấy</h2>
          <button type="button" class="auth-secondary" id="pantry-zw-refresh">Làm mới gợi ý</button>
        </div>
        <div id="pantry-zw-body" class="auth-copy">Đang phân tích tủ lạnh…</div>
      `;
      const pageCard = trang.vung_chua.querySelector('.pantry-page-card') || trang.vung_chua;
      pageCard.append(zwCard);
      const zwBody = zwCard.querySelector('#pantry-zw-body');
      const loadZeroWaste = async () => {
        if (!zwCard.isConnected) return;
        zwBody.textContent = 'Đang phân tích món ăn từ tủ lạnh…';
        try {
          const data = await yeu_cau_du_lieu('/pantry/suggestions');
          if (!zwCard.isConnected) return;
          if (!data.pantryCount) {
            zwBody.textContent = 'Hãy thêm vài nguyên liệu vào Tủ lạnh phía trên để Comi gợi ý món nấu ngay!';
            return;
          }
          const formatList = (arr) => {
            if (!arr?.length) return '';
            return arr.length > 3
              ? `${arr.slice(0, 3).join(', ')} +${arr.length - 3}`
              : arr.join(', ');
          };
          const renderCard = (d, isReady) => `<article class="zw-dish-card${d.giaiCuuSapHetHan?.length ? ' is-rescue' : ''}">
            <div class="zw-dish-head">
              <strong>${thoat_html(d.tenMon)}</strong>
              <span class="zw-match-pill ${isReady ? 'is-ready' : ''}">${isReady ? 'Nấu ngay' : `Thiếu ${d.conThieu.length}`}</span>
            </div>
            ${
              d.giaiCuuSapHetHan?.length
                ? `<p class="zw-rescue-tag">${bieu_tuong('warning', 'feature-icon is-warning')} Sắp hết hạn: <strong>${thoat_html(formatList(d.giaiCuuSapHetHan))}</strong></p>`
                : ''
            }
            <p class="auth-copy">${
              isReady
                ? `Có sẵn: ${thoat_html(formatList(d.daCo))}`
                : `Thiếu: <strong>${thoat_html(formatList(d.conThieu))}</strong>`
            }</p>
            <a class="soft-link" href="#/dishes">Xem món</a>
          </article>`;
          const renderGroup = (title, list, isReady, key) => {
            if (!list.length) return '';
            const visible = list.slice(0, 6);
            const hiddenCount = list.length - visible.length;
            return `<div class="zw-group" data-zw-group="${key}">
              <h3 class="zw-group-heading"><span>${title}</span><span class="zw-group-count">${list.length}</span></h3>
              <div class="zw-grid">
                ${visible.map((d) => renderCard(d, isReady)).join('')}
              </div>
              ${
                hiddenCount > 0
                  ? `<button type="button" class="auth-secondary zw-more-btn" data-zw-more="${key}">Xem thêm (${hiddenCount})</button>`
                  : ''
              }
            </div>`;
          };
          const readyList = data.readyNow || [];
          const almostList = data.almostReady || [];
          const html =
            renderGroup(`${bieu_tuong('check', 'feature-icon is-positive')} Nấu được luôn`, readyList, true, 'ready') +
            renderGroup(`${bieu_tuong('shopping', 'feature-icon is-accent')} Mua thêm 1–2 món`, almostList, false, 'almost');
          zwBody.innerHTML =
            html ||
            'Chưa có món khớp đủ nguyên liệu chính. Thử thêm thịt, cá, trứng hoặc rau vào tủ lạnh.';
          zwBody.querySelectorAll('[data-zw-more]').forEach((btn) => {
            btn.onclick = () => {
              const key = btn.dataset.zwMore;
              const isReady = key === 'ready';
              const list = isReady ? readyList : almostList;
              const grid = btn.closest('.zw-group')?.querySelector('.zw-grid');
              if (grid) grid.innerHTML = list.map((d) => renderCard(d, isReady)).join('');
              btn.remove();
            };
          });
        } catch (err) {
          if (zwCard.isConnected) zwBody.textContent = err.message || 'Chưa tải được gợi ý.';
        }
      };
      zwCard.querySelector('#pantry-zw-refresh').onclick = loadZeroWaste;
      trang.tai_goi_y_tu_lanh = loadZeroWaste;
      loadZeroWaste();
    }
    trang.them_co_ban_nut = trang.vung_chua.querySelector('#pantry-seed-basics');
    if (trang.them_co_ban_nut) {
      trang.them_co_ban_nut.onclick = async () => {
        if (!trang.phien?.csrfToken) return;
        trang.them_co_ban_nut.disabled = true;
        trang.them_co_ban_nut.textContent = 'Đang thêm…';
        trang.thiet_lap_dang_cho++;
        trang.cap_nhat_thiet_lap_trang_thai();
        try {
          const phan_hoi = await yeu_cau_du_lieu('/pantry/seed-basics', {
            method: 'POST',
            csrf: trang.phien.csrfToken,
          });
          trang.da_luu_kho_nguyen_lieu = phan_hoi.items || [];
          trang.hien_thi_da_luu_kho_nguyen_lieu();
          trang.them_co_ban_nut.textContent =
            phan_hoi.addedCount > 0 ? `Đã thêm ${phan_hoi.addedCount} gia vị` : 'Đã có đủ gia vị';
          if (trang.thiet_lap_che_do) return;
          const tiep_theo_thao_tac = await trang.lay_kho_nguyen_lieu_tiep_theo_thao_tac();
          hien_goi_y({
            title: 'Đã lưu gia vị & gạo cơ bản!',
            body:
              phan_hoi.message ||
              'Các gia vị cơ bản sẽ tự động được đánh dấu Đã có khi bạn đi chợ.',
            actions: [tiep_theo_thao_tac],
          });
        } catch (loi) {
          trang.them_co_ban_nut.disabled = false;
          trang.them_co_ban_nut.textContent = '+ Thêm gia vị & gạo';
          trang.cap_nhat_thiet_lap_trang_thai(
            loi.message || 'Chưa lưu được nguyên liệu. Vui lòng thử lại.',
          );
        } finally {
          trang.thiet_lap_dang_cho--;
          if (
            trang.thiet_lap_che_do &&
            trang.thiet_lap_dang_cho === 0 &&
            trang.them_co_ban_nut.disabled
          )
            trang.cap_nhat_thiet_lap_trang_thai();
          else if (trang.thiet_lap_che_do)
            trang.setupContinue.disabled = !trang.setupLoaded || trang.thiet_lap_dang_cho > 0;
        }
      };
    }
    trang.catTimer = undefined;
    if (trang.kho_nguyen_lieu_danh_muc_o_nhap && trang.kho_nguyen_lieu_danh_muc_cac_ket_qua) {
      trang.kho_nguyen_lieu_danh_muc_o_nhap.oninput = () => {
        clearTimeout(trang.catTimer);
        const q = trang.kho_nguyen_lieu_danh_muc_o_nhap.value.trim();
        trang.kho_nguyen_lieu_danh_muc_cac_ket_qua.replaceChildren();
        if (!q) return;
        trang.catTimer = setTimeout(async () => {
          try {
            const cac_muc = await yeu_cau_du_lieu(
              `/catalog/ingredients?q=${encodeURIComponent(q)}`,
            );
            trang.kho_nguyen_lieu_danh_muc_cac_ket_qua.replaceChildren();
            if (!cac_muc.length) {
              trang.kho_nguyen_lieu_danh_muc_cac_ket_qua.textContent =
                'Không tìm thấy nguyên liệu phù hợp.';
              return;
            }
            for (const nguyen_lieu of cac_muc.slice(0, 6)) {
              const ton_tai = trang.da_luu_kho_nguyen_lieu.some(
                (x) => x.maNguyenLieu === nguyen_lieu.maNguyenLieu,
              );
              const nut = document.createElement('button');
              nut.type = 'button';
              nut.className = 'quick-chip';
              nut.disabled = ton_tai;
              nut.textContent = ton_tai
                ? `${nguyen_lieu.tenNguyenLieu} · Đã lưu`
                : `+ Lưu ${nguyen_lieu.tenNguyenLieu}`;
              nut.onclick = async () => {
                if (!trang.phien?.csrfToken) return;
                nut.disabled = true;
                trang.thiet_lap_dang_cho++;
                trang.cap_nhat_thiet_lap_trang_thai();
                let da_luu = false;
                try {
                  const phan_hoi = await yeu_cau_du_lieu('/pantry', {
                    method: 'PUT',
                    body: {
                      maNguyenLieu: nguyen_lieu.maNguyenLieu,
                    },
                    csrf: trang.phien.csrfToken,
                  });
                  trang.da_luu_kho_nguyen_lieu = phan_hoi.items || [];
                  da_luu = true;
                  trang.kho_nguyen_lieu_danh_muc_o_nhap.value = '';
                  trang.kho_nguyen_lieu_danh_muc_cac_ket_qua.replaceChildren();
                  trang.hien_thi_da_luu_kho_nguyen_lieu();
                  if (trang.thiet_lap_che_do) return;
                  const tiep_theo_thao_tac = await trang.lay_kho_nguyen_lieu_tiep_theo_thao_tac();
                  hien_goi_y({
                    title: 'Đã lưu vào tủ lạnh!',
                    body: `Bạn đang có ${trang.da_luu_kho_nguyen_lieu.length} nguyên liệu sẵn. Hệ thống sẽ ưu tiên gợi ý món nấu và trừ tiền khi Đi chợ.`,
                    actions: [tiep_theo_thao_tac],
                  });
                } catch (loi) {
                  nut.disabled = false;
                  trang.cap_nhat_thiet_lap_trang_thai(
                    loi.message || 'Chưa lưu được nguyên liệu. Vui lòng thử lại.',
                  );
                } finally {
                  trang.thiet_lap_dang_cho--;
                  if (trang.thiet_lap_che_do && da_luu) trang.cap_nhat_thiet_lap_trang_thai();
                  else if (trang.thiet_lap_che_do)
                    trang.setupContinue.disabled =
                      !trang.setupLoaded || trang.thiet_lap_dang_cho > 0;
                }
              };
              trang.kho_nguyen_lieu_danh_muc_cac_ket_qua.append(nut);
            }
          } catch {
            /* ignore */
          }
        }, 220);
      };
    }
    if (trang.kho_nguyen_lieu_mo && trang.kho_nguyen_lieu_hop_thoai) {
      trang.kho_nguyen_lieu_mo.onclick = () => {
        trang.da_chon.clear();
        for (const muc of trang.da_luu_kho_nguyen_lieu) trang.da_chon.add(muc.tenNguyenLieu);
        trang.hien_thi_kho_nguyen_lieu_cac_the_nho();
        if (trang.kho_nguyen_lieu_cac_ket_qua_phan_tu)
          trang.kho_nguyen_lieu_cac_ket_qua_phan_tu.hidden = true;
        trang.kho_nguyen_lieu_hop_thoai.showModal();
        if (trang.da_chon.size) trang.tim_cac_cong_thuc();
      };
    }
    if (trang.kho_nguyen_lieu_dong_nut && trang.kho_nguyen_lieu_hop_thoai)
      trang.kho_nguyen_lieu_dong_nut.onclick = () => trang.kho_nguyen_lieu_hop_thoai.close();
    if (trang.kho_nguyen_lieu_tim_kiem)
      trang.kho_nguyen_lieu_tim_kiem.onclick = trang.tim_cac_cong_thuc;
    if (trang.kho_nguyen_lieu_them_tuy_chon && trang.kho_nguyen_lieu_o_nhap) {
      trang.kho_nguyen_lieu_them_tuy_chon.onclick = () => {
        const gia_tri = trang.kho_nguyen_lieu_o_nhap.value.trim();
        if (gia_tri) {
          trang.da_chon.add(gia_tri);
          trang.kho_nguyen_lieu_o_nhap.value = '';
          trang.hien_thi_kho_nguyen_lieu_cac_the_nho();
        }
      };
      trang.kho_nguyen_lieu_o_nhap.onkeydown = (e) => {
        if (e.key === 'Enter') {
          trang.kho_nguyen_lieu_them_tuy_chon.click();
          e.preventDefault();
        }
      };
    }
  }
  cap_nhat_thiet_lap_trang_thai = (thong_bao) => {
    const trang = this;
    if (!trang.thiet_lap_che_do || !trang.vung_chua.isConnected) return;
    trang.setupContinue.disabled = !trang.setupLoaded || trang.thiet_lap_dang_cho > 0;
    trang.thiet_lap_trang_thai.textContent =
      thong_bao ||
      (trang.thiet_lap_dang_cho
        ? 'Đang lưu nguyên liệu…'
        : trang.da_luu_kho_nguyen_lieu.length
          ? `Đã lưu ${trang.da_luu_kho_nguyen_lieu.length} nguyên liệu. Bạn có thể thêm tiếp hoặc lập thực đơn.`
          : 'Chưa lưu nguyên liệu. Bạn có thể thêm hoặc tiếp tục lập thực đơn.');
  };
  lay_kho_nguyen_lieu_tiep_theo_thao_tac = async () => {
    const trang = this;
    try {
      const hom_nay = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'Asia/Ho_Chi_Minh',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
      }).format(new Date());
      const tuan = await yeu_cau_du_lieu('/menus/week?start=' + hom_nay);
      const co_thuc_don = (tuan?.days || []).some((d) =>
        (d.meals || []).some((m) => (m.dishes || []).length > 0),
      );
      if (co_thuc_don)
        return {
          label: 'Xem đi chợ',
          href: '#/shopping',
          primary: true,
        };
    } catch {
      /* ignore */
    }
    return {
      label: 'Lập thực đơn từ tủ lạnh',
      href: '#/menu?open=plan',
      primary: true,
    };
  };
  nhom_kho_mac_dinh = (ten) => {
    const trang = this;
    const s = String(ten || '')
      .toLowerCase()
      .trim();
    if (
      /^(muối|đường|tiêu|ớt bột|ngũ vị)/.test(s) ||
      /(hạt nêm|nước mắm|nước tương|xì dầu|dầu ăn|dầu hào|giấm|tương ớt|tương cà|sa tế|bột ngọt|mì chính|bột hành|bột tỏi|tiêu xanh)/.test(
        s,
      )
    ) {
      return 'Gia vị';
    }
    if (
      /(thịt|heo|bò|gà|vịt|cá|tôm|mực|cua|trứng|đậu hũ|đậu phụ|chả|giò|xúc xích|sườn|lòng đỏ)/.test(
        s,
      )
    ) {
      return 'Thịt, cá, trứng, đậu';
    }
    if (/(gạo|cơm|bún|miến|mì|nui|phở|bánh mì|bánh tráng|bột )/.test(s)) {
      return 'Ngũ cốc và bột';
    }
    if (
      /(rau|cải|cà|bí|mướp|dưa|hành|tỏi|gừng|sả|ớt|khoai|nấm|giá|bắp|ngô|su|xà lách|ngò)/.test(s)
    ) {
      return 'Rau, củ, nấm';
    }
    return 'Khác';
  };
  hien_thi_da_luu_kho_nguyen_lieu = () => {
    const trang = this;
    if (trang.tai_goi_y_tu_lanh) {
      clearTimeout(trang._zwTimer);
      trang._zwTimer = setTimeout(() => trang.tai_goi_y_tu_lanh?.(), 250);
    }
    trang.cap_nhat_thiet_lap_trang_thai();
    const kho_nguyen_lieu_trang_so_luong = trang.vung_chua.querySelector('#pantry-page-count');
    if (kho_nguyen_lieu_trang_so_luong)
      kho_nguyen_lieu_trang_so_luong.textContent = String(trang.da_luu_kho_nguyen_lieu.length);
    if (trang.kho_nguyen_lieu_da_luu_so_luong)
      trang.kho_nguyen_lieu_da_luu_so_luong.textContent = String(
        trang.da_luu_kho_nguyen_lieu.length,
      );
    if (trang.pantryCardBody) {
      trang.pantryCardBody.textContent = trang.da_luu_kho_nguyen_lieu.length
        ? `Đang lưu ${trang.da_luu_kho_nguyen_lieu.length} nguyên liệu có sẵn`
        : 'Lưu nguyên liệu sẵn có để gợi ý món, lập thực đơn và trừ tiền khi đi chợ';
    }
    if (!trang.kho_nguyen_lieu_da_luu_cac_the_nho) return;
    trang.kho_nguyen_lieu_da_luu_cac_the_nho.replaceChildren();
    if (!trang.da_luu_kho_nguyen_lieu.length) {
      trang.kho_nguyen_lieu_da_luu_cac_the_nho.textContent =
        'Chưa có nguyên liệu nào trong tủ lạnh.';
      return;
    }
    const het_han = trang.da_luu_kho_nguyen_lieu.filter((m) => m.trangThaiHan === 'HET_HAN');
    const sap_het = trang.da_luu_kho_nguyen_lieu.filter((m) => m.trangThaiHan === 'SAP_HET_HAN');
    if (het_han.length || sap_het.length) {
      const alertBox = document.createElement('p');
      alertBox.className = 'pantry-expiry-alert';
      alertBox.setAttribute('role', 'status');
      const parts = [];
      if (het_han.length)
        parts.push(`${het_han.length} đã hết hạn (${het_han.map((x) => x.tenNguyenLieu).slice(0, 3).join(', ')})`);
      if (sap_het.length)
        parts.push(`${sap_het.length} sắp hết hạn (${sap_het.map((x) => x.tenNguyenLieu).slice(0, 3).join(', ')})`);
      alertBox.textContent = `Cảnh báo hạn sử dụng: ${parts.join('; ')} — ưu tiên nấu sớm để tránh lãng phí.`;
      trang.kho_nguyen_lieu_da_luu_cac_the_nho.append(alertBox);
    }
    const grouped = new Map();
    for (const muc of trang.da_luu_kho_nguyen_lieu) {
      trang.da_chon.add(muc.tenNguyenLieu);
      const nhom_ten = muc.tenNhom || trang.nhom_kho_mac_dinh(muc.tenNguyenLieu);
      if (!grouped.has(nhom_ten)) grouped.set(nhom_ten, []);
      grouped.get(nhom_ten).push(muc);
    }
    const cac_nhom = [...grouped.entries()].sort((a, b) => a[0].localeCompare(b[0], 'vi'));
    for (const [nhom_ten, cac_muc] of cac_nhom) {
      const chi_tiet = document.createElement('details');
      chi_tiet.className = 'pantry-group';
      if (
        trang.mo_kho_nguyen_lieu_cac_nhom.has(nhom_ten) ||
        (cac_nhom.length === 1 && cac_muc.length <= 6)
      ) {
        chi_tiet.open = true;
      }
      chi_tiet.ontoggle = () => {
        if (chi_tiet.open) trang.mo_kho_nguyen_lieu_cac_nhom.add(nhom_ten);
        else trang.mo_kho_nguyen_lieu_cac_nhom.delete(nhom_ten);
      };
      const tom_tat = document.createElement('summary');
      tom_tat.className = 'pantry-group-summary';
      const nhan = document.createElement('h3');
      nhan.textContent = nhom_ten;
      const so_luong = document.createElement('span');
      so_luong.className = 'pantry-group-count';
      so_luong.textContent = String(cac_muc.length);
      so_luong.setAttribute('aria-label', `${cac_muc.length} nguyên liệu`);
      tom_tat.append(nhan, so_luong);
      const dong = document.createElement('div');
      dong.className = 'pantry-group-chips';
      for (const muc of cac_muc) {
        const nhan_tron = document.createElement('span');
        nhan_tron.className = 'pantry-saved-chip';
        const van_ban = document.createElement('button');
        van_ban.type = 'button';
        van_ban.className = 'pantry-chip-edit';
        const so_luong_gon = muc.soLuong
          ? String(Number(muc.soLuong)).replace('.', ',')
          : '';
        const hsd_nhan =
          muc.trangThaiHan === 'HET_HAN'
            ? ' · Hết hạn!'
            : muc.trangThaiHan === 'SAP_HET_HAN'
              ? ' · Sắp hết hạn'
              : muc.hanSuDung
                ? ` · HSD ${muc.hanSuDung}`
                : '';
        van_ban.textContent =
          (so_luong_gon
            ? `${muc.tenNguyenLieu} · ${so_luong_gon}${muc.kyHieu ? ' ' + muc.kyHieu : ''}`
            : muc.tenNguyenLieu) + hsd_nhan;
        if (muc.trangThaiHan === 'HET_HAN') nhan_tron.classList.add('is-expired');
        else if (muc.trangThaiHan === 'SAP_HET_HAN') nhan_tron.classList.add('is-expiring');
        van_ban.title = 'Bấm để cập nhật số lượng và hạn sử dụng';
        van_ban.onclick = () => trang.mo_sua_so_luong_kho(muc);
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'pantry-chip-del';
        del.setAttribute('aria-label', `Xóa ${muc.tenNguyenLieu}`);
        del.textContent = '×';
        del.onclick = async () => {
          if (!trang.phien?.csrfToken) return;
          del.disabled = true;
          trang.thiet_lap_dang_cho++;
          trang.cap_nhat_thiet_lap_trang_thai();
          let removed = false;
          try {
            const phan_hoi = await yeu_cau_du_lieu(
              `/pantry/${encodeURIComponent(muc.maNguyenLieu)}`,
              {
                method: 'DELETE',
                csrf: trang.phien.csrfToken,
              },
            );
            trang.da_luu_kho_nguyen_lieu = phan_hoi.items || [];
            removed = true;
            trang.da_chon.delete(muc.tenNguyenLieu);
            trang.hien_thi_da_luu_kho_nguyen_lieu();
            trang.hien_thi_kho_nguyen_lieu_cac_the_nho();
          } catch (loi) {
            del.disabled = false;
            trang.cap_nhat_thiet_lap_trang_thai(
              loi.message || 'Chưa xóa được nguyên liệu. Vui lòng thử lại.',
            );
          } finally {
            trang.thiet_lap_dang_cho--;
            if (trang.thiet_lap_che_do && removed) trang.cap_nhat_thiet_lap_trang_thai();
            else if (trang.thiet_lap_che_do)
              trang.setupContinue.disabled = !trang.setupLoaded || trang.thiet_lap_dang_cho > 0;
          }
        };
        nhan_tron.append(van_ban, del);
        dong.append(nhan_tron);
      }
      chi_tiet.append(tom_tat, dong);
      trang.kho_nguyen_lieu_da_luu_cac_the_nho.append(chi_tiet);
    }
    trang.hien_thi_kho_nguyen_lieu_cac_the_nho();
  };
  mo_sua_so_luong_kho = (muc) => {
    const trang = this;
    if (!trang.phien?.csrfToken) return;
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog';
    hop_thoai.setAttribute('aria-label', `Cập nhật số lượng ${muc.tenNguyenLieu}`);
    const cac_dv = Array.isArray(muc.units) && muc.units.length ? muc.units : [];
    const dv_options = cac_dv
      .map(
        (u) =>
          `<option value="${thoat_html(u.maDonVi)}"${Number(u.maDonVi) === Number(muc.maDonVi) ? ' selected' : ''}>${thoat_html(u.kyHieu)}</option>`,
      )
      .join('');
    const bieu_mau = document.createElement('form');
    bieu_mau.className = 'pantry-qty-form';
    bieu_mau.innerHTML = `
      <h2>${thoat_html(muc.tenNguyenLieu)}</h2>
      <p>Nhập số lượng đang có để Comi hiển thị đối chiếu khi đi chợ và tự trừ khi bạn đánh dấu đã nấu (để trống nếu chỉ muốn ghi nhớ là đang có).</p>
      <label>Số lượng (tùy chọn)
        <input type="number" name="soLuong" step="0.001" min="0.001" placeholder="Ví dụ: 500" value="${muc.soLuong ? Number(muc.soLuong) : ''}">
      </label>
      ${
        cac_dv.length
          ? `<label>Đơn vị<select name="maDonVi">${dv_options}</select></label>`
          : ''
      }
      <label>Hạn sử dụng (tùy chọn)
        <input type="date" name="hanSuDung" value="${thoat_html(muc.hanSuDung || '')}">
      </label>
      <p class="pantry-qty-feedback" role="status"></p>
      <div class="editor-actions">
        <button type="button" class="auth-secondary" data-close>Đóng</button>
        <button type="submit" class="auth-primary">Lưu số lượng</button>
      </div>
    `;
    const feedback = bieu_mau.querySelector('.pantry-qty-feedback');
    const submitBtn = bieu_mau.querySelector('button[type="submit"]');
    bieu_mau.querySelector('[data-close]').onclick = () => hop_thoai.close();
    bieu_mau.onsubmit = async (e) => {
      e.preventDefault();
      const rawQty = bieu_mau.soLuong.value.trim();
      const soLuong = rawQty === '' ? null : rawQty;
      const maDonViEl = bieu_mau.querySelector('[name="maDonVi"]');
      const maDonVi = soLuong !== null && maDonViEl ? Number(maDonViEl.value) : null;
      const hanSuDung = bieu_mau.hanSuDung?.value?.trim() || null;
      submitBtn.disabled = true;
      feedback.textContent = 'Đang lưu…';
      try {
        const phan_hoi = await yeu_cau_du_lieu('/pantry', {
          method: 'PUT',
          csrf: trang.phien.csrfToken,
          body: {
            maNguyenLieu: muc.maNguyenLieu,
            soLuong,
            maDonVi,
            ghiChu: muc.ghiChu || null,
            hanSuDung,
          },
        });
        trang.da_luu_kho_nguyen_lieu = phan_hoi.items || [];
        trang.hien_thi_da_luu_kho_nguyen_lieu();
        hop_thoai.close();
      } catch (loi) {
        feedback.textContent = loi.message || 'Chưa lưu được số lượng.';
        submitBtn.disabled = false;
      }
    };
    hop_thoai.append(bieu_mau);
    document.body.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    sap_xep_hop_thoai(hop_thoai, { size: 'compact' });
    hop_thoai.showModal();
  };
  tai_da_luu_kho_nguyen_lieu = async () => {
    const trang = this;
    if (!trang.phien?.csrfToken) return;
    try {
      const phan_hoi = await yeu_cau_du_lieu('/pantry');
      trang.da_luu_kho_nguyen_lieu = phan_hoi.items || [];
      trang.setupLoaded = true;
      trang.hien_thi_da_luu_kho_nguyen_lieu();
    } catch (loi) {
      if (trang.thiet_lap_che_do && trang.vung_chua.isConnected) {
        trang.cap_nhat_thiet_lap_trang_thai(loi.message || 'Chưa tải được Kho. Vui lòng thử lại.');
        const thu_lai = document.createElement('button');
        thu_lai.type = 'button';
        thu_lai.className = 'auth-secondary';
        thu_lai.textContent = 'Thử tải lại Kho';
        thu_lai.onclick = () => {
          thu_lai.remove();
          trang.tai_da_luu_kho_nguyen_lieu();
        };
        trang.thiet_lap_trang_thai.after(thu_lai);
      } else if (trang.kho_nguyen_lieu_da_luu_cac_the_nho && trang.vung_chua.isConnected) {
        const thong_bao = document.createElement('p');
        thong_bao.setAttribute('role', 'alert');
        thong_bao.textContent = loi.message || 'Chưa tải được Kho. Vui lòng thử lại.';
        const thu_lai = document.createElement('button');
        thu_lai.type = 'button';
        thu_lai.className = 'auth-secondary';
        thu_lai.textContent = 'Thử tải lại Kho';
        thu_lai.onclick = () => {
          trang.kho_nguyen_lieu_da_luu_cac_the_nho.textContent = 'Đang tải nguyên liệu…';
          trang.tai_da_luu_kho_nguyen_lieu();
        };
        trang.kho_nguyen_lieu_da_luu_cac_the_nho.replaceChildren(thong_bao, thu_lai);
        if (trang.kho_nguyen_lieu_da_luu_so_luong)
          trang.kho_nguyen_lieu_da_luu_so_luong.textContent = '—';
      }
    }
  };
  hien_thi_kho_nguyen_lieu_cac_the_nho = () => {
    const trang = this;
    if (!trang.kho_nguyen_lieu_cac_the_nho) return;
    trang.kho_nguyen_lieu_cac_the_nho.replaceChildren();
    const tat_ca_cac_the_nho = new Set([...kho_nguyen_lieu_cac_tu_khoa, ...trang.da_chon]);
    for (const ten of tat_ca_cac_the_nho) {
      const the_nho = document.createElement('button');
      the_nho.type = 'button';
      the_nho.className = 'pantry-chip' + (trang.da_chon.has(ten) ? ' is-selected' : '');
      the_nho.textContent = ten;
      the_nho.onclick = () => {
        trang.da_chon.has(ten) ? trang.da_chon.delete(ten) : trang.da_chon.add(ten);
        the_nho.classList.toggle('is-selected', trang.da_chon.has(ten));
        if (
          trang.da_chon.has(ten) &&
          trang.kho_nguyen_lieu_danh_muc_o_nhap &&
          typeof trang.kho_nguyen_lieu_danh_muc_o_nhap.oninput === 'function'
        ) {
          trang.kho_nguyen_lieu_danh_muc_o_nhap.value = ten;
          trang.kho_nguyen_lieu_danh_muc_o_nhap.oninput();
        }
      };
      trang.kho_nguyen_lieu_cac_the_nho.append(the_nho);
    }
  };
  hien_kho_nguyen_lieu_thay_loi = (thong_bao) => {
    const trang = this;
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog';
    const tieu_de = document.createElement('h2');
    tieu_de.textContent = 'Chưa thể đổi món';
    const copy = document.createElement('p');
    copy.className = 'pantry-replace-error';
    copy.setAttribute('role', 'alert');
    copy.textContent = thong_bao || 'Không đổi được món. Vui lòng thử lại.';
    const dong_nut = document.createElement('button');
    dong_nut.type = 'button';
    dong_nut.className = 'auth-primary';
    dong_nut.textContent = 'Đóng';
    dong_nut.onclick = () => hop_thoai.close();
    const cac_thao_tac = document.createElement('div');
    cac_thao_tac.className = 'editor-actions';
    cac_thao_tac.append(dong_nut);
    hop_thoai.append(tieu_de, copy, cac_thao_tac);
    sap_xep_hop_thoai(hop_thoai);
    document.body.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    hop_thoai.showModal();
  };
  mo_mon_an_cong_thuc = async (mon_an_ma) => {
    const trang = this;
    const hop_thoai = document.createElement('dialog');
    hop_thoai.className = 'profile-dialog recipe-dialog';
    hop_thoai.setAttribute('aria-label', 'Công thức món ăn');
    const bang_noi_dung = document.createElement('div');
    bang_noi_dung.textContent = 'Đang tải công thức…';
    bang_noi_dung.setAttribute('role', 'status');
    const dong = document.createElement('button');
    dong.type = 'button';
    dong.className = 'auth-secondary';
    dong.textContent = 'Đóng';
    dong.onclick = () => hop_thoai.close();
    const h2 = document.createElement('h2');
    h2.textContent = 'Công thức món ăn';
    hop_thoai.append(h2, bang_noi_dung, dong);
    trang.vung_chua.append(hop_thoai);
    hop_thoai.onclose = () => hop_thoai.remove();
    sap_xep_hop_thoai(hop_thoai, {
      size: 'wide',
    });
    hop_thoai.showModal();
    try {
      const du_lieu = await yeu_cau_du_lieu('/catalog/dishes/' + mon_an_ma);
      if (hop_thoai.isConnected) hien_noi_dung_cong_thuc(bang_noi_dung, du_lieu);
    } catch (loi) {
      if (hop_thoai.isConnected) bang_noi_dung.textContent = loi.message;
    }
  };
  tim_cac_cong_thuc = async () => {
    const trang = this;
    if (!trang.kho_nguyen_lieu_cac_ket_qua_phan_tu || !trang.kho_nguyen_lieu_cac_ket_qua_danh_sach)
      return;
    if (!trang.da_chon.size) {
      trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.innerHTML =
        '<p class="auth-copy">Chọn ít nhất 1 nguyên liệu ở trên.</p>';
      trang.kho_nguyen_lieu_cac_ket_qua_phan_tu.hidden = false;
      return;
    }
    trang.kho_nguyen_lieu_cac_ket_qua_phan_tu.hidden = false;
    trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.innerHTML =
      '<p class="auth-copy" role="status">Đang tìm trong kho món ăn của Comi…</p>';
    trang.kho_nguyen_lieu_tim_kiem.disabled = true;
    try {
      const la_gia_vi = (ten) => {
        const s = String(ten || '')
          .toLowerCase()
          .trim();
        return /^(muối|đường|tiêu|ớt bột|ngũ vị|giấm|dầu ăn|dầu hào|nước mắm|nước tương|xì dầu|hạt nêm|bột ngọt|mì chính|bột hành|bột tỏi|tiêu xanh|tương |sa tế)/.test(
          s,
        );
      };
      const lay_truy_van_tu_khoa = (ten) => {
        const s = String(ten || '')
          .toLowerCase()
          .trim();
        if (/trứng/.test(s)) return 'trứng';
        if (/nui/.test(s)) return 'nui';
        if (/bún/.test(s)) return 'bún';
        if (/miến/.test(s)) return 'miến';
        if (/phở/.test(s)) return 'phở';
        if (/mì/.test(s)) return 'mì';
        if (/thịt heo|ba rọi|sườn/.test(s)) return 'thịt';
        if (/thịt bò/.test(s)) return 'bò';
        if (/gà/.test(s)) return 'gà';
        if (/cá/.test(s)) return 'cá';
        if (/tôm/.test(s)) return 'tôm';
        if (/đậu hũ|đậu phụ/.test(s)) return 'đậu';
        if (/cải/.test(s)) return 'cải';
        if (/cơm/.test(s)) return 'cơm';
        if (/dưa leo/.test(s)) return 'dưa';
        return s.split(/\s+/).slice(0, 2).join(' ');
      };
      const nonSeasoning = [...trang.da_chon].filter((n) => !la_gia_vi(n));
      const cac_truy_van = [
        ...new Set(
          (nonSeasoning.length ? nonSeasoning : [...trang.da_chon]).map(lay_truy_van_tu_khoa),
        ),
      ].slice(0, 8);
      const responses = await Promise.all(
        cac_truy_van.map(async (q) => {
          try {
            const dau = await yeu_cau_du_lieu(`/catalog/dishes?q=${encodeURIComponent(q)}&page=1`);
            const lon_nhat_cac_trang = dau.totalPages || 1;
            const rest =
              lon_nhat_cac_trang > 1
                ? await Promise.all(
                    Array.from(
                      {
                        length: lon_nhat_cac_trang - 1,
                      },
                      (_, i) =>
                        yeu_cau_du_lieu(
                          `/catalog/dishes?q=${encodeURIComponent(q)}&page=${i + 2}`,
                        ).catch(() => ({
                          items: [],
                        })),
                    ),
                  )
                : [];
            const uniqueForQuery = new Map();
            for (const muc of [...(dau.items || []), ...rest.flatMap((r) => r.items || [])]) {
              uniqueForQuery.set(muc.maMon, muc);
            }
            return {
              items: [...uniqueForQuery.values()],
            };
          } catch {
            return {
              items: [],
            };
          }
        }),
      );
      if (!trang.kho_nguyen_lieu_cac_ket_qua_phan_tu.isConnected) return;
      trang.kho_nguyen_lieu_cac_ket_qua_phan_tu.scrollIntoView({
        behavior: 'smooth',
        block: 'nearest',
      });
      const seen = new Map();
      const score = new Map();
      for (const phan_hoi of responses) {
        for (const muc of phan_hoi.items || []) {
          seen.set(muc.maMon, muc);
          score.set(muc.maMon, (score.get(muc.maMon) || 0) + 1);
        }
      }
      const da_khop = [...seen.values()]
        .sort((a, b) => (score.get(b.maMon) || 0) - (score.get(a.maMon) || 0))
        .slice(0, 8);
      trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.replaceChildren();
      if (!da_khop.length) {
        trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.innerHTML = nonSeasoning.length
          ? '<p class="auth-copy">Chưa tìm thấy món khớp trực tiếp trong kho — bạn thử thêm nguyên liệu chính (vd: trứng, thịt, cá, rau, đậu hũ…) nhé.</p>'
          : '<p class="auth-copy">Tủ lạnh hiện mới có gia vị & đồ khô — hãy thêm 1–2 nguyên liệu chính (vd: trứng, thịt, cá, rau, đậu hũ…) để gợi ý món nấu nhé.</p>';
        return;
      }
      let bua_an_cac_lua_chon = [];
      let bua_an_dich_loi = null;
      if (trang.phien?.csrfToken) {
        try {
          const hien_tai = new Date();
          const hom_nay = new Intl.DateTimeFormat('en-CA', {
            timeZone: 'Asia/Ho_Chi_Minh',
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
          }).format(hien_tai);
          const vnHour = Number(
            new Intl.DateTimeFormat('en-GB', {
              timeZone: 'Asia/Ho_Chi_Minh',
              hour: '2-digit',
              hour12: false,
            }).format(hien_tai),
          );
          const tuan = await yeu_cau_du_lieu('/menus/week?start=' + hom_nay);
          const thu_tu = {
            SANG: 0,
            TRUA: 1,
            TOI: 2,
          };
          const mealLabels = {
            SANG: 'Sáng',
            TRUA: 'Trưa',
            TOI: 'Tối',
          };
          const nho_nhat_thu_tu_hom_nay = vnHour < 10 ? 0 : vnHour < 15 ? 1 : 2;
          for (const d of tuan?.days || []) {
            if (d.date < hom_nay) continue;
            const dateShort =
              d.date === hom_nay ? 'hôm nay' : `${d.date.slice(8, 10)}/${d.date.slice(5, 7)}`;
            for (const m of [...(d.meals || [])].sort(
              (a, b) => (thu_tu[a.loaiBua] ?? 9) - (thu_tu[b.loaiBua] ?? 9),
            )) {
              if (m.daNau) continue;
              if (d.date === hom_nay && (thu_tu[m.loaiBua] ?? 9) < nho_nhat_thu_tu_hom_nay)
                continue;
              bua_an_cac_lua_chon.push({
                maBuaAn: m.maBuaAn,
                loaiBua: m.loaiBua,
                date: d.date,
                label: `Bữa ${mealLabels[m.loaiBua] || m.loaiBua} (${dateShort})`,
              });
            }
          }
          if (!bua_an_cac_lua_chon.length) {
            const todayObj = tuan?.days?.find((d) => d.date === hom_nay);
            for (const m of [...(todayObj?.meals || [])].sort(
              (a, b) => (thu_tu[a.loaiBua] ?? 9) - (thu_tu[b.loaiBua] ?? 9),
            )) {
              if (!m.daNau) {
                bua_an_cac_lua_chon.push({
                  maBuaAn: m.maBuaAn,
                  loaiBua: m.loaiBua,
                  date: hom_nay,
                  label: `Bữa ${mealLabels[m.loaiBua] || m.loaiBua} (hôm nay)`,
                });
              }
            }
          }
        } catch (loi) {
          bua_an_dich_loi = loi;
        }
      }
      let da_chon_bua_an_ma = bua_an_cac_lua_chon[0]?.maBuaAn ?? null;
      if (bua_an_cac_lua_chon.length) {
        const bo_chon_khung = document.createElement('div');
        bo_chon_khung.className = 'pantry-meal-target';
        const bo_chon_nhan = document.createElement('span');
        bo_chon_nhan.textContent = 'Áp dụng cho: ';
        const mealSel = document.createElement('select');
        mealSel.className = 'pantry-meal-select';
        for (const lua_chon of bua_an_cac_lua_chon) {
          mealSel.add(new Option(lua_chon.label, String(lua_chon.maBuaAn)));
        }
        mealSel.value = String(da_chon_bua_an_ma);
        mealSel.onchange = () => {
          da_chon_bua_an_ma = Number(mealSel.value);
        };
        bo_chon_khung.append(bo_chon_nhan, mealSel);
        trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.append(bo_chon_khung);
        cai_dat_lua_chon(mealSel);
      } else {
        const dich_thong_bao = document.createElement('div');
        dich_thong_bao.className = 'pantry-meal-target-empty';
        dich_thong_bao.setAttribute('role', 'status');
        const thong_bao_van_ban = document.createElement('p');
        thong_bao_van_ban.textContent = bua_an_dich_loi
          ? 'Không tải được lịch bữa ăn. Hãy thử lại.'
          : trang.phien?.csrfToken
            ? 'Chưa có bữa nào chưa nấu để chọn món.'
            : 'Đăng nhập để chọn món cho bữa ăn.';
        dich_thong_bao.append(thong_bao_van_ban);
        if (bua_an_dich_loi) {
          const thu_lai_nut = document.createElement('button');
          thu_lai_nut.type = 'button';
          thu_lai_nut.className = 'auth-secondary pantry-meal-target-action';
          thu_lai_nut.textContent = 'Thử lại';
          thu_lai_nut.onclick = () => {
            void trang.tim_cac_cong_thuc();
          };
          dich_thong_bao.append(thu_lai_nut);
        } else if (trang.phien?.csrfToken) {
          const thuc_don_lien_ket = document.createElement('a');
          thuc_don_lien_ket.className = 'auth-secondary pantry-meal-target-action';
          thuc_don_lien_ket.href = '#/menu';
          thuc_don_lien_ket.textContent = 'Mở thực đơn';
          dich_thong_bao.append(thuc_don_lien_ket);
        }
        trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.append(dich_thong_bao);
      }
      for (const mon_an of da_khop) {
        const the = document.createElement('div');
        the.className = 'pantry-recipe-item pantry-recipe-match pantry-dish-row';
        const anh = document.createElement('img');
        anh.className = 'pantry-dish-thumb';
        anh.src = lay_anh_mon(
          mon_an.tenMon,
          mon_an.loaiChayMan,
          mon_an.loaiMon,
          mon_an.duongDanAnh || '',
        );
        anh.alt = mon_an.tenMon;
        const thong_tin = document.createElement('div');
        thong_tin.className = 'pantry-dish-info';
        const tieu_de = document.createElement('strong');
        tieu_de.textContent = mon_an.tenMon;
        const meta = document.createElement('span');
        meta.className = 'pantry-recipe-note';
        const hits = score.get(mon_an.maMon) || 1;
        meta.textContent = `${mon_an.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'}, khớp ${hits} nguyên liệu`;
        thong_tin.append(tieu_de, meta);
        const cac_thao_tac_khung = document.createElement('div');
        cac_thao_tac_khung.className = 'pantry-dish-actions';
        const nut = document.createElement('button');
        nut.type = 'button';
        nut.className = 'auth-secondary pantry-recipe-btn';
        nut.innerHTML = bieu_tuong('book');
        nut.setAttribute('aria-label', 'Công thức');
        nut.title = 'Công thức';
        nut.onclick = () => {
          trang.kho_nguyen_lieu_hop_thoai?.close();
          trang.mo_mon_an_cong_thuc(mon_an.maMon);
        };
        cac_thao_tac_khung.append(nut);
        if (trang.phien?.csrfToken) {
          const useBtn = document.createElement('button');
          useBtn.type = 'button';
          useBtn.className = 'auth-primary pantry-recipe-btn';
          useBtn.innerHTML = bieu_tuong('check');
          useBtn.setAttribute('aria-label', 'Chọn món');
          useBtn.title = 'Chọn món';
          useBtn.disabled = !da_chon_bua_an_ma;
          if (!da_chon_bua_an_ma) {
            useBtn.title = bua_an_dich_loi
              ? 'Không tải được lịch bữa ăn. Hãy thử lại.'
              : 'Cần có bữa chưa nấu trong thực đơn để chọn món.';
          } else
            useBtn.onclick = async () => {
              useBtn.disabled = true;
              useBtn.classList.add('is-loading');
              useBtn.textContent = 'Đang đổi…';
              useBtn.setAttribute('aria-label', 'Đang chọn món');
              useBtn.title = 'Đang đổi…';
              try {
                await yeu_cau_du_lieu(`/meals/${da_chon_bua_an_ma}/replace-pantry`, {
                  method: 'POST',
                  body: {
                    maMon: mon_an.maMon,
                    availableIngredients: [...trang.da_chon],
                  },
                  csrf: trang.phien.csrfToken,
                });
                trang.kho_nguyen_lieu_hop_thoai?.close();
                window.dispatchEvent(new HashChangeEvent('hashchange'));
              } catch (loi) {
                useBtn.disabled = false;
                useBtn.classList.remove('is-loading');
                useBtn.innerHTML = bieu_tuong('check');
                useBtn.setAttribute('aria-label', 'Chọn món');
                useBtn.title = 'Chọn món';
                trang.hien_kho_nguyen_lieu_thay_loi(loi.message);
              }
            };
          cac_thao_tac_khung.append(useBtn);
        }
        the.append(anh, thong_tin, cac_thao_tac_khung);
        trang.kho_nguyen_lieu_cac_ket_qua_danh_sach.append(the);
      }
    } finally {
      trang.kho_nguyen_lieu_tim_kiem.disabled = false;
    }
  };
}
function khoi_tao_kho_nguyen_lieu(...tham_so) {
  return new TrangKhoNguyenLieu(...tham_so).khoi_tao();
}
export { kho_nguyen_lieu_cac_tu_khoa, TrangKhoNguyenLieu, khoi_tao_kho_nguyen_lieu };
