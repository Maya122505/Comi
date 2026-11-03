// Presentation of existing constraints; backend remains authoritative.
export function installFieldValidation(form) {
  const clear = event => { if (event.target.setCustomValidity) event.target.setCustomValidity(''); };
  form.addEventListener('input', clear); form.addEventListener('change', clear);
  form.addEventListener('invalid', event => {
    const input = event.target;
    if (!input.setCustomValidity) return;
    input.setCustomValidity('');
    const label = input.closest('label')?.firstChild?.textContent?.trim() || input.getAttribute('aria-label') || 'thông tin';
    if (input.name === 'giaThamChieu') input.setCustomValidity('Vui lòng nhập giá tham chiếu lớn hơn 0');
    else if (input.name === 'soLuong' || input.name === 'finalQuantity') input.setCustomValidity('Vui lòng nhập định lượng lớn hơn 0 và chọn đơn vị phù hợp.');
    else if (input.validity.valueMissing || ((input.tagName === 'TEXTAREA' || input.type === 'text') && !input.value.trim())) input.setCustomValidity(`Vui lòng bổ sung ${label}.`);
  }, true);
}
export function validateTrimmedFields(form) {
  for (const input of form.querySelectorAll('input[required],textarea[required]')) {
    if ((input.tagName === 'TEXTAREA' || input.type === 'text') && !input.value.trim()) {
      const label = input.closest('label')?.firstChild?.textContent?.trim() || 'thông tin';
      input.setCustomValidity(`Vui lòng bổ sung ${label}.`); input.reportValidity(); return false;
    }
  }
  return true;
}
export function requiredGroup(group, label) {
  const error = document.createElement('p'); error.setAttribute('role', 'alert'); group.append(error);
  group.addEventListener('input', () => { error.textContent = ''; });
  group.addEventListener('change', () => { error.textContent = ''; });
  return present => { error.textContent = present ? '' : `Vui lòng bổ sung ${label}.`; return Boolean(present); };
}
