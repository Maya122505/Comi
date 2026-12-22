function giao_dien_kho_nguyen_lieu() {
  return `<div class="page-heading"><h1>Kho nguyên liệu</h1></div>
  <div class="pantry-page-card">
    <section class="card pantry-section pantry-catalog-add" aria-labelledby="pantry-add-title">
      <h2 id="pantry-add-title"><label for="pantry-catalog-input">Thêm nguyên liệu</label></h2>
      <input type="search" class="pantry-input" id="pantry-catalog-input" placeholder="Tìm nguyên liệu (trứng, thịt, cải…)" autocomplete="off">
      <div id="pantry-catalog-results" class="pantry-catalog-results" aria-live="polite"></div>
      <button type="button" class="auth-secondary" id="pantry-seed-basics">+ Gia vị cơ bản</button>
    </section>
    <section class="card pantry-section pantry-saved-section" aria-labelledby="pantry-saved-title">
      <div class="pantry-saved-head">
        <h2 id="pantry-saved-title">Nguyên liệu đang có <span class="pantry-total-count"><span id="pantry-saved-count">0</span></span></h2>
      </div>
      <div id="pantry-saved-chips" class="pantry-saved-chips">Đang tải nguyên liệu…</div>
    </section>
    <section class="card pantry-section pantry-suggestions-card" aria-labelledby="pantry-suggestions-title">
      <div class="pantry-match-head">
        <h2 id="pantry-suggestions-title">Hôm nay nấu gì?</h2>
        <button type="button" class="auth-primary" id="pantry-search">Gợi ý món</button>
      </div>
      <div id="pantry-results" class="pantry-results" hidden>
        <div class="pantry-results-head">
          <h3>Món phù hợp</h3>
          <button type="button" class="pantry-results-close" id="pantry-results-close">Thu gọn</button>
        </div>
        <div id="pantry-results-list" class="pantry-results-list"></div>
      </div>
    </section>
  </div>`;
}
export { giao_dien_kho_nguyen_lieu };
