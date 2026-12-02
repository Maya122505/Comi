import { guestAuthentication } from './guest.js?v=20261130-fridge-labels-v1';
import { getHealth, authRequest, replaceRouteHash } from './api.js?v=20261202-tab-session-v1';
import { mountHome } from './home.js?v=20261202-tab-session-v1';
import { mountSystemReports } from './system-reports.js?v=20261202-tab-session-v1';
import { mountDishCatalog } from './dish-catalog.js?v=20261202-tab-session-v1';
import { mountIngredients } from './ingredients.js?v=20261202-tab-session-v1';
import { mountAuth } from './auth.js?v=20261202-tab-session-v1';
import { mountMenus } from './menus.js?v=20261202-tab-session-v1';
import { mountShopping } from './shopping.js?v=20261202-tab-session-v1';
import { mountStatistics } from './statistics.js?v=20261202-tab-session-v1';
import { mountStudentCatalog } from './student-catalog.js?v=20261202-tab-session-v1';
import { mountModeration } from './moderation.js?v=20261202-tab-session-v1';
import { mountHeaderNotifications } from './header-notifications.js?v=20261202-tab-session-v1';
import { showProfile } from './profile.js?v=20261202-tab-session-v1';
import { icon } from './icons.js?v=20261130-recipe-icons-v1';
import { mountAdminFeedback, mountFeedback } from './feedback.js?v=20261202-tab-session-v1';
import { navigation, views, initHomeFeatures } from './views.js?v=20261202-tab-session-v1';
import { enhanceSelect } from './custom-select.js?v=20261130-dropdown-label-fix-v1';
import { enhanceDatePicker } from './custom-datepicker.js?v=20261128-ux-audit';

export function autoEnhanceControls(root = document.body) {
  if (!root) return;
  root.querySelectorAll?.('select:not(.admin-visually-hidden-select):not(.custom-select-native)').forEach(enhanceSelect);
  root.querySelectorAll?.('input[type="date"]:not(.custom-datepicker-native)').forEach(enhanceDatePicker);
}

if (typeof MutationObserver !== 'undefined') {
  let timer;
  const domObserver = new MutationObserver(() => {
    clearTimeout(timer);
    timer = setTimeout(() => autoEnhanceControls(document.body), 50);
  });
  domObserver.observe(document.body, { childList: true, subtree: true });
}

const nav = document.querySelector('.main-nav');
const content = document.querySelector('#page-content');
const alert = document.querySelector('#connection-alert');
const retry = document.querySelector('#retry-connection');
let initialRender = true;
let checking = false;
let headerNotifications = null;

