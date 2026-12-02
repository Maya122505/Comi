import { profileRequest } from './api.js?v=20261130-back-navigation-v1';
import { getDishPhoto } from './dish-images.js?v=20261125-real-photos-v96';

const formatVnd = (v) => {
  const n = Math.round(Number(v || 0));
  return `${new Intl.NumberFormat('vi-VN').format(n > 0 ? n : 0)} VNĐ`;
};

export async function showMealSwapModal(root, meal, dish, session, onSwapped) {
  if (!session?.csrfToken || !meal?.maBuaAn || !dish?.maPhienBan) return;
  return openDishPickerModal(root, {
    eyebrow: 'Đổi món ăn',
    title: `Thay cho: ${dish.tenMon}`,
    fetchUrl: `/meals/${meal.maBuaAn}/dishes/${dish.maPhienBan}/alternatives`,
    onPick: async (alt) => {
      await profileRequest(`/meals/${meal.maBuaAn}/dishes/${dish.maPhienBan}/swap`, {
        method: 'POST',
        body: { maPhienBan: alt.maPhienBan },
        csrf: session.csrfToken,
      });
    },
    onDone: onSwapped,
  });
}

export async function showAddMealDishModal(root, planId, date, kind, label, session, onAdded) {
  if (!session?.csrfToken || !planId) return;
  return openDishPickerModal(root, {
    eyebrow: 'Thêm món tự nấu',
    title: `Chọn món cho bữa ${label.toLocaleLowerCase('vi-VN')}`,
    fetchUrl: `/plans/${planId}/eligible-dishes?ngayAn=${encodeURIComponent(date)}&loaiBua=${encodeURIComponent(kind)}`,
    onPick: async (alt) => {
      await profileRequest(`/plans/${planId}/meals/add-dish`, {
        method: 'POST',
        body: { ngayAn: date, loaiBua: kind, maPhienBan: alt.maPhienBan },
        csrf: session.csrfToken,
      });
    },
    onDone: onAdded,
  });
}

async function openDishPickerModal(root, { eyebrow, title, fetchUrl, onPick, onDone }) {
  document.querySelector('#meal-swap-dialog')?.remove();
  const dialog = document.createElement('dialog');
  dialog.id = 'meal-swap-dialog';
  dialog.className = 'meal-recipe-dialog meal-swap-dialog';
  dialog.innerHTML = `
    <div class="meal-recipe-head">
      <div>
        <p class="eyebrow"></p>
        <h3></h3>
      </div>
      <button type="button" class="auth-secondary meal-swap-close">Đóng</button>
    </div>
    <input type="search" class="meal-swap-search" placeholder="Tìm nhanh tên món…" aria-label="Tìm món">
    <div class="meal-swap-status" role="status">Đang tìm món phù hợp…</div>
    <div class="meal-swap-list"></div>
  `;
  dialog.querySelector('.eyebrow').textContent = eyebrow;
  dialog.querySelector('h3').textContent = title;
  const close = () => {
    dialog.close();
    dialog.remove();
  };
  dialog.querySelector('.meal-swap-close').onclick = close;
  dialog.addEventListener('cancel', (e) => {
    e.preventDefault();
    close();
  });
  dialog.addEventListener('click', (e) => {
    if (e.target === dialog) close();
  });
  (root.closest('main') || document.body).append(dialog);
  dialog.showModal();

  const statusEl = dialog.querySelector('.meal-swap-status');
  const listEl = dialog.querySelector('.meal-swap-list');
  const searchEl = dialog.querySelector('.meal-swap-search');

  let items = [];
  const renderList = () => {
    const q = searchEl.value.trim().toLocaleLowerCase('vi-VN');
    const filtered = q ? items.filter((x) => x.tenMon.toLocaleLowerCase('vi-VN').includes(q)) : items;
    listEl.replaceChildren();
    if (!filtered.length) {
      statusEl.hidden = false;
      statusEl.textContent = items.length ? 'Không có món khớp từ khóa.' : 'Không có món phù hợp hồ sơ hiện tại.';
      return;
    }
    statusEl.hidden = true;
    for (const alt of filtered) {
      const row = document.createElement('div');
      row.className = 'meal-swap-item';
      const img = document.createElement('img');
      img.className = 'menu-dish-photo';
      img.src = alt.duongDanAnh || getDishPhoto(alt.tenMon, alt.loaiChayMan, alt.loaiMon);
      img.alt = alt.tenMon;
      img.loading = 'lazy';
      const info = document.createElement('div');
      info.className = 'meal-swap-info';
      const name = document.createElement('strong');
      name.textContent = alt.tenMon;
      const meta = document.createElement('span');
      const dietLabel = alt.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn';
      meta.textContent = `${dietLabel} - ~${formatVnd(alt.cost)}`;
      info.append(name, meta);
      const chooseBtn = document.createElement('button');
      chooseBtn.type = 'button';
      chooseBtn.className = 'auth-primary meal-swap-pick';
      chooseBtn.textContent = 'Chọn món';
      chooseBtn.onclick = async () => {
        chooseBtn.disabled = true;
        chooseBtn.textContent = 'Đang lưu…';
        try {
          await onPick(alt);
          close();
          if (onDone) await onDone();
        } catch (err) {
          chooseBtn.disabled = false;
          chooseBtn.textContent = 'Chọn món';
          statusEl.hidden = false;
          statusEl.textContent = err.message || 'Không lưu được món.';
        }
      };
      row.append(img, info, chooseBtn);
      listEl.append(row);
    }
  };

  searchEl.oninput = renderList;

  try {
    const res = await profileRequest(fetchUrl);
    items = res.items || [];
    renderList();
  } catch (err) {
    statusEl.hidden = false;
    statusEl.textContent = err.message || 'Không tải được danh sách món.';
  }
}
