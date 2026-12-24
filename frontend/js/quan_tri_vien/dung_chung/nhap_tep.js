import { gui_kem_phien } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261224-hero-contrast-fix';
import { sap_xep_hop_thoai } from '../../dung_chung/hop_thoai/noi_dung.js?v=20261224-hero-contrast-fix';

const HEADER_ALIASES = {
  'Mã món': 'maMon',
  'Tên món': 'tenMon',
  'Phân loại': 'loaiMon',
  'Chế độ': 'loaiChayMan',
  'Trạng thái': 'trangThai',
  'Mô tả ngắn': 'moTaNgan',
  'Chuẩn bị (phút)': 'thoiGianChuanBi',
  'Nấu (phút)': 'thoiGianNau',
  'Độ khó': 'doKho',
  'Cách chế biến': 'huongDanCheBien',
  'Mẹo nấu': 'meoNau',
  'Hình ảnh': 'duongDanAnh',
  'Dụng cụ': 'dungCu',
  'Bữa phù hợp': 'buaPhuHop',
  'Nguyên liệu': 'tenNguyenLieu',
  'Số lượng': 'soLuong',
  'Đơn vị': 'donVi',
  'Mã nguyên liệu': 'maNguyenLieu',
  'Tên nguyên liệu': 'tenNguyenLieu',
  'Mã nhóm': 'maNhom',
  'Nhóm nguyên liệu': 'tenNhom',
  'Mã đơn vị chuẩn': 'maDonViChuan',
  'Đơn vị chuẩn': 'donViChuan',
  'Mã đơn vị tính giá': 'maDonViTinhGia',
  'Đơn vị tính giá': 'donViTinhGia',
  'Giá tham chiếu (VNĐ)': 'giaThamChieu',
  'Mã đơn vị quy đổi': 'quyDoi_maDonVi',
  'Đơn vị quy đổi': 'quyDoi_kyHieu',
  'Hệ số quy đổi': 'quyDoi_heSo',
};

function chuan_hoa_bang_2d(cac_dong) {
  if (!Array.isArray(cac_dong) || cac_dong.length < 2) return [];
  const headers = cac_dong[0].map((h) => String(h ?? '').trim());
  return cac_dong.slice(1).map((gia_tri) => {
    const obj = Object.create(null);
    headers.forEach((h, idx) => {
      if (!h) return;
      const v = String(gia_tri[idx] ?? '').trim();
      obj[h] = v;
      if (HEADER_ALIASES[h]) obj[HEADER_ALIASES[h]] = v;
    });
    return obj;
  });
}

