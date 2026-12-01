import { getDishPhoto } from './dish-images.js?v=20261119-recipe-modal-v22';
import { icon } from './icons.js?v=20261130-recipe-icons-v1';

let nextDialogId = 0;

// Shared presentation for existing student dialogs; native modal/focus behavior stays intact.
export function arrangeDialog(dialog, { size = 'regular' } = {}) {
  if (dialog.dataset.arranged) return dialog.querySelector('.student-dialog-body');
  dialog.dataset.arranged = 'true'; dialog.dataset.size = size;
  const frame = dialog.querySelector(':scope > form') || dialog;
  frame.classList.add('student-dialog-frame');
  const title = frame.querySelector(':scope > h2');
  let footer = frame.querySelector(':scope > .editor-actions');
  if (!footer) {
    footer = document.createElement('div'); footer.className = 'editor-actions';
    for (const button of [...frame.children].filter(node => node.tagName === 'BUTTON')) footer.append(button);
  }
  const children = [...frame.childNodes].filter(node => node !== title && node !== footer);
  const header = document.createElement('div'); header.className = 'student-dialog-header';
  if (title) {
    if (!title.id) {
      let id;
      do {
        id = `dialog-title-${++nextDialogId}`;
      } while (document.getElementById(id));
      title.id = id;
    }
    title.tabIndex = -1; title.autofocus = true;
    dialog.setAttribute('aria-labelledby', title.id); header.append(title);
  }
  const close = document.createElement('button'); close.type = 'button'; close.className = 'student-dialog-close'; close.textContent = '×'; close.setAttribute('aria-label', 'Đóng cửa sổ');
  close.onclick = () => { if (dialog.dispatchEvent(new Event('cancel', { cancelable: true }))) dialog.close(); };
  header.append(close);
  const body = document.createElement('div'); body.className = 'student-dialog-body'; body.append(...children);
  footer.classList.add('student-dialog-footer');
  frame.replaceChildren(header, body, footer);
  return body;
}

export function formatFriendlyQuantity(raw, unit = '') {
  if (raw === null || raw === undefined || raw === '') return '';
  const val = parseFloat(String(raw));
  if (isNaN(val) || val <= 0) return `${raw} ${unit}`.trim();

  const u = (unit || '').trim();
  const uLower = u.toLowerCase();

  // Grams / Milliliters: round decimals to natural approximate values
  if (uLower === 'g' || uLower === 'ml') {
    if (Math.abs(val - Math.round(val)) < 0.01) {
      return `${Math.round(val)} ${u}`;
    }
    const rounded = Math.max(1, Math.round(val / 5) * 5);
    return `khoảng ${rounded} ${u}`;
  }

  // Exact integers
  if (Math.abs(val - Math.round(val)) < 0.02) {
    return `${Math.round(val)} ${u}`.trim();
  }

  const whole = Math.floor(val);
  const frac = val - whole;

  // Map fraction to common cooking ratios
  let fracText = '';
  if (frac >= 0.44 && frac <= 0.56) {
    fracText = '1/2';
  } else if (frac >= 0.28 && frac <= 0.38) {
    fracText = '1/3';
  } else if (frac >= 0.62 && frac <= 0.72) {
    fracText = '2/3';
  } else if (frac >= 0.21 && frac <= 0.27) {
    fracText = '1/4';
  } else if (frac >= 0.73 && frac <= 0.79) {
    fracText = '3/4';
  } else if (frac >= 0.18 && frac <= 0.22) {
    fracText = '1/5';
  } else if (frac >= 0.10 && frac <= 0.16) {
    fracText = '1/8';
  } else if (frac >= 0.88) {
    return `${whole + 1} ${u}`.trim();
  } else if (frac <= 0.06) {
    return `${whole || 1} ${u}`.trim();
  }

  const isCountable = /^(quả|trái|củ|bó|miếng|cây|bắp|tép|nhánh|con|lát|bát|chén|lon|bìa|nải)$/i.test(uLower);
  const isKg = /^(kg|kí|ký)$/i.test(uLower);
  const isLang = /^(lạng)$/i.test(uLower);

  if (fracText) {
    if (whole === 0) {
      if (fracText === '1/2') {
        if (isCountable) return `1/2 (nửa) ${u}`.trim();
        if (isKg) return `1/2 kg (nửa ký)`;
        if (isLang) return `1/2 lạng (nửa lạng)`;
        return `1/2 ${u}`.trim();
      }
      return `${fracText} ${u}`.trim();
    } else {
      if (fracText === '1/2') {
        if (whole === 1 && (isCountable || isKg || isLang)) return `1 1/2 (1 rưỡi) ${u}`.trim();
        return `${whole} 1/2 ${u}`.trim();
      }
      return `${whole} ${fracText} ${u}`.trim();
    }
  }

  const clean = String(Math.round(val * 10) / 10).replace(/(\.\d*?[1-9])0+$|\.0+$/, '$1');
  return `khoảng ${clean} ${u}`.trim();
}

