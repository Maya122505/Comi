import { bieu_tuong } from '../../dung_chung/hinh_anh/bieu_tuong.js?v=20261224-hero-contrast-fix';
import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
function danh_gia_giao_dien() {
  return `${backHeading('Góp ý & Đánh giá', 'feedback-back')}
    <section class="card app-feedback-card" aria-label="Góp ý và đánh giá ứng dụng">
      <form id="app-feedback-form" class="app-feedback-form">
        <fieldset disabled>
          <legend>Trải nghiệm của bạn với Comi</legend>
          <div class="feedback-stars">
            ${[1, 2, 3, 4, 5].map((gia_tri) => `<label><input type="radio" name="soSao" value="${gia_tri}" required aria-label="${gia_tri} sao"><span aria-hidden="true">${bieu_tuong('star', 'feature-icon')}</span></label>`).join('')}
          </div>
          <label>Góp ý (không bắt buộc)
            <textarea name="noiDung" rows="3" maxlength="500" placeholder="Comi có thể cải thiện điều gì?"></textarea>
          </label>
          <button type="submit" class="auth-primary">Lưu đánh giá</button>
        </fieldset>
        <p role="status"></p>
      </form>
    </section>`;
}
export { danh_gia_giao_dien };
