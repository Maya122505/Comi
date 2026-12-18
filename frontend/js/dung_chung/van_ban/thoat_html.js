/** Thoát ký tự HTML an toàn trước khi nội suy vào template HTML. */
export function thoat_html(gia_tri) {
  return String(gia_tri ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

/** Chỉ chấp nhận đường dẫn ảnh nội bộ hợp lệ (/uploads/<sha256>.ext hoặc /assets/...). */
export function duong_dan_anh_an_toan(url) {
  const s = String(url ?? '').trim();
  if (!s) return '';
  if (/^\/uploads\/[0-9a-f]{64}\.(jpg|png|webp)$/i.test(s)) return s;
  if (s.startsWith('/assets/') && !s.includes('..') && !/[\s"'<>]/.test(s)) return s;
  return '';
}
