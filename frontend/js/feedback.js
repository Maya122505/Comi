import { profileRequest } from './api.js?v=20261202-student-data-v1';

export function mountFeedback(form, session) {
  const fields = form.querySelector('fieldset');
  const note = form.elements.noiDung;
  const status = form.querySelector('[role="status"]');

  async function load() {
    fields.disabled = true;
    status.textContent = 'Đang tải đánh giá…';
    try {
      const { review } = await profileRequest('/feedback');
      if (!form.isConnected) return;
      if (review) {
        form.elements.soSao.value = String(review.soSao);
        note.value = review.noiDung ?? '';
      }
      fields.disabled = false;
      status.textContent = '';
    } catch {
      status.textContent = 'Chưa thể tải đánh giá.';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'auth-secondary';
      retry.textContent = 'Thử lại';
      retry.onclick = load;
      status.append(' ', retry);
    }
  }

  form.onsubmit = async event => {
    event.preventDefault();
    if (fields.disabled || !form.reportValidity()) return;
    const body = { soSao: Number(form.elements.soSao.value), noiDung: note.value.trim() || null };
    fields.disabled = true;
    status.textContent = 'Đang gửi…';
    try {
      await profileRequest('/feedback', { method: 'PUT', body, csrf: session.csrfToken });
      status.textContent = 'Đã lưu đánh giá. Cảm ơn bạn đã góp ý!';
    } catch (error) {
      status.textContent = error.message || 'Chưa thể lưu đánh giá. Vui lòng thử lại.';
    } finally {
      fields.disabled = false;
    }
  };

  const details = form.closest('details');
  if (details) {
    details.addEventListener('toggle', function init() {
      if (!this.open) return;
      this.removeEventListener('toggle', init);
      load();
    });
  } else {
    load();
  }
}

function renderStars(count) {
  const wrap = document.createElement('span');
  wrap.className = 'feedback-stars';
  wrap.setAttribute('aria-label', `${count}/5 sao`);
  const starPath = '<path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9z"/>';
  for (let i = 1; i <= 5; i += 1) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', `feedback-star${i <= count ? ' is-filled' : ''}`);
    svg.innerHTML = starPath;
    wrap.append(svg);
  }
  const label = document.createElement('span');
  label.className = 'feedback-rating-text';
  label.textContent = `${count}/5`;
  wrap.append(label);
  return wrap;
}

export function mountAdminFeedback(root) {
  const status = root.querySelector('[role="status"]');
  const list = root.querySelector('.feedback-list');
  const pagination = root.querySelector('.feedback-pagination');
  const previous = root.querySelector('[data-feedback-prev]');
  const next = root.querySelector('[data-feedback-next]');
  let offset = 0;

  async function load(target) {
    previous.disabled = next.disabled = true;
    status.textContent = 'Đang tải đánh giá…';
    try {
      const data = await profileRequest(`/admin/feedback?offset=${target}`);
      if (!root.isConnected) return;
      offset = target;
      list.replaceChildren();
      for (const review of data.items) {
        const row = document.createElement('li');
        row.className = 'feedback-item';
        const head = document.createElement('div');
        head.className = 'feedback-item-head';
        const rating = renderStars(Number(review.soSao || 0));
        const date = document.createElement('time');
        date.className = 'feedback-item-date';
        const dt = new Date(review.ngayCapNhat);
        date.dateTime = dt.toISOString();
        date.textContent = dt.toLocaleString('vi-VN', {
          day: '2-digit', month: '2-digit', year: 'numeric',
          hour: '2-digit', minute: '2-digit'
        });
        head.append(rating, date);
        row.append(head);
        if (review.noiDung) {
          const note = document.createElement('p');
          note.className = 'feedback-item-note';
          note.textContent = review.noiDung;
          row.append(note);
        }
        list.append(row);
      }
      status.textContent = data.items.length ? '' : 'Chưa có đánh giá ở trang này.';
      next.disabled = data.nextOffset === null;
      next.onclick = () => load(data.nextOffset);
      if (pagination) pagination.hidden = offset === 0 && data.nextOffset === null;
    } catch {
      status.textContent = 'Chưa thể tải đánh giá.';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'auth-secondary';
      retry.textContent = 'Thử lại';
      retry.onclick = () => load(target);
      status.append(' ', retry);
      if (pagination) pagination.hidden = offset === 0;
    } finally {
      previous.disabled = offset === 0;
    }
  }

  previous.onclick = () => load(Math.max(0, offset - 25));
  load(0);
}
