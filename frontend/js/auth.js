import { authRequest, consumeAuthNotice } from './api.js?v=20261130-back-navigation-v1';
import { draft, bindDraft } from './drafts.js?v=20261125-real-photos-v96';

export async function mountAuth(container, { initialMode = 'login', verifiedSession } = {}) {
  let mode = initialMode === 'register' ? 'register' : 'login';
  let session = null;
  container.innerHTML = '<section class="card auth-card"><p role="status">Đang kiểm tra phiên đăng nhập…</p></section>';
  function show(message = '', failure = false) {
    if (!container.isConnected) return;
    container.dispatchEvent(new CustomEvent('mamplan-session', { detail: session }));
    if (session) {
      if (session.account.vaiTro === 'QUAN_TRI_VIEN') {
        container.innerHTML = '<section class="card auth-card"><h2>Tài khoản của bạn</h2><p id="account-name"></p><p class="auth-copy" id="account-email"></p><p class="auth-copy">Đăng xuất trên thiết bị này không ảnh hưởng đến các thiết bị khác.</p><p id="auth-message" role="status" aria-live="polite"></p></section>';
        container.querySelector('#account-name').textContent = session.account.hoTen;
        container.querySelector('#account-email').textContent = session.account.email;
        container.querySelector('#auth-message').textContent = message;
        return;
      }
      container.replaceChildren();
      const feedback = document.createElement('p');
      feedback.id = 'auth-message';
      feedback.setAttribute('role', failure ? 'alert' : 'status');
      feedback.setAttribute('aria-live', 'polite');
      feedback.textContent = message;
      feedback.hidden = !message;
      container.append(feedback);
      return;
    }
    const registering = mode === 'register';
    container.innerHTML = `<section class="card auth-card"><h2>${registering ? 'Tạo tài khoản' : 'Đăng nhập'}</h2><p class="auth-copy">${registering ? 'Tạo tài khoản mới để lưu hồ sơ và thực đơn tuần.' : 'Nhập email và mật khẩu để tiếp tục.'}</p><form id="auth-form">
      ${registering ? '<label>Họ tên<input name="hoTen" autocomplete="name" required maxlength="200"></label>' : ''}
      <label>Email<input name="email" type="email" autocomplete="email" placeholder="ban@example.com" autocapitalize="none" spellcheck="false" required maxlength="255"></label>
      <label>Mật khẩu<input name="password" type="password" autocomplete="${registering ? 'new-password' : 'current-password'}" required maxlength="128" ${registering ? 'minlength="15" aria-describedby="password-help"' : ''}></label>
      ${registering ? '<p class="auth-copy" id="password-help">Mật khẩu dài từ 15 đến 128 ký tự; có thể dùng cụm từ dễ nhớ.</p><label>Xác nhận mật khẩu<input name="confirmPassword" type="password" autocomplete="new-password" required maxlength="128"></label>' : ''}
      <label class="auth-checkbox"><input type="checkbox" id="show-password">Hiện mật khẩu</label>
      <p id="auth-message" role="${failure ? 'alert' : 'status'}" aria-live="polite"></p>
      <button class="auth-primary" type="submit">${registering ? 'Đăng ký' : 'Đăng nhập'}</button>
      <button class="auth-secondary" id="toggle-auth" type="button">${registering ? 'Đã có tài khoản? Đăng nhập' : 'Chưa có tài khoản? Đăng ký'}</button>
    </form></section>`;
    container.querySelector('#auth-message').textContent = message;
    const form = container.querySelector('form');
    const modeStore=draft('auth-mode'),loginDraft=draft('auth-login'),registerDraft=draft('auth-register');
    modeStore.write({mode,route:window.location.hash});const savedDraft=bindDraft(form,registering?'auth-register':'auth-login');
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
    container.querySelector('#toggle-auth').addEventListener('click', () => { mode = registering ? 'login' : 'register';modeStore.write({mode,route:window.location.hash}); show(); container.querySelector('input')?.focus(); });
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
        savedDraft.clear();loginDraft.clear();registerDraft.clear();modeStore.clear();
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
  function showGuest() {
    const pending=draft('auth-mode').read();if(pending?.route===window.location.hash&&performance.getEntriesByType('navigation')[0]?.type==='reload'&&(pending?.mode==='register'||pending?.mode==='login'))mode=pending.mode;if (container.isConnected) show(consumeAuthNotice());
  }
  try {
    session = verifiedSession === undefined ? await authRequest('me') : verifiedSession;
    if (session) show();
    else showGuest();
  } catch (error) {
    if (error.status === 401) showGuest();
    else {
      if (!container.isConnected) return;
      container.innerHTML = '<section class="card auth-card"><p role="alert"></p><button class="auth-secondary" type="button">Thử lại</button></section>';
      container.querySelector('p').textContent = error.message;
      container.querySelector('button').addEventListener('click', () => mountAuth(container));
    }
  }
}
