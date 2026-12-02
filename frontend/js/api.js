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


// undefined means this document has not checked the cookie; null means signed out.
let tabSession;
let sessionCheck;
let sessionGeneration = 0;
let expiryTimer;
const authChangeKey = 'comi:auth-change';

const studentReads = new Map();

function rememberSession(session) {
  studentReads.clear();
  sessionGeneration++;
  sessionCheck = undefined;
  clearTimeout(expiryTimer);
  tabSession = session;
  setDraftOwner(session?.account ?? null);
  if (session) {
    const remaining = Date.parse(session.expiresAt) - Date.now();
    if (Number.isFinite(remaining)) expiryTimer = setTimeout(expireSession, Math.max(0, remaining));
  }
}

function expireSession() {
  if (tabSession === null) return;
  pendingAuthNotice = 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại';
  rememberSession(null);
  window.dispatchEvent(new Event('comi-session-invalidated'));
}

function recheckCookie() {
  rememberSession(undefined);
  window.dispatchEvent(new Event('comi-session-invalidated'));
}

window.addEventListener('storage', event => {
  if (event.key === authChangeKey) recheckCookie();
});
window.addEventListener('pageshow', event => {
  if (event.persisted) recheckCookie();
});

function currentSession() {
  if (tabSession && Date.parse(tabSession.expiresAt) <= Date.now()) expireSession();
  if (tabSession === null) throw new ApiError('Vui lòng đăng nhập lại.', 401);
  if (tabSession && Number.isFinite(Date.parse(tabSession.expiresAt))) return tabSession;
  if (!sessionCheck) {
    const generation = sessionGeneration;
    sessionCheck = sendAuthRequest('me').then(session => {
      if (generation !== sessionGeneration) return currentSession();
      rememberSession(session);
      return session;
    }, error => {
      if (generation !== sessionGeneration) return currentSession();
      sessionCheck = undefined;
      if (error.status === 401) rememberSession(null);
      throw error;
    });
  }
  return sessionCheck;
}

export async function authRequest(path, options = {}) {
  if (path === 'me') return currentSession();
  const result = await sendAuthRequest(path, options);
  if (path === 'login' || path === 'logout') {
    if (path === 'logout') clearDrafts();
    rememberSession(path === 'login' ? result : null);
    // Only a change marker crosses tabs. Each tab reads its own current cookie.
    try { localStorage.setItem(authChangeKey, `${Date.now()}-${Math.random()}`); } catch { /* Storage unavailable. */ }
  }
  return result;
}

export async function sessionFetch(url, options) {
  const generation = sessionGeneration;
  const response = await fetch(url, options);
  if (response.status === 401 && generation === sessionGeneration) expireSession();
  return response;
}

async function sendAuthRequest(path, { method = 'GET', body, csrf } = {}) {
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
    return data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError('Chưa thể kết nối. Vui lòng thử lại.');
  } finally { clearTimeout(timer); }
}

// Week endpoints accept any day in the week and default to today in Vietnam.
function studentReadKey(path) {
  const match = /^\/(menus|shopping|calendar)\/week(?:\?start=(\d{4}-\d{2}-\d{2}))?$/.exec(path);
  if (!match) return path;
  const day = match[2] ?? new Date(Date.now() + 7 * 3600000).toISOString().slice(0, 10);
  const monday = new Date(day + 'T00:00:00Z');
  if (!Number.isFinite(monday.getTime()) || monday.toISOString().slice(0, 10) !== day) return path;
  monday.setUTCDate(monday.getUTCDate() - (monday.getUTCDay() + 6) % 7);
  return '/' + match[1] + '/week?start=' + monday.toISOString().slice(0, 10);
}

const mealData = ['menus', 'meals', 'plans', 'shopping', 'statistics'];
const changedReads = {
  favorites: ['favorites'],
  feedback: ['feedback'],
  notifications: ['notifications'],
  profile: ['profile', ...mealData],
  pantry: ['pantry', ...mealData],
  proposals: ['proposals', 'catalog', 'meals', 'plans'],
  shopping: mealData,
  meals: ['pantry', ...mealData],
  plans: mealData,
  planning: mealData,
  'eat-out': mealData,
};

function invalidateStudentReads(path) {
  if (['/planning/preview', '/planning/swap', '/planning/alternatives', '/planning/restore', '/proposals/quote'].includes(path)) return;
  const affected = changedReads[path.split(/[/?]/)[1]];
  for (const key of studentReads.keys()) {
    if (!affected || affected.includes(key.split(/[/?]/)[1])) studentReads.delete(key);
  }
}

export async function profileRequest(path, options = {}) {
  const method = options.method ?? 'GET';
  if (tabSession?.account?.vaiTro !== 'SINH_VIEN' || path.startsWith('/admin/')) {
    return requestJson(path, options);
  }
  if (Date.parse(tabSession.expiresAt) <= Date.now()) {
    expireSession();
    throw new ApiError('Vui lòng đăng nhập lại.', 401);
  }
  if (method !== 'GET') {
    const generation = sessionGeneration;
    try {
      const result = await requestJson(path, options);
      if (generation === sessionGeneration) invalidateStudentReads(path);
      return result;
    } catch (error) {
      // Conflicts and ambiguous transport failures may require fetching committed state.
      if (generation === sessionGeneration && (error.status === 409 || !error.status || error.status >= 500)) invalidateStudentReads(path);
      throw error;
    }
  }

  const key = studentReadKey(path);
  let request = studentReads.get(key);
  if (!request) {
    request = requestJson(path, options);
    studentReads.set(key, request);
  }
  try {
    // Callers edit display models locally. Keep the cached JSON independent.
    const result = await request;
    return typeof structuredClone === 'function' ? structuredClone(result) : JSON.parse(JSON.stringify(result));
  } catch (error) {
    if (studentReads.get(key) === request) studentReads.delete(key);
    throw error;
  }
}

async function requestJson(path, { method = 'GET', body, csrf } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    const headers = { Accept: 'application/json' };
    if (body) headers['Content-Type'] = 'application/json';
    if (csrf) headers['X-CSRF-Token'] = csrf;
    const response = await sessionFetch(`/api${path}`, { method, headers, credentials: 'same-origin', cache: 'no-store', signal: controller.signal, body: body ? (typeof body === 'string' ? body : JSON.stringify(body)) : undefined });
    const data = await response.json();
    if (!response.ok) throw new ApiError(data?.error?.message || 'Chưa thể xử lý. Vui lòng thử lại.', response.status);
    return data;
  } catch (error) {
    if (error instanceof ApiError) throw error;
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
