import { getHealth, authRequest } from './api.js';
import { mountHome } from './home.js';
import { mountSystemReports } from './system-reports.js';
import { mountDishCatalog } from './dish-catalog.js';
import { mountIngredients } from './ingredients.js';
import { mountAdminHome } from './admin-home.js';
import { mountAuth } from './auth.js';
import { mountMenus } from './menus.js';
import { mountShopping } from './shopping.js';
import { mountStatistics } from './statistics.js';
import { mountStudentCatalog } from './student-catalog.js';
import { mountModeration } from './moderation.js';
import { mountNotifications } from './notifications.js';
import { showProfile } from './profile.js';
import { icon } from './icons.js';
import { navigation, views } from './views.js';

const nav = document.querySelector('.main-nav');
const content = document.querySelector('#page-content');
const alert = document.querySelector('#connection-alert');
const retry = document.querySelector('#retry-connection');
let initialRender = true;
let checking = false;

let shellSession = null;
let renderSequence = 0;
const adminNavigation = [
  { id: 'admin', label: 'Trang chủ quản trị', symbol: 'home' },
  { id: 'admin/proposals', label: 'Duyệt đề xuất', symbol: 'dishes' },
  { id: 'admin/dishes', label: 'Món ăn', symbol: 'dishes' },
  { id: 'admin/ingredients', label: 'Nguyên liệu', symbol: 'dishes' },
  { id: 'admin/reports', label: 'Báo cáo', symbol: 'home' },
  { id: 'profile', label: 'Tài khoản', symbol: 'profile' },
];
const studentRoutes = new Set([...navigation.map(x => x.id), 'statistics']);
function setShell(session, pending = false) {
  shellSession = session;
  const admin = session?.account.vaiTro === 'QUAN_TRI_VIEN';
  document.body.dataset.role = pending ? 'pending' : admin ? 'admin' : 'student';
  nav.hidden = pending;
  document.querySelector('.brand').href = admin ? '#/admin' : '#/home';
  document.querySelector('.brand').setAttribute('aria-label', admin ? 'MămPlan — Trang chủ quản trị' : 'MămPlan — Trang chủ');
  document.querySelector('.brand small').textContent = pending ? 'ĐANG KIỂM TRA PHIÊN' : admin ? 'QUẢN TRỊ VIÊN' : 'DÀNH CHO SINH VIÊN';
  document.querySelector('.preview-badge').textContent = admin ? 'Khu vực quản trị' : 'Bản xem trước';
  document.querySelector('.preview-note').hidden = Boolean(session) || pending;
  document.querySelector('#admin-account-link').hidden = !admin;
  document.querySelector('#shell-logout').hidden = !admin;
  const items = admin ? adminNavigation : navigation;
  nav.setAttribute('aria-label', admin ? 'Điều hướng quản trị' : 'Điều hướng chính');
  nav.innerHTML = items.map(({ id, label, symbol }) => `<a href="#/${id}" data-route="${id}">${icon(symbol)}<span>${label}</span></a>`).join('');
  nav.querySelectorAll('a').forEach(link => { if (link.dataset.route === (window.location.hash === '#/statistics' ? 'home' : window.location.hash.slice(2))) link.setAttribute('aria-current', 'page'); });

}
function focusPage() {
  if (!initialRender) { document.querySelector('#main-content').focus({ preventScroll: true }); window.scrollTo({ top: 0, behavior: 'instant' }); }
  initialRender = false;
}
function display(route, session) {
  const admin = session?.account.vaiTro === 'QUAN_TRI_VIEN';
  if (admin && studentRoutes.has(route) && route !== 'profile') { history.replaceState(null, '', '#/admin'); route = 'admin'; }
  if (route.startsWith('admin') && !admin) {
    content.innerHTML = '<section class="card not-found" id="role-denied"><h1>Không thể truy cập khu vực quản trị</h1><p>Chức năng này dành cho Quản trị viên.</p><a class="soft-link" href="#/profile">Đến Hồ sơ để đăng nhập</a></section>';
    document.title = 'MămPlan · Không có quyền truy cập'; focusPage(); return;
  }
  const adminRoute = adminNavigation.find(x => x.id === route);
  const active = (admin ? adminRoute : navigation.find(x => x.id === route)) || (!admin && route === 'statistics' ? { id: 'statistics', label: 'Thống kê chi tiêu' } : null);
  if (!active) { content.innerHTML = `<section class="card not-found"><h1>Không tìm thấy trang</h1><a class="soft-link" href="#/${admin ? 'admin' : 'home'}">Về Trang chủ</a></section>`; document.title = 'MămPlan · Không tìm thấy trang'; }
  else {
    if (route === 'admin') { content.innerHTML = '<div id="admin-dashboard"></div>'; mountAdminHome(content.querySelector('#admin-dashboard')); }
    else if (route === 'admin/reports') { content.innerHTML = '<div id="system-reports"></div>'; mountSystemReports(content.querySelector('#system-reports')); }
    else if (route === 'admin/dishes') { content.innerHTML = '<div id="dish-catalog"></div>'; mountDishCatalog(content.querySelector('#dish-catalog')); }
    else if (route === 'admin/ingredients') { content.innerHTML = '<div id="ingredients"></div>'; mountIngredients(content.querySelector('#ingredients')); }
    else if (route === 'admin/proposals') { content.innerHTML = '<div class="page-heading"><p class="eyebrow">QUẢN TRỊ</p><h1>Duyệt đề xuất món ăn</h1><a class="soft-link" href="#/admin">Về Trang chủ quản trị</a></div><div id="moderation"></div>'; mountModeration(content.querySelector('#moderation')); }
    else {
      content.innerHTML = route === 'statistics' ? '<div class="page-heading"><p class="eyebrow">CHI TIÊU CỦA BẠN</p><h1>Thống kê chi tiêu</h1><p>Xem dự toán và thực chi đã ghi nhận.</p><a class="soft-link" href="#/home">Về Trang chủ</a></div><div id="statistics"></div>' : views[route]();
      if (route === 'home') { mountHome(content, session); mountNotifications(content.querySelector('#home-notifications')); }
      if (route === 'statistics') mountStatistics(content.querySelector('#statistics'));
      if (route === 'menu' || route === 'dishes' || route === 'shopping') { const root = document.createElement('div'); root.id = { menu: 'menus', dishes: 'proposals', shopping: 'shopping' }[route]; content.querySelector('.large-card').replaceWith(root); ({ menu: mountMenus, dishes: mountStudentCatalog, shopping: mountShopping })[route](root); }
      if (route === 'profile') {
        if (admin) content.querySelector('.page-heading').innerHTML = '<p class="eyebrow">QUẢN TRỊ</p><h1>Tài khoản quản trị</h1><p>Thông tin phiên đăng nhập và đăng xuất.</p>';
        const authentication = document.createElement('div'); authentication.id = 'authentication'; content.querySelector('.page-heading').after(authentication);
        const editor = content.querySelector('.profile-grid'); editor.className = ''; editor.id = 'profile-editor'; editor.textContent = 'Đang kiểm tra phiên đăng nhập…';
        authentication.addEventListener('mamplan-session', event => showProfile(editor, event.detail)); mountAuth(authentication);
      }
    }
    document.title = `MămPlan · ${active.label}`;
  }
  nav.querySelectorAll('a').forEach(link => { if (link.dataset.route === (route === 'statistics' ? 'home' : route)) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current'); });
  focusPage();
}
async function render() {
  const request = ++renderSequence;
  content.innerHTML = '<p role="status">Đang kiểm tra phiên đăng nhập…</p>';
  try {
    let session = null;
    try { session = await authRequest('me'); } catch (error) { if (error.status !== 401) throw error; }
    if (request !== renderSequence) return;
    setShell(session); display(window.location.hash.slice(2) || (session?.destination || (session ? 'profile' : 'home')), session);
  } catch (error) {
    if (request !== renderSequence) return;
    setShell(null, true); content.innerHTML = '<section class="card"><p role="alert"></p><button type="button" class="auth-secondary" id="retry-session">Thử lại</button></section>'; content.querySelector('p').textContent = error.message; content.querySelector('button').onclick = render;
  }
}
window.addEventListener('mamplan-auth-changed', event => {
  ++renderSequence;
  const { session, action } = event.detail; setShell(session);
  if (action === 'login' && session) { const destination = ['admin', 'home', 'profile'].includes(session.destination) ? session.destination : 'profile'; if (window.location.hash !== '#/' + destination) window.location.hash = '#/' + destination; }
  else if (action === 'login' && !document.querySelector('#account-email')) { render(); }
  else if (action === 'logout') { if (window.location.hash !== '#/profile') window.location.hash = '#/profile'; else render(); }
});
document.querySelector('#shell-logout').onclick = async event => {
  const target = event.currentTarget; target.disabled = true;
  try { await authRequest('logout', { method: 'POST', csrf: shellSession?.csrfToken }); setShell(null); if (window.location.hash === '#/profile') render(); else window.location.hash = '#/profile'; }
  catch (error) { document.querySelector('#shell-message').textContent = error.message; }
  finally { target.disabled = false; }
};
setShell(null, true);

async function checkConnection() {
  if (checking) return;
  checking = true;
  retry.disabled = true;
  retry.textContent = 'Đang thử…';
  try {
    await getHealth();
    alert.hidden = true;
  } catch {
    alert.hidden = false;
  } finally {
    checking = false;
    retry.disabled = false;
    retry.textContent = 'Thử lại';
  }
}

window.addEventListener('hashchange', render);
document.querySelector('.skip-link').addEventListener('click', (event) => {
  event.preventDefault();
  document.querySelector('#main-content').focus();
});
retry.addEventListener('click', checkConnection);
window.addEventListener('online', checkConnection);
render();
checkConnection();