let shellSession = null;
let renderSequence = 0;
let renderedPage = null;
const adminNavigation = [
  { id: 'admin', label: 'Báo cáo', symbol: 'home' },
  { id: 'admin/proposals', label: 'Duyệt đề xuất', symbol: 'dishes' },
  { id: 'admin/dishes', label: 'Món ăn', symbol: 'dishes' },
  { id: 'admin/ingredients', label: 'Nguyên liệu', symbol: 'dishes' },
  { id: 'admin/feedback', label: 'Đánh giá', symbol: 'sparkle' },
];
const studentRoutes = new Set([...navigation.map(x => x.id), 'settings']);
function setShell(session, pending = false) {
  const previous = shellSession;
  shellSession = session;
  if (session && previous && previous.csrfToken === session.csrfToken
      && ['maTaiKhoan', 'vaiTro', 'hoTen', 'email'].every(key => previous.account[key] === session.account[key])) {
    document.querySelector('#account-popover').hidden = true;
    document.querySelector('#account-menu-toggle').setAttribute('aria-expanded', 'false');
    headerNotifications.onNavigate();
    return;
  }
  const admin = session?.account.vaiTro === 'QUAN_TRI_VIEN';
  document.body.dataset.role = pending ? 'pending' : !session ? 'guest' : admin ? 'admin' : 'student';
  nav.hidden = pending || !session;
  document.querySelector('.brand').href = admin ? '#/admin' : '#/home';
  document.querySelector('.brand').setAttribute('aria-label', admin ? 'Comi - Báo cáo quản trị' : 'Comi - Trang chủ');
  const brandSub = document.querySelector('.brand small');
  if (brandSub) brandSub.textContent = pending ? 'ĐANG KIỂM TRA PHIÊN' : !session ? 'BỮA CƠM SINH VIÊN' : admin ? 'QUẢN TRỊ VIÊN' : 'DÀNH CHO SINH VIÊN';
  document.querySelector('.preview-badge').textContent = admin ? 'Khu vực quản trị' : 'Bản xem trước';
  document.querySelector('.preview-note').hidden = Boolean(session) || pending;
  document.querySelector('#admin-account-link')?.remove();
  if (headerNotifications) {
    headerNotifications.dispose();
    headerNotifications = null;
  }
  const studentTools = document.querySelector('#student-account-tools');
  studentTools.replaceChildren();
  if (!session && !pending) studentTools.replaceChildren();
  if (session) {
    headerNotifications = mountHeaderNotifications(document.querySelector('#header-notifications'), session);
    const account = document.createElement('div');
    account.className = 'header-account-menu';
    const trigger = document.createElement('button');
    trigger.id = 'account-menu-toggle';
    trigger.className = 'account-avatar';
    trigger.type = 'button';
    trigger.setAttribute('aria-label', 'Thông tin cá nhân');
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-controls', 'account-popover');
    trigger.innerHTML = icon('profile');
    const popover = document.createElement('section');
    popover.id = 'account-popover';
    popover.className = 'account-popover';
    popover.hidden = true;
    popover.setAttribute('aria-labelledby', 'account-popover-title');
    const title = document.createElement('h2');
    title.id = 'account-popover-title';
    title.textContent = 'Tài khoản của bạn';
    const name = document.createElement('p');
    name.id = 'account-name';
    const nameLabel = document.createElement('span');
    nameLabel.className = 'account-detail-label';
    nameLabel.textContent = 'Họ và tên: ';
    name.append(nameLabel, session.account.hoTen);
    const email = document.createElement('p');
    email.id = 'account-email';
    const emailLabel = document.createElement('span');
    emailLabel.className = 'account-detail-label';
    emailLabel.textContent = 'Email: ';
    email.append(emailLabel, session.account.email);
    const profileLink = document.createElement('a');
    profileLink.href = admin ? '#/admin' : '#/settings';
    profileLink.innerHTML = `${icon(admin ? 'profile' : 'settings')}<span>${admin ? 'Khu vực quản trị' : 'Cài đặt'}</span>`;
    const details = document.createElement('div');
    details.className = 'account-popover-details';
    details.append(title, name, email);
    popover.append(details, profileLink);
    if (!admin) {
      const dishesLink = document.createElement('a');
      dishesLink.href = '#/dishes';
      dishesLink.innerHTML = `${icon('dishes')}<span>Món ăn &amp; Yêu thích</span>`;
      dishesLink.addEventListener('click', () => {
        popover.hidden = true;
        trigger.setAttribute('aria-expanded', 'false');
      });
      popover.append(dishesLink);
    }
    const logout = document.createElement('button');
    logout.id = 'logout-button';
    logout.className = 'auth-secondary header-logout';
    logout.type = 'button';
    logout.innerHTML = icon('logout');
    logout.setAttribute('aria-label', 'Đăng xuất');
    logout.title = 'Đăng xuất';
    account.append(trigger, popover);
    studentTools.append(account, logout);
    trigger.addEventListener('click', () => {
      popover.hidden = !popover.hidden;
      trigger.setAttribute('aria-expanded', String(!popover.hidden));
    });
    profileLink.addEventListener('click', () => {
      popover.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
    });
    logout.addEventListener('click', async () => {
      logout.disabled = true;
      try {
        await authRequest('logout', { method: 'POST', csrf: session.csrfToken });
        window.dispatchEvent(new CustomEvent('mamplan-auth-changed', { detail: { session: null, action: 'logout' } }));
      } catch (error) {
        document.querySelector('#shell-message').textContent = error.message;
      } finally {
        logout.disabled = false;
      }
    });
  }
  const items = admin ? adminNavigation : navigation;
  nav.setAttribute('aria-label', admin ? 'Điều hướng quản trị' : 'Điều hướng chính');
  nav.innerHTML = items.map(({ id, label, symbol }) => `<a href="#/${id}" data-route="${id}">${icon(symbol)}<span>${label}</span></a>`).join('');
  nav.querySelectorAll('a').forEach(link => {
    const raw = (window.location.hash || '').slice(2).split('?')[0];
    const target = raw === 'admin/reports' ? 'admin' : raw;
    if (link.dataset.route === target) link.setAttribute('aria-current', 'page');
  });

}
function focusPage() {
  if (!initialRender) { document.querySelector('#main-content').focus({ preventScroll: true }); window.scrollTo({ top: 0, behavior: 'instant' }); }
  initialRender = false;
}
function rememberPage(session) {
  const hash = window.location.hash || '#/home';
  const account = session.account.maTaiKhoan;
  const entry = history.state?.comiPage;
  if (entry?.hash !== hash || entry.account !== account) {
    const from = renderedPage?.account === account && renderedPage.hash !== hash
      ? renderedPage.hash : null;
    history.replaceState({ ...history.state, comiPage: { hash, account, from } }, '');
  }
  renderedPage = { hash, account };
}

