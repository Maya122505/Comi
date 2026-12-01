export function parseCsvRows(text, { strict = false } = {}) {
  const clean = String(text || '').replace(/^\uFEFF/, '');
  const rows = [];
  let row = [];
  let cell = '';
  let inQuotes = false;
  let closedQuote = false;
  let line = 1;
  let start = 1;
  const starts = [];
  const finish = () => {
    row.push(cell);
    if (row.some(v => v.trim() !== '')) {
      rows.push(row);
      starts.push(start);
    }
    row = [];
    cell = '';
    closedQuote = false;
  };

  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i];
    if (inQuotes) {
      if (ch === '"') {
        if (clean[i + 1] === '"') {
          cell += '"';
          i++;
        } else {
          inQuotes = false;
          closedQuote = true;
        }
      } else {
        if (ch === '\n' || (ch === '\r' && clean[i + 1] !== '\n')) line++;
        cell += ch;
      }
      continue;
    }
    if (ch === '"') {
      if (strict && (cell || closedQuote)) throw new Error(`Dòng ${line}: dấu ngoặc kép không hợp lệ.`);
      inQuotes = true;
    } else if (ch === ',') {
      row.push(cell);
      cell = '';
      closedQuote = false;
    } else if (ch === '\r' || ch === '\n') {
      if (ch === '\r' && clean[i + 1] === '\n') i++;
      finish();
      start = ++line;
    } else {
      if (strict && closedQuote) throw new Error(`Dòng ${line}: cần dấu phẩy sau ô có ngoặc kép.`);
      cell += ch;
    }
  }
  if (strict && inQuotes) throw new Error(`Dòng ${start}: thiếu dấu ngoặc kép đóng.`);
  finish();
  if (rows.length < 2) return [];

  const headers = rows[0].map(h => h.trim());
  if (strict && (headers.some(h => !h) || new Set(headers).size !== headers.length)) {
    throw new Error('Kiểm tra dòng tiêu đề: tên cột bị thiếu hoặc trùng.');
  }
  return rows.slice(1).map((values, index) => {
    if (strict && values.length !== headers.length) {
      throw new Error(`Dòng ${starts[index + 1]}: số ô khác với dòng tiêu đề.`);
    }
    const obj = Object.create(null);
    headers.forEach((h, idx) => {
      if (h) obj[h] = (values[idx] ?? '').trim();
    });
    return strict ? { line: starts[index + 1], data: obj } : obj;
  });
}

