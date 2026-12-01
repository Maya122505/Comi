import { profileRequest } from './api.js';
import { icon } from './icons.js?v=20261119-recipe-modal-v22';
import { openProposalHistory, openProposalInEditor } from './proposals.js?v=20261130-proposals-serving-note-v1';

function parseNotification(text) {
  const isRejected = /từ chối/i.test(text);
  const isApproved = /được duyệt|phê duyệt/i.test(text);
  const matchName = text.match(/[“"']([^”"']+)[”"']/);
  const dishName = matchName ? matchName[1] : '';
  const matchReason = text.match(/Lý do:\s*([^.]+.*)$/i);
  const reason = matchReason ? matchReason[1].trim() : '';

  return { isRejected, isApproved, dishName, reason, raw: text };
}

export function mountHeaderNotifications(root, session) {
  const isAdmin = session?.account?.vaiTro === 'QUAN_TRI_VIEN';
  let disposed = false, sequence = 0, rows = null;
  const host = document.createElement('div'); host.className = 'notification-menu';

  // 1. Toggle button in header
  const trigger = document.createElement('button'); trigger.type = 'button';
  trigger.id = 'notifications-toggle'; trigger.className = 'notification-toggle';
  trigger.setAttribute('aria-expanded', 'false'); trigger.setAttribute('aria-controls', 'notifications-panel'); trigger.innerHTML = icon('bell');
  const badge = document.createElement('span'); badge.className = 'notification-badge'; badge.hidden = true; badge.setAttribute('aria-hidden', 'true'); trigger.append(badge);

  // 2. Dropdown popover panel
  const panel = document.createElement('section'); panel.id = 'notifications-panel'; panel.className = 'notification-panel'; panel.hidden = true; panel.setAttribute('aria-labelledby', 'notifications-title');

  // 3. Panel Header
  const top = document.createElement('div'); top.className = 'notification-heading';
  const headingLeft = document.createElement('div'); headingLeft.className = 'notification-heading-left';
  const title = document.createElement('h2'); title.id = 'notifications-title'; title.tabIndex = -1; title.textContent = 'Thông báo';
  const countChip = document.createElement('span'); countChip.className = 'notification-count-chip'; countChip.hidden = true;
  headingLeft.append(title, countChip);

  const summary = document.createElement('p'); summary.className = 'notification-summary'; summary.hidden = true;

  const headingRight = document.createElement('div'); headingRight.className = 'notification-heading-right';
  const markAllBtn = document.createElement('button'); markAllBtn.type = 'button'; markAllBtn.className = 'notification-mark-all'; markAllBtn.textContent = 'Đọc tất cả';
  const close = document.createElement('button'); close.type = 'button'; close.className = 'notification-close'; close.textContent = 'Đóng';
  headingRight.append(markAllBtn, close);

  top.append(headingLeft, summary, headingRight);

  // 4. Panel List Body
  const body = document.createElement('div'); body.id = 'notifications-list'; body.setAttribute('aria-live', 'polite');
  panel.append(top, body);
  host.append(trigger, panel);
  root.append(host);

  function count() {
    const unread = rows?.filter(row => !row.daDoc).length || 0;
    summary.textContent = rows === null ? 'Kết quả đề xuất món ăn' : `${unread} thông báo chưa đọc`;
    badge.hidden = !unread; badge.textContent = unread > 99 ? '99+' : String(unread);
    trigger.setAttribute('aria-label', rows === null ? 'Thông báo' : `Thông báo, ${unread} chưa đọc`);

    if (rows === null || !rows.length) {
      countChip.hidden = true;
      markAllBtn.hidden = true;
    } else if (unread > 0) {
      countChip.hidden = false;
      countChip.className = 'notification-count-chip unread';
      countChip.textContent = isAdmin ? `${unread} chờ duyệt` : `${unread} mới`;
      markAllBtn.hidden = isAdmin;
    } else {
      countChip.hidden = false;
      countChip.className = 'notification-count-chip all-read';
      countChip.textContent = 'Đã đọc hết';
      markAllBtn.hidden = true;
    }
  }

  function hide(focus = false) {
    panel.hidden = true;
    trigger.setAttribute('aria-expanded', 'false');
    if (focus && !disposed) trigger.focus();
  }

  async function markRowRead(row, article, stateEl, readBtn) {
    if (row.daDoc) return;
    try {
      await profileRequest(`/notifications/${row.maThongBao}/read`, { method: 'POST', csrf: session.csrfToken });
      if (disposed) return;
      row.daDoc = true;
      const currentRow = rows?.find(item => item.maThongBao === row.maThongBao);
      if (currentRow) currentRow.daDoc = true;
      if (article && article.isConnected) {
        article.dataset.unread = 'false';
        if (stateEl) {
          stateEl.textContent = 'Đã đọc';
          stateEl.className = 'notification-state read';
        }
        if (readBtn) readBtn.remove();
        const unreadDot = article.querySelector('.notif-unread-dot');
        if (unreadDot) unreadDot.remove();
      }
      count();
    } catch (error) {
      throw error;
    }
  }

  markAllBtn.onclick = async () => {
    const unreadRows = rows?.filter(r => !r.daDoc) || [];
    if (!unreadRows.length) return;
    markAllBtn.disabled = true;
    markAllBtn.textContent = 'Đang lưu…';
    try {
      await Promise.all(unreadRows.map(r => profileRequest(`/notifications/${r.maThongBao}/read`, { method: 'POST', csrf: session.csrfToken })));
      if (disposed) return;
      unreadRows.forEach(r => { r.daDoc = true; });
      render();
    } catch {
      // Keep state
    } finally {
      if (!disposed) {
        markAllBtn.disabled = false;
        markAllBtn.textContent = 'Đọc tất cả';
      }
    }
  };

  function render() {
    body.replaceChildren(); count();
    if (!rows.length) {
      const empty = document.createElement('div');
      empty.className = 'notification-empty-box';
      empty.innerHTML = isAdmin
        ? `
          <div class="empty-notif-icon">${icon('bell')}</div>
          <p class="notification-empty">Không có đề xuất mới chờ duyệt.</p>
          <span class="empty-notif-sub">Khi sinh viên gửi đề xuất món ăn mới, thông báo sẽ hiển thị tại đây.</span>
        `
        : `
          <div class="empty-notif-icon">${icon('bell')}</div>
          <p class="notification-empty">Bạn chưa có thông báo kết quả đề xuất.</p>
          <span class="empty-notif-sub">Khi người quản trị duyệt hoặc phản hồi đề xuất món ăn của bạn, kết quả sẽ xuất hiện tại đây.</span>
        `;
      body.append(empty);
      return;
    }

    if (isAdmin) {
      for (const row of rows) {
        const article = document.createElement('article');
        article.className = 'notification-item admin-notif-item';
        article.dataset.unread = 'true';
        article.tabIndex = 0;
        article.setAttribute('role', 'button');
        article.setAttribute('aria-label', `Đề xuất ${row.tenMon} từ ${row.nguoiGui}. Nhấn để xét duyệt.`);

        const mainBox = document.createElement('div');
        mainBox.className = 'notif-main-box';

        const headerLine = document.createElement('div');
        headerLine.className = 'notif-header-line';
        const dishTitle = document.createElement('span');
        dishTitle.className = 'notif-dish-name';
        dishTitle.textContent = row.tenMon;
        const stateTag = document.createElement('span');
        stateTag.className = `notification-state ${row.loaiChayMan === 'CHAY' ? 'is-chay' : 'is-man'}`;
        stateTag.textContent = row.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn';
        headerLine.append(dishTitle, stateTag);

        const sender = document.createElement('p');
        sender.className = 'notif-reason-text';
        sender.textContent = `${row.nguoiGui} đã gửi đề xuất`;

        mainBox.append(headerLine, sender);
        article.append(mainBox);

        article.onclick = () => {
          hide(false);
          window.location.hash = '#/admin/proposals';
        };
        article.onkeydown = (e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            article.click();
          }
        };
        body.append(article);
      }
      return;
    }

    for (const row of rows) {
      const parsed = parseNotification(row.noiDung);
      const article = document.createElement('article');
      article.className = 'notification-item';
      article.dataset.unread = String(!row.daDoc);
      article.tabIndex = 0;
      article.setAttribute('role', 'button');
      article.setAttribute('aria-label', `Thông báo: ${row.noiDung}. Nhấn để xem trong Đề xuất của tôi.`);

      // Left Icon Avatar
      const avatar = document.createElement('div');
      avatar.className = `notif-avatar ${parsed.isApproved ? 'avatar-approved' : 'avatar-rejected'}`;
      avatar.innerHTML = parsed.isApproved
        ? `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`
        : `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
      article.append(avatar);

      // Main Content Box
      const mainBox = document.createElement('div');
      mainBox.className = 'notif-main-box';

      // Header line inside item: Status title + State pills / actions
      const headerLine = document.createElement('div');
      headerLine.className = 'notif-header-line';

      const kindTitle = document.createElement('strong');
      kindTitle.className = `notif-kind-title ${parsed.isApproved ? 'approved' : 'rejected'}`;
      kindTitle.textContent = parsed.isApproved ? 'Đề xuất đã được duyệt' : 'Đề xuất chưa được duyệt';

      const actionsWrap = document.createElement('div');
      actionsWrap.className = 'notif-state-actions';

      const state = document.createElement('span');
      state.className = `notification-state ${row.daDoc ? 'read' : 'unread'}`;
      state.textContent = row.daDoc ? 'Đã đọc' : 'Chưa đọc';

      let unreadDot = null;
      if (!row.daDoc) {
        unreadDot = document.createElement('span');
        unreadDot.className = 'notif-unread-dot';
        unreadDot.setAttribute('aria-hidden', 'true');
      }

      actionsWrap.append(state);
      if (unreadDot) actionsWrap.append(unreadDot);

      const feedback = document.createElement('p');
      feedback.className = 'notification-feedback';
      feedback.setAttribute('role', 'status');

      let read = null;
      if (!row.daDoc) {
        read = document.createElement('button');
        read.type = 'button';
        read.className = 'auth-secondary notification-read';
        read.textContent = 'Đánh dấu đã đọc';
        read.onclick = async (e) => {
          e.stopPropagation();
          read.disabled = true;
          try {
            await markRowRead(row, article, state, read);
            if (document.activeElement === read) title.focus();
            feedback.textContent = '';
          } catch (error) {
            if (!disposed) {
              feedback.textContent = error.message;
              read.disabled = false;
            }
          }
        };
      }

      headerLine.append(kindTitle, actionsWrap);
      mainBox.append(headerLine);

      // Friendly prose message
      const prose = document.createElement('p');
      prose.className = 'notif-prose';
      if (parsed.dishName) {
        prose.innerHTML = parsed.isApproved
          ? `Món <strong>“${parsed.dishName}”</strong> của bạn đã được công khai vào kho món.`
          : `Món <strong>“${parsed.dishName}”</strong> cần bổ sung trước khi công khai.`;
      } else {
        prose.textContent = row.noiDung;
      }
      mainBox.append(prose);

      // Rejection reason as an elegant quote
      if (parsed.isRejected && parsed.reason) {
        const quote = document.createElement('div');
        quote.className = 'notif-quote-reason';
        quote.textContent = `Lý do: ${parsed.reason}`;
        mainBox.append(quote);
      }

      // Action hint link and footer
      const footerLine = document.createElement('div');
      footerLine.className = 'notif-card-footer';

      const actionHint = document.createElement('div');
      actionHint.className = 'notif-action-hint';
      actionHint.innerHTML = `<span>Xem chi tiết công thức</span> <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"/></svg>`;
      footerLine.append(actionHint);

      if (read) {
        footerLine.append(read);
      }
      mainBox.append(footerLine);

      if (feedback) mainBox.append(feedback);

      // Raw message container for test assertions
      const message = document.createElement('p');
      message.className = 'notif-full-message sr-only';
      message.textContent = row.noiDung;
      mainBox.append(message);

      article.append(mainBox);

      // CLICK HANDLER: Open directly into proposal editor
      article.onclick = async (e) => {
        if (e.target.closest('.notification-read')) return;
        if (!row.daDoc) {
          markRowRead(row, article, state, read).catch(() => {});
        }
        hide();

        if (location.hash.startsWith('#/dishes')) {
          try {
            const data = await profileRequest('/proposals');
            const clean = (parsed.dishName || '').trim().toLowerCase();
            const matched = data.items.find(it => (it.tenMon || '').toLowerCase().includes(clean));
            if (matched) {
              openProposalInEditor(matched, matched.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
              return;
            }
          } catch {
            // Fallback
          }
          const rootTarget = document.querySelector('#proposals') || document.querySelector('#catalog-proposals') || document.body;
          openProposalHistory(rootTarget, undefined, true, parsed.dishName);
        } else {
          location.hash = parsed.dishName
            ? `#/dishes?open_proposal=${encodeURIComponent(parsed.dishName)}`
            : '#/dishes?history=open';
        }
      };

      article.onkeydown = (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          article.click();
        }
      };

      body.append(article);
    }
  }

  async function load() {
    const current = ++sequence; body.textContent = 'Đang tải thông báo…';
    try {
      const next = isAdmin
        ? (await profileRequest('/admin/proposals')).map(p => ({ ...p, daDoc: false }))
        : await profileRequest('/notifications');
      if (disposed || current !== sequence) return;
      rows = next;
      render();
    }
    catch (error) {
      if (disposed || current !== sequence) return;
      rows = null; count(); body.replaceChildren();
      const text = document.createElement('p'); text.setAttribute('role', 'alert'); text.textContent = error.message;
      const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại'; retry.onclick = load; body.append(text, retry);
    }
  }

  trigger.onclick = () => { if (!panel.hidden) hide(); else { panel.hidden = false; trigger.setAttribute('aria-expanded', 'true'); title.focus(); load(); } };
  close.onclick = () => hide(true);
  const outside = event => { if (!host.contains(event.target)) hide(); };
  const escape = event => { if (event.key === 'Escape' && !panel.hidden) { event.preventDefault(); hide(true); } };
  document.addEventListener('click', outside); document.addEventListener('keydown', escape); document.addEventListener('focusin', outside);
  count(); load();
  return () => { disposed = true; ++sequence; document.removeEventListener('click', outside); document.removeEventListener('keydown', escape); document.removeEventListener('focusin', outside); host.remove(); };
}