function doc_dong_csv(van_ban, { strict = false } = {}) {
  const clean = String(van_ban || '').replace(/^\uFEFF/, '');
  const cac_dong = [];
  let dong = [];
  let o = '';
  let inQuotes = false;
  let closedQuote = false;
  let line = 1;
  let ngay_bat_dau = 1;
  const starts = [];
  const finish = () => {
    dong.push(o);
    if (dong.some((v) => v.trim() !== '')) {
      cac_dong.push(dong);
      starts.push(ngay_bat_dau);
    }
    dong = [];
    o = '';
    closedQuote = false;
  };
  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i];
    if (inQuotes) {
      if (ch === '"') {
        if (clean[i + 1] === '"') {
          o += '"';
          i++;
        } else {
          inQuotes = false;
          closedQuote = true;
        }
      } else {
        if (ch === '\n' || (ch === '\r' && clean[i + 1] !== '\n')) line++;
        o += ch;
      }
      continue;
    }
    if (ch === '"') {
      if (strict && (o || closedQuote))
        throw new Error(`Dòng ${line}: dấu ngoặc kép không hợp lệ.`);
      inQuotes = true;
    } else if (ch === ',') {
      dong.push(o);
      o = '';
      closedQuote = false;
    } else if (ch === '\r' || ch === '\n') {
      if (ch === '\r' && clean[i + 1] === '\n') i++;
      finish();
      ngay_bat_dau = ++line;
    } else {
      if (strict && closedQuote) throw new Error(`Dòng ${line}: cần dấu phẩy sau ô có ngoặc kép.`);
      o += ch;
    }
  }
  if (strict && inQuotes) throw new Error(`Dòng ${ngay_bat_dau}: thiếu dấu ngoặc kép đóng.`);
  finish();
  if (cac_dong.length < 2) return [];
  const headers = cac_dong[0].map((h) => h.trim());
  if (strict && (headers.some((h) => !h) || new Set(headers).size !== headers.length)) {
    throw new Error('Kiểm tra dòng tiêu đề: tên cột bị thiếu hoặc trùng.');
  }
  return cac_dong.slice(1).map((cac_gia_tri, vi_tri) => {
    if (strict && cac_gia_tri.length !== headers.length) {
      throw new Error(`Dòng ${starts[vi_tri + 1]}: số ô khác với dòng tiêu đề.`);
    }
    const obj = Object.create(null);
    headers.forEach((h, vi_tri) => {
      if (h) obj[h] = (cac_gia_tri[vi_tri] ?? '').trim();
    });
    return strict
      ? {
          line: starts[vi_tri + 1],
          data: obj,
        }
      : obj;
  });
}
export { doc_dong_csv };
function mo_nhap_hang_loat({
  root: vung_chua,
  title: tieu_de,
  hint: goi_y,
  csrf: ma_csrf,
  mapRow: bang_anh_xa_dong,
  onSubmit: khi_gui,
}) {
  const hop_thoai = document.createElement('dialog');
  hop_thoai.className = 'profile-dialog bulk-import-dialog';
  hop_thoai.setAttribute('aria-label', tieu_de);
  const tieu_de_muc = document.createElement('h2');
  tieu_de_muc.textContent = tieu_de;
  const mo_ta = goi_y ? document.createElement('p') : null;
  if (mo_ta) {
    mo_ta.className = 'auth-copy';
    mo_ta.textContent = goi_y;
  }
  const bieu_mau = document.createElement('form');
  bieu_mau.className = 'bulk-import-form';
  const tep_nhan = document.createElement('label');
  tep_nhan.className = 'bulk-import-file-label';
  tep_nhan.textContent = 'Chọn file Excel (.xlsx) hoặc CSV';
  const tep_o_nhap = document.createElement('input');
  tep_o_nhap.type = 'file';
  tep_o_nhap.accept =
    '.xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
  tep_o_nhap.required = true;
  tep_nhan.append(tep_o_nhap);
  const xem_truoc = document.createElement('p');
  xem_truoc.className = 'auth-copy bulk-import-preview';
  xem_truoc.setAttribute('role', 'status');
  const loi_phan_tu = document.createElement('p');
  loi_phan_tu.className = 'field-error';
  loi_phan_tu.setAttribute('role', 'alert');
  const cac_thao_tac = document.createElement('div');
  cac_thao_tac.className = 'editor-actions bulk-import-actions';
  const cancelBtn = document.createElement('button');
  cancelBtn.type = 'button';
  cancelBtn.className = 'auth-secondary';
  cancelBtn.textContent = 'Hủy';
  cancelBtn.onclick = () => hop_thoai.close();
  const gui_nut = document.createElement('button');
  gui_nut.type = 'submit';
  gui_nut.className = 'auth-primary';
  gui_nut.textContent = 'Cập nhật';
  gui_nut.disabled = true;
  cac_thao_tac.append(cancelBtn, gui_nut);
  const reviewArea = null;
  bieu_mau.append(...(mo_ta ? [tieu_de_muc, mo_ta, tep_nhan, xem_truoc, loi_phan_tu, cac_thao_tac] : [tieu_de_muc, tep_nhan, xem_truoc, loi_phan_tu, cac_thao_tac]));
  hop_thoai.append(bieu_mau);
  (document.body || vung_chua).append(hop_thoai);
  sap_xep_hop_thoai(hop_thoai, { size: 'compact' });
  hop_thoai.onclose = () => hop_thoai.remove();
  let parsedRows = [];
  let lua_chon = 0;
  let submitting = false;
  hop_thoai.addEventListener('cancel', (su_kien) => {
    if (submitting) su_kien.preventDefault();
  });
  tep_o_nhap.onchange = async () => {
    const hien_tai = ++lua_chon;
    loi_phan_tu.textContent = '';
    xem_truoc.textContent = '';
    gui_nut.disabled = true;
    parsedRows = [];
    const tep = tep_o_nhap.files?.[0];
    if (!tep) return;
    try {
      const la_xlsx = tep.name.toLowerCase().endsWith('.xlsx');
      if (tep.size > (la_xlsx ? 12 : 2) * 1024 * 1024) {
        throw new Error(la_xlsx ? 'File Excel tối đa 12 MB.' : 'File CSV tối đa 2 MB.');
      }
      let goc_cac_dong;
      if (la_xlsx) {
        const headers = {
          'Content-Type':
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        };
        if (ma_csrf) headers['X-CSRF-Token'] = ma_csrf;
        const phan_hoi = await gui_kem_phien('/api/admin/xlsx/rows', {
          method: 'POST',
          credentials: 'same-origin',
          cache: 'no-store',
          headers,
          body: await tep.arrayBuffer(),
        });
        const du_lieu = await phan_hoi.json().catch(() => ({}));
        if (!phan_hoi.ok) {
          throw new Error(du_lieu?.error?.message || 'Không thể đọc file Excel.');
        }
        goc_cac_dong = chuan_hoa_bang_2d(Array.isArray(du_lieu.rows) ? du_lieu.rows : []);
      } else {
        const van_ban = await tep.text();
        goc_cac_dong = doc_dong_csv(van_ban);
      }
      const cac_dong = goc_cac_dong.map(bang_anh_xa_dong).filter(Boolean);
      if (!cac_dong.length) throw new Error('Không tìm thấy dữ liệu trong file.');
      if (hien_tai !== lua_chon || !hop_thoai.open) return;
      parsedRows = cac_dong;
      xem_truoc.textContent = `Đã đọc ${cac_dong.length} dòng sẵn sàng cập nhật.`;
      gui_nut.disabled = false;
    } catch (loi) {
      if (hien_tai !== lua_chon || !hop_thoai.open) return;
      xem_truoc.textContent = '';
      loi_phan_tu.textContent = loi?.message || 'Không thể đọc file.';
      tep_o_nhap.value = '';
    }
  };
  bieu_mau.onsubmit = async (su_kien) => {
    su_kien.preventDefault();
    if (!parsedRows.length || submitting) return;
    submitting = true;
    loi_phan_tu.textContent = '';
    gui_nut.disabled = true;
    cancelBtn.disabled = true;
    tep_o_nhap.disabled = true;
    gui_nut.textContent = 'Đang cập nhật…';
    try {
      const cap_nhat_tien_do = (text) => {
        if (text) xem_truoc.textContent = text;
      };
      if ((await khi_gui(parsedRows, cap_nhat_tien_do)) !== false) hop_thoai.close();
    } catch (loi) {
      loi_phan_tu.textContent = loi?.message || 'Cập nhật thất bại.';
    } finally {
      submitting = false;
      tep_o_nhap.disabled = false;
      gui_nut.disabled = !parsedRows.length;
      cancelBtn.disabled = false;
      gui_nut.textContent = 'Cập nhật';
    }
  };
  hop_thoai.showModal();
}
export { mo_nhap_hang_loat };
function mo_nhap_excel({
  root: vung_chua,
  title: tieu_de = 'Nhập duyệt đề xuất',
  label: nhan = 'Chọn file Excel (.xlsx)',
  accept = '.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  onSubmit: khi_gui,
}) {
  const hop_thoai = document.createElement('dialog');
  hop_thoai.className = 'profile-dialog bulk-import-dialog';
  hop_thoai.setAttribute('aria-label', tieu_de);
  const tieu_de_muc = document.createElement('h2');
  tieu_de_muc.textContent = tieu_de;
  const bieu_mau = document.createElement('form');
  bieu_mau.className = 'bulk-import-form';
  const tep_nhan = document.createElement('label');
  tep_nhan.className = 'bulk-import-file-label';
  tep_nhan.textContent = nhan;
  const tep_o_nhap = document.createElement('input');
  tep_o_nhap.type = 'file';
  tep_o_nhap.accept = accept;
  tep_nhan.append(tep_o_nhap);
  const xem_truoc = document.createElement('p');
  xem_truoc.className = 'bulk-import-preview';
  const loi_phan_tu = document.createElement('p');
  loi_phan_tu.className = 'bulk-import-error';
  loi_phan_tu.setAttribute('role', 'alert');
  const cac_thao_tac = document.createElement('div');
  cac_thao_tac.className = 'editor-actions';
  const cancelBtn = document.createElement('button');
  cancelBtn.type = 'button';
  cancelBtn.className = 'auth-secondary';
  cancelBtn.textContent = 'Hủy';
  cancelBtn.onclick = () => hop_thoai.close();
  const gui_nut = document.createElement('button');
  gui_nut.type = 'submit';
  gui_nut.className = 'auth-primary';
  gui_nut.textContent = 'Cập nhật';
  gui_nut.disabled = true;
  cac_thao_tac.append(cancelBtn, gui_nut);
  bieu_mau.append(tieu_de_muc, tep_nhan, xem_truoc, loi_phan_tu, cac_thao_tac);
  hop_thoai.append(bieu_mau);
  (document.body || vung_chua).append(hop_thoai);
  sap_xep_hop_thoai(hop_thoai, { size: 'compact' });
  hop_thoai.onclose = () => hop_thoai.remove();
  let submitting = false;
  hop_thoai.addEventListener('cancel', (su_kien) => {
    if (submitting) su_kien.preventDefault();
  });
  tep_o_nhap.onchange = () => {
    loi_phan_tu.textContent = '';
    const tep = tep_o_nhap.files?.[0];
    xem_truoc.textContent = tep ? `Đã chọn tệp: ${tep.name}` : '';
    gui_nut.disabled = !tep;
  };
  const hien_thi_ket_qua_giao_dien = (du_lieu) => {
    hop_thoai.classList.add('excel-result-dialog');
    const ket_qua_khung = document.createElement('div');
    ket_qua_khung.className = 'excel-import-result';
    const stats = document.createElement('div');
    stats.className = 'moderation-import-stats';
    const addStat = (van_ban, lop_css = '') => {
      const s = document.createElement('span');
      s.className = `moderation-stat${lop_css ? ` ${lop_css}` : ''}`;
      s.textContent = van_ban;
      stats.append(s);
    };
    addStat(`Đã duyệt ${du_lieu.approved ?? 0}`);
    addStat(`Từ chối ${du_lieu.rejected ?? 0}`);
    addStat(`Bỏ qua ${du_lieu.skipped ?? 0}`);
    addStat(`Lỗi ${du_lieu.failed ?? 0}`, 'is-error');
    ket_qua_khung.append(stats);
    const trang_thai_nhan = {
      approved: 'Đã duyệt',
      rejected: 'Từ chối',
      skipped: 'Bỏ qua',
      error: 'Lỗi',
    };
    const cac_dong = [...(du_lieu.results || [])].sort((a, b) =>
      a.status === 'error' ? -1 : b.status === 'error' ? 1 : 0,
    );
    if (cac_dong.length) {
      const bang_khung = document.createElement('div');
      bang_khung.className = 'excel-result-table';
      const bang = document.createElement('table');
      bang.innerHTML =
        '<thead><tr><th>Mã đề xuất</th><th>Kết quả</th><th>Chi tiết</th></tr></thead>';
      const tbody = document.createElement('tbody');
      for (const r of cac_dong) {
        const tr = document.createElement('tr');
        if (r.status === 'error') tr.className = 'is-error';
        const tdId = document.createElement('td');
        tdId.textContent = `#${r.maDeXuat}`;
        const tdStatus = document.createElement('td');
        const nhan = document.createElement('span');
        nhan.className = `excel-result-badge is-${r.status}`;
        nhan.textContent = trang_thai_nhan[r.status] || r.status;
        tdStatus.append(nhan);
        const tdMsg = document.createElement('td');
        tdMsg.textContent = r.status === 'error' ? r.message || 'Lỗi không xác định' : '—';
        tr.append(tdId, tdStatus, tdMsg);
        tbody.append(tr);
      }
      bang.append(tbody);
      bang_khung.append(bang);
      ket_qua_khung.append(bang_khung);
    }
    const ket_qua_cac_thao_tac = document.createElement('div');
    ket_qua_cac_thao_tac.className = 'editor-actions';
    const thu_lai_nut = document.createElement('button');
    thu_lai_nut.type = 'button';
    thu_lai_nut.className = 'auth-secondary';
    thu_lai_nut.textContent = 'Chọn file khác';
    thu_lai_nut.onclick = () => {
      hop_thoai.classList.remove('excel-result-dialog');
      tieu_de_muc.textContent = tieu_de;
      tep_o_nhap.value = '';
      xem_truoc.textContent = '';
      loi_phan_tu.textContent = '';
      gui_nut.disabled = true;
      hop_thoai.replaceChildren(tieu_de_muc, bieu_mau);
    };
    const dong_nut = document.createElement('button');
    dong_nut.type = 'button';
    dong_nut.className = 'auth-primary';
    dong_nut.textContent = 'Đóng';
    dong_nut.onclick = () => hop_thoai.close();
    ket_qua_cac_thao_tac.append(thu_lai_nut, dong_nut);
    ket_qua_khung.append(ket_qua_cac_thao_tac);
    tieu_de_muc.textContent = 'Kết quả kiểm tra';
    hop_thoai.replaceChildren(tieu_de_muc, ket_qua_khung);
  };
  bieu_mau.onsubmit = async (su_kien) => {
    su_kien.preventDefault();
    const tep = tep_o_nhap.files?.[0];
    if (!tep || submitting) return;
    submitting = true;
    loi_phan_tu.textContent = '';
    gui_nut.disabled = true;
    cancelBtn.disabled = true;
    tep_o_nhap.disabled = true;
    gui_nut.textContent = 'Đang cập nhật…';
    try {
      const ket_qua = await khi_gui(tep);
      if (ket_qua && typeof ket_qua === 'object' && (ket_qua.failed ?? 0) > 0) {
        hien_thi_ket_qua_giao_dien(ket_qua);
      } else if (ket_qua !== false) {
        hop_thoai.close();
      }
    } catch (loi) {
      loi_phan_tu.textContent = loi?.message || 'Chưa thể xử lý file Excel.';
    } finally {
      submitting = false;
      tep_o_nhap.disabled = false;
      gui_nut.disabled = !tep_o_nhap.files?.[0];
      cancelBtn.disabled = false;
      gui_nut.textContent = 'Cập nhật';
    }
  };
  hop_thoai.showModal();
  return hop_thoai;
}
export { mo_nhap_excel };
