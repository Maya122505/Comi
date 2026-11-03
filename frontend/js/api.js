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
    return data;
  } catch (error) {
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
