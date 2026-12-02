import { sessionFetch } from './api.js?v=20261202-student-data-v1';
const uploaded = new Map();

export async function persistImage(value, csrf) {
  if (!value || !value.startsWith('data:')) return value || null;
  if (uploaded.has(value)) return uploaded.get(value);
  if (value.length > Math.ceil(5 * 1024 * 1024 / 3) * 4 + 100) {
    throw new Error('Ảnh tối đa 5 MB.');
  }
  const parts = /^data:(image\/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)$/.exec(value);
  if (!parts) throw new Error('Chọn ảnh JPG, PNG hoặc WebP hợp lệ.');
  const bytes = Uint8Array.from(atob(parts[2]), character => character.charCodeAt(0));
  const blob = new Blob([bytes], { type: parts[1] });
  if (blob.size > 5 * 1024 * 1024) throw new Error('Ảnh tối đa 5 MB.');
  const response = await sessionFetch('/api/images', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': blob.type, 'X-CSRF-Token': csrf },
    body: blob,
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error?.message || 'Chưa lưu được ảnh. Vui lòng thử lại.');
  uploaded.set(value, result.url);
  return result.url;
}
