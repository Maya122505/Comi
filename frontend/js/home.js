import { profileRequest } from './api.js';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const money = value => new Intl.NumberFormat('vi-VN').format(BigInt(String(value).split('.')[0])) + ' VNĐ / tuần';

export async function mountHome(root, session) {
  const budget = root.querySelector('#home-budget'), budgetStatus = root.querySelector('#home-budget-status'), todayRoot = root.querySelector('#home-today');
  if (!session) { budget.textContent = 'Đăng nhập để xem'; budgetStatus.textContent = 'Ngân sách từ hồ sơ ăn uống của bạn.'; todayRoot.textContent = 'Đăng nhập tại Hồ sơ để xem thực đơn đã xác nhận.'; return; }
  async function loadBudget() {
    budget.textContent = 'Đang tải…'; budgetStatus.replaceChildren();
    try {
      const profile = await profileRequest('/profile'); if (!root.isConnected) return;
      budget.textContent = profile.nganSachTuan == null ? 'Chưa thiết lập' : money(profile.nganSachTuan);
      budgetStatus.textContent = 'Ngân sách hiện tại trong Hồ sơ; dự toán thực đơn đã xác nhận được giữ riêng.';
    } catch (error) {
      if (!root.isConnected) return; budget.textContent = 'Chưa tải được ngân sách'; budgetStatus.textContent = error.message;
      const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại ngân sách'; retry.onclick = loadBudget; budgetStatus.append(retry);
    }
  }
  async function loadToday() {
    todayRoot.textContent = 'Đang tải thực đơn hôm nay…';
    const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
    try {
      const week = await profileRequest('/menus/week?start=' + today); if (!root.isConnected) return;
      todayRoot.replaceChildren();
      if (!week.plan) { todayRoot.textContent = 'Bạn chưa có thực đơn cho tuần này.'; return; }
      const day = week.days.find(x => x.date === today);
      if (!day) throw new Error('Không tìm thấy ngày hiện tại trong thực đơn.');
      for (const [kind, label] of Object.entries(meals)) {
        const meal = day.meals.find(x => x.loaiBua === kind), section = document.createElement('section'), heading = document.createElement('h3'); heading.textContent = label; section.append(heading);
        const text = document.createElement('p'); text.textContent = meal ? meal.dishes.map(d => `${d.tenMon} (${d.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn'})`).join(', ') : 'Không tự nấu theo kế hoạch'; section.append(text);
        if (meal) { const cooked = document.createElement('p'); cooked.textContent = meal.daNau ? 'Đã nấu' : 'Chưa đánh dấu đã nấu'; section.append(cooked); }
        todayRoot.append(section);
      }
    } catch (error) {
      if (!root.isConnected) return; todayRoot.textContent = 'Chưa thể tải thực đơn hôm nay. ' + error.message;
      const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại thực đơn'; retry.onclick = loadToday; todayRoot.append(retry);
    }
  }
  await Promise.allSettled([loadBudget(), loadToday()]);
}
