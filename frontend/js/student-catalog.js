import { authRequest, profileRequest } from './api.js';
import { mountProposals } from './proposals.js';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
export async function mountStudentCatalog(root) {
  root.innerHTML = '<section class="card shopping-card"><h2>Kho món ăn</h2><p>Xem công thức cho một người. Các điều kiện cá nhân được kiểm tra khi bạn lập thực đơn.</p><form class="proposal-form" id="student-catalog-search"><label>Tìm tên món<input name="q" type="search"></label><button class="auth-secondary">Tìm món</button></form><p id="student-catalog-status" role="status"></p><div id="student-catalog-list"></div></section><div id="catalog-proposals"></div>';
  const status = root.querySelector('#student-catalog-status'), list = root.querySelector('#student-catalog-list');
  let session, sequence = 0, favoriteVersion = 0;
  const pendingFavorites = new Set();
  function hearts(id, value, disabled = false) { root.querySelectorAll('[data-catalog-dish]').forEach(b => { if (b.dataset.catalogDish === String(id)) { b.textContent = value ? '♥' : '♡'; b.setAttribute('aria-pressed', String(value)); b.disabled = disabled || pendingFavorites.has(String(id)); } }); }
  function heart(id, name, value, feedback) {
    const b = node('button', value ? '♥' : '♡', 'auth-secondary favorite-button'); b.type = 'button'; b.dataset.catalogDish = id; b.setAttribute('aria-pressed', String(value)); b.setAttribute('aria-label', `Yêu thích ${name}`);
    b.onclick = async () => {
      const previous = b.getAttribute('aria-pressed') === 'true'; pendingFavorites.add(String(id)); hearts(id, previous, true);
      try { const saved = await profileRequest(`/dishes/${id}/favorite`, { method: 'PUT', body: { yeuThich: !previous }, csrf: session.csrfToken }); ++favoriteVersion; pendingFavorites.delete(String(id)); hearts(id, saved.yeuThich); feedback.textContent = 'Đã cập nhật món yêu thích.'; }
      catch (error) { pendingFavorites.delete(String(id)); hearts(id, previous); feedback.textContent = 'Chưa thể cập nhật món yêu thích. ' + error.message; }
    }; return b;
  }
  async function detail(id) {
    const dialog = node('dialog', undefined, 'profile-dialog recipe-dialog'); dialog.setAttribute('aria-label', 'Công thức hiện hành'); const panel = node('div', 'Đang tải công thức…'); panel.setAttribute('role', 'status'); const close = node('button', 'Đóng', 'auth-secondary'); close.type = 'button'; close.onclick = () => dialog.close(); dialog.append(node('h2', 'Công thức hiện hành'), panel, close); root.append(dialog); dialog.onclose = () => dialog.remove(); dialog.showModal();
    async function loadDetail() {
      panel.textContent = 'Đang tải công thức…'; const version = favoriteVersion;
      try {
        const data = await profileRequest('/catalog/dishes/' + id); if (!dialog.isConnected) return; if (version !== favoriteVersion) { loadDetail(); return; }
        panel.replaceChildren(node('h3', data.tenMon), node('p', `${data.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'} · ${data.buaAn.map(x => meals[x]).join(', ')}`));
        const ingredients = node('ul'); for (const line of data.ingredients) ingredients.append(node('li', `${line.tenNguyenLieu}: ${line.soLuong} ${line.donVi}`));
        const feedback = node('p'); feedback.setAttribute('role', 'status'); panel.append(ingredients, node('p', `Dụng cụ: ${data.tools.join(', ')}`), node('p', data.huongDanCheBien, 'recipe-steps'), heart(data.maMon, data.tenMon, data.yeuThich, feedback), feedback); hearts(data.maMon, data.yeuThich);
      } catch (error) { if (!dialog.isConnected) return; panel.textContent = error.message; const retry = node('button', 'Thử lại công thức', 'auth-secondary'); retry.type = 'button'; retry.onclick = loadDetail; panel.append(retry); }
    }
    loadDetail();
  }
  async function load() {
    const request = ++sequence, version = favoriteVersion; status.textContent = 'Đang tải kho món…';
    try {
      const rows = await profileRequest('/catalog/dishes?q=' + encodeURIComponent(root.querySelector('[name=q]').value));
      if (!root.isConnected || request !== sequence) return;
      if (version !== favoriteVersion) { load(); return; }
      list.replaceChildren(); status.textContent = rows.length ? `${rows.length} món đang phục vụ` : 'Không tìm thấy món phù hợp.';
      for (const row of rows) { const card = node('section', undefined, 'shopping-card'); const view = node('button', 'Xem công thức', 'auth-secondary'); view.type = 'button'; view.onclick = () => detail(row.maMon); card.append(node('h3', row.tenMon), node('p', row.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'), view, heart(row.maMon, row.tenMon, row.yeuThich, status)); list.append(card); }
    } catch (error) { if (!root.isConnected || request !== sequence) return; status.textContent = 'Chưa thể tải kho món. ' + error.message; const retry = node('button', 'Thử lại kho món', 'auth-secondary'); retry.type = 'button'; retry.onclick = load; status.append(retry); }
  }
  root.querySelector('#student-catalog-search').onsubmit = event => { event.preventDefault(); load(); };
  try { session = await authRequest('me'); if (!root.isConnected) return; await Promise.allSettled([load(), mountProposals(root.querySelector('#catalog-proposals'))]); }
  catch (error) { if (!root.isConnected) return; status.textContent = error.message; const link = node('a', 'Đăng nhập tại Hồ sơ', 'soft-link'); link.href = '#/profile'; status.append(link); }
}
