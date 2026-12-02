import { profileRequest } from './api.js?v=20261130-back-navigation-v1';

function askOverBudgetPopup(root, message) {
  return new Promise((resolve) => {
    document.querySelector('#eatout-budget-dialog')?.remove();
    const dialog = document.createElement('dialog');
    dialog.id = 'eatout-budget-dialog';
    dialog.className = 'eatout-confirm-dialog';
    dialog.innerHTML = `
      <div class="eatout-confirm-head">
        <h3>Vượt ngân sách dự kiến</h3>
      </div>
      <p class="eatout-confirm-msg"></p>
      <div class="eatout-confirm-actions">
        <button type="button" class="auth-secondary" data-action="cancel">Hủy</button>
        <button type="button" class="auth-primary" data-action="confirm">Vẫn lưu</button>
      </div>
    `;
    dialog.querySelector('.eatout-confirm-msg').textContent = `${message} Bạn vẫn muốn lưu khoản ăn ngoài này chứ?`;
    const finish = (ok) => {
      dialog.close();
      dialog.remove();
      resolve(ok);
    };
    dialog.querySelector('[data-action="cancel"]').onclick = () => finish(false);
    dialog.querySelector('[data-action="confirm"]').onclick = () => finish(true);
    dialog.addEventListener('cancel', (e) => {
      e.preventDefault();
      finish(false);
    });
    dialog.addEventListener('click', (e) => {
      if (e.target === dialog) finish(false);
    });
    (root?.closest?.('main') || document.body).append(dialog);
    dialog.showModal();
  });
}

export async function saveEatOutWithConfirm(root, body, csrf) {
  try {
    const res = await profileRequest('/eat-out', {
      method: 'PUT',
      body: { ...body, xacNhanVuotNganSach: false },
      csrf,
    });
    return { saved: true, data: res };
  } catch (err) {
    if (err.status === 409) {
      const ok = await askOverBudgetPopup(root, err.message);
      if (!ok) return { saved: false, cancelled: true };
      const res = await profileRequest('/eat-out', {
        method: 'PUT',
        body: { ...body, xacNhanVuotNganSach: true },
        csrf,
      });
      return { saved: true, data: res };
    }
    throw err;
  }
}
