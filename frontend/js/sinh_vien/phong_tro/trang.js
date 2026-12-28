import {
  yeu_cau_du_lieu,
  yeu_cau_xac_thuc,
  hien_goi_y,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261228-audit-fix-v1';
import { xac_nhan_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261229-inapp-dialogs-v1';
import { thoat_html } from '../../dung_chung/van_ban/thoat_html.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';

const dinh_dang_tien = (v) => `${Math.round(Number(v || 0)).toLocaleString('vi-VN')} VNĐ`;

export class TrangPhongTro extends TrangCoSo {
  constructor(vung_chua, phien) {
    super(vung_chua, phien);
  }

  async khoi_tao() {
    this.vung_chua.innerHTML = `<div class="page-heading"><h1>Phòng trọ dùng chung</h1></div><div id="room-content" class="card shopping-card">Đang tải thông tin phòng trọ…</div>`;
    this.noi_dung = this.vung_chua.querySelector('#room-content');
    try {
      this.phien = this.phien ?? (await yeu_cau_xac_thuc('me'));
    } catch (e) {
      this.noi_dung.textContent = e.message;
      return;
    }
    await this.tai();
  }

  async tai() {
    if (!this.vung_chua.isConnected) return;
    try {
      const data = await yeu_cau_du_lieu('/room');
      if (!this.vung_chua.isConnected) return;
      this.hien_thi(data.room);
    } catch (err) {
      this.noi_dung.textContent = err.message || 'Chưa tải được thông tin phòng trọ.';
    }
  }

  hien_thi(room) {
    const trang = this;
    const el = trang.noi_dung;
    el.replaceChildren();
    if (!room) {
      el.innerHTML = `
        <p>Tạo hoặc tham gia phòng trọ để xem chung thực đơn tuần và chia tiền ăn/đi chợ minh bạch giữa các bạn ở ghép (miễn phí 100%).</p>
        <div class="room-entry-grid">
          <form id="room-create-form" class="card room-subcard">
            <h3>Tạo phòng trọ mới</h3>
            <label>Tên phòng<input name="tenPhong" required maxlength="120" placeholder="Ví dụ: Phòng 302 - KTX Khu B"></label>
            <button type="submit" class="auth-primary">Tạo phòng</button>
          </form>
          <form id="room-join-form" class="card room-subcard">
            <h3>Tham gia phòng bằng mã mời</h3>
            <label>Mã mời<input name="maMoi" required maxlength="16" placeholder="Ví dụ: A1B2C3D4"></label>
            <button type="submit" class="auth-secondary">Tham gia phòng</button>
          </form>
        </div>
        <p id="room-feedback" role="alert"></p>
      `;
      const fb = el.querySelector('#room-feedback');
      el.querySelector('#room-create-form').onsubmit = async (e) => {
        e.preventDefault();
        const btn = e.target.querySelector('button[type="submit"]');
        fb.textContent = '';
        if (btn) btn.disabled = true;
        try {
          const res = await yeu_cau_du_lieu('/room', {
            method: 'POST',
            csrf: trang.phien.csrfToken,
            body: { tenPhong: e.target.tenPhong.value.trim() },
          });
          hien_goi_y({ title: 'Tạo phòng thành công', body: res.message });
          trang.hien_thi(res.room);
        } catch (err) {
          fb.textContent = err.message;
        } finally {
          if (btn) btn.disabled = false;
        }
      };
      el.querySelector('#room-join-form').onsubmit = async (e) => {
        e.preventDefault();
        const btn = e.target.querySelector('button[type="submit"]');
        fb.textContent = '';
        if (btn) btn.disabled = true;
        try {
          const res = await yeu_cau_du_lieu('/room/join', {
            method: 'POST',
            csrf: trang.phien.csrfToken,
            body: { maMoi: e.target.maMoi.value.trim() },
          });
          hien_goi_y({ title: 'Tham gia phòng thành công', body: res.message });
          trang.hien_thi(res.room);
        } catch (err) {
          fb.textContent = err.message;
        } finally {
          if (btn) btn.disabled = false;
        }
      };
      return;
    }

    const s = room.settlement || { total: 0, perPerson: 0, balances: [], transfers: [] };
    const sharedDays = room.sharedMenu?.days || [];
    const cookedCount = sharedDays.reduce(
      (acc, d) => acc + Object.values(d.meals || {}).filter((m) => m?.dishes?.length).length,
      0,
    );
    el.innerHTML = `
      <div class="room-header-bar">
        <div>
          <h2>${thoat_html(room.tenPhong)}</h2>
          <p>Mã mời: <code class="room-invite-code">${thoat_html(room.maMoi)}</code> <button type="button" class="auth-secondary" id="room-copy-code">Sao chép mã</button></p>
        </div>
        <button type="button" class="auth-secondary" id="room-leave-btn">Rời phòng</button>
      </div>
      <section class="room-section">
        <h3>Thành viên (${room.members.length} người)</h3>
        <ul class="room-member-list">
          ${room.members
            .map(
              (m) =>
                `<li><strong>${thoat_html(m.hoTen)}</strong> (${thoat_html(m.email)})${m.laTruongPhong ? ' · <em>Trưởng phòng</em>' : ''}</li>`,
            )
            .join('')}
        </ul>
      </section>
      <section class="room-section">
        <h3>Thực đơn tuần chung (từ trưởng phòng)</h3>
        <p>${
          room.sharedMenu?.plan
            ? `Tuần ${thoat_html(room.sharedMenu.start)} — đang có ${cookedCount} bữa nấu.`
            : 'Trưởng phòng chưa lập thực đơn tuần hiện tại.'
        }</p>
      </section>
      <section class="room-section" id="room-shared-shopping">
        <div class="room-shopping-head">
          <h3>Đi chợ chung phòng trọ <small class="auth-copy">(tự động đồng bộ mỗi 5 giây)</small></h3>
          <button type="button" class="auth-secondary" id="room-shop-refresh">Làm mới</button>
        </div>
        <div id="room-shop-body" class="auth-copy">Đang tải danh sách đi chợ chung…</div>
      </section>
      <section class="room-section">
        <h3>Sổ chi tiêu phòng trọ &amp; Quyết toán</h3>
        <p>Tổng chi: <strong>${thoat_html(dinh_dang_tien(s.total))}</strong> · Bình quân mỗi người: <strong>${thoat_html(dinh_dang_tien(s.perPerson))}</strong></p>
        ${(() => {
          const catLabels = {
            AN_UONG: 'Ăn uống',
            DIEN_NUOC: 'Điện nước',
            WIFI_NHA: 'Wifi / Nhà',
            DO_DUNG: 'Đồ dùng chung',
            KHAC: 'Khác',
          };
          const entries = Object.entries(room.categoryTotals || {}).filter(([, v]) => v > 0);
          return entries.length
            ? `<div class="room-cat-pills">${entries
                .map(
                  ([k, v]) =>
                    `<span class="recipe-sub-chip">${thoat_html(catLabels[k] || k)}: <strong>${thoat_html(dinh_dang_tien(v))}</strong></span>`,
                )
                .join('')}</div>`
            : '';
        })()}
        <div class="room-transfers">
          ${
            s.transfers.length
              ? `<ul>${s.transfers
                  .map(
                    (t) =>
                      `<li><strong>${thoat_html(t.fromName)}</strong> chuyển cho <strong>${thoat_html(t.toName)}</strong>: <strong>${thoat_html(dinh_dang_tien(t.amount))}</strong></li>`,
                  )
                  .join('')}</ul>`
              : '<p>Mọi người đã cân bằng chi tiêu, chưa cần chuyển khoản.</p>'
          }
        </div>
        <form id="room-expense-form" class="room-expense-form">
          <select name="danhMuc" aria-label="Danh mục chi tiêu">
            <option value="AN_UONG">Ăn uống</option>
            <option value="DIEN_NUOC">Điện nước</option>
            <option value="WIFI_NHA">Wifi / Tiền nhà</option>
            <option value="DO_DUNG">Đồ dùng chung</option>
            <option value="KHAC">Khác</option>
          </select>
          <input name="moTa" required maxlength="200" placeholder="Nội dung chi (vd: Tiền điện tháng 12, Mua thịt rau…)">
          <input name="soTien" type="number" min="1000" step="1000" required placeholder="Số tiền (VNĐ)">
          <button type="submit" class="auth-primary">+ Ghi khoản chi</button>
        </form>
        <p id="room-exp-feedback" role="alert"></p>
        <ul class="room-expense-list">
          ${
            room.expenses.length
              ? room.expenses
                  .map(
                    (ex) =>
                      `<li><span><strong>${thoat_html(ex.moTa)}</strong> — ${thoat_html(dinh_dang_tien(ex.soTien))} (do ${thoat_html(ex.tenNguoiChi)} chi)</span>${ex.coTheXoa ? `<button type="button" class="auth-secondary" data-del-exp="${thoat_html(ex.maChiTieu)}">Xóa</button>` : ''}</li>`,
                  )
                  .join('')
              : '<li>Chưa có khoản chi tiêu chung nào.</li>'
          }
        </ul>
      </section>
    `;
    el.querySelector('#room-copy-code').onclick = async () => {
      try {
        await navigator.clipboard.writeText(room.maMoi);
        hien_goi_y({ title: 'Đã sao chép mã mời', body: `Gửi mã ${room.maMoi} cho bạn cùng phòng.` });
      } catch {}
    };
    const leaveBtn = el.querySelector('#room-leave-btn');
    leaveBtn.onclick = async () => {
      const ok = await xac_nhan_hop_thoai({
        title: 'Rời khỏi phòng trọ?',
        message: 'Bạn có chắc muốn rời khỏi phòng trọ này?',
        confirmText: 'Rời phòng',
        cancelText: 'Hủy',
      });
      if (!ok) return;
      leaveBtn.disabled = true;
      const fb = el.querySelector('#room-exp-feedback');
      try {
        const res = await yeu_cau_du_lieu('/room/leave', {
          method: 'POST',
          csrf: trang.phien.csrfToken,
        });
        hien_goi_y({ title: 'Đã rời phòng', body: res.message });
        trang.hien_thi(null);
      } catch (err) {
        if (fb) fb.textContent = err.message;
        leaveBtn.disabled = false;
      }
    };
    el.querySelector('#room-expense-form').onsubmit = async (e) => {
      e.preventDefault();
      const btn = e.target.querySelector('button[type="submit"]');
      const fb = el.querySelector('#room-exp-feedback');
      fb.textContent = '';
      if (btn) btn.disabled = true;
      try {
        const res = await yeu_cau_du_lieu('/room/expenses', {
          method: 'POST',
          csrf: trang.phien.csrfToken,
          body: {
            danhMuc: e.target.danhMuc?.value || 'AN_UONG',
            moTa: e.target.moTa.value.trim(),
            soTien: Number(e.target.soTien.value),
          },
        });
        trang.hien_thi(res.room);
      } catch (err) {
        fb.textContent = err.message;
      } finally {
        if (btn) btn.disabled = false;
      }
    };
    el.querySelectorAll('[data-del-exp]').forEach((btn) => {
      btn.onclick = async () => {
        btn.disabled = true;
        const fb = el.querySelector('#room-exp-feedback');
        try {
          const res = await yeu_cau_du_lieu(`/room/expenses/${btn.dataset.delExp}`, {
            method: 'DELETE',
            csrf: trang.phien.csrfToken,
          });
          trang.hien_thi(res.room);
        } catch (err) {
          if (fb) fb.textContent = err.message;
          btn.disabled = false;
        }
      };
    });

    const shopBody = el.querySelector('#room-shop-body');
    const shopRefresh = el.querySelector('#room-shop-refresh');
    if (trang._shopTimer) clearInterval(trang._shopTimer);
    const loadRoomShopping = async () => {
      if (!el.isConnected) {
        if (trang._shopTimer) clearInterval(trang._shopTimer);
        return;
      }
      try {
        const data = await yeu_cau_du_lieu('/room/shopping');
        if (!el.isConnected) return;
        const batch = data.batch;
        if (!batch) {
          shopBody.textContent =
            'Trưởng phòng chưa tạo đợt đi chợ cho tuần hiện tại. Hãy tạo đợt đi chợ ở mục Đi chợ để cả phòng cùng tick.';
          return;
        }
        const items = batch.ingredients || [];
        shopBody.innerHTML = `
          <p><strong>${thoat_html(batch.tenDot)}</strong> · Đã mua: <strong>${thoat_html(batch.done)}/${thoat_html(batch.total)}</strong> · Cần mua thêm: <strong>${thoat_html(dinh_dang_tien(batch.tongCanChiDuKien))}</strong></p>
          <ul class="room-shopping-list">
            ${items
              .map(
                (it) => `<li class="room-shop-item${it.daMua ? ' is-done' : ''}${it.daCoSan ? ' is-avail' : ''}">
                  <label>
                    <input type="checkbox" data-room-shop-code="${thoat_html(it.maNguyenLieu)}" ${it.daMua ? 'checked' : ''} ${it.daCoSan ? 'disabled' : ''}>
                    <span><strong>${thoat_html(it.displayLabel)}</strong>${it.quantitySummary ? ` (${thoat_html(it.quantitySummary.soLuong)} ${thoat_html(it.quantitySummary.donVi)})` : ''}${it.daCoSan ? ' · Đã có sẵn' : ''}</span>
                  </label>
                  <span class="auth-copy">${thoat_html(dinh_dang_tien(it.thanhTienDuKien))}</span>
                </li>`,
              )
              .join('')}
          </ul>
        `;
        shopBody.querySelectorAll('[data-room-shop-code]').forEach((chk) => {
          chk.onchange = async () => {
            chk.disabled = true;
            try {
              await yeu_cau_du_lieu(
                `/room/shopping/${batch.maDotMua}/ingredients/${encodeURIComponent(chk.dataset.roomShopCode)}`,
                {
                  method: 'PUT',
                  body: { daMua: chk.checked, daCoSan: false },
                  csrf: trang.phien.csrfToken,
                },
              );
              await loadRoomShopping();
            } catch (err) {
              chk.checked = !chk.checked;
              hien_goi_y({ title: 'Chưa thể cập nhật', body: err.message });
            } finally {
              chk.disabled = false;
            }
          };
        });
      } catch {
        if (el.isConnected) shopBody.textContent = 'Chưa tải được danh sách đi chợ chung.';
      }
    };
    if (shopRefresh) shopRefresh.onclick = () => loadRoomShopping();
    loadRoomShopping();
    trang._shopTimer = setInterval(loadRoomShopping, 5000);
  }
}

export function khoi_tao_phong_tro(...args) {
  return new TrangPhongTro(...args).khoi_tao();
}
