// Tab-local drafts. Never store credentials or replay a submit action.
const prefix = 'mamplan:draft:v1:';
let chu_so_huu = 'guest',
  phien_ban = 0,
  warned = false;
const bindings = new Set();
function canh_bao() {
  if (warned) return;
  warned = true;
  const p = document.createElement('p');
  p.className = 'workspace-notice';
  p.setAttribute('role', 'alert');
  p.textContent =
    'Trình duyệt chưa thể giữ bản nháp. Nếu tải lại trang, thông tin chưa lưu có thể bị mất.';
  (document.querySelector('#main-content') || document.body).prepend(p);
}
function dat_chu_so_huu_nhap(tai_khoan) {
  const tiep_theo = tai_khoan ? `${tai_khoan.vaiTro}:${tai_khoan.maTaiKhoan}` : 'guest';
  if (tiep_theo !== chu_so_huu) {
    chu_so_huu = tiep_theo;
    phien_ban++;
  }
}
export { dat_chu_so_huu_nhap };
function xoa_cac_ban_nhap() {
  phien_ban++;
  try {
    for (const khoa of Object.keys(sessionStorage))
      if (khoa.startsWith(prefix)) sessionStorage.removeItem(khoa);
  } catch {
    canh_bao();
  }
}
export { xoa_cac_ban_nhap };
function ban_nhap(pham_vi) {
  const who = chu_so_huu,
    epoch = phien_ban,
    khoa = prefix + who + ':' + pham_vi;
  return {
    read() {
      if (who !== chu_so_huu || epoch !== phien_ban) return null;
      try {
        const du_lieu = JSON.parse(sessionStorage.getItem(khoa) || 'null');
        return du_lieu && du_lieu.version === 1 ? du_lieu.value : null;
      } catch {
        return null;
      }
    },
    write(gia_tri) {
      if (who !== chu_so_huu || epoch !== phien_ban) return;
      try {
        sessionStorage.setItem(
          khoa,
          JSON.stringify({
            version: 1,
            value: gia_tri,
          }),
        );
      } catch {
        canh_bao();
      }
    },
    clear() {
      try {
        sessionStorage.removeItem(khoa);
      } catch {
        canh_bao();
      }
    },
  };
}
export { ban_nhap };
function cac_o_nhap(bieu_mau) {
  const seen = new Map();
  return [...bieu_mau.querySelectorAll('input,select,textarea')]
    .filter(
      (phan_tu) =>
        !phan_tu.readOnly &&
        phan_tu.type !== 'hidden' &&
        phan_tu.type !== 'file' &&
        phan_tu.type !== 'password' &&
        !/password|secret|csrf|token|show-password/i.test(phan_tu.name || phan_tu.id || ''),
    )
    .map((phan_tu) => {
      const base = JSON.stringify([
        phan_tu.name || phan_tu.id || phan_tu.getAttribute('aria-label') || phan_tu.tagName,
        phan_tu.type,
        ['checkbox', 'radio'].includes(phan_tu.type) ? phan_tu.value : '',
      ]);
      const vi_tri = seen.get(base) || 0;
      seen.set(base, vi_tri + 1);
      return {
        el: phan_tu,
        key: base + ':' + vi_tri,
      };
    });
}
function chup_trang_thai(bieu_mau) {
  return cac_o_nhap(bieu_mau).map(({ el: phan_tu, key: khoa }) => ({
    key: khoa,
    value: phan_tu.value,
    checked: phan_tu.checked,
  }));
}
function gan_ban_nhap(
  bieu_mau,
  pham_vi,
  {
    meta: thong_tin = {},
    extra = () => null,
    restoreExtra = () => {},
    afterRestore: sau_khoi_phuc = () => {},
  } = {},
) {
  const kho_luu = ban_nhap(pham_vi),
    da_luu = kho_luu.read();
  let restoring = true,
    stopped = false;
  const luu = () => {
    if (!bieu_mau.isConnected) {
      bindings.delete(luu);
      return;
    }
    if (!stopped && !restoring)
      kho_luu.write({
        meta: thong_tin,
        fields: chup_trang_thai(bieu_mau),
        extra: extra(),
        pending: Boolean(bieu_mau.querySelector('button.auth-primary:disabled')),
      });
  };
  const xoa = () => {
    stopped = true;
    bindings.delete(luu);
    kho_luu.clear();
  };
  if (da_luu) {
    if (da_luu.pending) {
      const p = document.createElement('p');
      p.className = 'workspace-notice';
      p.textContent =
        'Yêu cầu trước có thể đã được xử lý. Hãy kiểm tra dữ liệu đã lưu trước khi gửi lại.';
      bieu_mau.prepend(p);
    }
    restoreExtra(da_luu.extra);
    const dang_cho = Array.isArray(da_luu.fields) ? [...da_luu.fields] : [];
    const ap_dung = () => {
      for (let i = dang_cho.length - 1; i >= 0; i--) {
        const muc = dang_cho[i],
          tim_thay = cac_o_nhap(bieu_mau).find((c) => c.key === muc.key);
        if (!tim_thay) continue;
        const phan_tu = tim_thay.el;
        if (
          phan_tu.tagName === 'SELECT' &&
          ![...phan_tu.options].some((o) => o.value === muc.value)
        )
          continue;
        if (['checkbox', 'radio'].includes(phan_tu.type)) {
          if (phan_tu.checked !== Boolean(muc.checked)) {
            phan_tu.checked = Boolean(muc.checked);
            if (phan_tu.type !== 'radio' || phan_tu.checked)
              phan_tu.dispatchEvent(
                new Event('change', {
                  bubbles: true,
                }),
              );
          }
        } else if (phan_tu.value !== String(muc.value ?? '')) {
          phan_tu.value = String(muc.value ?? '');
          phan_tu.dispatchEvent(
            new Event('input', {
              bubbles: true,
            }),
          );
          phan_tu.dispatchEvent(
            new Event('change', {
              bubbles: true,
            }),
          );
        }
        dang_cho.splice(i, 1);
      }
    };
    // Restore dependencies (ingredient -> units, diet -> calendar) in DOM order.
    dang_cho.reverse();
    ap_dung();
    let attempts = 0;
    const finish = () => {
      ap_dung();
      if (dang_cho.length && ++attempts < 40 && bieu_mau.isConnected) {
        requestAnimationFrame(finish);
        return;
      }
      restoring = false;
      sau_khoi_phuc();
      if (!dang_cho.length) luu();
    };
    requestAnimationFrame(finish);
  } else {
    restoring = false;
    luu();
  }
  bindings.add(luu);
  bieu_mau.addEventListener('input', luu);
  bieu_mau.addEventListener('change', luu);
  return {
    save: luu,
    clear: xoa,
    store: kho_luu,
    saved: da_luu,
  };
}
export { gan_ban_nhap };
function luu_tat_ca() {
  for (const luu of bindings) luu();
}
document.addEventListener('click', () => queueMicrotask(luu_tat_ca));
window.addEventListener('pagehide', luu_tat_ca);
