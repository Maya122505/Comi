import {
  yeu_cau_xac_thuc,
  lay_thong_bao_xac_thuc,
} from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { ban_nhap, gan_ban_nhap } from '../../dung_chung/bieu_mau/ban_nhap.js?v=20261224-hero-contrast-fix';
import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
/* Mỗi lần mở tạo một đối tượng trang, giữ dữ liệu và các thao tác của lần mở đó. */ export class TrangXacThuc extends TrangCoSo {
  constructor(
    vung_chua_noi_dung,
    { initialMode: ban_dau_che_do = 'login', verifiedSession: phien_da_xac_minh } = {},
  ) {
    super(vung_chua_noi_dung, phien_da_xac_minh);
    this.vung_chua_noi_dung = vung_chua_noi_dung;
    this.phien_da_xac_minh = phien_da_xac_minh;
    this.ban_dau_che_do = ban_dau_che_do;
  }
  async khoi_tao() {
    const trang = this;
    trang.che_do = trang.ban_dau_che_do === 'register' ? 'register' : 'login';
    trang.phien = null;
    trang.vung_chua_noi_dung.innerHTML =
      '<section class="card auth-card"><p role="status">Đang kiểm tra phiên đăng nhập…</p></section>';
    try {
      trang.phien =
        trang.phien_da_xac_minh === undefined
          ? await yeu_cau_xac_thuc('me')
          : trang.phien_da_xac_minh;
      if (trang.phien) trang.hien();
      else trang.hien_khach();
    } catch (loi) {
      if (loi.status === 401) trang.hien_khach();
      else {
        if (!trang.vung_chua_noi_dung.isConnected) return;
        trang.vung_chua_noi_dung.innerHTML =
          '<section class="card auth-card"><p role="alert"></p><button class="auth-secondary" type="button">Thử lại</button></section>';
        trang.vung_chua_noi_dung.querySelector('p').textContent = loi.message;
        trang.vung_chua_noi_dung
          .querySelector('button')
          .addEventListener('click', () => khoi_tao_xac_thuc(trang.vung_chua_noi_dung));
      }
    }
  }
  hien = (thong_bao = '', loi = false) => {
    const trang = this;
    if (!trang.vung_chua_noi_dung.isConnected) return;
    trang.vung_chua_noi_dung.dispatchEvent(
      new CustomEvent('mamplan-session', {
        detail: trang.phien,
      }),
    );
    if (trang.phien) {
      if (trang.phien.account.vaiTro === 'QUAN_TRI_VIEN') {
        trang.vung_chua_noi_dung.innerHTML =
          '<section class="card auth-card"><h2>Tài khoản của bạn</h2><p id="account-name"></p><p class="auth-copy" id="account-email"></p><p class="auth-copy">Đăng xuất trên thiết bị này không ảnh hưởng đến các thiết bị khác.</p><p id="auth-message" role="status" aria-live="polite"></p></section>';
        trang.vung_chua_noi_dung.querySelector('#account-name').textContent =
          trang.phien.account.hoTen;
        trang.vung_chua_noi_dung.querySelector('#account-email').textContent =
          trang.phien.account.email;
        trang.vung_chua_noi_dung.querySelector('#auth-message').textContent = thong_bao;
        return;
      }
      trang.vung_chua_noi_dung.replaceChildren();
      const danh_gia = document.createElement('p');
      danh_gia.id = 'auth-message';
      danh_gia.setAttribute('role', loi ? 'alert' : 'status');
      danh_gia.setAttribute('aria-live', 'polite');
      danh_gia.textContent = thong_bao;
      danh_gia.hidden = !thong_bao;
      trang.vung_chua_noi_dung.append(danh_gia);
      return;
    }
    const dang_ky = trang.che_do === 'register';
    trang.vung_chua_noi_dung.innerHTML = `<section class="card auth-card"><h2>${dang_ky ? 'Tạo tài khoản' : 'Đăng nhập'}</h2><p class="auth-copy">${dang_ky ? 'Tạo tài khoản mới để lưu hồ sơ và thực đơn tuần.' : 'Nhập email và mật khẩu để tiếp tục.'}</p><form id="auth-form">
      ${dang_ky ? '<label>Họ tên<input name="hoTen" autocomplete="name" required maxlength="200"></label>' : ''}
      <label>Email<input name="email" type="email" autocomplete="email" placeholder="ban@example.com" autocapitalize="none" spellcheck="false" required maxlength="255"></label>
      <label>Mật khẩu
        <span class="auth-password-wrap">
          <input name="password" type="password" autocomplete="${dang_ky ? 'new-password' : 'current-password'}" required maxlength="128" ${dang_ky ? 'minlength="8" aria-describedby="password-help"' : ''}>
          <button type="button" id="show-password" class="auth-eye-btn" aria-label="Hiện mật khẩu" aria-pressed="false" title="Hiện mật khẩu">${bieu_tuong('eye', 'feature-icon')}</button>
        </span>
      </label>
      ${dang_ky ? '<div class="password-strength" id="password-strength" hidden><div class="password-strength-bar"><span id="password-strength-fill"></span></div><span class="password-strength-label" id="password-strength-label"></span></div><p class="auth-copy" id="password-help">Mật khẩu dài từ 8 đến 128 ký tự; nên kết hợp chữ và số để an toàn hơn.</p><label>Xác nhận mật khẩu<input name="confirmPassword" type="password" autocomplete="new-password" required minlength="8" maxlength="128"></label>' : ''}
      ${!dang_ky ? '<p class="auth-forgot-row"><button type="button" id="forgot-password-btn" class="auth-text-link">Quên mật khẩu?</button></p>' : ''}
      <p id="auth-message" role="${loi ? 'alert' : 'status'}" aria-live="polite"></p>
      <button class="auth-primary" type="submit">${dang_ky ? 'Đăng ký' : 'Đăng nhập'}</button>
      <button class="auth-secondary" id="toggle-auth" type="button">${dang_ky ? 'Đã có tài khoản? Đăng nhập' : 'Chưa có tài khoản? Đăng ký'}</button>
    </form></section>`;
    trang.vung_chua_noi_dung.querySelector('#auth-message').textContent = thong_bao;
    const bieu_mau = trang.vung_chua_noi_dung.querySelector('form');
    const che_do_kho_luu = ban_nhap('auth-mode'),
      dang_nhap_ban_nhap = ban_nhap('auth-login'),
      dang_ky_ban_nhap = ban_nhap('auth-register');
    che_do_kho_luu.write({
      mode: trang.che_do,
      route: window.location.hash,
    });
    const da_luu_ban_nhap = gan_ban_nhap(bieu_mau, dang_ky ? 'auth-register' : 'auth-login');
    bieu_mau.querySelectorAll('[name="email"], [name="password"]').forEach((o_nhap) => {
      o_nhap.addEventListener('input', () => o_nhap.setCustomValidity(''));
      o_nhap.addEventListener('invalid', () => {
        o_nhap.setCustomValidity('');
        if (o_nhap.validity.valueMissing) {
          o_nhap.setCustomValidity(
            o_nhap.name === 'email' ? 'Vui lòng nhập Email' : 'Vui lòng nhập mật khẩu',
          );
        } else if (o_nhap.name === 'email' && o_nhap.validity.typeMismatch) {
          o_nhap.setCustomValidity('Email không đúng định dạng');
        }
      });
    });
    const nut_mat = trang.vung_chua_noi_dung.querySelector('#show-password');
    nut_mat?.addEventListener('click', () => {
      const dang_hien = nut_mat.getAttribute('aria-pressed') === 'true';
      const tiep_theo = !dang_hien;
      nut_mat.setAttribute('aria-pressed', String(tiep_theo));
      nut_mat.setAttribute('aria-label', tiep_theo ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
      nut_mat.title = tiep_theo ? 'Ẩn mật khẩu' : 'Hiện mật khẩu';
      nut_mat.innerHTML = bieu_tuong(tiep_theo ? 'eye_off' : 'eye', 'feature-icon');
      bieu_mau
        .querySelectorAll('[name="password"], [name="confirmPassword"]')
        .forEach((o_nhap) => {
          o_nhap.type = tiep_theo ? 'text' : 'password';
        });
    });
    if (dang_ky) {
      const pwInput = bieu_mau.querySelector('[name="password"]');
      const strengthBox = bieu_mau.querySelector('#password-strength');
      const strengthFill = bieu_mau.querySelector('#password-strength-fill');
      const strengthLabel = bieu_mau.querySelector('#password-strength-label');
      const updateStrength = () => {
        const val = pwInput?.value || '';
        if (!val) {
          if (strengthBox) strengthBox.hidden = true;
          return;
        }
        if (strengthBox) strengthBox.hidden = false;
        let score = 0;
        if (val.length >= 8) score += 1;
        if (val.length >= 12) score += 1;
        if (/[A-Z]/.test(val) && /[a-z]/.test(val)) score += 1;
        if (/[0-9]/.test(val)) score += 1;
        if (/[^A-Za-z0-9]/.test(val)) score += 1;
        const level =
          val.length < 8 ? 'weak' : score <= 2 ? 'weak' : score <= 3 ? 'medium' : 'strong';
        const labels = {
          weak: val.length < 8 ? `Cần thêm ${8 - val.length} ký tự nữa` : 'Độ mạnh: Yếu',
          medium: 'Độ mạnh: Trung bình',
          strong: 'Độ mạnh: Mạnh',
        };
        if (strengthBox) strengthBox.dataset.level = level;
        if (strengthFill)
          strengthFill.style.width =
            level === 'strong' ? '100%' : level === 'medium' ? '66%' : '33%';
        if (strengthLabel) strengthLabel.textContent = labels[level];
      };
      pwInput?.addEventListener('input', updateStrength);
      updateStrength();
    }
    trang.vung_chua_noi_dung.querySelector('#forgot-password-btn')?.addEventListener('click', () => {
      const danh_gia = trang.vung_chua_noi_dung.querySelector('#auth-message');
      danh_gia.setAttribute('role', 'status');
      danh_gia.textContent =
        'Cách lấy lại mật khẩu: (1) Gửi email bạn đã đăng ký cho Quản trị viên Comi để nhận mật khẩu tạm thời miễn phí. (2) Đăng nhập bằng mật khẩu tạm và đổi lại mật khẩu mới trong mục Cài đặt → Đổi mật khẩu.';
    });
    trang.vung_chua_noi_dung.querySelector('#toggle-auth').addEventListener('click', () => {
      trang.che_do = dang_ky ? 'login' : 'register';
      che_do_kho_luu.write({
        mode: trang.che_do,
        route: window.location.hash,
      });
      trang.hien();
      trang.vung_chua_noi_dung.querySelector('input')?.focus();
    });
    bieu_mau.addEventListener('submit', async (su_kien) => {
      su_kien.preventDefault();
      const noi_dung_gui = Object.fromEntries(new FormData(bieu_mau));
      const danh_gia = trang.vung_chua_noi_dung.querySelector('#auth-message');
      if (dang_ky && noi_dung_gui.password !== noi_dung_gui.confirmPassword) {
        danh_gia.textContent = 'Mật khẩu xác nhận chưa trùng khớp.';
        danh_gia.setAttribute('role', 'alert');
        return;
      }
      const cac_nut = bieu_mau.querySelectorAll('button');
      cac_nut.forEach((tao_nut) => {
        tao_nut.disabled = true;
      });
      danh_gia.textContent = 'Đang xử lý…';
      try {
        const du_lieu = await yeu_cau_xac_thuc(dang_ky ? 'register' : 'login', {
          method: 'POST',
          body: noi_dung_gui,
        });
        da_luu_ban_nhap.clear();
        dang_nhap_ban_nhap.clear();
        dang_ky_ban_nhap.clear();
        che_do_kho_luu.clear();
        bieu_mau.reset();
        if (dang_ky && !du_lieu?.account) {
          trang.che_do = 'login';
          trang.hien(du_lieu.message);
        } else {
          trang.phien = du_lieu;
          trang.hien(
            trang.phien.profileLoadError
              ? 'Đã đăng nhập. Chưa thể tải thông tin hồ sơ. Vui lòng thử lại.'
              : dang_ky
                ? 'Đăng ký thành công! Đang chuyển đến thiết lập hồ sơ…'
                : 'Đăng nhập thành công.',
          );
          window.dispatchEvent(
            new CustomEvent('mamplan-auth-changed', {
              detail: {
                session: trang.phien,
                action: 'login',
              },
            }),
          );
        }
      } catch (loi) {
        if (!trang.vung_chua_noi_dung.isConnected) return;
        danh_gia.textContent =
          !dang_ky && (loi.status === 0 || loi.status >= 500)
            ? 'Chưa thể đăng nhập. Vui lòng thử lại'
            : loi.message;
        danh_gia.setAttribute('role', 'alert');
        cac_nut.forEach((tao_nut) => {
          tao_nut.disabled = false;
        });
      }
    });
  };
  hien_khach = () => {
    const trang = this;
    const dang_cho = ban_nhap('auth-mode').read();
    if (
      dang_cho?.route === window.location.hash &&
      performance.getEntriesByType('navigation')[0]?.type === 'reload' &&
      (dang_cho?.mode === 'register' || dang_cho?.mode === 'login')
    )
      trang.che_do = dang_cho.mode;
    if (trang.vung_chua_noi_dung.isConnected) trang.hien(lay_thong_bao_xac_thuc());
  };
}
function khoi_tao_xac_thuc(...tham_so) {
  return new TrangXacThuc(...tham_so).khoi_tao();
}
export { khoi_tao_xac_thuc };