export function renderRecipeContent(panel, data) {
  const node = (tag, text, className = '') => { const el = document.createElement(tag); if (text) el.textContent = text; if (className) el.className = className; return el; };
  panel.replaceChildren(); panel.classList.add('student-recipe');

  const hero = node('div', '', 'recipe-hero');
  const photoUrl = data.duongDanAnh || getDishPhoto(data.tenMon || '', data.loaiChayMan || 'MAN', data.loaiMon || '');
  if (photoUrl) {
    const imgWrap = node('div', '', 'recipe-hero-image-wrap');
    const img = document.createElement('img');
    img.className = 'recipe-hero-img';
    img.src = photoUrl;
    img.alt = data.tenMon || 'Món ăn';
    img.loading = 'lazy';
    imgWrap.append(img);
    hero.append(imgWrap);
  }

  const heroInfo = node('div', '', 'recipe-hero-info');
  const heading = node('div', '', 'recipe-title-row');
  heading.append(
    node('h3', data.tenMon || 'Món ăn'),
    node('span', data.loaiChayMan === 'CHAY' ? 'Chay' : 'Mặn', `recipe-diet ${data.loaiChayMan === 'CHAY' ? 'diet-chay' : 'diet-man'}`)
  );
  heroInfo.append(heading);

  const rawText = data.huongDanCheBien || '';
  let cleanText = rawText;
  let time = '', difficulty = '', tip = '';
  const descMatch = cleanText.match(/\[MÔ TẢ:\s*([^\]]+)\]/i);
  if (descMatch) {
    cleanText = cleanText.replace(descMatch[0], '').trim();
  }
  const prepCookMatch = cleanText.match(/\[(?:CHUẨN BỊ:\s*([^|\]]+))?(?:\s*\|\s*)?(?:NẤU:\s*([^|\]]+))?(?:\s*\|\s*)?(?:ĐỘ KHÓ:\s*([^\]]+))?\]/i);
  if (prepCookMatch && (prepCookMatch[1] || prepCookMatch[2] || prepCookMatch[3])) {
    const parts = [];
    if (prepCookMatch[1]) parts.push(`Chuẩn bị ${prepCookMatch[1].trim()}`);
    if (prepCookMatch[2]) parts.push(`Nấu ${prepCookMatch[2].trim()}`);
    if (parts.length) time = parts.join(', ');
    if (prepCookMatch[3]) difficulty = prepCookMatch[3].trim();
    cleanText = cleanText.replace(prepCookMatch[0], '').trim();
  }
  const timeDiffMatch = cleanText.match(/\[(?:THỜI GIAN:\s*([^|\]]+))?(?:\s*\|\s*)?(?:ĐỘ KHÓ:\s*([^\]]+))?\]/i);
  if (timeDiffMatch) {
    if (timeDiffMatch[1]) time = timeDiffMatch[1].trim();
    if (timeDiffMatch[2]) difficulty = timeDiffMatch[2].trim();
    cleanText = cleanText.replace(timeDiffMatch[0], '').trim();
  }
  const tipMatch = cleanText.match(/\[MẸO:\s*([^\]]+)\]/i);
  if (tipMatch) {
    tip = tipMatch[1].trim();
    cleanText = cleanText.replace(tipMatch[0], '').trim();
  }

  if (data.thoiGianChuanBi != null || data.thoiGianNau != null) {
    const durations = [];
    if (data.thoiGianChuanBi != null) durations.push(`Chuẩn bị ${data.thoiGianChuanBi} phút`);
    if (data.thoiGianNau != null) durations.push(`Nấu ${data.thoiGianNau} phút`);
    time = durations.join(', ');
  }
  difficulty = data.doKho ?? difficulty;
  tip = data.meoNau ?? tip;
  const mealNames = { SANG: 'Sáng', TRUA: 'Trưa', TOI: 'Tối' };
  const metaItems = [];
  if (data.buaAn?.length) {
    metaItems.push({ text: data.buaAn.map(value => mealNames[value] || value).join(', ') });
  }
  if (time) metaItems.push({ iconName: 'clock', text: time });
  if (difficulty) metaItems.push({ iconName: 'gauge', text: difficulty });
  if (metaItems.length) {
    const metaRow = node('div', '', 'recipe-meta');
    for (const item of metaItems) {
      const chip = node('span', '', 'recipe-meta-chip');
      if (item.iconName) chip.insertAdjacentHTML('beforeend', icon(item.iconName, 'recipe-meta-icon'));
      chip.append(document.createTextNode(item.text));
      metaRow.append(chip);
    }
    heroInfo.append(metaRow);
  }
  hero.append(heroInfo);
  panel.append(hero);

  const columns = node('div', '', 'student-recipe-columns');
  const facts = node('div', '', 'student-recipe-facts');

  const ingredients = node('section', '', 'recipe-section-ingredients');
  ingredients.append(node('h4', 'Nguyên liệu'));
  const list = node('ul', '', 'recipe-ingredients-list');
  for (const item of (data.ingredients || [])) {
    const row = node('li', '', 'recipe-ingredient');
    const unitText = item.donVi || '';
    const nameText = item.tenNguyenLieu || item.name || '';
    const qtyText = formatFriendlyQuantity(item.soLuong, unitText);
    row.append(
      node('span', nameText),
      node('strong', qtyText, 'recipe-quantity')
    );
    list.append(row);
  }
  ingredients.append(list);

  const tools = node('section', '', 'recipe-section-tools');
  tools.append(node('h4', 'Dụng cụ'));
  const tags = node('div', '', 'recipe-tools');
  const toolList = (data.tools || []).length ? data.tools : (data.dungCu || []);
  for (const tool of toolList) {
    const text = typeof tool === 'object' ? (tool.tenDungCu || tool.name || '') : String(tool);
    if (text) tags.append(node('span', text));
  }
  if (!tags.childNodes.length) tags.append(node('span', 'Không yêu cầu dụng cụ đặc biệt'));
  tools.append(tags);

  facts.append(ingredients, tools);

  const method = node('section', '', 'student-recipe-method');
  method.append(node('h4', 'Cách chế biến'));

  if (tip) {
    const tipBox = node('div', '', 'proposal-recipe-tip');
    tipBox.insertAdjacentHTML('beforeend', icon('lightbulb', 'proposal-recipe-tip-icon'));
    const tipBody = node('div', '', 'proposal-recipe-tip-body');
    tipBody.append(node('strong', 'Mẹo nấu:'), document.createTextNode(` ${tip}`));
    tipBox.append(tipBody);
    method.append(tipBox);
  }

  const stepsContainer = node('div', '', 'recipe-steps');
  const paragraphs = cleanText.split(/\n+/).map(s => s.trim()).filter(Boolean);
  if (paragraphs.length > 1) {
    paragraphs.forEach((pText, idx) => {
      const stepItem = node('div', '', 'recipe-step-item');
      const badge = node('span', `Bước ${idx + 1}`, 'step-badge');
      const content = node('p', pText, 'step-text');
      stepItem.append(badge, content);
      stepsContainer.append(stepItem);
    });
  } else if (paragraphs.length === 1) {
    const stepItem = node('div', '', 'recipe-step-item single-step');
    const badge = node('span', 'Thực hiện', 'step-badge');
    const content = node('p', paragraphs[0], 'step-text');
    stepItem.append(badge, content);
    stepsContainer.append(stepItem);
  } else {
    stepsContainer.append(node('p', 'Chưa có hướng dẫn chế biến.', 'recipe-step-empty'));
  }
  method.append(stepsContainer);

  columns.append(facts, method);
  panel.append(columns);

  panel.append(node('p', 'Công thức và lượng gia vị mang tính tham khảo; bạn có thể nêm nếm theo khẩu vị của mình.', 'recipe-reference-note'));
}
