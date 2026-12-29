import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { yeu_cau_du_lieu, hien_goi_y } from '../../dung_chung/ket_noi/yeu_cau_api.js?v=20261228-audit-fix-v1';

const vnd = (n) => `${Math.round(Number(n || 0)).toLocaleString('vi-VN')}đ`;

function ve_the_bo_goc(ctx, x, y, w, h, r, fill, stroke = null) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = 3;
    ctx.stroke();
  }
}

export function tai_anh_wrapped(data, tenNguoiDung = 'Sinh viên Comi') {
  const canvas = document.createElement('canvas');
  canvas.width = 1080;
  canvas.height = 1920;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const theme = getComputedStyle(document.documentElement);
  const color = (name) => theme.getPropertyValue(`--${name}`).trim();

  // Background gradient warm cream -> soft peach
  const grad = ctx.createLinearGradient(0, 0, 0, 1920);
  grad.addColorStop(0, color('primary'));
  grad.addColorStop(0.32, color('primary-dark'));
  grad.addColorStop(0.321, color('on-primary'));
  grad.addColorStop(1, color('soft-alt'));
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 1080, 1920);

  // Header
  ctx.fillStyle = color('on-primary');
  ctx.font = '800 44px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText('COMI WRAPPED', 84, 150);
  ctx.font = '700 72px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(data.monthLabel || 'Tổng kết tháng', 84, 245);
  ctx.fillStyle = color('soft');
  ctx.font = '500 36px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(`Đầu bếp: ${tenNguoiDung}`, 84, 315);

  // Main Hero Card: Tiết kiệm
  ve_the_bo_goc(ctx, 72, 410, 936, 310, 36, color('card'), color('line'));
  ctx.fillStyle = color('muted');
  ctx.font = '600 34px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText('TIẾT KIỆM ƯỚC TÍNH SO VỚI ĂN QUÁN', 124, 495);
  ctx.fillStyle = color('primary');
  ctx.font = '800 96px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(vnd(data.savedVsEatOutMonth), 124, 610);
  ctx.fillStyle = color('muted');
  ctx.font = '500 30px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(`(So với ăn ngoài trung bình 40.000đ/bữa · Thực chi: ${vnd(data.spentMonth)})`, 124, 675);

  // 2 Stat Tiles: Streak & Cooked Meals
  ve_the_bo_goc(ctx, 72, 760, 448, 250, 32, color('card'), color('line'));
  ctx.fillStyle = color('muted');
  ctx.font = '600 30px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText('CHUỖI TỰ NẤU', 112, 835);
  ctx.fillStyle = color('ink');
  ctx.font = '800 76px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(`${data.streakDays || 0} ngày`, 112, 945);

  ve_the_bo_goc(ctx, 560, 760, 448, 250, 32, color('card'), color('line'));
  ctx.fillStyle = color('muted');
  ctx.font = '600 30px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText('BỮA TỰ NẤU THÁNG', 600, 835);
  ctx.fillStyle = color('ink');
  ctx.font = '800 76px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(`${data.cookedMealsMonth || 0} bữa`, 600, 945);

  // Favorite Dish Card
  ve_the_bo_goc(ctx, 72, 1050, 936, 230, 32, color('card'), color('line'));
  ctx.fillStyle = color('muted');
  ctx.font = '600 30px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText('MÓN RUỘT CỦA THÁNG', 124, 1125);
  ctx.fillStyle = color('ink');
  ctx.font = '700 48px "Be Vietnam Pro", system-ui, sans-serif';
  const favTxt = data.favoriteCookedDish
    ? `${data.favoriteCookedDish.tenMon} (${data.favoriteCookedDish.soLan} lần)`
    : 'Bắt đầu nấu để ghi nhận món ruột!';
  ctx.fillText(favTxt, 124, 1210, 832);

  // Unlocked Badges
  const unlocked = (data.badges || []).filter((b) => b.unlocked);
  ve_the_bo_goc(ctx, 72, 1320, 936, 390, 32, color('card'), color('line'));
  ctx.fillStyle = color('muted');
  ctx.font = '600 30px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText(`HUY HIỆU ĐÃ MỞ KHÓA (${unlocked.length}/${(data.badges || []).length})`, 124, 1390, 832);
  if (unlocked.length) {
    unlocked.slice(0, 4).forEach((b, i) => {
      const yBase = 1448 + i * 70;
      ctx.fillStyle = color('ink');
      ctx.font = '700 30px "Be Vietnam Pro", system-ui, sans-serif';
      ctx.fillText(`★  ${b.title}`, 124, yBase, 832);
      ctx.fillStyle = color('muted');
      ctx.font = '500 24px "Be Vietnam Pro", system-ui, sans-serif';
      ctx.fillText(b.desc || '', 164, yBase + 32, 792);
    });
  } else {
    ctx.fillStyle = color('muted');
    ctx.font = '500 28px "Be Vietnam Pro", system-ui, sans-serif';
    ctx.fillText('Hoàn thành bữa tự nấu đầu tiên để mở khóa huy hiệu!', 124, 1485, 832);
  }

  // Footer branding
  ctx.fillStyle = color('primary-dark');
  ctx.font = '700 34px "Be Vietnam Pro", system-ui, sans-serif';
  ctx.fillText('Comi — Bữa cơm sinh viên thông minh & tiết kiệm', 84, 1810, 912);

  const link = document.createElement('a');
  link.download = `comi-wrapped-${data.month || 'thang'}.png`;
  link.href = canvas.toDataURL('image/png');
  link.click();
  hien_goi_y({
    title: 'Đã tải ảnh Comi Wrapped!',
    body: 'Bạn có thể đăng ngay lên Story Facebook, Instagram hoặc TikTok để khoe thành tích tự nấu.',
  });
}

