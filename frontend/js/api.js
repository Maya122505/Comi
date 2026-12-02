import { setDraftOwner, clearDrafts } from './drafts.js?v=20261125-real-photos-v96';
let pendingAuthNotice = '';
export function consumeAuthNotice() {
  const notice = pendingAuthNotice;
  pendingAuthNotice = '';
  return notice;
}

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export function replaceRouteHash(hash) {
  const state = window.history.state;
  const page = state?.comiPage;
  const nextState = page ? { ...state, comiPage: { ...page, hash } } : state;
  window.history.replaceState(nextState, '', hash);
}

export async function getHealth({ timeout = 5000 } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetch('/api/health', {
      headers: { Accept: 'application/json' },
      credentials: 'same-origin',
      cache: 'no-store',
      signal: controller.signal,
    });
    if (!response.ok) throw new ApiError('Chưa thể kết nối. Vui lòng thử lại.', response.status);
    const body = await response.json();
    if (body.status !== 'ok' || body.database !== 'not_checked') {
      throw new ApiError('Phản hồi không hợp lệ. Vui lòng thử lại.');
    }
    return body;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError('Chưa thể kết nối. Vui lòng thử lại.');
  } finally {
    clearTimeout(timer);
  }
}


export async function authRequest(path, { method = 'GET', body, csrf } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const headers = { Accept: 'application/json' };
    if (body) headers['Content-Type'] = 'application/json';
    if (csrf) headers['X-CSRF-Token'] = csrf;
    const response = await fetch(`/api/auth/${path}`, {
      method, headers, credentials: 'same-origin', cache: 'no-store',
      body: body ? JSON.stringify(body) : undefined, signal: controller.signal,
    });
    const data = response.status === 204 ? null : await response.json();
    if (!response.ok) throw new ApiError(data?.error?.message || 'Chưa thể xử lý. Vui lòng thử lại.', response.status);
    if(data?.account)setDraftOwner(data.account);
    if(path==='logout'){clearDrafts();setDraftOwner(null);}
    return data;
  } catch (error) {
    if(path==='me'&&error.status===401)setDraftOwner(null);
    if (error instanceof ApiError) throw error;
    throw new ApiError('Chưa thể kết nối. Vui lòng thử lại.');
  } finally { clearTimeout(timer); }
}

export async function profileRequest(path, { method = 'GET', body, csrf } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const headers = { Accept: 'application/json' };
    if (body) headers['Content-Type'] = 'application/json';
    if (csrf) headers['X-CSRF-Token'] = csrf;
    const response = await fetch(`/api${path}`, { method, headers, credentials: 'same-origin', cache: 'no-store', signal: controller.signal, body: body ? (typeof body === 'string' ? body : JSON.stringify(body)) : undefined });
    const data = await response.json();
    if (!response.ok) throw new ApiError(data?.error?.message || 'Chưa thể xử lý. Vui lòng thử lại.', response.status);
    return data;
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) {
        if (method !== 'GET' && path.startsWith('/profile/')) {
          pendingAuthNotice = 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại';
        }
        window.dispatchEvent(new Event('hashchange'));
      }
      throw error;
    }
    throw new ApiError('Chưa thể kết nối. Vui lòng thử lại.');
  } finally { clearTimeout(timer); }
}

export function dismissNextStepPrompt() {
  document.getElementById('floating-next-guide')?.remove();
}

export function showNextStepPrompt({ title, body, actions = [], durationMs = 12000 } = {}) {
  dismissNextStepPrompt();
  const box = document.createElement('aside');
  box.id = 'floating-next-guide';
  box.className = 'floating-next-guide';
  box.setAttribute('role', 'status');
  box.setAttribute('aria-live', 'polite');

  const top = document.createElement('div');
  top.className = 'floating-next-head';
  const h = document.createElement('strong');
  h.textContent = title || 'Gợi ý bước tiếp theo';
  const close = document.createElement('button');
  close.type = 'button';
  close.className = 'floating-next-close';
  close.setAttribute('aria-label', 'Đóng gợi ý');
  close.textContent = '×';
  close.onclick = () => box.remove();
  top.append(h, close);

  const desc = document.createElement('p');
  desc.className = 'floating-next-body';
  desc.textContent = body || '';

  const row = document.createElement('div');
  row.className = 'floating-next-actions';
  for (const act of actions) {
    const btn = document.createElement(act.href ? 'a' : 'button');
    if (act.href) {
      btn.href = act.href;
    } else {
      btn.type = 'button';
    }
    btn.className = act.primary ? 'auth-primary floating-next-btn' : 'auth-secondary floating-next-btn';
    btn.textContent = act.label;
    btn.onclick = () => {
      if (typeof act.onClick === 'function') act.onClick();
      box.remove();
    };
    row.append(btn);
  }

  box.append(top, desc);
  if (actions.length) box.append(row);
  const host = document.querySelector('dialog[open]') || document.body;
  host.appendChild(box);
  if (durationMs > 0) {
    setTimeout(() => { if (box.isConnected) box.remove(); }, durationMs);
  }
}
