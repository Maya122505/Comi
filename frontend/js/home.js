import { icon } from './icons.js?v=20261128-meal-icons';
import { showMealRecipe, mealDiet, inferDayDiet } from './meal-recipe.js?v=20261130-recipe-icons-v1';
import { showMealSwapModal, showAddMealDishModal } from './meal-swap.js?v=20261125-dish-constraints-v88';
import { saveEatOutWithConfirm } from './eatout-confirm.js?v=20261125-eatout-popup-v57';
import { profileRequest } from './api.js';
import { getDishPhoto } from './dish-images.js?v=20261125-real-photos-v96';
const meals = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
const ceil1000 = value => {
  if (value === null || value === undefined || value === '') return 0n;
  try {
    const [whole, frac] = String(value).split('.');
    let raw = BigInt(whole || '0');
    if (frac && /[1-9]/.test(frac)) raw += 1n;
    if (raw <= 0n) return 0n;
    return ((raw + 999n) / 1000n) * 1000n;
  } catch {
    return 0n;
  }
};
const money = value => `${new Intl.NumberFormat('vi-VN').format(ceil1000(value))} VNĐ`;

export async function mountHome(root, session) {
  const menuAction = root.querySelector('#home-menu-action');
  function showMenuAction(hasPlan) {
    const label = hasPlan ? 'Xem thực đơn tuần' : 'Lập thực đơn tuần';
    menuAction.innerHTML = `<span>${label}</span> ${icon('arrow')}`;
    menuAction.setAttribute('aria-label', label);
    menuAction.classList.toggle('home-plan-create', !hasPlan);
    menuAction.hidden = false;
  }
  const daily = root.querySelector('#home-daily-budget');
  const budget = root.querySelector('#home-budget'), budgetStatus = root.querySelector('#home-budget-status'), todayRoot = root.querySelector('#home-today');
  if (!session) {
    if (daily) daily.textContent = 'Đăng nhập để xem';
    if (budget) budget.textContent = 'Đăng nhập để xem';
    if (budgetStatus) budgetStatus.textContent = '';
    todayRoot.textContent = 'Đăng nhập tại Hồ sơ để xem thực đơn đã xác nhận.';
    return;
  }

  let cachedDailyBudget = null;
  let cachedTodayCost = null;
  let weekEatOutMeals = [];
  let favSet = new Set();
  profileRequest('/favorites').then(res => { if (Array.isArray(res?.favorites)) favSet = new Set(res.favorites); }).catch(() => {});

  function updateBudgetStatusAndBadge() {
    const todayCostEl = root.querySelector('#home-today-cost');
    const todayBadgeEl = root.querySelector('#home-today-badge');
    if (cachedTodayCost !== null) {
      if (todayCostEl) todayCostEl.textContent = money(cachedTodayCost);
      if (todayBadgeEl) {
        if (cachedDailyBudget !== null && cachedDailyBudget > 0n) {
          const dispToday = ceil1000(cachedTodayCost);
          const dispBudget = ceil1000(cachedDailyBudget);
          todayBadgeEl.hidden = false;
          if (dispToday <= dispBudget) {
            todayBadgeEl.className = 'home-budget-badge is-safe';
            const remaining = dispBudget - dispToday;
            todayBadgeEl.textContent = remaining > 0n ? `Còn dư ${money(remaining)}` : 'Vừa khít hạn mức';
          } else {
            todayBadgeEl.className = 'home-budget-badge is-warn';
            const over = dispToday - dispBudget;
            todayBadgeEl.textContent = `Vượt hạn mức ${money(over)}`;
          }
        } else {
          todayBadgeEl.hidden = true;
        }
      }
    } else {
      if (todayCostEl) todayCostEl.textContent = '—';
      if (todayBadgeEl) todayBadgeEl.hidden = true;
    }
  }

  let cachedProfile = null;
  function updateGuideBanner(week) {
    const banner = root.querySelector('#home-guide-banner');
    if (!banner || !cachedProfile) return;
    const budgetPanel = root.querySelector('.home-budget-panel');
    if (budgetPanel) budgetPanel.hidden = !cachedProfile.complete;
    if (week?.plan) {
      banner.hidden = true;
      return;
    }
    banner.hidden = false;
    banner.innerHTML = `
      <div class="guide-banner-body">
        <div class="guide-banner-text">
          <h3>Lập thực đơn tuần này</h3>
          <p>${cachedProfile.complete
            ? 'Xem các món phù hợp với ngân sách bạn đã đặt.'
            : 'Chọn ngân sách và dụng cụ đang có để xem các món phù hợp.'}</p>
        </div>
        <div class="guide-banner-actions">
          <a class="auth-primary guide-cta" href="#/menu?open=plan">Lập thực đơn tuần này ${icon('arrow')}</a>
        </div>
      </div>
    `;
  }
  async function loadBudget() {
    if (!budget || !daily) return;
    budget.textContent = 'Đang tải…'; daily.textContent = 'Đang tải…';
    if (budgetStatus) budgetStatus.replaceChildren();
    try {
      const profile = await profileRequest('/profile'); if (!root.isConnected) return;
      cachedProfile = profile;
      budget.textContent = profile.nganSachTuan == null ? 'Chưa thiết lập' : money(profile.nganSachTuan);
      if (profile.nganSachTuan != null) {
        const weeklyRaw = BigInt(profile.nganSachTuan.split('.')[0]);
        const eatoutTotal = weekEatOutMeals.reduce((sum, item) => sum + BigInt(String(item.chiPhi || 0).split('.')[0]), 0n);
        const remainingWeekly = weeklyRaw > eatoutTotal ? weeklyRaw - eatoutTotal : 0n;
        cachedDailyBudget = remainingWeekly / 7n;
        daily.textContent = money(cachedDailyBudget.toString());
        if (budgetStatus && eatoutTotal === 0n) {
          budgetStatus.textContent = `Mức mỗi ngày áp dụng cho tất cả các bữa tự nấu của ${profile.soNguoiAn || 1} người.`;
        }
      } else {
        cachedDailyBudget = null;
        daily.textContent = 'Chưa thiết lập';
        if (budgetStatus) budgetStatus.textContent = 'Cấu hình ngân sách để xem mức tiền dành cho mỗi ngày.';
      }
      updateBudgetStatusAndBadge();
      root.querySelector('.home-savings-banner')?.remove();
    } catch (error) {
      if (!root.isConnected) return; daily.textContent = '—'; budget.textContent = 'Chưa tải được ngân sách';
      if (budgetStatus) {
        budgetStatus.textContent = error.message;
        const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại ngân sách'; retry.onclick = loadBudget; budgetStatus.append(retry);
      }
    }
  }
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  async function loadToday() {
    menuAction.hidden = true;
    todayRoot.textContent = 'Đang tải thực đơn hôm nay…';
    try {
      const [week, prof] = await Promise.all([
        profileRequest('/menus/week?start=' + today),
        cachedProfile ? Promise.resolve(cachedProfile) : profileRequest('/profile').catch(() => null),
      ]);
      if (!root.isConnected) return;
      if (prof) cachedProfile = prof;
      weekEatOutMeals = week.eatOutMeals || [];
      updateGuideBanner(week);
      todayRoot.replaceChildren();
      if (!week.plan) {
        cachedTodayCost = null;
        updateBudgetStatusAndBadge();
        menuAction.hidden = true;
        const emptyWrap = document.createElement('div');
        emptyWrap.className = 'home-empty-plan';

        const showcase = document.createElement('div');
        showcase.className = 'home-dish-showcase';
        const showcaseTitle = document.createElement('h3');
        showcaseTitle.className = 'home-showcase-heading';
        showcaseTitle.innerHTML = '<span>Gợi ý món ngon sinh viên</span>';
        showcase.append(showcaseTitle);

        const grid = document.createElement('div');
        grid.className = 'home-showcase-grid';

        const sampleDishes = [
          { name: 'Thịt vai kho tiêu', img: '/assets/dishes/thit-kho-tieu.jpg' },
          { name: 'Đậu phụ sốt cà chua', img: '/assets/dishes/dau-sot-ca.jpg' },
          { name: 'Khổ qua xào trứng', img: '/assets/dishes/kho-qua-xao-trung.jpg' },
          { name: 'Bắp cải luộc chấm nước tương', img: '/assets/dishes/bap-cai-luoc.jpg' }
        ];

        for (const dish of sampleDishes) {
          const card = document.createElement('div');
          card.className = 'home-showcase-card';
          card.innerHTML = `
            <div class="home-showcase-img-wrap">
              <img src="${dish.img}" alt="${dish.name}" class="home-showcase-img" loading="lazy">
            </div>
            <div class="home-showcase-info">
              <strong>${dish.name}</strong>
            </div>
          `;
          grid.append(card);
        }
        showcase.append(grid);

        const guideVisible = !root.querySelector('#home-guide-banner')?.hidden;
        if (guideVisible) {
          emptyWrap.append(showcase);
        } else {
          const intro = document.createElement('div');
          intro.className = 'home-empty-intro';
          intro.innerHTML = `
            <div class="home-empty-text">
              <h3 class="home-empty-message">Bạn chưa có thực đơn cho tuần này</h3>
              <p class="home-empty-sub">Lên thực đơn để Comi tự động cân đối dinh dưỡng và chuẩn bị danh sách đi chợ tiết kiệm nhất cho bạn!</p>
            </div>
            <a href="#/menu?open=plan" class="auth-primary home-empty-create-btn">Tạo thực đơn tuần mới ${icon('arrow')}</a>
          `;
          emptyWrap.append(showcase, intro);
        }
        todayRoot.replaceChildren(emptyWrap);
        return;
      }
      const day = week.days.find(x => x.date === today);
      if (!day) throw new Error('Không tìm thấy ngày hiện tại trong thực đơn.');
      showMenuAction(true);

      const calcTodayCost = () => {
        const selfCook = day.meals.flatMap(m => m.dishes).reduce((sum, d) => sum + BigInt(String(d.chiPhiChot || 0).split('.')[0]), 0n);
        let eatOut = 0n;
        for (const k of ['SANG', 'TRUA', 'TOI']) {
          if (!day.meals.find(x => x.loaiBua === k)) {
            const dbEat = weekEatOutMeals.find(e => e.ngayAn === today && e.loaiBua === k);
            if (dbEat) eatOut += BigInt(String(dbEat.chiPhi || 0).split('.')[0]);
          }
        }
        return selfCook + eatOut;
      };
      cachedTodayCost = calcTodayCost();
      updateBudgetStatusAndBadge();

      const dishTypeLabels = {
        CANH: 'Món canh',
        KHO: 'Món kho',
        XAO: 'Món xào',
        CHIEN_RAN: 'Chiên/rán',
        LUOC_HAP: 'Luộc/hấp',
        MON_NUOC: 'Món nước',
        MON_TINH_BOT: 'Cơm/bún/mì',
        KHAC: 'Món ăn kèm'
      };

      for (const [kind, label] of Object.entries(meals)) {
        const meal = day.meals.find(x => x.loaiBua === kind);
        const section = document.createElement('section');
        section.className = 'home-meal-row';

        const heading = document.createElement('h3');
        const titleGroup = document.createElement('span');
        titleGroup.className = 'home-meal-title-group';
        titleGroup.innerHTML = `${icon(kind === 'TOI' ? 'moon' : 'sun')}<span>Bữa ${label.toLocaleLowerCase('vi-VN')}</span>`;
        heading.append(titleGroup);
        section.append(heading);

        const detail = document.createElement('div');
        detail.className = 'home-meal-detail';

        if (meal) {
          const dietText = day.dayDiet === 'CHAY' ? 'Chay' : day.dayDiet === 'MAN' ? 'Mặn' : mealDiet(meal);
          const dietCls = dietText === 'Chay' ? 'is-chay' : dietText === 'Mặn' ? 'is-man' : 'is-mixed';
          const diet = document.createElement('span');
          diet.className = `meal-diet ${dietCls}`;
          diet.textContent = dietText;
          heading.append(diet);
          if (session?.csrfToken) {
            const skipOnlyBtn = document.createElement('button');
            skipOnlyBtn.type = 'button';
            skipOnlyBtn.className = 'meal-skip-link';
            skipOnlyBtn.textContent = 'Không nấu';
            skipOnlyBtn.title = 'Hủy nấu bữa này (có thể bỏ bữa hoặc nhập ăn ngoài)';
            skipOnlyBtn.onclick = async () => {
              skipOnlyBtn.disabled = true;
              skipOnlyBtn.textContent = 'Đang hủy…';
              try {
                await profileRequest(`/meals/${meal.maBuaAn}/skip`, { method: 'POST', csrf: session.csrfToken });
                await loadToday();
                await loadBudget();
              } catch (err) {
                skipOnlyBtn.disabled = false;
                skipOnlyBtn.textContent = 'Không nấu';
              }
            };
            heading.append(skipOnlyBtn);
          }

          if (meal.dishes && meal.dishes.length > 0) {
            for (const dish of meal.dishes) {
              const row = document.createElement('div');
              row.className = 'home-dish';

              const img = document.createElement('img');
              img.className = 'home-dish-photo';
              img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
              img.alt = dish.tenMon;
              img.loading = 'lazy';

              const info = document.createElement('div');
              info.className = 'home-dish-info';

              const name = document.createElement('strong');
              name.className = 'home-dish-name';
              name.textContent = dish.tenMon;

              const title = document.createElement('div');
              title.className = 'home-dish-title';
              title.append(name);

              const actions = document.createElement('div');
              actions.className = 'meal-dish-actions';
              if (session?.csrfToken && dish.maPhienBan && !meal.daNau) {
                const swapBtn = document.createElement('button');
                swapBtn.type = 'button';
                swapBtn.className = 'meal-swap-btn';
                swapBtn.classList.add('meal-icon-action');
                swapBtn.title = 'Đổi món';
                swapBtn.innerHTML = `<span class="meal-action-label">Đổi món</span>${icon('repeat', 'meal-action-icon')}`;
                swapBtn.setAttribute('aria-label', `Đổi món khác thay cho ${dish.tenMon}`);
                swapBtn.onclick = (e) => {
                  e.stopPropagation();
                  showMealSwapModal(root, meal, dish, session, async () => {
                    await loadToday();
                    await loadBudget();
                  });
                };
                actions.append(swapBtn);
                if (meal.dishes.length > 1) {
                  const removeBtn = document.createElement('button');
                  removeBtn.type = 'button';
                  removeBtn.className = 'meal-remove-btn';
                  removeBtn.classList.add('meal-icon-action');
                  removeBtn.title = 'Bỏ món';
                  removeBtn.innerHTML = `<span class="meal-action-label">Bỏ món</span>${icon('trash', 'meal-action-icon')}`;
                  removeBtn.setAttribute('aria-label', `Bỏ ${dish.tenMon} khỏi bữa`);
                  removeBtn.onclick = async (e) => {
                    e.stopPropagation();
                    removeBtn.disabled = true;
                    try {
                      await profileRequest(`/meals/${meal.maBuaAn}/dishes/${dish.maPhienBan}`, { method: 'DELETE', csrf: session.csrfToken });
                      await loadToday();
                      await loadBudget();
                    } catch {
                      removeBtn.disabled = false;
                    }
                  };
                  actions.append(removeBtn);
                }
              }
              const button = document.createElement('button');
              button.type = 'button';
              button.className = 'auth-secondary home-dish-btn';
              button.classList.add('meal-icon-action');
              button.title = 'Công thức';
              button.setAttribute('aria-label', `Xem công thức: ${dish.tenMon}`);
              button.innerHTML = `<span class="meal-action-label">Công thức</span> ${icon('arrow', 'meal-action-label')} ${icon('book', 'meal-action-icon')}`;
              button.setAttribute('aria-label', `Xem công thức: ${dish.tenMon}`);
              button.onclick = (e) => {
                e.stopPropagation();
                showMealRecipe(root, meal, dish);
              };
              actions.append(button);
              if (session?.csrfToken && dish.maMon) {
                const favBtn = document.createElement('button');
                favBtn.type = 'button';
                const isFav = favSet.has(dish.maMon);
                favBtn.className = 'dish-fav-inline' + (isFav ? ' is-fav' : '');
                favBtn.textContent = isFav ? '♥' : '♡';
                favBtn.setAttribute('aria-pressed', String(isFav));
                favBtn.setAttribute('aria-label', isFav ? `Bỏ yêu thích ${dish.tenMon}` : `Yêu thích ${dish.tenMon}`);
                favBtn.onclick = async (e) => {
                  e.stopPropagation();
                  favBtn.disabled = true;
                  try {
                    const res = await profileRequest(`/favorites/${dish.maMon}/toggle`, { method: 'POST', csrf: session.csrfToken });
                    favSet = new Set(res.favorites || []);
                    const nowFav = favSet.has(dish.maMon);
                    favBtn.classList.toggle('is-fav', nowFav);
                    favBtn.textContent = nowFav ? '♥' : '♡';
                    favBtn.setAttribute('aria-pressed', String(nowFav));
                  } catch { /* ignore */ } finally {
                    favBtn.disabled = false;
                  }
                };
                actions.append(favBtn);
              }
              const rawDishCost = Number(dish.chiPhiChot ?? dish.giaDuKien ?? 0);
              if (rawDishCost > 0) {
                const costSpan = document.createElement('span');
                costSpan.className = 'meal-dish-cost';
                costSpan.textContent = money(rawDishCost);
                title.append(costSpan);
              }

              info.append(title, actions);
              row.append(img, info);
              row.onclick = () => showMealRecipe(root, meal, dish);
              detail.append(row);
            }
          } else {
            const text = document.createElement('p');
            text.className = 'home-meal-empty';
            text.textContent = 'Không tự nấu';
            detail.append(text);
          }
        } else {
          const dbReused = (week.reusedMeals || []).find(r => r.ngayAn === today && r.loaiBua === kind);
          const srcRef = dbReused ? { date: dbReused.sourceDate, kind: dbReused.sourceKind } : null;
          const srcDayObj = srcRef ? week.days.find(d => d.date === srcRef.date) : null;
          const srcMeal = srcDayObj ? srcDayObj.meals.find(m => m.loaiBua === srcRef.kind) : null;
          if (srcMeal?.dishes?.length) {
            const reuseBadge = document.createElement('span');
            reuseBadge.className = 'meal-diet is-mixed';
            reuseBadge.textContent = `Ghép bữa từ ${meals[srcRef.kind]} ${srcRef.date.slice(8, 10)}/${srcRef.date.slice(5, 7)}`;
            heading.append(reuseBadge);
            for (const dish of srcMeal.dishes) {
              const row = document.createElement('div');
              row.className = 'home-dish home-dish-reused';
              const img = document.createElement('img');
              img.className = 'home-dish-photo';
              img.src = dish.duongDanAnh || getDishPhoto(dish.tenMon, dish.loaiChayMan, dish.loaiMon);
              img.alt = dish.tenMon; img.loading = 'lazy';
              const info = document.createElement('div');
              info.className = 'home-dish-info';
              const name = document.createElement('strong');
              name.className = 'home-dish-name';
              name.textContent = dish.tenMon;
              info.append(name);
              const button = document.createElement('button');
              button.type = 'button'; button.className = 'auth-secondary home-dish-btn';
              button.classList.add('meal-icon-action');
              button.title = 'Công thức';
              button.setAttribute('aria-label', `Xem công thức: ${dish.tenMon}`);
              button.innerHTML = `<span class="meal-action-label">Công thức</span> ${icon('arrow', 'meal-action-label')} ${icon('book', 'meal-action-icon')}`;
              button.onclick = (e) => { e.stopPropagation(); showMealRecipe(root, srcMeal, dish); };
              row.append(img, info, button);
              row.onclick = () => showMealRecipe(root, srcMeal, dish);
              detail.append(row);
            }
          } else {
            const dbEat = weekEatOutMeals.find(e => e.ngayAn === today && e.loaiBua === kind);
            const isEatout = Boolean(dbEat);
            const eatCost = dbEat ? String(dbEat.chiPhi).split('.')[0] : '';
            const eatNote = dbEat?.ghiChu || '';
            const dayDietText = day.dayDiet === 'CHAY' ? 'Chay' : day.dayDiet === 'MAN' ? 'Mặn' : inferDayDiet(day.meals, today, cachedProfile);
            if (dayDietText) {
              const dietCls = dayDietText === 'Chay' ? 'is-chay' : dayDietText === 'Mặn' ? 'is-man' : 'is-mixed';
              const diet = document.createElement('span');
              diet.className = `meal-diet ${dietCls}`;
              diet.textContent = dayDietText;
              heading.append(diet);
            }
            const statusTag = document.createElement('span');
            statusTag.className = 'meal-not-cook-tag';
            statusTag.textContent = 'Không tự nấu';
            statusTag.hidden = isEatout;
            heading.append(statusTag);

            const emptyBox = document.createElement('div');
            emptyBox.className = 'home-eatout-inline';

            let addCookBtn = null;
            if (session?.csrfToken && week.plan?.maThucDon) {
              addCookBtn = document.createElement('button');
              addCookBtn.type = 'button';
              addCookBtn.className = 'auth-secondary meal-add-dish-btn';
              addCookBtn.textContent = '+ Chọn món tự nấu';
              addCookBtn.hidden = isEatout;
              addCookBtn.onclick = () => showAddMealDishModal(root, week.plan.maThucDon, today, kind, label, session, async () => {
                await loadToday();
                await loadBudget();
              });
              emptyBox.append(addCookBtn);
            }

            if (session?.csrfToken) {
              const eatoutRow = document.createElement('div');
              eatoutRow.className = 'meal-eatout-row' + (isEatout ? ' is-active' : '');
              const eatoutTop = document.createElement('div');
              eatoutTop.className = 'meal-eatout-top';
              const eatoutLabel = document.createElement('label');
              eatoutLabel.className = 'meal-eatout-label';
              const eatoutCheck = document.createElement('input');
              eatoutCheck.type = 'checkbox';
              eatoutCheck.className = 'meal-eatout-check';
              eatoutCheck.checked = isEatout;
              const eatoutText = document.createElement('span');
              eatoutText.className = 'meal-eatout-text';
              eatoutText.textContent = 'Ăn ngoài';
              const eatoutPrice = document.createElement('span');
              eatoutPrice.className = 'home-eatout-price';
              eatoutPrice.textContent = isEatout ? money(eatCost) : '';
              eatoutPrice.hidden = !isEatout;

              const summaryBox = document.createElement('div');
              summaryBox.className = 'home-eatout-summary';
              summaryBox.hidden = !isEatout;
              const summaryName = document.createElement('strong');
              summaryName.textContent = eatNote || 'Ăn ngoài';
              const editBtn = document.createElement('button');
              editBtn.type = 'button';
              editBtn.className = 'home-eatout-edit-link';
              editBtn.textContent = 'Sửa';
              summaryBox.append(summaryName, editBtn);

              const customForm = document.createElement('form');
              customForm.className = 'home-eatout-custom';
              customForm.hidden = true;
              editBtn.onclick = () => {
                summaryBox.hidden = true;
                customForm.hidden = false;
                noteInput.focus();
              };
              const noteInput = document.createElement('input');
              noteInput.type = 'text';
              noteInput.className = 'home-eatout-note';
              noteInput.placeholder = 'Tên món (vd: Mỳ Quảng)';
              noteInput.value = eatNote;
              noteInput.maxLength = 120;
              noteInput.setAttribute('aria-label', `Tên món ăn ngoài bữa ${label.toLocaleLowerCase('vi-VN')}`);
              const costInput = document.createElement('input');
              costInput.type = 'number';
              costInput.min = '0';
              costInput.step = '1000';
              costInput.className = 'home-eatout-cost';
              costInput.placeholder = 'Nhập tiền (đ)';
              costInput.value = isEatout ? eatCost : '';
              costInput.setAttribute('aria-label', `Chi phí ăn ngoài bữa ${label.toLocaleLowerCase('vi-VN')} (VNĐ)`);
              const saveBtn = document.createElement('button');
              saveBtn.type = 'submit';
              saveBtn.className = 'auth-secondary home-eatout-save';
              saveBtn.textContent = 'Lưu';
              customForm.onsubmit = async (e) => {
                e.preventDefault();
                const costVal = Number(costInput.value || 0);
                if (!Number.isFinite(costVal) || costVal < 0) return;
                saveBtn.disabled = true;
                try {
                  const res = await saveEatOutWithConfirm(
                    root,
                    { ngayAn: today, loaiBua: kind, chiPhi: costVal, ghiChu: noteInput.value.trim() || null },
                    session.csrfToken,
                    eatoutRow,
                  );
                  if (res.saved) {
                    await loadToday();
                    await loadBudget();
                  }
                } finally { saveBtn.disabled = false; }
              };
              eatoutCheck.onchange = async () => {
                const active = eatoutCheck.checked;
                statusTag.hidden = active;
                if (addCookBtn) addCookBtn.hidden = active;
                eatoutPrice.hidden = !active;
                summaryBox.hidden = true;
                customForm.hidden = !active;
                eatoutRow.classList.toggle('is-active', active);
                if (active) {
                  noteInput.focus();
                } else {
                  await profileRequest(`/eat-out?ngayAn=${today}&loaiBua=${kind}`, { method: 'DELETE', csrf: session.csrfToken });
                  await loadToday();
                  await loadBudget();
                }
              };
              eatoutLabel.append(eatoutCheck, eatoutText);
              eatoutTop.append(eatoutLabel, eatoutPrice);
              customForm.append(noteInput, costInput, saveBtn);
              eatoutRow.append(eatoutTop, summaryBox, customForm);
              emptyBox.append(eatoutRow);
            }
            detail.append(emptyBox);
          }
        }
        section.append(detail);
        todayRoot.append(section);
      }
    } catch (error) {
      if (!root.isConnected) return; todayRoot.textContent = 'Chưa thể tải thực đơn hôm nay. ' + error.message;
      const retry = document.createElement('button'); retry.type = 'button'; retry.className = 'auth-secondary'; retry.textContent = 'Thử lại thực đơn'; retry.onclick = loadToday; todayRoot.append(retry);
    }
  }
  await Promise.allSettled([loadBudget(), loadToday()]);
}

