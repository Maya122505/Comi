-- Tao 5 tai khoan Sinh vien (mat khau: Comi1234) cho DB remote / Render
IF NOT EXISTS (SELECT 1 FROM dbo.TaiKhoan WHERE email = N'sv01@comi.vn')
INSERT INTO dbo.TaiKhoan (hoTen, email, matKhauHash, vaiTro, trangThai, soLanDangNhapSai, ngayTao)
VALUES (N'Nguyễn Minh Anh', N'sv01@comi.vn', N'scrypt$32768$8$1$hm1wEmFI/xcRbaQWK0v90g==$xIo4ChrVh4WhKKF2ovG62rMY1dTB2+JN+mMoPVbhNCk=', N'SINH_VIEN', N'HOAT_DONG', 0, SYSUTCDATETIME());
IF NOT EXISTS (SELECT 1 FROM dbo.TaiKhoan WHERE email = N'sv02@comi.vn')
INSERT INTO dbo.TaiKhoan (hoTen, email, matKhauHash, vaiTro, trangThai, soLanDangNhapSai, ngayTao)
VALUES (N'Trần Quốc Bảo', N'sv02@comi.vn', N'scrypt$32768$8$1$v3k/9GWtX2VyWEgHWkPIug==$duEb9tPonO6phSiri93HnM+smPC6qdyMHSsnnpDw0XY=', N'SINH_VIEN', N'HOAT_DONG', 0, SYSUTCDATETIME());
IF NOT EXISTS (SELECT 1 FROM dbo.TaiKhoan WHERE email = N'sv03@comi.vn')
INSERT INTO dbo.TaiKhoan (hoTen, email, matKhauHash, vaiTro, trangThai, soLanDangNhapSai, ngayTao)
VALUES (N'Lê Thảo Vy', N'sv03@comi.vn', N'scrypt$32768$8$1$3UBb95tcQvBmTkRQwPJbAw==$oQ/T3SF8vcwjtcwxgDIhNtGshGC8+3Hsw+C92amySsc=', N'SINH_VIEN', N'HOAT_DONG', 0, SYSUTCDATETIME());
IF NOT EXISTS (SELECT 1 FROM dbo.TaiKhoan WHERE email = N'sv04@comi.vn')
INSERT INTO dbo.TaiKhoan (hoTen, email, matKhauHash, vaiTro, trangThai, soLanDangNhapSai, ngayTao)
VALUES (N'Phạm Gia Huy', N'sv04@comi.vn', N'scrypt$32768$8$1$SVp1CHNeIsEmnL4dZ6aHEg==$o5Pl2rCkTT0y0K3zl/XVVW/5ZeYPwy2wtHmqB4ruJ4g=', N'SINH_VIEN', N'HOAT_DONG', 0, SYSUTCDATETIME());
IF NOT EXISTS (SELECT 1 FROM dbo.TaiKhoan WHERE email = N'sv05@comi.vn')
INSERT INTO dbo.TaiKhoan (hoTen, email, matKhauHash, vaiTro, trangThai, soLanDangNhapSai, ngayTao)
VALUES (N'Hoàng Khánh Linh', N'sv05@comi.vn', N'scrypt$32768$8$1$aAo3gmCjhFYeaPoHZJUA3w==$/u4k3zBoqZCD+5GykYdxC92uhxO09HCtvILLlNvzJME=', N'SINH_VIEN', N'HOAT_DONG', 0, SYSUTCDATETIME());
