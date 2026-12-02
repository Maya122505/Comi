import { arrangeDialog, renderRecipeContent } from './student-dialog.js?v=20261130-recipe-icons-v1';
import { authRequest, profileRequest, replaceRouteHash } from './api.js?v=20261202-student-data-v1';
import { bindDraft } from './drafts.js?v=20261125-real-photos-v96';
import { mountProposals, openProposalHistory, openProposalInEditor } from './proposals.js?v=20261202-student-data-v1';
import { getDishPhoto } from './dish-images.js?v=20261125-real-photos-v96';
import { icon } from './icons.js?v=20261130-recipe-icons-v1';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function proposalActionContent(label, symbol) {
  return `${icon(symbol, 'catalog-action-icon')}<span class="catalog-action-label">${label}</span>`;
}

export async function mountStudentCatalog(root, params = new URLSearchParams(), verifiedSession) {
  root.innerHTML = `<section class="card catalog-toolbar"><div class="catalog-heading"><h2>Kho món ăn</h2><div class="catalog-header-actions" aria-busy="true"><button type="button" class="auth-primary" aria-label="Đề xuất món ăn" disabled>${proposalActionContent('Đề xuất món ăn', 'plus')}</button></div></div><form id="student-catalog-search"><label class="catalog-search-field"><div class="search-input-box"><input name="q" type="search" placeholder="Nhập tên món ăn cần tìm…" aria-label="Tìm tên món"><button type="submit" class="catalog-search-btn"><span>Tìm món</span></button></div></label></form><div class="catalog-filter-controls" role="group" aria-label="Lọc kho món">
    <select id="catalog-dish-type" aria-label="Loại món">
      <option value="">Tất cả loại món</option><option value="CANH">Canh</option><option value="KHO">Kho</option>
      <option value="XAO">Xào</option><option value="CHIEN_RAN">Chiên/rán</option><option value="LUOC_HAP">Luộc/hấp</option>
      <option value="MON_NUOC">Món nước</option><option value="MON_TINH_BOT">Cơm/bún/mì</option><option value="KHAC">Khác</option>
    </select>
    <button type="button" class="catalog-filter-chip" id="catalog-favorite-filter" aria-pressed="false"><span class="catalog-favorite-heart" aria-hidden="true">♥</span> Yêu thích</button>
  </div><p id="student-catalog-status" role="status"></p></section><div id="catalog-proposals" data-loading="true"></div><div id="student-catalog-list"></div><nav id="student-catalog-pagination" aria-label="Phân trang kho món"></nav>`;
  const status = root.querySelector('#student-catalog-status'), list = root.querySelector('#student-catalog-list');
  const pagination = root.querySelector('#student-catalog-pagination');
  let sequence = 0, page = 1;
  let favSet = new Set();
  let csrfToken = null;
  const sessionRequest = verifiedSession ? Promise.resolve(verifiedSession) : authRequest('me');
  Promise.all([
    sessionRequest.catch(() => null),
    profileRequest('/favorites').catch(() => ({ favorites: [] })),
  ]).then(([me, favRes]) => {
    if (me?.csrfToken) csrfToken = me.csrfToken;
    if (Array.isArray(favRes?.favorites)) {
      favSet = new Set(favRes.favorites);
      if (activeType === 'FAVORITE') load();
      root.querySelectorAll('.dish-fav-btn').forEach(btn => {
        const isFav = favSet.has(Number(btn.dataset.dishId));
        btn.classList.toggle('is-fav', isFav);
        btn.setAttribute('aria-pressed', String(isFav));
      });
    }
  });

  const initialFav = params?.get('fav') === '1' || params?.get('type') === 'FAVORITE';
  let activeType = initialFav ? 'FAVORITE' : '';
  const typeFilter = root.querySelector('#catalog-dish-type');
  const favoriteFilter = root.querySelector('#catalog-favorite-filter');
  if (initialFav) {
    favoriteFilter.setAttribute('aria-pressed', 'true');
    favoriteFilter.classList.add('is-active');
  }
  function selectFilter(type) {
    activeType = type;
    const favorites = type === 'FAVORITE';
    favoriteFilter.setAttribute('aria-pressed', String(favorites));
    favoriteFilter.classList.toggle('is-active', favorites);
    page = 1;
    load();
  }
  typeFilter.onchange = () => selectFilter(typeFilter.value);
  favoriteFilter.onclick = () => {
    typeFilter.value = '';
    typeFilter._customSync?.();
    selectFilter(activeType === 'FAVORITE' ? '' : 'FAVORITE');
  };
  async function detail(id) {
    const dialog = node('dialog', undefined, 'profile-dialog recipe-dialog'); dialog.setAttribute('aria-label', 'Công thức hiện hành'); const panel = node('div', 'Đang tải công thức…'); panel.setAttribute('role', 'status'); const close = node('button', 'Đóng', 'auth-secondary'); close.type = 'button'; close.onclick = () => dialog.close(); dialog.append(node('h2', 'Công thức hiện hành'), panel, close); root.append(dialog); dialog.onclose = () => dialog.remove(); arrangeDialog(dialog, { size: 'wide' }); dialog.showModal();
    async function loadDetail() {
      panel.textContent = 'Đang tải công thức…';
      try {
        const data = await profileRequest('/catalog/dishes/' + id); if (!dialog.isConnected) return;
        renderRecipeContent(panel, data);
      } catch (error) { if (!dialog.isConnected) return; panel.textContent = error.message; const retry = node('button', 'Thử lại công thức', 'auth-secondary'); retry.type = 'button'; retry.onclick = loadDetail; panel.append(retry); }
    }
    loadDetail();
  }
  async function load() {
    const request = ++sequence; list.replaceChildren(); pagination.replaceChildren(); status.textContent = 'Đang tải kho món…';
    try {
      const q = root.querySelector('[name=q]').value;
      let data;
      if (activeType) {
        const first = await profileRequest(`/catalog/dishes?q=${encodeURIComponent(q)}&page=1`);
        if (!root.isConnected || request !== sequence) return;
        const maxPages = first.totalPages || 1;
        const rest = maxPages > 1
          ? await Promise.all(Array.from({ length: maxPages - 1 }, (_, i) => profileRequest(`/catalog/dishes?q=${encodeURIComponent(q)}&page=${i + 2}`)))
          : [];
        if (!root.isConnected || request !== sequence) return;
        const allItems = [...first.items, ...rest.flatMap(r => r.items)].filter(row =>
          activeType === 'FAVORITE' ? favSet.has(row.maMon) : row.loaiMon === activeType
        );
        const pageSize = 21;
        const totalPages = Math.max(1, Math.ceil(allItems.length / pageSize));
        if (page > totalPages) page = totalPages;
        const slice = allItems.slice((page - 1) * pageSize, page * pageSize);
        data = { items: slice, total: allItems.length, totalPages, pageSize, hasMore: page < totalPages };
      } else {
        data = await profileRequest(`/catalog/dishes?q=${encodeURIComponent(q)}&page=${page}`);
      }
      if (!root.isConnected || request !== sequence) return;
      list.replaceChildren(); pagination.replaceChildren();
      status.textContent = data.items.length ? '' : 'Không tìm thấy món phù hợp.';
      for (const row of data.items) {
        const card = node('section', undefined, 'card catalog-dish');
        const photoWrap = node('div', undefined, 'dish-photo-wrap');
        const img = document.createElement('img');
        img.className = 'dish-photo';
        img.src = row.duongDanAnh || getDishPhoto(row.tenMon, row.loaiChayMan, row.loaiMon);
        img.alt = row.tenMon;
        img.loading = 'lazy';
        const isChay = row.loaiChayMan === 'CHAY';
        const isPrivate = row.trangThai === 'RIENG_TU';
        const label = (isChay ? 'Chay' : 'Mặn') + (isPrivate ? ' / Món riêng' : '');
        const typeBadge = node('span', label, 'dish-type ' + (isChay ? 'is-chay' : 'is-man') + (isPrivate ? ' is-private' : ''));
        photoWrap.append(img);

        const body = node('div', undefined, 'dish-card-body');
        const titleRow = node('div', undefined, 'dish-title-row');
        const titleEl = node('h3', row.tenMon);
        titleEl.title = row.tenMon;
        titleRow.append(titleEl, typeBadge);
        const view = node('button', undefined, 'auth-secondary catalog-view-btn');
        view.type = 'button';
        view.innerHTML = '<svg class="recipe-btn-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"></path><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"></path></svg><span>Xem công thức</span>';
        view.onclick = () => detail(row.maMon);

        const favBtn = node('button', undefined, 'dish-fav-btn' + (favSet.has(row.maMon) ? ' is-fav' : ''));
        favBtn.innerHTML = '<svg class="dish-fav-heart" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21 2.9 12a5.3 5.3 0 0 1 7.5-7.5L12 6.1l1.6-1.6a5.3 5.3 0 0 1 7.5 7.5z"/></svg>';
        favBtn.type = 'button';
        favBtn.dataset.dishId = String(row.maMon);
        favBtn.setAttribute('aria-pressed', String(favSet.has(row.maMon)));
        favBtn.setAttribute('aria-label', `Yêu thích ${row.tenMon}`);
        favBtn.title = 'Yêu thích';
        favBtn.onclick = async () => {
          if (!csrfToken) return;
          favBtn.disabled = true;
          try {
            const res = await profileRequest(`/favorites/${row.maMon}/toggle`, { method: 'POST', csrf: csrfToken });
            favSet = new Set(res.favorites || []);
            const nowFav = favSet.has(row.maMon);
            favBtn.classList.toggle('is-fav', nowFav);
            favBtn.setAttribute('aria-pressed', String(nowFav));
            if (activeType === 'FAVORITE' && !nowFav) load();
          } finally {
            favBtn.disabled = false;
          }
        };

        const actionsRow = node('div', undefined, 'dish-card-actions');
        actionsRow.append(view, favBtn);
        body.append(titleRow, actionsRow);
        card.append(photoWrap, body);
        list.append(card);
      }
      const totalPages = data.totalPages || (data.total ? Math.ceil(data.total / (data.pageSize || 21)) : (data.hasMore ? page + 1 : page));
      const previous = node('button', '‹', 'catalog-page-arrow');
      previous.setAttribute('aria-label', 'Trang trước');
      previous.type = 'button';
      previous.disabled = page === 1;
      previous.onclick = () => { if (page > 1) { page -= 1; load(); } };
      pagination.append(previous);

      function addPageBtn(p) {
        if (p === page) {
          const current = node('span', String(p), 'catalog-page-current');
          current.setAttribute('aria-label', `Trang ${p}`);
          current.setAttribute('aria-current', 'page');
          pagination.append(current);
        } else {
          const numBtn = node('button', String(p), 'catalog-page-num');
          numBtn.type = 'button';
          numBtn.setAttribute('aria-label', `Đến trang ${p}`);
          numBtn.onclick = () => { page = p; load(); };
          pagination.append(numBtn);
        }
      }

      function addEllipsis() {
        const el = node('span', '…', 'catalog-page-ellipsis');
        el.setAttribute('aria-hidden', 'true');
        pagination.append(el);
      }

      if (totalPages <= 7) {
        for (let p = 1; p <= totalPages; p++) addPageBtn(p);
      } else {
        addPageBtn(1);
        if (page > 3) addEllipsis();
        const start = Math.max(2, page - 1);
        const end = Math.min(totalPages - 1, page + 1);
        for (let p = start; p <= end; p++) addPageBtn(p);
        if (page < totalPages - 2) addEllipsis();
        addPageBtn(totalPages);
      }

      const next = node('button', '›', 'catalog-page-arrow');
      next.setAttribute('aria-label', 'Trang sau');
      next.type = 'button';
      next.disabled = page >= totalPages || !data.hasMore;
      next.onclick = () => { if (page < totalPages && data.hasMore) { page += 1; load(); } };
      pagination.append(next);
    } catch (error) { if (!root.isConnected || request !== sequence) return; status.textContent = 'Chưa thể tải kho món. ' + error.message; const retry = node('button', 'Thử lại kho món', 'auth-secondary'); retry.type = 'button'; retry.onclick = load; status.append(retry); }
  }
  root.querySelector('#student-catalog-search').onsubmit = event => { event.preventDefault(); page = 1; load(); };
  try {
    const session = await sessionRequest; if (!root.isConnected) return;
    const proposalsRoot = root.querySelector('#catalog-proposals');
    const actions = root.querySelector('.catalog-header-actions');
    const historyBtn = node('button', 'Đề xuất của tôi', 'auth-secondary');
    historyBtn.type = 'button';
    historyBtn.setAttribute('aria-label', 'Đề xuất của tôi');
    historyBtn.title = 'Đề xuất của tôi';
    historyBtn.innerHTML = proposalActionContent('Đề xuất của tôi', 'menu');
    historyBtn.onclick = () => openProposalHistory(root);
    actions.prepend(historyBtn);
    const prepareProposals = mountProposals(proposalsRoot, (open, section) => {
      if (!root.isConnected) return;
      open.setAttribute('aria-label', 'Đề xuất món ăn');
      open.title = 'Đề xuất món ăn';
      open.innerHTML = proposalActionContent('Đề xuất món ăn', 'plus');
      actions.replaceChildren(historyBtn, open); section.className = 'catalog-feedback'; section.querySelector('h2').remove();
    }, session).finally(() => {
      if (!root.isConnected) return;
      actions.setAttribute('aria-busy', 'false'); proposalsRoot.dataset.loading = 'false';
      if (!actions.querySelector('#proposal-open')) actions.replaceChildren(historyBtn);
    });
    bindDraft(root.querySelector('#student-catalog-search'),'student-catalog-search');
    await Promise.allSettled([load(), prepareProposals]);
    if (params?.get('open_proposal') || location.hash.includes('open_proposal=')) {
      const targetDish = params?.get('open_proposal') || new URLSearchParams(location.hash.split('?')[1] || '').get('open_proposal') || '';
      try {
        const data = await profileRequest('/proposals');
        const clean = (targetDish || '').trim().toLowerCase();
        const matched = data.items.find(it => (it.tenMon || '').toLowerCase().includes(clean));
        if (matched) {
          openProposalInEditor(matched, matched.trangThaiDuyet === 'TU_CHOI' ? 'edit' : 'view');
        } else {
          openProposalHistory(root, undefined, true, targetDish);
        }
      } catch {
        openProposalHistory(root, undefined, true, targetDish);
      }
      replaceRouteHash('#/dishes');
    } else if (params?.get('history') === 'open' || location.hash.includes('history=open')) {
      const targetDish = params?.get('dish') || new URLSearchParams(location.hash.split('?')[1] || '').get('dish') || '';
      openProposalHistory(root, undefined, true, targetDish);
      if (location.hash.includes('history=open')) {
        replaceRouteHash('#/dishes');
      }
    }
  }
  catch (error) { if (!root.isConnected) return; status.textContent = error.message; const link = node('a', 'Đăng nhập tại Hồ sơ', 'soft-link'); link.href = '#/profile'; status.append(link); }
}
