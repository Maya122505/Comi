import { backHeading } from '../../dung_chung/khung_trang/thanh_phan.js?v=20261224-hero-contrast-fix';

import { TrangCoSo } from '../../dung_chung/khung_trang/trang_co_so.js?v=20261224-hero-contrast-fix';
const CAM_NANG_NHOM = [
  {
    id: 'chon-thit-ca',
    title: 'Chọn thịt, cá, trứng tươi ngoài chợ',
    items: [
      {
        head: 'Thịt heo tươi',
        body: 'Chọn miếng có màu hồng nhạt, bề mặt khô ráo không nhớt, ấn ngón tay vào có độ đàn hồi tốt và không có mùi lạ.',
      },
      {
        head: 'Ức gà & thịt gà',
        body: 'Thịt gà tươi có màu hồng sáng, da vàng nhạt tự nhiên, không tụ máu bầm và không có mùi hôi nồng.',
      },
      {
        head: 'Cá tươi (cá basa, cá diêu hồng, cá lóc)',
        body: 'Mắt cá trong suốt không đục, mang cá đỏ hồng, vảy bám chắc và thân cá săn chắc khi ấn nhẹ.',
      },
      {
        head: 'Trứng gà / trứng vịt',
        body: 'Vỏ trứng có lớp phấn mỏng hơi nhám, không nứt; lắc nhẹ không nghe tiếng động lọc xọc bên trong.',
      },
    ],
  },
  {
    id: 'chon-rau',
    title: 'Chọn & rửa rau củ sạch, giòn',
    items: [
      {
        head: 'Rau ăn lá (rau muống, cải ngọt, mồng tơi)',
        body: 'Chọn bó có lá xanh tự nhiên, cọng giòn không dập úa; tránh lá quá bóng mướt hoặc to bất thường.',
      },
      {
        head: 'Cà chua, dưa leo, cà rốt',
        body: 'Cà chua chín đỏ đều còn cuống xanh tươi; dưa leo thẳng, vỏ xanh đậm còn gai nhỏ; cà rốt cứng tay, không mềm đầu.',
      },
      {
        head: 'Rửa rau đúng cách',
        body: 'Rửa trực tiếp dưới vòi nước chảy 2–3 lần để trôi bụi bẩn, sau đó ngâm nước muối loãng 5–10 phút rồi vớt ráo nước.',
      },
    ],
  },
  {
    id: 'bao-quan',
    title: 'Bảo quản trong tủ lạnh mini phòng trọ',
    items: [
      {
        head: 'Giữ rau xanh tươi 4–5 ngày không bị úng',
        body: 'Nhặt bỏ lá úa, KHÔNG rửa nước trước khi cất; bọc rau bằng giấy ăn hoặc túi zip có lót giấy thấm ẩm rồi để ngăn mát.',
      },
      {
        head: 'Chia khẩu phần thịt/cá theo bữa trước khi cấp đông',
        body: 'Chia sẵn từng túi 150–200g cho từng bữa ăn, chỉ lấy đúng phần cần nấu để rã đông, tránh rã đông đi rã đông lại làm hỏng thịt.',
      },
      {
        head: 'Đậu hũ & hành lá',
        body: 'Đậu hũ ngâm ngập nước sạch trong hộp đậy kín (thay nước mỗi ngày) giữ được 3 ngày; hành lá cắt nhỏ để hộp kín ngăn đá dùng dần rất tiện.',
      },
    ],
  },
  {
    id: 'meo-bep',
    title: 'Sơ chế không tanh & Mẹo nấu phòng trọ',
    items: [
      {
        head: 'Khử mùi tanh cá & thịt heo',
        body: 'Rửa cá với chút muối hạt + chanh/giấm hoặc nước vo gạo; chần sơ thịt heo 2 phút với vài lát gừng đập dập rồi rửa lại trước khi kho/nấu canh.',
      },
      {
        head: 'Nấu ăn bằng 1 nồi cơm điện',
        body: 'Tận dụng xửng hấp phía trên khi đang nấu cơm để hấp trứng, hấp rau củ hoặc hấp cá — vừa tiết kiệm điện vừa rút ngắn một nửa thời gian nấu.',
      },
      {
        head: 'Mẹo nêm nếm cơ bản cho người mới',
        body: 'Công thức nêm nhanh cho 1 người: món xào dùng 1/2 mcf hạt nêm + 1 mcf dầu hào/nước tương; món kho dùng 1 mc nước mắm + 1 mcf đường + 1/2 mcf tiêu.',
      },
    ],
  },
];

export class TrangCamNang extends TrangCoSo {
  constructor(vung_chua) {
    super(vung_chua);
    this.vung_chua = vung_chua;
  }

  khoi_tao() {
    let activeTab = CAM_NANG_NHOM[0].id;
    let query = '';
    this.vung_chua.innerHTML = `
      ${backHeading('Cẩm nang đi chợ & Mẹo bếp', 'guide-back')}
      <section class="card guide-card">
        <p class="auth-copy">Bí kíp thực tế giúp sinh viên năm nhất chọn đồ tươi ngon, bảo quản lâu trong tủ lạnh mini và tự tin vào bếp phòng trọ.</p>
        <div class="guide-search-row">
          <input type="search" id="guide-search" placeholder="Tìm nhanh (vd: thịt heo, rau muống, không tanh, nồi cơm điện)…" aria-label="Tìm mẹo bếp">
        </div>
        <div class="guide-tabs" role="tablist" aria-label="Nhóm cẩm nang"></div>
        <div id="guide-list" class="guide-list"></div>
      </section>
    `;
    const tabsEl = this.vung_chua.querySelector('.guide-tabs');
    const listEl = this.vung_chua.querySelector('#guide-list');
    const searchEl = this.vung_chua.querySelector('#guide-search');

    const render = () => {
      tabsEl.replaceChildren();
      for (const nhom of CAM_NANG_NHOM) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = `guide-tab${nhom.id === activeTab && !query ? ' is-active' : ''}`;
        b.textContent = nhom.title;
        b.onclick = () => {
          activeTab = nhom.id;
          query = '';
          searchEl.value = '';
          render();
        };
        tabsEl.append(b);
      }

      listEl.replaceChildren();
      const q = query.trim().toLowerCase();
      const source = q
        ? CAM_NANG_NHOM.flatMap((g) => g.items)
        : (CAM_NANG_NHOM.find((g) => g.id === activeTab)?.items || []);
      const filtered = q
        ? source.filter(
            (i) => i.head.toLowerCase().includes(q) || i.body.toLowerCase().includes(q),
          )
        : source;

      if (!filtered.length) {
        const p = document.createElement('p');
        p.textContent = 'Không tìm thấy mẹo phù hợp với từ khóa này.';
        listEl.append(p);
        return;
      }
      for (const item of filtered) {
        const art = document.createElement('article');
        art.className = 'guide-item';
        const h = document.createElement('h3');
        h.textContent = item.head;
        const p = document.createElement('p');
        p.textContent = item.body;
        art.append(h, p);
        listEl.append(art);
      }
    };

    searchEl.oninput = () => {
      query = searchEl.value;
      render();
    };
    render();
  }
}

export function khoi_tao_cam_nang(vung_chua) {
  return new TrangCamNang(vung_chua).khoi_tao();
}
