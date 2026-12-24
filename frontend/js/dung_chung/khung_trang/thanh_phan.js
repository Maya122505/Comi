import { bieu_tuong } from '../hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
const rong = (ky_hieu, tieu_de, copy) =>
  `<div class="empty-state">${bieu_tuong(ky_hieu)}<h3>${tieu_de}</h3><p>${copy}</p></div>`;
const tieu_de_muc = (tieu_de) => `<div class="page-heading"><h1>${tieu_de}</h1></div>`;
const backHeading = (tieu_de, ma) => `<div class="page-heading">
  <div class="heading-title-group">
    <a id="${ma}" class="stats-back-btn" href="#/home" aria-label="Quay lại" title="Quay lại">
      ${bieu_tuong('back')}
    </a>
    <h1>${tieu_de}</h1>
  </div>
</div>`;
function tao_phan_tu(the, van_ban, lop_css) {
  const el = document.createElement(the);
  if (van_ban !== undefined) el.textContent = van_ban;
  if (lop_css) el.className = lop_css;
  return el;
}
export { rong, tieu_de_muc, backHeading, tao_phan_tu };
