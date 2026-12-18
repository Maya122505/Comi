import {
  yeu_cau_du_lieu,
  hien_goi_y,
} from '../ket_noi/yeu_cau_api.js?v=20261217-rc1';
import { sap_xep_hop_thoai } from '../hop_thoai/noi_dung.js?v=20261217-rc1';

function tao_phan_tu(the, van_ban, lop_css) {
  const el = document.createElement(the);
  if (van_ban !== undefined) el.textContent = van_ban;
  if (lop_css) el.className = lop_css;
  return el;
}

export function mo_hop_thoai_doi_mat_khau(phien) {
  if (!phien?.csrfToken) return;
  const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog');
  hop_thoai.setAttribute('aria-label', 'Đổi mật khẩu');
  const form = tao_phan_tu('form', undefined, 'password-change-form');
  form.innerHTML = `
    <h2>Đổi mật khẩu</h2>
    <label>Mật khẩu hiện tại
      <input type="password" name="currentPassword" autocomplete="current-password" required maxlength="128">
    </label>
    <label>Mật khẩu mới (tối thiểu 15 ký tự)
      <input type="password" name="newPassword" autocomplete="new-password" required minlength="15" maxlength="128">
    </label>
    <label>Xác nhận mật khẩu mới
      <input type="password" name="confirmPassword" autocomplete="new-password" required minlength="15" maxlength="128">
    </label>
    <p class="password-feedback" role="status"></p>
    <div class="editor-actions">
      <button type="button" class="auth-secondary" data-close>Đóng</button>
      <button type="submit" class="auth-primary">Lưu mật khẩu mới</button>
    </div>
  `;
  const feedback = form.querySelector('.password-feedback');
  const submitBtn = form.querySelector('button[type="submit"]');
  form.querySelector('[data-close]').onclick = () => hop_thoai.close();
  form.onsubmit = async (e) => {
    e.preventDefault();
    const cur = form.currentPassword.value;
    const nw = form.newPassword.value;
    const cf = form.confirmPassword.value;
    if (nw.length < 15 || nw.length > 128) {
      feedback.textContent = 'Mật khẩu mới phải có từ 15 đến 128 ký tự.';
      return;
    }
    if (nw !== cf) {
      feedback.textContent = 'Xác nhận mật khẩu mới không khớp.';
      return;
    }
    submitBtn.disabled = true;
    feedback.textContent = 'Đang cập nhật mật khẩu…';
    try {
      const kq = await yeu_cau_du_lieu('/auth/password', {
        method: 'PUT',
        csrf: phien.csrfToken,
        body: { currentPassword: cur, newPassword: nw, confirmPassword: cf },
      });
      hop_thoai.close();
      hien_goi_y({
        title: 'Đổi mật khẩu thành công',
        body: kq.message || 'Mật khẩu mới đã được áp dụng cho lần đăng nhập tiếp theo.',
      });
    } catch (loi) {
      feedback.textContent = loi.message;
    } finally {
      if (submitBtn.isConnected) submitBtn.disabled = false;
    }
  };
  hop_thoai.append(form);
  document.body.append(hop_thoai);
  hop_thoai.onclose = () => hop_thoai.remove();
  sap_xep_hop_thoai(hop_thoai, { size: 'compact' });
  hop_thoai.showModal();
}

export function mo_hop_thoai_cap_lai_mat_khau(phien) {
  if (!phien?.csrfToken) return;
  const hop_thoai = tao_phan_tu('dialog', undefined, 'profile-dialog');
  hop_thoai.setAttribute('aria-label', 'Cấp lại mật khẩu tạm thời cho sinh viên');
  const form = tao_phan_tu('form', undefined, 'password-reset-form');
  form.innerHTML = `
    <h2>Cấp lại mật khẩu sinh viên</h2>
    <p>Nhập email tài khoản sinh viên quên mật khẩu để tạo mật khẩu tạm thời (miễn phí, không cần dịch vụ email).</p>
    <label>Email sinh viên
      <input type="email" name="email" required maxlength="255" placeholder="sinhvien@example.com">
    </label>
    <p class="password-feedback" role="status"></p>
    <div class="temp-password-result" hidden>
      <p><strong>Mật khẩu tạm thời:</strong></p>
      <div class="temp-password-row">
        <code class="temp-password-value"></code>
        <button type="button" class="auth-secondary" data-copy>Sao chép</button>
      </div>
    </div>
    <div class="editor-actions">
      <button type="button" class="auth-secondary" data-close>Đóng</button>
      <button type="submit" class="auth-primary">Tạo mật khẩu tạm</button>
    </div>
  `;
  const feedback = form.querySelector('.password-feedback');
  const submitBtn = form.querySelector('button[type="submit"]');
  const resultBox = form.querySelector('.temp-password-result');
  const codeEl = form.querySelector('.temp-password-value');
  const copyBtn = form.querySelector('[data-copy]');
  form.querySelector('[data-close]').onclick = () => hop_thoai.close();
  copyBtn.onclick = async () => {
    try {
      await navigator.clipboard.writeText(codeEl.textContent || '');
      copyBtn.textContent = 'Đã sao chép';
      setTimeout(() => {
        if (copyBtn.isConnected) copyBtn.textContent = 'Sao chép';
      }, 2000);
    } catch {
      feedback.textContent = 'Không thể tự động sao chép, vui lòng bôi đen mật khẩu ở trên.';
    }
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    const email = form.email.value.trim();
    if (!email) return;
    submitBtn.disabled = true;
    resultBox.hidden = true;
    feedback.textContent = 'Đang tạo mật khẩu tạm thời…';
    try {
      const kq = await yeu_cau_du_lieu('/auth/admin/reset-password', {
        method: 'POST',
        csrf: phien.csrfToken,
        body: { email },
      });
      codeEl.textContent = kq.temporaryPassword;
      resultBox.hidden = false;
      feedback.textContent = `Đã cấp lại cho ${kq.hoTen} (${kq.email}). Hãy gửi mật khẩu này cho sinh viên và nhắc đổi mật khẩu sau khi đăng nhập.`;
    } catch (loi) {
      feedback.textContent = loi.message;
    } finally {
      if (submitBtn.isConnected) submitBtn.disabled = false;
    }
  };
  hop_thoai.append(form);
  document.body.append(hop_thoai);
  hop_thoai.onclose = () => hop_thoai.remove();
  sap_xep_hop_thoai(hop_thoai, { size: 'compact' });
  hop_thoai.showModal();
}
