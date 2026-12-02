import { profileRequest } from './api.js?v=20261130-back-navigation-v1';
import { arrangeDialog, renderRecipeContent } from './student-dialog.js?v=20261130-recipe-icons-v1';

export function mealDiet(meal) {
  const kinds = new Set(meal.dishes.filter(d=>!d.isRice).map(d => d.loaiChayMan));
  return kinds.size > 1 ? 'Chay và mặn' : kinds.has('CHAY') ? 'Chay' : 'Mặn';
}

export function inferDayDiet(dayMeals, dateStr, profile) {
  const dishes = (dayMeals || []).flatMap(m => m.dishes || []).filter(d => !d.isRice);
  if (dishes.length) {
    const kinds = new Set(dishes.map(d => d.loaiChayMan));
    return kinds.size > 1 ? 'Chay và mặn' : kinds.has('CHAY') ? 'Chay' : 'Mặn';
  }
  if (!profile?.cheDoAn) return null;
  if (profile.cheDoAn === 'CHAY_TRUONG') return 'Chay';
  if (profile.cheDoAn === 'CHAY_LINH_HOAT') {
    return (profile.ngayAnChay || []).includes(dateStr) ? 'Chay' : 'Mặn';
  }
  return 'Mặn';
}

export function showMealRecipe(root, meal, dish) {
    const dialog = document.createElement('dialog'); dialog.className = 'profile-dialog recipe-dialog';
    dialog.innerHTML = '<h2>Chi tiết công thức</h2><div class="recipe-body" role="status"></div><button type="button" class="auth-secondary">Đóng</button>';
    dialog.setAttribute('aria-label', 'Chi tiết công thức'); root.append(dialog);
    dialog.querySelector('button').onclick = () => dialog.close(); dialog.onclose = () => dialog.remove(); arrangeDialog(dialog, { size: 'wide' }); dialog.showModal();
    const body = dialog.querySelector('.recipe-body');
    for (const one of [dish]) {
      const part = document.createElement('section'); part.className = 'meal-recipe-part'; body.append(part);
      async function fetchRecipe() {
        part.textContent = `Đang tải công thức ${one.tenMon}…`;
        try {
          const recipe = await profileRequest(`/meals/${meal.maBuaAn}/recipes/${one.maPhienBan}`); if (!dialog.isConnected) return;
          renderRecipeContent(part, recipe);
        } catch {
          if (!dialog.isConnected) return;
          const message = document.createElement('p'); message.setAttribute('role', 'alert'); message.textContent = `Chưa thể tải công thức ${one.tenMon}. Vui lòng thử lại.`;
          const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại'; retry.onclick = fetchRecipe; part.replaceChildren(message, retry);
        }
      }
      fetchRecipe();
    }
  }