export function openBulkImportDialog({ root, title, hint, mapRow, onSubmit }) {
  const dialog = document.createElement('dialog');
  dialog.className = 'profile-dialog bulk-import-dialog';
  dialog.setAttribute('aria-label', title);

  const heading = document.createElement('h2');
  heading.textContent = title;

  const desc = hint ? document.createElement('p') : null;
  if (desc) {
    desc.className = 'auth-copy';
    desc.textContent = hint;
  }

  const form = document.createElement('form');
  form.className = 'bulk-import-form';

  const fileLabel = document.createElement('label');
  fileLabel.className = 'bulk-import-file-label';
  fileLabel.textContent = 'Chọn file CSV';

  const fileInput = document.createElement('input');
  fileInput.type = 'file';
  fileInput.accept = '.csv,text/csv';
  fileInput.required = true;
  fileLabel.append(fileInput);

  const preview = document.createElement('p');
  preview.className = 'auth-copy bulk-import-preview';
  preview.setAttribute('role', 'status');

  const errorEl = document.createElement('p');
  errorEl.className = 'field-error';
  errorEl.setAttribute('role', 'alert');

  const actions = document.createElement('div');
  actions.className = 'bulk-import-actions';

  const cancelBtn = document.createElement('button');
  cancelBtn.type = 'button';
  cancelBtn.className = 'auth-secondary';
  cancelBtn.textContent = 'Hủy';
  cancelBtn.onclick = () => dialog.close();

  const submitBtn = document.createElement('button');
  submitBtn.type = 'submit';
  submitBtn.className = 'auth-primary';
  submitBtn.textContent = 'Cập nhật';
  submitBtn.disabled = true;

  actions.append(cancelBtn, submitBtn);
  const reviewArea = null;
  form.append(fileLabel, preview, errorEl, actions);
  dialog.append(...(desc ? [heading, desc, form] : [heading, form]));
  (document.body || root).append(dialog);
  dialog.onclose = () => dialog.remove();

  let parsedRows = [];
  let selection = 0;
  let submitting = false;
  dialog.addEventListener('cancel', event => { if (submitting) event.preventDefault(); });
  fileInput.onchange = async () => {
    const current = ++selection;
    errorEl.textContent = '';
    preview.textContent = '';
    submitBtn.disabled = true;
    parsedRows = [];
    const file = fileInput.files?.[0];
    if (!file) return;
    try {
      if (file.size > 2 * 1024 * 1024) throw new Error('File CSV tối đa 2 MB.');
      const text = await file.text();
      const rawRows = parseCsvRows(text);
      const rows = rawRows.map(mapRow).filter(Boolean);
      if (!rows.length) throw new Error('Không tìm thấy dữ liệu trong file CSV.');
      if (current !== selection || !dialog.open) return;
      parsedRows = rows;
      preview.textContent = `Đã đọc ${rows.length} dòng sẵn sàng cập nhật.`;
      submitBtn.disabled = false;
    } catch (err) {
      if (current !== selection || !dialog.open) return;
      preview.textContent = '';
      errorEl.textContent = err?.message || 'Không thể đọc file CSV.';
      fileInput.value = '';
    }
  };

  form.onsubmit = async event => {
    event.preventDefault();
    if (!parsedRows.length || submitting) return;
    submitting = true;
    errorEl.textContent = '';
    submitBtn.disabled = true;
    cancelBtn.disabled = true;
    fileInput.disabled = true;
    submitBtn.textContent = 'Đang cập nhật…';
    try {
      if (await onSubmit(parsedRows) !== false) dialog.close();
    } catch (err) {
      errorEl.textContent = err?.message || 'Cập nhật thất bại.';
    } finally {
      submitting = false;
      fileInput.disabled = false;
      submitBtn.disabled = !parsedRows.length;
      cancelBtn.disabled = false;
      submitBtn.textContent = 'Cập nhật';
    }
  };

  dialog.showModal();
}

