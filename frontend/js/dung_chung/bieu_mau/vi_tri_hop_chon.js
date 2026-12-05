let dang_chon_bo_chon;
let dang_cho_khung;
function dat_vi_tri_hop_chon(trigger, hop_noi) {
  dang_chon_bo_chon = {
    trigger,
    popup: hop_noi,
  };
  const khung_nhin = window.visualViewport;
  const khung = trigger.closest('dialog')?.getBoundingClientRect();
  const khung_nhin_trai = khung_nhin?.offsetLeft ?? 0;
  const khung_nhin_tren = khung_nhin?.offsetTop ?? 0;
  const khung_nhin_phai =
    khung_nhin_trai + (khung_nhin?.width ?? document.documentElement.clientWidth);
  const khung_nhin_duoi =
    khung_nhin_tren + (khung_nhin?.height ?? document.documentElement.clientHeight);
  const trai = Math.max(khung_nhin_trai, khung?.left ?? khung_nhin_trai) + 8;
  const phai = Math.min(khung_nhin_phai, khung?.right ?? khung_nhin_phai) - 8;
  const tren = Math.max(khung_nhin_tren, khung?.top ?? khung_nhin_tren) + 8;
  const duoi = Math.min(khung_nhin_duoi, khung?.bottom ?? khung_nhin_duoi) - 8;
  const anchor = trigger.getBoundingClientRect();
  const truoc_cuon = hop_noi.scrollTop;
  hop_noi.style.left = '0px';
  hop_noi.style.top = '0px';
  const lon_nhat_rong = `${Math.max(1, phai - trai)}px`;
  hop_noi.style.setProperty('--picker-fit-width', lon_nhat_rong);
  hop_noi.style.maxWidth = lon_nhat_rong;
  hop_noi.style.maxHeight = '';
  const origin = hop_noi.getBoundingClientRect();
  const khoang_trong_truoc = Math.max(0, anchor.top - tren - 6);
  const khoang_trong_sau = Math.max(0, duoi - anchor.bottom - 6);
  const opensAbove = origin.height > khoang_trong_sau && khoang_trong_truoc > khoang_trong_sau;
  const uu_tien_khoang_trong = opensAbove ? khoang_trong_truoc : khoang_trong_sau;
  // On a very short screen, let the picker overlap its trigger and scroll inside.
  const san_co_cao =
    uu_tien_khoang_trong < Math.min(origin.height, 128) ? duoi - tren : uu_tien_khoang_trong;
  hop_noi.style.maxHeight = `${Math.max(1, Math.min(origin.height, san_co_cao))}px`;
  const cao = hop_noi.getBoundingClientRect().height;
  const x = Math.max(trai, Math.min(anchor.left, phai - origin.width));
  const preferredY = opensAbove ? anchor.top - cao - 6 : anchor.bottom + 6;
  const y = Math.max(tren, Math.min(preferredY, duoi - cao));
  hop_noi.style.left = `${x - origin.left}px`;
  hop_noi.style.top = `${y - origin.top}px`;
  hop_noi.scrollTop = truoc_cuon;
}
export { dat_vi_tri_hop_chon };
function can_lai_hop_chon(su_kien) {
  if (
    !dang_chon_bo_chon ||
    (su_kien.target instanceof Node && dang_chon_bo_chon.popup.contains(su_kien.target)) ||
    dang_cho_khung
  )
    return;
  dang_cho_khung = requestAnimationFrame(() => {
    dang_cho_khung = null;
    const bo_chon = dang_chon_bo_chon;
    if (bo_chon?.popup.getClientRects().length) dat_vi_tri_hop_chon(bo_chon.trigger, bo_chon.popup);
    else dang_chon_bo_chon = null;
  });
}
window.addEventListener('resize', can_lai_hop_chon);
window.addEventListener('scroll', can_lai_hop_chon, {
  capture: true,
  passive: true,
});
window.visualViewport?.addEventListener('resize', can_lai_hop_chon);
window.visualViewport?.addEventListener('scroll', can_lai_hop_chon);
