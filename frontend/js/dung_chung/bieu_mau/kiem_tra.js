// Presentation of existing constraints; backend remains authoritative.
function cai_dat_kiem_tra_truong(bieu_mau) {
  const xoa = (su_kien) => {
    if (su_kien.target.setCustomValidity) su_kien.target.setCustomValidity('');
  };
  bieu_mau.addEventListener('input', xoa);
  bieu_mau.addEventListener('change', xoa);
  bieu_mau.addEventListener(
    'invalid',
    (su_kien) => {
      const o_nhap = su_kien.target;
      if (!o_nhap.setCustomValidity) return;
      o_nhap.setCustomValidity('');
      const nhan =
        o_nhap.closest('label')?.firstChild?.textContent?.trim() ||
        o_nhap.getAttribute('aria-label') ||
        'thông tin';
      if (o_nhap.name === 'giaThamChieu')
        o_nhap.setCustomValidity('Vui lòng nhập giá tham chiếu lớn hơn 0');
      else if (o_nhap.name === 'soLuong' || o_nhap.name === 'finalQuantity')
        o_nhap.setCustomValidity('Vui lòng nhập định lượng lớn hơn 0 và chọn đơn vị phù hợp.');
      else if (
        o_nhap.validity.valueMissing ||
        ((o_nhap.tagName === 'TEXTAREA' || o_nhap.type === 'text') && !o_nhap.value.trim())
      )
        o_nhap.setCustomValidity(`Vui lòng bổ sung ${nhan}.`);
    },
    true,
  );
}
export { cai_dat_kiem_tra_truong };
function kiem_tra_truong(bieu_mau) {
  for (const o_nhap of bieu_mau.querySelectorAll('input[required],textarea[required]')) {
    if ((o_nhap.tagName === 'TEXTAREA' || o_nhap.type === 'text') && !o_nhap.value.trim()) {
      const nhan = o_nhap.closest('label')?.firstChild?.textContent?.trim() || 'thông tin';
      o_nhap.setCustomValidity(`Vui lòng bổ sung ${nhan}.`);
      o_nhap.reportValidity();
      return false;
    }
  }
  return true;
}
export { kiem_tra_truong };
function nhom_bat_buoc(nhom, nhan) {
  const loi = document.createElement('p');
  loi.setAttribute('role', 'alert');
  nhom.append(loi);
  nhom.addEventListener('input', () => {
    loi.textContent = '';
  });
  nhom.addEventListener('change', () => {
    loi.textContent = '';
  });
  return (present) => {
    loi.textContent = present ? '' : `Vui lòng bổ sung ${nhan}.`;
    return Boolean(present);
  };
}
export { nhom_bat_buoc };