export function openExcelImportDialog({
  root,
  title = 'Nhập duyệt đề xuất',
  label = 'Chọn file Excel (.xlsx)',
  accept = '.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  onSubmit
}) {
  const dialog = document.createElement('dialog');
  dialog.className = 'profile-dialog bulk-import-dialog';
  dialog.setAttribute('aria-label', title);

  const heading = document.createElement('h2');
  heading.textContent = title;

  const form = document.createElement('form');
  form.className = 'bulk-import-form';

  const fileLabel = document.createElement('label');
  fileLabel.className = 'bulk-import-file-label';
  fileLabel.textContent = label;
  const fileInput = document.createElement('input');
  fileInput.type = 'file';
  fileInput.accept = accept;
  fileLabel.append(fileInput);

  const preview = document.createElement('p');
  preview.className = 'bulk-import-preview';

  const errorEl = document.createElement('p');
  errorEl.className = 'bulk-import-error';
  errorEl.setAttribute('role', 'alert');

  const actions = document.createElement('div');
  actions.className = 'editor-actions';
  const cancelBtn = document.createElement('button');
  cancelBtn.type = 'button';
  cancelBtn.className = 'auth-secondary';
  cancelBtn.textContent = 'Hủy';
  cancelBtn.onclick = () => dialog.close();
  const submitBtn = document.createElement('button');
  submitBtn.type = 'submit';
  submitBtn.className = 'auth-primary';
  submitBtn.textContent = 'Cập nhật';
  submitBtn.disabled = true;
  actions.append(cancelBtn, submitBtn);

  form.append(fileLabel, preview, errorEl, actions);
  dialog.append(heading, form);
  (document.body || root).append(dialog);
  dialog.onclose = () => dialog.remove();

  let submitting = false;
  dialog.addEventListener('cancel', event => { if (submitting) event.preventDefault(); });

  fileInput.onchange = () => {
    errorEl.textContent = '';
    const file = fileInput.files?.[0];
    preview.textContent = file ? `Đã chọn tệp: ${file.name}` : '';
    submitBtn.disabled = !file;
  };

  const renderResultView = data => {
    dialog.classList.add('excel-result-dialog');
    const resultWrap = document.createElement('div');
    resultWrap.className = 'excel-import-result';

    const stats = document.createElement('div');
    stats.className = 'moderation-import-stats';
    const addStat = (text, cls = '') => {
      const s = document.createElement('span');
      s.className = `moderation-stat${cls ? ` ${cls}` : ''}`;
      s.textContent = text;
      stats.append(s);
    };
    addStat(`Đã duyệt ${data.approved ?? 0}`);
    addStat(`Từ chối ${data.rejected ?? 0}`);
    addStat(`Bỏ qua ${data.skipped ?? 0}`);
    addStat(`Lỗi ${data.failed ?? 0}`, 'is-error');
    resultWrap.append(stats);

    const statusLabel = { approved: 'Đã duyệt', rejected: 'Từ chối', skipped: 'Bỏ qua', error: 'Lỗi' };
    const rows = [...(data.results || [])].sort((a, b) => (a.status === 'error' ? -1 : b.status === 'error' ? 1 : 0));
    if (rows.length) {
      const tableWrap = document.createElement('div');
      tableWrap.className = 'excel-result-table';
      const table = document.createElement('table');
      table.innerHTML = '<thead><tr><th>Mã đề xuất</th><th>Kết quả</th><th>Chi tiết</th></tr></thead>';
      const tbody = document.createElement('tbody');
      for (const r of rows) {
        const tr = document.createElement('tr');
        if (r.status === 'error') tr.className = 'is-error';
        const tdId = document.createElement('td');
        tdId.textContent = `#${r.maDeXuat}`;
        const tdStatus = document.createElement('td');
        const badge = document.createElement('span');
        badge.className = `excel-result-badge is-${r.status}`;
        badge.textContent = statusLabel[r.status] || r.status;
        tdStatus.append(badge);
        const tdMsg = document.createElement('td');
        tdMsg.textContent = r.status === 'error' ? (r.message || 'Lỗi không xác định') : '—';
        tr.append(tdId, tdStatus, tdMsg);
        tbody.append(tr);
      }
      table.append(tbody);
      tableWrap.append(table);
      resultWrap.append(tableWrap);
    }

    const resultActions = document.createElement('div');
    resultActions.className = 'editor-actions';
    const retryBtn = document.createElement('button');
    retryBtn.type = 'button';
    retryBtn.className = 'auth-secondary';
    retryBtn.textContent = 'Chọn file khác';
    retryBtn.onclick = () => {
      dialog.classList.remove('excel-result-dialog');
      heading.textContent = title;
      fileInput.value = '';
      preview.textContent = '';
      errorEl.textContent = '';
      submitBtn.disabled = true;
      dialog.replaceChildren(heading, form);
    };
    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'auth-primary';
    closeBtn.textContent = 'Đóng';
    closeBtn.onclick = () => dialog.close();
    resultActions.append(retryBtn, closeBtn);
    resultWrap.append(resultActions);

    heading.textContent = 'Kết quả kiểm tra';
    dialog.replaceChildren(heading, resultWrap);
  };

  form.onsubmit = async event => {
    event.preventDefault();
    const file = fileInput.files?.[0];
    if (!file || submitting) return;
    submitting = true;
    errorEl.textContent = '';
    submitBtn.disabled = true;
    cancelBtn.disabled = true;
    fileInput.disabled = true;
    submitBtn.textContent = 'Đang cập nhật…';
    try {
      const result = await onSubmit(file);
      if (result && typeof result === 'object' && (result.failed ?? 0) > 0) {
        renderResultView(result);
      } else if (result !== false) {
        dialog.close();
      }
    } catch (err) {
      errorEl.textContent = err?.message || 'Chưa thể xử lý file Excel.';
    } finally {
      submitting = false;
      fileInput.disabled = false;
      submitBtn.disabled = !fileInput.files?.[0];
      cancelBtn.disabled = false;
      submitBtn.textContent = 'Cập nhật';
    }
  };

  dialog.showModal();
  return dialog;
}
