import { authRequest, consumeAuthNotice } from './api.js';

export async function mountAuth(container) {
  let mode = 'login';
  let session = null;
  container.innerHTML = '<section class="card auth-card"><p role="status">Đang kiểm tra phiên đăng nhập…</p></section>';
  function show(message = '', failure = false) {
    if (!container.isConnected) return;
    container.dispatchEvent(new CustomEvent('mamplan-session', { detail: session }));
    if (session) {
      container.innerHTML = `<section class="card auth-card"><div class="card-heading"><h2>Tài khoản của bạn</h2><button class="auth-secondary" id="logout-button" type="button">Đăng xuất</button></div><p id="account-name"></p><p class="auth-copy" id="account-email"></p><p class="auth-copy">Đăng xuất trên thiết bị này không ảnh hưởng đến các thiết bị khác.</p><p id="auth-message" role="status" aria-live="polite"></p></section>`;
      container.querySelector('#account-name').textContent = session.account.hoTen;
      container.querySelector('#account-email').textContent = session.account.email;
      container.querySelector('#auth-message').textContent = message;
      container.querySelector('#logout-button').addEventListener('click', async (event) => {
        event.currentTarget.disabled = true;
        try {
          await authRequest('logout', { method: 'POST', csrf: session.csrfToken });
          session = null;
          show('Bạn đã đăng xuất trên thiết bị này.');
          window.dispatchEvent(new CustomEvent('mamplan-auth-changed', { detail: { session: null, action: 'logout' } }));
        } catch (error) { show(error.message, true); }
      });
      return;
    }
    const registering = mode === 'register';
    container.innerHTML = `<section class="card auth-card"><h2>${registering ? 'Tạo tài khoản sinh viên' : 'Đăng nhập MămPlan'}</h2><p class="auth-copy">${registering ? 'Tạo tài khoản để lưu hồ sơ ăn uống của bạn.' : 'Đăng nhập để truy cập hồ sơ và kế hoạch của bạn.'}</p><form id="auth-form">
      ${registering ? '<label>Họ tên<input name="hoTen" autocomplete="name" required maxlength="200"></label>' : ''}
      <label>Email<input name="email" type="email" autocomplete="email" required maxlength="255"></label>
      <label>Mật khẩu<input name="password" type="password" autocomplete="${registering ? 'new-password' : 'current-password'}" required maxlength="128" ${registering ? 'minlength="15" aria-describedby="password-help"' : ''}></label>
      ${registering ? '<p class="auth-copy" id="password-help">Mật khẩu dài từ 15 đến 128 ký tự; có thể dùng cụm từ dễ nhớ.</p><label>Xác nhận mật khẩu<input name="confirmPassword" type="password" autocomplete="new-password" required maxlength="128"></label>' : ''}
      <label class="auth-checkbox"><input type="checkbox" id="show-password">Hiện mật khẩu</label>
      <p id="auth-message" role="${failure ? 'alert' : 'status'}" aria-live="polite"></p>
      <button class="auth-primary" type="submit">${registering ? 'Đăng ký' : 'Đăng nhập'}</button>
      <button class="auth-secondary" id="toggle-auth" type="button">${registering ? 'Đã có tài khoản? Đăng nhập' : 'Chưa có tài khoản? Đăng ký'}</button>
    </form></section>`;
    container.querySelector('#auth-message').textContent = message;
    const form = container.querySelector('form');
    form.querySelectorAll('[name="email"], [name="password"]').forEach((input) => {
      input.addEventListener('input', () => input.setCustomValidity(''));
      input.addEventListener('invalid', () => {
        input.setCustomValidity('');
        if (input.validity.valueMissing) {
          input.setCustomValidity(input.name === 'email' ? 'Vui lòng nhập Email' : 'Vui lòng nhập mật khẩu');
        } else if (input.name === 'email' && input.validity.typeMismatch) {
          input.setCustomValidity('Email không đúng định dạng');
        }
      });
    });
    container.querySelector('#show-password').addEventListener('change', (event) => {
      form.querySelectorAll('[name="password"], [name="confirmPassword"]').forEach((input) => { input.type = event.target.checked ? 'text' : 'password'; });
    });
    container.querySelector('#toggle-auth').addEventListener('click', () => { mode = registering ? 'login' : 'register'; show(); });
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const payload = Object.fromEntries(new FormData(form));
      const feedback = container.querySelector('#auth-message');
      if (registering && payload.password !== payload.confirmPassword) {
        feedback.textContent = 'Mật khẩu xác nhận chưa trùng khớp.';
        feedback.setAttribute('role', 'alert');
        return;
      }
      const buttons = form.querySelectorAll('button');
      buttons.forEach((button) => { button.disabled = true; });
      feedback.textContent = 'Đang xử lý…';
      try {
        const data = await authRequest(registering ? 'register' : 'login', { method: 'POST', body: payload });
        form.reset();
        if (registering) { mode = 'login'; show(data.message); }
        else { session = data; show(session.profileLoadError ? 'Đã đăng nhập. Chưa thể tải thông tin hồ sơ. Vui lòng thử lại.' : 'Đăng nhập thành công.'); window.dispatchEvent(new CustomEvent('mamplan-auth-changed', { detail: { session, action: 'login' } })); }
      } catch (error) {
        if (!container.isConnected) return;
        feedback.textContent = !registering && (error.status === 0 || error.status >= 500)
          ? 'Chưa thể đăng nhập. Vui lòng thử lại'
          : error.message;
        feedback.setAttribute('role', 'alert');
        buttons.forEach((button) => { button.disabled = false; });
      }
    });
  }
  try { session = await authRequest('me'); show(); }
  catch (error) {
    if (error.status === 401) { if (container.isConnected) show(consumeAuthNotice()); }
    else {
      if (!container.isConnected) return;
      container.innerHTML = '<section class="card auth-card"><p role="alert"></p><button class="auth-secondary" type="button">Thử lại</button></section>';
      container.querySelector('p').textContent = error.message;
      container.querySelector('button').addEventListener('click', () => mountAuth(container));
    }
  }
}
