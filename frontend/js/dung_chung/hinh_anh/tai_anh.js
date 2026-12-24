import { gui_kem_phien } from '../ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
const da_tai_len = new Map();
async function luu_anh(gia_tri, ma_csrf) {
  if (!gia_tri || !gia_tri.startsWith('data:')) return gia_tri || null;
  if (da_tai_len.has(gia_tri)) return da_tai_len.get(gia_tri);
  if (gia_tri.length > Math.ceil((5 * 1024 * 1024) / 3) * 4 + 100) {
    throw new Error('Ảnh tối đa 5 MB.');
  }
  const cac_phan = /^data:(image\/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)$/.exec(gia_tri);
  if (!cac_phan) throw new Error('Chọn ảnh JPG, PNG hoặc WebP hợp lệ.');
  const byte = Uint8Array.from(atob(cac_phan[2]), (character) => character.charCodeAt(0));
  const blob = new Blob([byte], {
    type: cac_phan[1],
  });
  if (blob.size > 5 * 1024 * 1024) throw new Error('Ảnh tối đa 5 MB.');
  const phan_hoi = await gui_kem_phien('/api/images', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': blob.type,
      'X-CSRF-Token': ma_csrf,
    },
    body: blob,
  });
  const ket_qua = await phan_hoi.json();
  if (!phan_hoi.ok)
    throw new Error(ket_qua.error?.message || 'Chưa lưu được ảnh. Vui lòng thử lại.');
  da_tai_len.set(gia_tri, ket_qua.url);
  return ket_qua.url;
}
export { luu_anh };
