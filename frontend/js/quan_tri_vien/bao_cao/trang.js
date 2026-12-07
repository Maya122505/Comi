import { tieu_de_quan_tri, thong_bao_quan_tri } from '../dung_chung/giao_dien.js?v=20261204-oop-v1';
import {
  gui_kem_phien,
  yeu_cau_xac_thuc,
  yeu_cau_du_lieu,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261204-oop-v1';
const trang_thai_thong_tin = {
  CHO_DUYET: {
    label: 'Chờ duyệt',
    class: 'state-pending',
    actionText: 'Duyệt ngay',
    actionHref: '#/admin/proposals',
  },
  CONG_KHAI: {
    label: 'Công khai',
    class: 'state-active',
    actionText: 'Xem kho món',
    actionHref: '#/admin/dishes?state=CONG_KHAI',
  },
  TU_CHOI: {
    label: 'Từ chối',
    class: 'state-rejected',
    actionText: 'Xem lý do',
  },
  NGUNG_PHUC_VU: {
    label: 'Ngừng phục vụ',
    class: 'state-stopped',
    actionText: 'Kích hoạt lại',
    actionHref: '#/admin/dishes?state=NGUNG_PHUC_VU',
  },
};
function dinh_dang_tien_dong(gia_tri) {
  return Math.round(Number(gia_tri || 0)).toLocaleString('vi-VN') + ' VNĐ';
}
function dinh_dang_tien_gon(gia_tri) {
  const n = Math.round(Number(gia_tri || 0));
  if (n >= 1000000)
    return `${(n / 1000000).toLocaleString('vi-VN', {
      maximumFractionDigits: 1,
    })} tr`;
  if (n >= 1000) return `${Math.round(n / 1000).toLocaleString('vi-VN')}k`;
  return String(n);
}
function dinh_dang_nguyen_lieu_ten(ten) {
  const s = String(ten || '').trim();
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
}
function dinh_dang_nguyen_lieu_so_luong(so_luong, don_vi) {
  const n = Number(so_luong || 0);
  const u = String(don_vi || '').trim();
  if (u === 'g' && n >= 1000) {
    return `${(n / 1000).toLocaleString('vi-VN', {
      maximumFractionDigits: 1,
    })} kg`;
  }
  if (u === 'ml' && n >= 1000) {
    return `${(n / 1000).toLocaleString('vi-VN', {
      maximumFractionDigits: 1,
    })} l`;
  }
  return `${n.toLocaleString('vi-VN', {
    maximumFractionDigits: 1,
  })} ${u}`.trim();
}
function tao_phan_tu(the, van_ban, lop_css) {
  const phan_tu = document.createElement(the);
  if (van_ban !== undefined) phan_tu.textContent = van_ban;
  if (lop_css) phan_tu.className = lop_css;
  return phan_tu;
}
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */
export class TrangBaoCao {
  constructor(vung_chua, phien_da_xac_minh) {
    this.vung_chua = vung_chua;
    this.phien_da_xac_minh = phien_da_xac_minh;
  }
  async khoi_tao() {
    const trang = this;
    trang.vnNow = new Date(
      new Date().toLocaleString('en-US', {
        timeZone: 'Asia/Ho_Chi_Minh',
      }),
    );
    trang.hien_tai_nam = trang.vnNow.getFullYear();
    trang.hien_tai_thang = trang.vnNow.getMonth() + 1;
    trang.cac_nam = [trang.hien_tai_nam - 1, trang.hien_tai_nam, trang.hien_tai_nam + 1];
    trang.vung_chua.innerHTML = `
    <section class="card shopping-card admin-report-card">
      <div class="admin-page-title-wrap">
        <h1>Báo cáo</h1>
      </div>
      <div class="editor-actions admin-report-actions">
        <label class="report-filter-field">
          <span class="sr-only">Kỳ báo cáo</span>
          <select id="report-period" aria-label="Kỳ báo cáo">
            <option value="all" selected>Toàn thời gian</option>
            <option value="month">Theo tháng</option>
            <option value="year">Theo năm</option>
          </select>
        </label>
        <label class="report-filter-field" id="report-month-wrap" hidden>
          <span class="sr-only">Tháng</span>
          <select id="report-month" aria-label="Tháng">
            ${Array.from(
              {
                length: 12,
              },
              (_, i) => i + 1,
            )
              .map(
                (m) =>
                  `<option value="${m}"${m === trang.hien_tai_thang ? ' selected' : ''}>Tháng ${m}</option>`,
              )
              .join('')}
          </select>
        </label>
        <label class="report-filter-field" id="report-year-wrap" hidden>
          <span class="sr-only">Năm</span>
          <select id="report-year" aria-label="Năm">
            ${trang.cac_nam.map((y) => `<option value="${y}"${y === trang.hien_tai_nam ? ' selected' : ''}>Năm ${y}</option>`).join('')}
          </select>
        </label>
        <button id="report-reload" class="auth-secondary report-btn-reload" type="button" title="Tải lại số liệu">
          <svg class="btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/></svg>
          <span>Tải lại</span>
        </button>
        <button id="report-export" class="auth-primary report-btn-export" type="button" disabled title="Tải file Excel tổng hợp">
          <svg class="btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          <span>Xuất Excel</span>
        </button>
      </div>
      <p id="report-feedback" role="status"></p>
      <div id="report-result"></div>
    </section>
  `;
    trang.dau_khung = tao_phan_tu(
      'header',
      undefined,
      'admin-page-header admin-toolbar-row admin-report-header',
    );
    trang.tieu_de_khung = trang.vung_chua.querySelector('.admin-page-title-wrap');
    trang.cac_thao_tac_khung = trang.vung_chua.querySelector('.editor-actions');
    trang.tieu_de_khung.before(trang.dau_khung);
    trang.dau_khung.append(trang.tieu_de_khung, trang.cac_thao_tac_khung);
    trang.output = trang.vung_chua.querySelector('#report-result');
    trang.danh_gia = trang.vung_chua.querySelector('#report-feedback');
    trang.reload = trang.vung_chua.querySelector('#report-reload');
    trang.exportButton = trang.vung_chua.querySelector('#report-export');
    trang.ky_o_chon = trang.vung_chua.querySelector('#report-period');
    trang.thang_o_chon = trang.vung_chua.querySelector('#report-month');
    trang.nam_o_chon = trang.vung_chua.querySelector('#report-year');
    trang.thang_khung = trang.vung_chua.querySelector('#report-month-wrap');
    trang.nam_khung = trang.vung_chua.querySelector('#report-year-wrap');
    trang.phien = undefined;
    trang.displayed = null;
    trang.ticket = 0;
    trang.ky_o_chon.onchange = trang.tai;
    trang.thang_o_chon.onchange = trang.tai;
    trang.nam_o_chon.onchange = trang.tai;
    trang.reload.onclick = trang.tai;
    trang.exportButton.onclick = async () => {
      if (!trang.displayed) return;
      trang.reload.disabled = trang.exportButton.disabled = true;
      const controller = new AbortController();
      const bo_hen_gio = setTimeout(() => controller.abort(), 15000);
      try {
        const phan_hoi = await gui_kem_phien('/api/admin/reports/export', {
          method: 'POST',
          credentials: 'same-origin',
          cache: 'no-store',
          signal: controller.signal,
          headers: {
            'Content-Type': 'application/json',
            'X-CSRF-Token': trang.phien?.csrfToken,
          },
          body: JSON.stringify({
            token: trang.displayed.exportToken,
          }),
        });
        if (!phan_hoi.ok) {
          const du_lieu = await phan_hoi.json();
          throw new Error(du_lieu?.error?.message || 'Chưa thể xuất báo cáo.');
        }
        const dia_chi = URL.createObjectURL(await phan_hoi.blob());
        const lien_ket = tao_phan_tu('a');
        lien_ket.href = dia_chi;
        lien_ket.download = 'Comi-tong-hop.xlsx';
        lien_ket.click();
        setTimeout(() => URL.revokeObjectURL(dia_chi), 1000);
        trang.danh_gia.textContent = '';
        thong_bao_quan_tri('Đã xuất báo cáo đang hiển thị.');
      } catch (loi) {
        trang.danh_gia.textContent = loi.message;
      } finally {
        clearTimeout(bo_hen_gio);
        trang.reload.disabled = false;
        trang.exportButton.disabled = !trang.displayed;
      }
    };
    try {
      trang.phien = trang.phien_da_xac_minh ?? (await yeu_cau_xac_thuc('me'));
    } catch {}
    trang.tai();
  }
  dong_bo_ky_cac_o_nhap = () => {
    const trang = this;
    const p = trang.ky_o_chon.value;
    trang.thang_khung.hidden = p !== 'month';
    trang.nam_khung.hidden = p === 'all';
  };
  tai = async () => {
    const trang = this;
    trang.dong_bo_ky_cac_o_nhap();
    const yeu_cau = ++trang.ticket;
    trang.reload.disabled = trang.exportButton.disabled = true;
    trang.danh_gia.textContent = 'Đang tải báo cáo…';
    const p = trang.ky_o_chon.value;
    const tham_so = new URLSearchParams();
    if (p !== 'all') {
      tham_so.set('period', p);
      tham_so.set('year', trang.nam_o_chon.value);
      if (p === 'month') tham_so.set('month', trang.thang_o_chon.value);
    }
    const endpoint = tham_so.toString() ? `/admin/reports?${tham_so.toString()}` : '/admin/reports';
    try {
      const du_lieu = await yeu_cau_du_lieu(endpoint);
      if (!trang.vung_chua.isConnected || yeu_cau !== trang.ticket) return;
      trang.displayed = du_lieu;
      trang.output.replaceChildren();

      // 1. Meta context bar (Clean, natural, no dot separators or fake live indicator)
      const thong_tin_thanh = tao_phan_tu('div', undefined, 'report-meta-strip');
      const formattedDate = new Date(du_lieu.generatedAt).toLocaleString('vi-VN', {
        timeZone: 'Asia/Ho_Chi_Minh',
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      });
      thong_tin_thanh.innerHTML = `
        <div class="report-meta-item">
          <span class="report-meta-label">Phạm vi:</span>
          <strong class="report-meta-val">${du_lieu.scopeLabel || 'Toàn thời gian'}</strong>
        </div>
        <div class="report-meta-item">
          <span class="report-meta-label">Cập nhật:</span>
          <time class="report-meta-val">${formattedDate}</time>
        </div>
      `;
      trang.output.append(thong_tin_thanh);

      // Extract metrics from backend
      const comm = du_lieu.commercial || {};
      const totalGMV = comm.totalBudgetGMV || 0;
      const trung_binh_ngan_sach = comm.avgWeeklyBudget || 0;
      const tong_cac_bua_an = comm.totalMeals || 0;
      const dang_cho_so_luong = du_lieu.proposals?.CHO_DUYET ?? 0;

      // 2. Operational KPIs
      const sinh_vien_don_vi =
        du_lieu.period && du_lieu.period !== 'all' ? 'tài khoản mới' : 'sinh viên';
      const commercialCards = [
        {
          label: 'Tổng ngân sách thực đơn',
          value: dinh_dang_tien_dong(totalGMV),
        },
        {
          label: 'Quy mô sinh viên',
          value: `${Number(du_lieu.students || 0).toLocaleString('vi-VN')} ${sinh_vien_don_vi}`,
        },
        {
          label: 'Kho món đang phục vụ',
          value: `${Number(comm.activeDishes || 0).toLocaleString('vi-VN')} món`,
        },
        {
          label: 'Bữa ăn đã lên',
          value: `${Number(tong_cac_bua_an).toLocaleString('vi-VN')} bữa ăn`,
        },
      ];
      const cac_the = tao_phan_tu(
        'div',
        undefined,
        'admin-dashboard-grid stats-reports-grid commercial-kpi-grid',
      );
      for (const t of commercialCards) {
        const the = tao_phan_tu('section', undefined, 'shopping-card admin-metric-tile');
        const nhan = tao_phan_tu('span', t.label, 'metric-tile-title');
        const so = tao_phan_tu('strong', t.value, 'report-number');
        the.append(nhan, so);
        cac_the.append(the);
      }
      trang.output.append(cac_the);

      // 2b. Saved budgets and planned ingredient costs.
      const cac_bieu_do_dong = tao_phan_tu('div', undefined, 'report-charts-grid');
      const chartSeries = comm.chart || [];
      const maxGMV = Math.max(1, ...chartSeries.map((b) => b.gmv || 0));
      const co_bieu_do_du_lieu = chartSeries.some((b) => (b.gmv || 0) > 0 || (b.plans || 0) > 0);
      const bieu_do_the = tao_phan_tu(
        'section',
        undefined,
        'commercial-demand-card report-chart-card',
      );
      const bieu_do_dau = `
        <div class="demand-header">
          <h2 class="demand-title">Ngân sách thực đơn theo thời gian</h2>
          <span class="report-chart-note">Tổng ngân sách thực đơn theo thời gian</span>
        </div>
      `;
      if (!co_bieu_do_du_lieu) {
        bieu_do_the.innerHTML =
          bieu_do_dau + '<p class="demand-sub">Chưa có thực đơn phát sinh trong kỳ này.</p>';
      } else {
        const yTicks = [maxGMV, Math.round(maxGMV / 2), 0];
        bieu_do_the.innerHTML = bieu_do_dau;
        const vchart = tao_phan_tu('div', undefined, 'report-vchart');
        const yAxis = tao_phan_tu('div', undefined, 'report-vchart-y');
        for (const v of yTicks) yAxis.append(tao_phan_tu('span', dinh_dang_tien_gon(v)));
        const plot = tao_phan_tu(
          'div',
          undefined,
          `report-vchart-plot${chartSeries.length > 6 ? ' is-wide' : ''}`,
        );
        const grid = tao_phan_tu('div', undefined, 'report-vchart-grid');
        grid.append(tao_phan_tu('span'), tao_phan_tu('span'), tao_phan_tu('span'));
        const cac_thanh = tao_phan_tu('div', undefined, 'report-vchart-bars');
        const cac_nam = new Set(
          chartSeries.map((muc) => String(muc.label || '').split('/')[1]).filter(Boolean),
        );
        for (const [vi_tri, b] of chartSeries.entries()) {
          const gmv = b.gmv || 0;
          const cac_ke_hoach = b.plans || 0;
          const barH = gmv > 0 ? Math.max(6, Math.round((gmv / maxGMV) * 136)) : 0;
          const cot = tao_phan_tu('div', undefined, 'report-vchart-col');
          cot.dataset.tip = `${b.label}: ${dinh_dang_tien_dong(gmv)} (${cac_ke_hoach} thực đơn)`;
          const track = tao_phan_tu('div', undefined, 'report-vchart-track');
          const nhan = tao_phan_tu(
            'span',
            gmv > 0 ? dinh_dang_tien_gon(gmv) : '0',
            `vbar-count${gmv === 0 ? ' is-zero' : ''}`,
          );
          track.append(nhan);
          if (gmv > 0) {
            const thanh = tao_phan_tu('span', undefined, 'vbar-gmv');
            thanh.style.height = `${barH}px`;
            track.append(thanh);
          }
          const [mPart, yPart] = String(b.label || '').split('/');
          const prevY =
            vi_tri > 0 ? String(chartSeries[vi_tri - 1].label || '').split('/')[1] : null;
          const shortX =
            chartSeries.length > 6
              ? cac_nam.size > 1 && yPart && (vi_tri === 0 || yPart !== prevY)
                ? `${mPart}/${yPart.slice(-2)}`
                : mPart
              : b.label;
          const xLbl = tao_phan_tu('span', shortX, 'report-vchart-x');
          xLbl.title = b.label;
          cot.append(track, xLbl);
          cac_thanh.append(cot);
        }
        plot.append(grid, cac_thanh);
        vchart.append(yAxis, plot);
        bieu_do_the.append(vchart);
      }
      const nhom_chi_tieu = comm.groupSpending || [];
      const tong_nhom_so_tien = nhom_chi_tieu.reduce((s, g) => s + (g.amount || 0), 0) || 1;
      const lon_nhat_nhom_so_tien = Math.max(1, ...nhom_chi_tieu.map((g) => g.amount || 0));
      const nhom_the = tao_phan_tu(
        'section',
        undefined,
        'commercial-demand-card report-chart-card',
      );
      const nhom_dau = `
        <div class="demand-header">
          <h2 class="demand-title">Dự toán theo nhóm nguyên liệu</h2>
        </div>
      `;
      if (nhom_chi_tieu.length === 0) {
        nhom_the.innerHTML =
          nhom_dau + '<p class="demand-sub">Chưa có dữ liệu nguyên liệu trong kỳ này.</p>';
      } else {
        nhom_the.innerHTML = nhom_dau;
        const danh_sach = tao_phan_tu('div', undefined, 'report-hbar-list');
        for (const g of nhom_chi_tieu) {
          const pct = Math.round(((g.amount || 0) / tong_nhom_so_tien) * 100);
          const w = Math.round(((g.amount || 0) / lon_nhat_nhom_so_tien) * 100);
          const dong = tao_phan_tu('div', undefined, 'report-hbar-row');
          const thong_tin = tao_phan_tu('div', undefined, 'report-hbar-meta');
          thong_tin.append(
            tao_phan_tu('span', g.name, 'report-hbar-name'),
            tao_phan_tu('span', `${dinh_dang_tien_dong(g.amount)} (${pct}%)`, 'report-hbar-val'),
          );
          const track = tao_phan_tu('div', undefined, 'report-hbar-track');
          const fill = tao_phan_tu('span');
          fill.style.width = `${Math.max(3, w)}%`;
          track.append(fill);
          dong.append(thong_tin, track);
          danh_sach.append(dong);
        }
        nhom_the.append(danh_sach);
      }
      cac_bieu_do_dong.append(bieu_do_the, nhom_the);
      trang.output.append(cac_bieu_do_dong);

      // 3. Top grocery demand
      const tren_cac_nguyen_lieu = comm.topIngredients || [];
      if (tren_cac_nguyen_lieu.length > 0) {
        const nguyen_lieu_the = tao_phan_tu('section', undefined, 'commercial-demand-card');
        nguyen_lieu_the.innerHTML = `
          <div class="demand-header">
            <h2 class="demand-title">Nguyên liệu có dự toán cao nhất</h2>
            <a class="auth-secondary demand-action-btn" href="#/admin/ingredients">Quản lý nguyên liệu</a>
          </div>
          <div class="demand-table-wrap">
            <table class="commercial-demand-table">
              <thead>
                <tr>
                  <th>Nguyên liệu</th>
                  <th class="col-num">Tổng lượng cần mua</th>
                  <th class="col-num">Dự toán</th>
                </tr>
              </thead>
              <tbody>
                ${tren_cac_nguyen_lieu
                  .map(
                    (nguyen_lieu) => `
                  <tr>
                    <td>${dinh_dang_nguyen_lieu_ten(nguyen_lieu.name)}</td>
                    <td class="col-num">${dinh_dang_nguyen_lieu_so_luong(nguyen_lieu.quantity, nguyen_lieu.unit)}</td>
                    <td class="col-num"><strong>${dinh_dang_tien_dong(nguyen_lieu.amount)}</strong></td>
                  </tr>
                `,
                  )
                  .join('')}
              </tbody>
            </table>
          </div>
        `;
        trang.output.append(nguyen_lieu_the);
      }

      // 3b. Phase 3: Student-Segment & Recommendation Optimization Insights
      const ins = du_lieu.recommendationInsights;
      if (ins) {
        const insCard = tao_phan_tu(
          'section',
          undefined,
          'commercial-demand-card admin-insights-card',
        );
        const hien_thi_thanh_danh_sach = (cac_muc, rong_thong_bao) => {
          if (!cac_muc || !cac_muc.length) return `<p class="auth-copy">${rong_thong_bao}</p>`;
          const lon_nhat_gia_tri = Math.max(...cac_muc.map((x) => Number(x.count || 0)), 1);
          return cac_muc
            .map((x) => {
              const pct = Math.round((Number(x.count || 0) / lon_nhat_gia_tri) * 100);
              return `<div class="insight-bar-item">
              <div class="insight-kv-row"><span>${x.label || x.name}</span><strong>${x.count}</strong></div>
              <progress class="insight-progress" value="${pct}" max="100"></progress>
            </div>`;
            })
            .join('');
        };
        insCard.innerHTML = `
          <div class="demand-header">
            <div>
              <h2 class="demand-title">Phân tích tệp sinh viên &amp; Tối ưu hệ thống gợi ý</h2>
              <p class="auth-copy">Số liệu hành vi giúp tinh chỉnh kho món ăn và thuật toán gợi ý sát nhu cầu thực tế.</p>
            </div>
            <div class="insight-pills-wrap">
              <span class="insight-pantry-pill">Tủ lạnh: <strong>${ins.pantryUsers || 0}</strong> SV (${ins.pantryItemsTotal || 0} nguyên liệu)</span>
              <span class="insight-pantry-pill">Tiết kiệm đồ sẵn: <strong>${new Intl.NumberFormat('vi-VN').format(ins.pantrySavingsTotal || 0)} đ</strong> (${ins.pantrySavedItems || 0} món)</span>
            </div>
          </div>
          <div class="admin-insights-grid">
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Phân khúc ngân sách / tuần</h3>
              ${hien_thi_thanh_danh_sach(ins.budgetSegments, 'Chưa có dữ liệu')}
            </div>
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Chế độ ăn &amp; Khẩu phần</h3>
              ${hien_thi_thanh_danh_sach([...(ins.dietDistribution || []), ...(ins.householdSegments || [])], 'Chưa có dữ liệu')}
            </div>
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Dụng cụ nấu &amp; Nguyên liệu trong tủ lạnh phổ biến</h3>
              ${hien_thi_thanh_danh_sach([...(ins.topTools || []).slice(0, 3), ...(ins.topPantryIngredients || []).slice(0, 3)], 'Chưa có dữ liệu')}
            </div>
            <div class="card insight-subcard">
              <h3 class="insight-subcard-title">Top món được lên thực đơn &amp; yêu thích</h3>
              ${hien_thi_thanh_danh_sach([...(ins.topFavorites || []).slice(0, 3), ...(ins.topPlannedDishes || []).slice(0, 3)], 'Chưa có dữ liệu món ăn')}
            </div>
          </div>
        `;
        trang.output.append(insCard);
      }

      // 4. Operation & Proposal Pipeline
      const cac_so_luong = Object.entries(trang_thai_thong_tin).map(([trang_thai, thong_tin]) => ({
        state: trang_thai,
        label: thong_tin.label,
        count: du_lieu.proposals[trang_thai] ?? 0,
        meta: thong_tin,
      }));
      const tong_cac_de_xuat =
        du_lieu.proposalTotal || cac_so_luong.reduce((acc, c) => acc + c.count, 0) || 1;
      const trang_thai_phan = tao_phan_tu(
        'section',
        undefined,
        'admin-report-section commercial-pipeline-section',
      );

      // Section Header
      const phan_dau = tao_phan_tu('div', undefined, 'report-section-header');
      const dau_tieu_de = tao_phan_tu('div', undefined, 'report-section-title-wrap');
      dau_tieu_de.append(tao_phan_tu('h2', 'Đề xuất theo trạng thái', 'report-section-title'));
      const tong_nhan = tao_phan_tu('div', undefined, 'report-total-badge');
      tong_nhan.innerHTML = `<span id="admin-pending-count">${dang_cho_so_luong > 0 ? `${dang_cho_so_luong} đề xuất chờ duyệt` : 'Không có đề xuất chờ duyệt'}</span>`;
      phan_dau.append(dau_tieu_de, tong_nhan);
      trang_thai_phan.append(phan_dau);

      // Clean 5-column Operational Data Table
      const bang = tao_phan_tu('table', undefined, 'admin-report-table');
      bang.setAttribute('aria-label', 'Đề xuất theo trạng thái hiện tại');
      const thead = bang.createTHead();
      const dau_dong = thead.insertRow();
      for (const cot of [
        {
          name: 'Trạng thái',
          cls: 'col-state',
        },
        {
          name: 'Số lượng',
          cls: 'col-count',
        },
        {
          name: 'Tỷ lệ',
          cls: 'col-pct',
        },
        {
          name: 'Phân bổ',
          cls: 'col-bar',
        },
        {
          name: 'Thao tác',
          cls: 'col-action',
        },
      ]) {
        const th = tao_phan_tu('th', cot.name, cot.cls);
        th.scope = 'col';
        dau_dong.append(th);
      }
      const tbody = bang.createTBody();
      for (const muc of cac_so_luong) {
        const pct = Math.round((muc.count / tong_cac_de_xuat) * 100);
        const dong = tbody.insertRow();

        // 1. Badge State
        const tdState = tao_phan_tu('th', undefined, 'cell-state');
        tdState.scope = 'row';
        const nhan = tao_phan_tu('span', muc.label, `report-badge ${muc.meta.class}`);
        tdState.append(nhan);

        // 2. Count
        const tdCount = tao_phan_tu('td', `${muc.count} món`, 'cell-count report-td-count');

        // 3. Percentage
        const tdPct = tao_phan_tu('td', `${pct}%`, 'cell-pct report-td-pct');

        // 4. Visual Track Bar
        const tdBar = tao_phan_tu('td', undefined, 'cell-bar');
        const track = tao_phan_tu('div', undefined, 'report-status-track');
        const fill = tao_phan_tu('span', undefined, `report-status-fill ${muc.meta.class}`);
        fill.style.width = `${pct}%`;
        track.append(fill);
        tdBar.append(track);

        // 5. Direct Action Button
        const tdAction = tao_phan_tu('td', undefined, 'cell-action');
        if (muc.state === 'CHO_DUYET' && muc.count > 0) {
          const nut = tao_phan_tu(
            'a',
            `${muc.meta.actionText} (${muc.count})`,
            'auth-primary table-action-btn',
          );
          nut.href = muc.meta.actionHref;
          tdAction.append(nut);
        } else if (muc.state === 'CONG_KHAI' || muc.state === 'NGUNG_PHUC_VU') {
          const nut = tao_phan_tu('a', muc.meta.actionText, 'auth-secondary table-action-btn');
          nut.href = muc.meta.actionHref;
          tdAction.append(nut);
        } else if (muc.state === 'TU_CHOI') {
          // Báo cáo hiện chỉ có số lượng; API quản trị chưa có màn hình lịch sử
          // để lấy chi tiết/lý do của các đề xuất đã từ chối.
          const nut = tao_phan_tu('button', muc.meta.actionText, 'auth-secondary table-action-btn');
          nut.type = 'button';
          nut.disabled = true;
          nut.title = 'Chưa có màn hình quản trị xem lịch sử lý do từ chối.';
          nut.setAttribute('aria-label', 'Chưa có màn hình xem lý do từ chối');
          tdAction.append(nut);
        } else {
          const nut = tao_phan_tu('a', muc.meta.actionText, 'auth-secondary table-action-btn');
          nut.href = muc.meta.actionHref;
          tdAction.append(nut);
        }
        dong.append(tdState, tdCount, tdPct, tdBar, tdAction);
      }
      trang_thai_phan.append(bang);
      trang.output.append(trang_thai_phan);
      trang.danh_gia.textContent = '';
    } catch (loi) {
      if (trang.vung_chua.isConnected && yeu_cau === trang.ticket) {
        trang.danh_gia.textContent = 'Chưa thể tải báo cáo. ' + loi.message;
      }
    } finally {
      if (yeu_cau === trang.ticket) {
        trang.reload.disabled = false;
        trang.exportButton.disabled = !trang.displayed;
      }
    }
  };
}
function khoi_tao_bao_cao(...tham_so) {
  return new TrangBaoCao(...tham_so).khoi_tao();
}
export { khoi_tao_bao_cao };
