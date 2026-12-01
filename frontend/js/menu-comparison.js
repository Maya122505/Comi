const mealNames = {SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối'};
const amount = value => BigInt(String(value ?? 0).split('.')[0]);
const key = (date, kind) => `${date}:${kind}`;

export const comparisonMoney = value => `${new Intl.NumberFormat('vi-VN').format(amount(value))} VNĐ`;

function cooking(dishes, multiplier, previewRice = null) {
  const lines = dishes.map(dish => dish.isRice ? 'Cơm trắng' : dish.tenMon).sort((a,b) => a.localeCompare(b, 'vi'));
  if (previewRice) lines.push('Cơm trắng');
  lines.sort((a,b) => a.localeCompare(b, 'vi'));
  if (multiplier > 1) lines.push(`Nấu cho ${multiplier} bữa`);
  const cost = dishes.reduce((total, dish) => total + amount(dish.chiPhiChot ?? dish.chiPhi), amount(previewRice?.chiPhi));
  return {lines, cost: cost.toString(), mode: 'cook'};
}

function addOtherMeals(map, eatOut, reuse) {
  for (const entry of eatOut || []) {
    const slot = key(entry.ngayAn, entry.loaiBua);
    if (map.has(slot)) continue;
    map.set(slot, {
      lines: [entry.ghiChu ? `Ăn ngoài · ${entry.ghiChu}` : 'Ăn ngoài'],
      cost: amount(entry.chiPhi).toString(),
      mode: 'eatout',
    });
  }
  for (const {ngayAn, loaiBua, sourceDate, sourceKind} of reuse || []) {
    const slot = key(ngayAn, loaiBua);
    if (map.has(slot)) continue;
    const source = map.get(key(sourceDate, sourceKind));
    map.set(slot, {
      lines: [`Dùng lại bữa ${mealNames[sourceKind]?.toLowerCase()} ${sourceDate.slice(8,10)}/${sourceDate.slice(5,7)}`, ...(source?.lines.filter(line => !line.startsWith('Nấu cho ')) || [])],
      cost: '0',
      mode: 'reuse',
    });
  }
  return map;
}

function storageKey(accountId, planId) {
  return `comi:menu-comparison:${accountId}:${planId}`;
}

export function saveOriginal(accountId, planId, model, targets) {
  if (!accountId || !planId) return;
  const map = new Map(model.meals.map(meal => [
    key(meal.date, meal.loaiBua), cooking(meal.dishes, meal.multiplier, meal.rice)
  ]));
  const reuse = [...targets].map(([slot, source]) => {
    const [ngayAn, loaiBua] = slot.split(':');
    return {ngayAn, loaiBua, sourceDate: source.date, sourceKind: source.kind};
  });
  addOtherMeals(map, model.eatOutMeals, reuse);
  try {
    localStorage.setItem(storageKey(accountId, planId), JSON.stringify([...map]));
  } catch { /* The saved plan is usable even when browser storage is unavailable. */ }
}

export function readOriginal(accountId, planId) {
  if (!accountId || !planId) return null;
  try {
    const value = JSON.parse(localStorage.getItem(storageKey(accountId, planId)));
    return Array.isArray(value) && value.length ? new Map(value) : null;
  } catch {
    return null;
  }
}