function routeIsAvailable(hash, admin) {
  if (typeof hash !== 'string' || !hash.startsWith('#/')) return false;
  const route = hash.slice(2).split('?')[0];
  return admin
    ? route === 'admin/reports' || adminNavigation.some(item => item.id === route)
    : studentRoutes.has(route);
}

function installBackNavigation(session, route) {
  const admin = session.account.vaiTro === 'QUAN_TRI_VIEN';
  const currentHash = window.location.hash || `#/${route}`;
  const page = history.state?.comiPage;
  const from = page?.account === session.account.maTaiKhoan
    && page.hash === currentHash
    && page.from !== currentHash
    && routeIsAvailable(page.from, admin)
    ? page.from
    : null;
  const rootRoute = admin ? 'admin' : 'home';
  const isRoot = route === rootRoute || (admin && route === 'admin/reports');
  if (!from && isRoot) return;

  const fallback = admin ? '#/admin' : route === 'settings' ? '#/profile' : '#/home';
  let link = content.querySelector('.stats-back-btn, .admin-back-btn, .app-page-back');
  if (!link) {
    link = document.createElement('a');
    const heading = content.querySelector('h1');
    const titleRow = heading?.closest('.heading-title-group, .admin-title-row, .admin-moderation-header');
    if (titleRow) {
      titleRow.insertBefore(link, heading);
    } else if (heading) {
      const row = document.createElement('div');
      row.className = 'app-title-row';
      heading.replaceWith(row);
      row.append(link, heading);
    } else {
      content.prepend(link);
    }
  }

  const target = from || fallback;
  link.className = 'app-page-back';
  link.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 12H5m7 7-7-7 7-7"/></svg>';
  link.href = target;
  link.setAttribute('aria-label', 'Quay lại');
  link.removeAttribute('title');
  link.onclick = event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (from) {
      history.back();
      return;
    }
    history.replaceState(null, '', target);
    renderedPage = null;
    render();
  };
}

function replaceAppRoute(hash) {
  history.replaceState(null, '', hash);
  renderedPage = null;
  render();
}