export async function hien_thi_gamification(vung_chua, phien) {
  if (!vung_chua) return;
  try {
    const data = await yeu_cau_du_lieu('/statistics/gamification');
    if (!vung_chua.isConnected) return;
    const badges = Array.isArray(data.badges) ? data.badges : [];
    const challenges = Array.isArray(data.challenges) ? data.challenges : [];
    const unlockedCount = badges.filter((b) => b.unlocked).length;
    const doneChallenges = challenges.filter((c) => c.completed).length;
    const medalTones = ['is-gold', 'is-emerald', 'is-rose', 'is-violet', 'is-sky'];
    const medalIcons = ['flame', 'star', 'dishes', 'shopping', 'check'];
    const wrap = document.createElement('div');
    wrap.className = 'duo-achievements-wrap';
    wrap.innerHTML = `
      <section class="duo-streak-hero">
        <div class="duo-streak-top">
          <div>
            <span class="duo-streak-eyebrow">Thành tích · ${data.monthLabel || 'Tháng này'}</span>
            <h2 class="duo-streak-title">${bieu_tuong('flame', 'duo-flame-icon')} ${data.streakDays || 0} ngày tự nấu liên tiếp</h2>
          </div>
          <button type="button" class="duo-wrapped-btn" id="comi-wrapped-btn">Tải Wrapped</button>
        </div>
        <div class="duo-streak-stats">
          <div class="duo-streak-pill">
            <span>Tiết kiệm ước tính</span>
            <strong>~${vnd(data.savedVsEatOutMonth)}</strong>
          </div>
          <div class="duo-streak-pill">
            <span>Bữa tự nấu tháng</span>
            <strong>${data.cookedMealsMonth || 0} bữa</strong>
          </div>
        </div>
      </section>

      <section class="card duo-trophy-section">
        <div class="duo-section-head">
          <h3>Danh hiệu của bạn</h3>
          <span class="duo-count-pill">${unlockedCount}/${badges.length} đã mở</span>
        </div>
        <div class="duo-badge-grid">
          ${badges
            .map((b, idx) => {
              const tone = medalTones[idx % medalTones.length];
              const icon = medalIcons[idx % medalIcons.length];
              return `<article class="duo-badge-card ${b.unlocked ? `is-unlocked ${tone}` : 'is-locked'}">
                <div class="duo-medal">${bieu_tuong(b.unlocked ? icon : 'circle')}</div>
                <strong class="duo-badge-title">${b.title}</strong>
                <p class="duo-badge-desc">${b.desc || ''}</p>
                <span class="duo-badge-state">${b.unlocked ? 'Đã đạt' : 'Chưa mở'}</span>
              </article>`;
            })
            .join('')}
        </div>
      </section>

      ${
        challenges.length
          ? `<section class="card duo-quest-section">
        <div class="duo-section-head">
          <h3>Thử thách tuần</h3>
          <span class="duo-count-pill">${doneChallenges}/${challenges.length} hoàn thành</span>
        </div>
        <ul class="duo-quest-list">
          ${challenges
            .map(
              (c) => `<li class="duo-quest-item ${c.completed ? 'is-done' : ''}">
                <span class="duo-quest-icon">${bieu_tuong(c.completed ? 'check' : 'star')}</span>
                <div class="duo-quest-body">
                  <strong>${c.title}</strong>
                  <span>${c.statusText || ''}</span>
                </div>
                <span class="duo-quest-badge">${c.completed ? 'Xong' : 'Đang làm'}</span>
              </li>`,
            )
            .join('')}
        </ul>
      </section>`
          : ''
      }
    `;
    wrap.querySelector('#comi-wrapped-btn').onclick = () =>
      tai_anh_wrapped(data, phien?.account?.hoTen || 'Sinh viên Comi');
    vung_chua.replaceChildren(wrap);
  } catch {
    /* Optional widget: keep page usable if unavailable */
  }
}
