-- Bổ sung đầy đủ thuộc tính và nguyên liệu còn thiếu cho 5 đề xuất đang chờ duyệt
-- (223: Đậu hũ hấp hành, 224: Đậu hũ áp chảo giòn, 516: Rau muống luộc, 20585: Rau lang luộc, 20586: Canh rau ngót nấu thịt bằm)

-- 1. 223 - Đậu hũ hấp hành
UPDATE dbo.DeXuatMon
SET loaiMon = N'LUOC_HAP',
    moTaNgan = N'Đậu hũ mềm mịn hấp cùng hành lá thơm lừng và nước tương đậm đà, thanh đạm dễ làm.',
    thoiGianChuanBi = 5,
    thoiGianNau = 10,
    doKho = N'Dễ',
    meoNau = N'Trụng sơ đậu hũ qua nước sôi trước khi hấp giúp khử mùi và đậu không bị vỡ.',
    duongDanAnh = N'/assets/dishes/dau-hu-non-hap-tuong.jpg',
    huongDanCheBien = N'Cắt đậu hũ thành miếng vừa ăn, xếp ra đĩa sâu lòng.
Rắc hành lá cắt nhỏ lên trên, rưới nước tương, dầu ăn và chút tiêu xay.
Cho đĩa đậu hũ vào nồi hấp cách thủy khoảng 10 phút là chín, dùng nóng với cơm.'
WHERE maDeXuat = 223 AND trangThaiDuyet = N'CHO_DUYET';

IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 223 AND soDong = 2)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (223, 2, N'hành lá', 10.000, N'g');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 223 AND soDong = 3)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (223, 3, N'nước tương', 1.000, N'muỗng canh');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 223 AND soDong = 4)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (223, 4, N'dầu ăn', 1.000, N'muỗng cà phê');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 223 AND soDong = 5)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (223, 5, N'tiêu', 0.250, N'muỗng cà phê');

-- 2. 224 - Đậu hũ áp chảo giòn
UPDATE dbo.DeXuatMon
SET loaiMon = N'CHIEN_RAN',
    moTaNgan = N'Đậu hũ áp chảo vàng giòn bên ngoài, mềm béo bên trong, tiết kiệm dầu ăn.',
    thoiGianChuanBi = 5,
    thoiGianNau = 12,
    doKho = N'Dễ',
    meoNau = N'Thấm khô bề mặt đậu hũ bằng khăn giấy trước khi áp chảo để không bị bắn dầu và nhanh vàng giòn.',
    duongDanAnh = N'/assets/dishes/dau-hu-chien-sa-ot.jpg',
    huongDanCheBien = N'Cắt đậu hũ thành miếng vuông dày vừa ăn, thấm ráo nước và rắc chút muối.
Làm nóng chảo với ít dầu ăn, cho đậu hũ vào áp chảo lửa vừa đến khi vàng giòn hai mặt.
Rắc thêm hành lá cắt nhỏ đảo nhanh rồi gắp ra đĩa, chấm cùng nước tương.'
WHERE maDeXuat = 224 AND trangThaiDuyet = N'CHO_DUYET';

IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 224 AND soDong = 2)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (224, 2, N'dầu ăn', 1.000, N'muỗng canh');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 224 AND soDong = 3)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (224, 3, N'muối', 0.250, N'muỗng cà phê');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 224 AND soDong = 4)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (224, 4, N'hành lá', 5.000, N'g');

-- 3. 516 - Rau muống luộc
UPDATE dbo.DeXuatMon
SET loaiMon = N'LUOC_HAP',
    moTaNgan = N'Rau muống luộc xanh giòn thanh mát, giữ trọn vị ngọt tự nhiên cho bữa cơm sinh viên.',
    thoiGianChuanBi = 5,
    thoiGianNau = 5,
    doKho = N'Dễ',
    meoNau = N'Đun nước thật sôi mới thả rau và mở nắp nồi lúc luộc để rau giữ màu xanh mướt.',
    duongDanAnh = N'/assets/dishes/rau-lang-luoc.jpg'
WHERE maDeXuat = 516 AND trangThaiDuyet = N'CHO_DUYET';

IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 516 AND soDong = 3)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (516, 3, N'muối', 0.500, N'muỗng cà phê');

-- 4. 20585 - Rau lang luộc
UPDATE dbo.DeXuatMon
SET loaiMon = N'LUOC_HAP',
    moTaNgan = N'Rau khoai lang luộc mềm ngọt, thanh nhiệt, chế biến cực nhanh chỉ trong 10 phút.',
    thoiGianChuanBi = 5,
    thoiGianNau = 5,
    doKho = N'Dễ',
    meoNau = N'Chỉ luộc rau lang khoảng 2–3 phút sau khi nước sôi lại để rau chín tới, không bị nhũn.',
    duongDanAnh = N'/assets/dishes/rau-lang-luoc.jpg',
    huongDanCheBien = N'Nhặt lấy phần đọt non và lá xanh của rau lang, rửa sạch nhiều lần với nước rồi để ráo.
Đun sôi nước lọc cùng chút muối, thả rau lang vào nhấn chìm đều.
Luộc khoảng 2–3 phút cho rau chín tới rồi vớt ra đĩa, dùng kèm nước mắm hoặc nước tương.'
WHERE maDeXuat = 20585 AND trangThaiDuyet = N'CHO_DUYET';

IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 20585 AND soDong = 3)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (20585, 3, N'muối', 0.500, N'muỗng cà phê');

-- 5. 20586 - Canh rau ngót nấu thịt bằm
UPDATE dbo.DeXuatMon
SET loaiMon = N'CANH',
    moTaNgan = N'Canh rau ngót ngọt thanh nấu cùng thịt heo bằm mềm thơm, món canh quốc dân dễ nấu.',
    thoiGianChuanBi = 8,
    thoiGianNau = 12,
    doKho = N'Dễ',
    meoNau = N'Vò nhẹ lá rau ngót sau khi rửa giúp lá mềm hơn và nước canh ngọt đậm đà hơn.',
    duongDanAnh = N'/assets/dishes/canh-rau-ngot.jpg',
    huongDanCheBien = N'Tuốt lá rau ngót, rửa sạch và vò nhẹ cho lá hơi dập; hành tím bóc vỏ băm nhỏ.
Phi thơm hành tím với ít dầu ăn, cho thịt bằm vào đảo săn cùng chút nước mắm.
Đổ nước lọc vào đun sôi, hớt bọt rồi thả rau ngót vào nấu thêm 3–4 phút, nêm hạt nêm và muối vừa ăn rồi tắt bếp.'
WHERE maDeXuat = 20586 AND trangThaiDuyet = N'CHO_DUYET';

IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 20586 AND soDong = 3)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (20586, 3, N'nước lọc', 500.000, N'ml');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 20586 AND soDong = 4)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (20586, 4, N'hành tím', 1.000, N'củ');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 20586 AND soDong = 5)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (20586, 5, N'dầu ăn', 1.000, N'muỗng cà phê');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 20586 AND soDong = 6)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (20586, 6, N'nước mắm', 1.000, N'muỗng cà phê');
IF NOT EXISTS (SELECT 1 FROM dbo.DeXuatThanhPhan WHERE maDeXuat = 20586 AND soDong = 7)
INSERT INTO dbo.DeXuatThanhPhan (maDeXuat, soDong, tenNguyenLieuDeXuat, soLuong, donViDeXuat)
VALUES (20586, 7, N'muối', 0.500, N'muỗng cà phê');
