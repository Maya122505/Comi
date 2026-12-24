import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';
function giao_dien_gioi_thieu() {
  return `${backHeading('Về Comi', 'about-back')}
    <section class="card app-about-card" aria-label="Giới thiệu hệ thống Comi">
      <div class="app-about-hero">
        <span class="app-about-logo"><img src="/assets/brand.svg" width="32" height="32" alt=""></span>
        <div>
          <h2>Comi — Trợ lý bữa ăn cho sinh viên</h2>
          <p>Comi giúp bạn tự động lập thực đơn theo tuần phù hợp với ngân sách, khẩu phần, dụng cụ bếp và chế độ ăn cá nhân, đồng thời tổng hợp danh sách đi chợ và theo dõi chi tiêu ăn uống hằng ngày.</p>
        </div>
      </div>
    </section>
    <section class="card app-about-card" aria-label="Hướng dẫn sử dụng nhanh">
      <h2>Cách sử dụng Comi</h2>
      <ol class="app-about-steps">
        <li>
          <span class="app-about-step-num" aria-hidden="true">1</span>
          <div><strong>Thiết lập Hồ sơ</strong><p>Chọn ngân sách tuần, số người ăn, chế độ ăn, dụng cụ bếp, nguyên liệu cần tránh và đồ đang có sẵn (nếu có) để Comi gợi ý đúng nhu cầu.</p></div>
        </li>
        <li>
          <span class="app-about-step-num" aria-hidden="true">2</span>
          <div><strong>Cập nhật Tủ lạnh</strong><p>Lưu các nguyên liệu đang có trong <em>Tủ lạnh</em> để xem món nấu được ngay, đổi nhanh cho bữa hôm nay và tự động trừ khi đi chợ.</p></div>
        </li>
        <li>
          <span class="app-about-step-num" aria-hidden="true">3</span>
          <div><strong>Lập Thực đơn tuần</strong><p>Vào <em>Thực đơn</em>, chọn ngày và các bữa muốn nấu (tích <em>Món dùng nguyên liệu có sẵn</em> nếu muốn ưu tiên đồ trong tủ), đổi món tùy ý rồi lưu.</p></div>
        </li>
        <li>
          <span class="app-about-step-num" aria-hidden="true">4</span>
          <div><strong>Đi chợ &amp; Xem Thống kê</strong><p>Theo dõi danh sách cần mua ở mục <em>Đi chợ</em>, tích <em>Đã có</em> hoặc <em>Đã mua</em> để cập nhật số tiền, ghi nhận thực chi và xem báo cáo tại <em>Thống kê</em>.</p></div>
        </li>
      </ol>
    </section>`;
}
export { giao_dien_gioi_thieu };