function display(location, session) {
  let [route, query] = location.split('?', 2);
  const admin = session?.account.vaiTro === 'QUAN_TRI_VIEN';
  if (session && route === 'register') { history.replaceState(null, '', '#/profile'); route = 'profile'; }
  if (admin && studentRoutes.has(route)) { history.replaceState(null, '', '#/admin'); route = 'admin'; }
  if (session && route.startsWith('admin') && !admin) {
    rememberPage(session);
    content.innerHTML = '<section class="card not-found" id="role-denied"><h1>Không thể truy cập khu vực quản trị</h1><p>Chức năng này dành cho Quản trị viên.</p><a class="soft-link" href="#/profile">Đến Hồ sơ để đăng nhập</a></section>';
    installBackNavigation(session, route);
    document.title = 'Comi - Không có quyền truy cập'; focusPage(); return;
  }
  if (!session) {
    renderedPage = null;
    content.innerHTML = guestAuthentication();
    mountAuth(content.querySelector('#authentication'), { verifiedSession: session, initialMode: route === 'register' ? 'register' : 'login' });
    document.title = route === 'register' ? 'Comi - Đăng ký' : 'Comi - Đăng nhập';
    focusPage(); return;
  }
  const adminRoute = adminNavigation.find(x => x.id === route) || (route === 'admin/reports' ? { id: 'admin', label: 'Báo cáo' } : null);
  const active = admin ? adminRoute : navigation.find(x => x.id === route)
    ?? (route === 'settings' ? { id: 'settings', label: 'Cài đặt' } : null);
  if (!active) { rememberPage(session); content.innerHTML = `<section class="card not-found"><h1>Không tìm thấy trang</h1><a class="soft-link" href="#/${admin ? 'admin' : 'home'}">Về Trang chủ</a></section>`; document.title = 'Comi - Không tìm thấy trang'; }
  else {
    rememberPage(session);
    if (route === 'admin' || route === 'admin/reports') {
      content.innerHTML = '<div id="admin-dashboard"><div id="system-reports"></div></div>';
      mountSystemReports(content.querySelector('#system-reports'), session);
      document.title = 'Comi - Báo cáo';
    }
    else if (route === 'admin/dishes') { content.innerHTML = '<div id="dish-catalog"></div>'; mountDishCatalog(content.querySelector('#dish-catalog'), session); }
    else if (route === 'admin/ingredients') { content.innerHTML = '<div id="ingredients"></div>'; mountIngredients(content.querySelector('#ingredients'), session); }
    else if (route === 'admin/feedback') {
      content.innerHTML = `<div class="page-heading"><h1>Góp ý &amp; Đánh giá</h1></div>
        <section class="card feedback-admin">
          <p role="status"></p><ul class="feedback-list"></ul>
          <div class="feedback-pagination">
            <button type="button" class="auth-secondary" data-feedback-prev>Trang trước</button>
            <button type="button" class="auth-secondary" data-feedback-next>Trang sau</button>
          </div>
        </section>`;
      mountAdminFeedback(content.querySelector('.feedback-admin'));
    }
    else if (route === 'admin/proposals') {
      content.innerHTML = `<header class="admin-moderation-header"><a class="soft-link admin-back-btn" href="#/admin" aria-label="Quay lại">${icon('arrow')}</a><h1>Duyệt đề xuất món ăn</h1></header><div id="moderation"></div>`;
      mountModeration(content.querySelector('#moderation'), session);
    }
    else {
      content.innerHTML = route === 'statistics' ? `
        <div class="page-heading statistics-page-heading">
          <div class="heading-title-group">
            <a class="stats-back-btn" href="#/home" aria-label="Quay lại" title="Quay lại">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M19 12H5M12 19l-7-7 7-7"/>
              </svg>
            </a>
            <h1>Thống kê chi tiêu</h1>
          </div>
        </div>
        <div id="statistics"></div>
      ` : views[route]();
      if (route === 'home') {
        mountHome(content, session);
        initHomeFeatures(content, session);
      }
      if (route === 'pantry') {
        initHomeFeatures(content, session, new URLSearchParams(query));
      }
      if (route === 'settings') {
        mountFeedback(content.querySelector('#app-feedback-form'), session);
      }
      if (route === 'statistics') {
        mountStatistics(content.querySelector('#statistics'), session);
      }
      if (route === 'menu' || route === 'dishes' || route === 'shopping') { const root = document.createElement('div'); root.id = { menu: 'menus', dishes: 'proposals', shopping: 'shopping' }[route]; content.querySelector('.large-card').replaceWith(root); if (route === 'shopping') mountShopping(root, new URLSearchParams(query), session); else if (route === 'dishes') mountStudentCatalog(root, new URLSearchParams(query), session); else mountMenus(root, '', '', new URLSearchParams(query), session); }
      if (route === 'profile') {
        const authentication = document.createElement('div'); authentication.id = 'authentication'; content.querySelector('.page-heading').after(authentication);
        const editor = content.querySelector('.profile-grid'); editor.className = ''; editor.id = 'profile-editor'; editor.textContent = 'Đang kiểm tra phiên đăng nhập…';
        authentication.addEventListener('mamplan-session', event => showProfile(editor, event.detail)); mountAuth(authentication, { verifiedSession: session });
      }
    }
    document.title = `Comi - ${active.label}`;
  }
  installBackNavigation(session, route);
  const activeNavRoute = route === 'admin/reports' ? 'admin' : route;
  nav.querySelectorAll('a').forEach(link => { if (link.dataset.route === activeNavRoute) link.setAttribute('aria-current', 'page'); else link.removeAttribute('aria-current'); });
  autoEnhanceControls(content);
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
  if (action === 'login' && session) { const destination = ['admin', 'home', 'profile'].includes(session.destination) ? session.destination : 'profile'; replaceAppRoute('#/' + destination); }
  else if (action === 'login' && !document.querySelector('#account-email')) { render(); }
  else if (action === 'logout') { replaceAppRoute('#/profile'); }
});
document.querySelector('#shell-logout').onclick = async event => {
  const target = event.currentTarget; target.disabled = true;
  try { await authRequest('logout', { method: 'POST', csrf: shellSession?.csrfToken }); setShell(null); replaceAppRoute('#/profile'); }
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

window.addEventListener('comi-session-invalidated', render);
window.addEventListener('hashchange', render);
document.addEventListener('click', event => {
  const account = document.querySelector('.header-account-menu');
  if (!account || account.contains(event.target)) return;
  const popover = account.querySelector('#account-popover');
  const trigger = account.querySelector('#account-menu-toggle');
  popover.hidden = true;
  trigger.setAttribute('aria-expanded', 'false');
});
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  const account = document.querySelector('.header-account-menu');
  if (!account) return;
  const popover = account.querySelector('#account-popover');
  const trigger = account.querySelector('#account-menu-toggle');
  if (popover.hidden) return;
  popover.hidden = true;
  trigger.setAttribute('aria-expanded', 'false');
  trigger.focus();
});
document.querySelector('.skip-link').addEventListener('click', (event) => {
  event.preventDefault();
  document.querySelector('#main-content').focus();
});
retry.addEventListener('click', checkConnection);
window.addEventListener('online', checkConnection);
render();
checkConnection();
