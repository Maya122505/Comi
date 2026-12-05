import { bieu_tuong } from '../hinh_anh/bieu_tuong.js?v=20261204-oop-v1';
const rong = (ky_hieu, tieu_de, copy) =>
  `<div class="empty-state">${bieu_tuong(ky_hieu)}<h3>${tieu_de}</h3><p>${copy}</p></div>`;
const tieu_de_muc = (tieu_de) => `<div class="page-heading"><h1>${tieu_de}</h1></div>`;
const backHeading = (tieu_de, ma) => `<div class="page-heading">
  <div class="heading-title-group">
    <a id="${ma}" class="stats-back-btn" href="#/home" aria-label="Quay lại" title="Quay lại">
      <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5m7 7-7-7 7-7"/></svg>
    </a>
    <h1>${tieu_de}</h1>
  </div>
</div>`;
export { rong, tieu_de_muc, backHeading };
