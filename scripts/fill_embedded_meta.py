"""
fill_embedded_meta.py
---------------------
Điền [MÔ TẢ], [CHUẨN BỊ|NẤU|ĐỘ KHÓ] và [MẸO] vào cột huongDanCheBien
của PhienBanMon cho 70 món ăn trong database Comi_Development.

Chỉ UPDATE trực tiếp cột huongDanCheBien, KHÔNG tạo version mới.
Chỉ update bản phiên bản đang có trangThaiPhienBan = 'HIEU_LUC'.

Usage:
    python scripts/fill_embedded_meta.py           # dry run (preview only)
    python scripts/fill_embedded_meta.py --apply   # commit to DB
"""

import re
import sys
from typing import Optional

sys.path.insert(0, ".")

import sqlalchemy as sa

from backend.app.development_db import development_engine, require_development
from backend.app.models import metadata as sa_metadata

# ---------------------------------------------------------------------------
# Dữ liệu meta cho 70 món
# ---------------------------------------------------------------------------
DISH_META: dict[int, dict] = {
    1313: {"mota": "Rau tươi luộc chín mềm, chấm nước tương tỏi ớt đậm đà, thanh mát dễ ăn.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Luộc vừa chín tới để rau giữ màu xanh đẹp, không luộc quá lâu sẽ bị nhũn."},
    1314: {"mota": "Lạc rang giòn thơm vị muối vừa ăn, món ăn kèm đơn giản bổ dưỡng.", "cb": 5, "nau": 15, "dokho": "Dễ", "meo": "Rang lửa nhỏ đều tay, khi lạc bắt đầu thơm thì giảm lửa để không bị cháy."},
    1315: {"mota": "Đậu rán vàng giòn bên ngoài, mềm bên trong, chấm nước tương tỏi ớt chua ngọt.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Thấm khô đậu trước khi rán để không bắn dầu và vỏ giòn hơn."},
    1316: {"mota": "Bắp cải xào tỏi thơm, giòn ngon, thanh nhẹ dễ ăn kèm cơm.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Xào lửa lớn nhanh tay để bắp cải giữ độ giòn và màu xanh đẹp."},
    1317: {"mota": "Thịt kho tiêu đậm đà, thấm vị, nước kho sánh béo ngậy ăn kèm cơm trắng.", "cb": 15, "nau": 30, "dokho": "Trung bình", "meo": "Ướp thịt ít nhất 15 phút cho thấm gia vị, kho lửa nhỏ cho thịt mềm và nước sánh."},
    1318: {"mota": "Canh bí đỏ ngọt tự nhiên nấu với thịt bằm đậm đà, bổ dưỡng dễ nấu.", "cb": 15, "nau": 20, "dokho": "Dễ", "meo": "Phi thơm hành trước khi cho thịt vào xào, bí đỏ cắt đều để chín đồng đều."},
    1336: {"mota": "Canh cà chua trứng chua ngọt tự nhiên, màu sắc hấp dẫn, nấu nhanh đơn giản.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Đánh trứng loãng rồi đổ từ từ vào nồi đang sôi để trứng chín tơi đẹp."},
    1337: {"mota": "Đậu phụ mềm sốt cà chua đậm vị, chua ngọt hài hòa, ăn kèm cơm rất bắt.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Rán đậu vàng sơ trước khi cho vào sốt để đậu giữ form và thấm vị hơn."},
    1338: {"mota": "Cải ngồng xào tỏi thơm giòn, giữ trọn vị ngọt tự nhiên của rau.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Chần sơ cải ngồng qua nước sôi trước khi xào nếu muốn rau chín đều hơn."},
    1339: {"mota": "Khoai tây xào tỏi vàng thơm, giòn mềm vừa phải, món ăn kèm quen thuộc.", "cb": 15, "nau": 15, "dokho": "Dễ", "meo": "Ngâm khoai tây vào nước muối loãng sau khi thái để không bị thâm đen."},
    1340: {"mota": "Rau lang luộc chín mềm, chấm nước tương tỏi ớt thanh mát bổ dưỡng.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Chỉ luộc phần ngọn rau lang, luộc vừa chín tới để giữ màu xanh đẹp."},
    1341: {"mota": "Canh nấm rơm đậu hũ thanh đạm, nước dùng ngọt tự nhiên, phù hợp ăn chay.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Cho đậu hũ vào sau cùng để không bị vỡ nát, nêm nhạt vừa phải."},
    1342: {"mota": "Mướp xào nấm thơm ngon, nước ngọt tự nhiên, thanh mát dễ tiêu.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Mướp xào nhanh lửa lớn, không nên nấu lâu sẽ bị nhũn và mất nước."},
    1343: {"mota": "Canh cải ngọt thịt bằm ngọt thanh, đơn giản mà đậm đà, bổ dưỡng mỗi ngày.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Cho thịt vào khi nước sôi để thịt tơi không bị vón cục."},
    1344: {"mota": "Canh rau ngót thịt bằm ngọt tự nhiên, giàu dinh dưỡng, nấu nhanh ăn ngon.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Rau ngót cho vào sau cùng khi nước đã sôi, chỉ đun thêm 2-3 phút là đủ."},
    1367: {"mota": "Su su luộc chín giòn mát, chấm nước tương tỏi ớt thanh nhẹ dễ ăn.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Luộc su su vừa chín tới để giữ độ giòn, không nên luộc quá lâu."},
    1368: {"mota": "Cải thảo xào tỏi mềm ngọt tự nhiên, đơn giản nhanh gọn ăn kèm cơm.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Cải thảo nhiều nước nên xào lửa lớn nhanh tay, nêm ít muối vì rau sẽ tiết nước."},
    1369: {"mota": "Khổ qua xào trứng vị đắng nhẹ đặc trưng hòa quyện với trứng mềm thơm.", "cb": 15, "nau": 15, "dokho": "Dễ", "meo": "Chà muối khổ qua trước khi xào để bớt đắng, vắt bỏ nước rồi mới cho vào chảo."},
    1370: {"mota": "Nấm rơm kho tiêu đậm đà thấm vị, hương thơm nấm tự nhiên hấp dẫn.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Cho nhiều tiêu để tạo hương thơm đặc trưng, kho lửa nhỏ cho nấm thấm đều."},
    1371: {"mota": "Đậu hũ kho tiêu đậm vị thơm ngon, protein cao phù hợp bữa cơm hàng ngày.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Rán sơ đậu hũ trước khi kho để đậu không bị vỡ và thấm gia vị tốt hơn."},
    1372: {"mota": "Cà tím kho nước tương đậm đà mềm bùi, hương vị đậm chất bữa cơm Việt.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Ngâm cà tím vào nước muối loãng sau khi cắt để không bị thâm và bớt đắng."},
    1414: {"mota": "Cơm trắng dẻo thơm nấu bằng nồi cơm điện, nền tảng của mọi bữa ăn.", "cb": 5, "nau": 30, "dokho": "Dễ", "meo": "Vo gạo 2-3 lần cho đến khi nước trong, tỉ lệ gạo:nước = 1:1,2 cho cơm dẻo vừa."},
    1415: {"mota": "Cơm trắng dẻo thơm nấu truyền thống bằng nồi trên bếp gas.", "cb": 5, "nau": 25, "dokho": "Trung bình", "meo": "Đun sôi lửa lớn rồi hạ nhỏ, để lửa liu riu 15 phút cho cơm chín đều không bị khê."},
    1586: {"mota": "Canh bí đao đậu hũ nấm rơm thanh mát, nhẹ nhàng bổ dưỡng phù hợp ăn chay.", "cb": 15, "nau": 20, "dokho": "Dễ", "meo": "Bí đao cắt mỏng vừa phải để chín đều, không nên nấu quá lâu sẽ bị nhũn."},
    1589: {"mota": "Canh cải thảo nấm rơm ngọt thanh nhẹ nhàng, dễ nấu nhanh gọn.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Cho cải thảo vào sau cùng vì rau chín rất nhanh, chỉ cần đun 3-4 phút là đủ."},
    1590: {"mota": "Cháo bí đỏ nấm rơm sánh mịn ngọt tự nhiên, bổ dưỡng dễ tiêu.", "cb": 15, "nau": 30, "dokho": "Dễ", "meo": "Rang gạo sơ trước khi nấu cháo để cháo thơm hơn và sánh mịn hơn."},
    1593: {"mota": "Đậu hũ áp chảo vàng giòn sốt cà chua chua ngọt đậm đà hấp dẫn.", "cb": 10, "nau": 20, "dokho": "Trung bình", "meo": "Thấm khô đậu hũ trước khi áp chảo để vỏ vàng giòn không bị bắn dầu."},
    1594: {"mota": "Cháo thịt heo bằm trứng gà nóng hổi bổ dưỡng, dễ tiêu phù hợp mọi bữa.", "cb": 15, "nau": 35, "dokho": "Dễ", "meo": "Cho trứng vào khi cháo đã sánh, khuấy nhẹ để trứng chín tơi đẹp."},
    1597: {"mota": "Cà tím kho nấm rơm đậm đà thơm ngon, hai nguyên liệu bổ trợ nhau hoàn hảo.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Xào nấm sơ trước để nấm ra bớt nước, kho cùng cà tím sẽ thấm vị hơn."},
    1598: {"mota": "Canh bí đỏ thịt heo bằm ngọt bùi đậm đà, nấu nhanh bổ dưỡng mỗi ngày.", "cb": 15, "nau": 20, "dokho": "Dễ", "meo": "Xào thịt bằm chín tới trước khi cho nước vào, bí đỏ cắt đều để chín đồng đều."},
    1604: {"mota": "Cải thảo xào nấm rơm chay thơm ngon giòn ngọt, đơn giản tốt cho sức khỏe.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Xào lửa lớn nhanh tay, nêm vừa muối vì cải thảo và nấm rơm đã có vị ngọt tự nhiên."},
    1605: {"mota": "Bắp cải xào cà chua trứng gà màu sắc hấp dẫn, chua ngọt vừa miệng.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Xào cà chua chín mềm trước để ra nước chua, sau mới cho bắp cải và trứng vào."},
    1608: {"mota": "Canh cải thảo đậu hũ chay thanh mát nhẹ nhàng, bổ dưỡng phù hợp ăn chay.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Cho đậu hũ vào sau cùng để không bị nát, nêm nhạt tay vừa phải."},
    1609: {"mota": "Thịt heo xay rim nước mắm đậm đà thấm vị, ăn với cơm nóng rất hao cơm.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Rim lửa nhỏ cho đến khi nước sệt lại và thịt thấm đều gia vị."},
    1612: {"mota": "Canh bí đỏ đậu phộng chay ngọt bùi thơm đặc biệt, bổ dưỡng dễ nấu.", "cb": 10, "nau": 25, "dokho": "Dễ", "meo": "Rang đậu phộng sơ trước để thơm hơn, cho vào cùng bí đỏ để nấu cùng lúc."},
    1613: {"mota": "Trứng hấp mềm mịn sốt thịt heo bằm đậm đà, món ăn ngon miệng bổ dưỡng.", "cb": 15, "nau": 20, "dokho": "Trung bình", "meo": "Đánh trứng với nước ấm tỉ lệ 1:1 để trứng hấp mịn, lọc qua rây để loại bọt."},
    1616: {"mota": "Bún đậu hũ trộn dưa leo chay tươi mát, thanh nhẹ dễ ăn phù hợp bữa sáng.", "cb": 15, "nau": 10, "dokho": "Dễ", "meo": "Rán đậu hũ vàng đều, dưa leo thái mỏng ngâm nước đá để giòn hơn."},
    1617: {"mota": "Bánh mì trứng ốp la dưa leo nhanh gọn, no lâu, bữa sáng đơn giản tiện lợi.", "cb": 5, "nau": 10, "dokho": "Dễ", "meo": "Chiên trứng lửa vừa, lòng đỏ còn hơi sống để ăn béo ngậy hơn."},
    1628: {"mota": "Bánh mì đậu hũ áp chảo cà chua chay thơm ngon no bụng, bữa sáng lý tưởng.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Áp chảo đậu hũ lửa vừa đến khi vàng đều cả hai mặt rồi mới cho sốt cà chua vào."},
    1629: {"mota": "Bún nước cà chua đậu hũ chay nóng hổi chua ngọt thanh, ấm bụng dễ ăn.", "cb": 15, "nau": 20, "dokho": "Dễ", "meo": "Xào cà chua chín kỹ để ra hết nước chua, nước dùng sẽ đậm vị và đẹp màu hơn."},
    1630: {"mota": "Bún xào bắp cải cà rốt đậu hũ chay nhiều rau tươi ngon, bổ dưỡng cân bằng.", "cb": 15, "nau": 15, "dokho": "Trung bình", "meo": "Trần bún sơ qua nước sôi trước khi xào để bún không bị dính và chín đều hơn."},
    1631: {"mota": "Cháo đậu xanh cà vỏ ngọt thanh bổ dưỡng, dễ tiêu phù hợp mọi lứa tuổi.", "cb": 10, "nau": 40, "dokho": "Dễ", "meo": "Ngâm đậu xanh 2 tiếng trước khi nấu để đậu mau mềm và cháo nhanh sánh hơn."},
    1632: {"mota": "Cơm chiên nấm rơm cà rốt chay thơm ngon đủ chất, biến tấu từ cơm nguội tiện lợi.", "cb": 15, "nau": 15, "dokho": "Trung bình", "meo": "Dùng cơm nguội để hạt cơm tơi không bị dính khi chiên, lửa lớn xào nhanh tay."},
    1633: {"mota": "Bún nước thịt heo bằm cà chua đậm vị chua ngọt hài hòa, ăn sáng no lâu.", "cb": 15, "nau": 20, "dokho": "Dễ", "meo": "Xào cà chua và thịt bằm thật chín trước để nước dùng đậm vị, nêm thêm chút đường cân bằng vị."},
    1634: {"mota": "Cháo thịt bằm đậu hũ cà chua sánh mịn đủ chất, bữa sáng ấm bụng bổ dưỡng.", "cb": 15, "nau": 35, "dokho": "Dễ", "meo": "Cho thịt bằm vào khi cháo gần sánh để thịt tơi không bị vón cục."},
    1635: {"mota": "Bánh mì thịt bằm sốt cà chua đậm đà thơm ngon, bữa sáng no lâu tiện lợi.", "cb": 15, "nau": 20, "dokho": "Dễ", "meo": "Xào thịt chín kỹ trước khi cho sốt cà chua vào, nêm đủ vị để sốt thấm đều."},
    1636: {"mota": "Cơm chiên trứng cà rốt vàng thơm hấp dẫn, món ăn tận dụng cơm nguội ngon miệng.", "cb": 10, "nau": 15, "dokho": "Trung bình", "meo": "Đánh trứng vào cơm trước khi chiên để từng hạt cơm bọc trứng, chiên lửa lớn."},
    1637: {"mota": "Bún xào thịt bằm cải thảo cà rốt đầy đủ dinh dưỡng, đậm vị dễ ăn.", "cb": 15, "nau": 15, "dokho": "Trung bình", "meo": "Xào thịt bằm chín trước, trần bún sơ qua nước sôi, xào nhanh lửa lớn để bún không dính."},
    1643: {"mota": "Bánh mì nấm rơm áp chảo dưa leo chay thơm ngon tươi mát, bữa sáng nhẹ nhàng.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Áp chảo nấm rơm lửa lớn để nấm vàng thơm, không để nấm ra quá nhiều nước."},
    1644: {"mota": "Miến trộn nấm rơm đậu hũ chay dai ngon, nhiều rau thanh mát dễ ăn.", "cb": 15, "nau": 10, "dokho": "Dễ", "meo": "Ngâm miến vừa đủ mềm không ngâm quá lâu sẽ bị nát khi trộn."},
    1645: {"mota": "Nui xào cà rốt nấm rơm đậu hũ đủ màu sắc hấp dẫn, bổ dưỡng cân bằng.", "cb": 15, "nau": 20, "dokho": "Trung bình", "meo": "Luộc nui vừa chín tới rồi xào, xào lửa lớn nhanh tay để nui không bị nát."},
    1646: {"mota": "Xôi đậu xanh dẻo thơm bùi ngọt tự nhiên, bữa sáng truyền thống no lâu.", "cb": 60, "nau": 30, "dokho": "Trung bình", "meo": "Ngâm gạo nếp và đậu xanh riêng ít nhất 4 tiếng, trộn đều trước khi nấu."},
    1647: {"mota": "Cháo bí đỏ đậu xanh cà vỏ ngọt bùi thơm bổ dưỡng, dễ tiêu ăn sáng lý tưởng.", "cb": 15, "nau": 40, "dokho": "Dễ", "meo": "Ngâm đậu xanh trước 2 tiếng, nấu đậu chín trước rồi mới cho gạo và bí đỏ vào."},
    1653: {"mota": "Nui sốt cà chua thịt heo xay đậm đà thơm ngon kiểu Ý biến tấu Việt dễ làm.", "cb": 15, "nau": 25, "dokho": "Trung bình", "meo": "Xào thịt và cà chua thật kỹ cho ra vị chua ngọt đậm, luộc nui vừa chín tới al dente."},
    1654: {"mota": "Miến xào thịt bằm cà rốt dai ngon đủ chất, biến tấu đơn giản từ nguyên liệu quen thuộc.", "cb": 15, "nau": 15, "dokho": "Trung bình", "meo": "Xào thịt bằm chín vàng trước, miến ngâm mềm vừa đủ, xào nhanh lửa lớn."},
    1655: {"mota": "Cháo gà xé nấm rơm cà rốt thơm ngon bổ dưỡng, nước dùng ngọt tự nhiên từ gà.", "cb": 20, "nau": 45, "dokho": "Trung bình", "meo": "Luộc gà với gừng và muối để nước dùng thơm ngon, xé nhỏ thịt gà rồi mới cho vào cháo."},
    1656: {"mota": "Bánh mì chấm xíu mại sốt cà chua đậm đà thơm ngon, bữa sáng no lâu hấp dẫn.", "cb": 15, "nau": 25, "dokho": "Trung bình", "meo": "Nhào xíu mại vừa tay không quá chắc, vo tròn đều nhau để chín đồng đều khi hấp."},
    1657: {"mota": "Bún trộn gà xé dưa leo tươi mát chua ngọt hài hòa, bữa sáng nhẹ nhàng dễ ăn.", "cb": 20, "nau": 30, "dokho": "Trung bình", "meo": "Xé gà nhỏ dọc thớ thịt để miếng gà đẹp và thấm nước trộn hơn."},
    1673: {"mota": "Su su cà rốt xào nấm rơm giòn ngọt tự nhiên, nhiều màu sắc hấp dẫn.", "cb": 15, "nau": 15, "dokho": "Dễ", "meo": "Thái mỏng đều tay để su su và cà rốt chín cùng lúc, xào lửa lớn giữ độ giòn."},
    1674: {"mota": "Đậu hũ hấp tương gừng thơm nồng ấm áp, món chay đơn giản mà tinh tế.", "cb": 15, "nau": 15, "dokho": "Trung bình", "meo": "Hấp đậu hũ cho chín trước rồi mới rưới sốt tương gừng nóng lên trên để thấm vị."},
    1675: {"mota": "Canh cà chua nấm rơm đậu hũ chay chua ngọt thanh mát, đơn giản bổ dưỡng.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Xào cà chua chín nát trước để ra hết vị chua, nước canh sẽ đậm đà hơn."},
    1676: {"mota": "Bí đao kho chay đậm đà thấm vị, bí đao mềm ngọt bùi ngậy rất bắt cơm.", "cb": 10, "nau": 25, "dokho": "Dễ", "meo": "Kho lửa nhỏ lâu cho bí đao thấm đều gia vị và nước kho sánh lại."},
    1677: {"mota": "Đậu hũ kho nấm rơm đậm đà thơm ngon, hai nguyên liệu chay kết hợp hoàn hảo.", "cb": 10, "nau": 20, "dokho": "Dễ", "meo": "Rán sơ đậu hũ trước khi kho để đậu không bị vỡ và hút gia vị tốt hơn."},
    1678: {"mota": "Ức gà kho gừng thơm ấm đậm đà, thịt gà mềm thấm vị ăn kèm cơm rất ngon.", "cb": 15, "nau": 25, "dokho": "Trung bình", "meo": "Ướp gà với gừng ít nhất 15 phút, kho lửa vừa để gà chín mềm không bị khô."},
    1679: {"mota": "Bắp cải xào ức gà giòn ngon nhiều đạm, bổ dưỡng đơn giản cho bữa cơm.", "cb": 15, "nau": 15, "dokho": "Trung bình", "meo": "Thái gà mỏng đều tay, xào gà chín trước rồi mới cho bắp cải vào xào cùng."},
    1680: {"mota": "Cải thảo xào thịt bằm ngọt mềm đậm vị, món ăn kèm cơm quen thuộc dễ nấu.", "cb": 10, "nau": 15, "dokho": "Dễ", "meo": "Xào thịt bằm chín vàng trước, cải thảo cho vào sau xào nhanh lửa lớn để giữ vị giòn."},
    1681: {"mota": "Trứng chiên nấm rơm thơm vàng mềm ngon, bổ dưỡng đơn giản nhanh gọn.", "cb": 10, "nau": 10, "dokho": "Dễ", "meo": "Xào nấm rơm chín trước rồi mới đổ trứng vào, để lửa vừa cho trứng chín vàng đều."},
    1682: {"mota": "Canh ức gà su su cà rốt ngọt thanh bổ dưỡng, nước dùng trong veo hấp dẫn.", "cb": 15, "nau": 25, "dokho": "Trung bình", "meo": "Ninh gà sơ rồi hớt bọt cho nước dùng trong, su su và cà rốt cho vào sau để không bị nhũn."},
    1732: {"mota": "Cà chua đảo mềm chín ngọt tự nhiên, đơn giản nhanh gọn ăn kèm bữa cơm.", "cb": 5, "nau": 10, "dokho": "Dễ", "meo": "Đảo lửa vừa đến khi cà chua mềm và ra nước, nêm chút đường để cân bằng vị chua."},
    1735: {"mota": "Cà chua đảo mềm chín ngọt tự nhiên, đơn giản nhanh gọn ăn kèm bữa cơm.", "cb": 5, "nau": 10, "dokho": "Dễ", "meo": "Đảo lửa vừa đến khi cà chua mềm và ra nước, nêm chút đường để cân bằng vị chua."},
}

# ---------------------------------------------------------------------------
# Regex patterns để strip các tag cũ
# ---------------------------------------------------------------------------
_RE_MO_TA = re.compile(r"^\[MÔ TẢ:[^\]]*\]\s*\n?", re.MULTILINE)
_RE_CHUAN_BI = re.compile(r"^\[CHUẨN BỊ:[^\]]*\]\s*\n?", re.MULTILINE)
_RE_MEO = re.compile(r"\n?\[MẸO:[^\]]*\]\s*$", re.MULTILINE)


def strip_old_tags(text: Optional[str]) -> str:
    """Xóa các tag [MÔ TẢ:...], [CHUẨN BỊ:...|NẤU:...|ĐỘ KHÓ:...], [MẸO:...] nếu đã có."""
    if not text:
        return ""
    text = _RE_MO_TA.sub("", text)
    text = _RE_CHUAN_BI.sub("", text)
    text = _RE_MEO.sub("", text)
    return text.strip()


def build_new_content(meta: dict, existing: Optional[str]) -> str:
    """
    Xây dựng nội dung huongDanCheBien mới theo format:
    [MÔ TẢ: ...]
    [CHUẨN BỊ: X phút | NẤU: X phút | ĐỘ KHÓ: ...]

    <instructions hiện có>

    [MẸO: ...]
    """
    core = strip_old_tags(existing)

    header = (
        f"[MÔ TẢ: {meta['mota']}]\n"
        f"[CHUẨN BỊ: {meta['cb']} phút | NẤU: {meta['nau']} phút | ĐỘ KHÓ: {meta['dokho']}]"
    )
    footer = f"[MẸO: {meta['meo']}]"

    if core:
        return f"{header}\n\n{core}\n\n{footer}"
    else:
        return f"{header}\n\n{footer}"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    apply = "--apply" in sys.argv

    require_development()
    engine = development_engine()

    tbl = sa_metadata.tables["dbo.PhienBanMon"]

    # Lấy danh sách maMon cần xử lý
    mon_ids = list(DISH_META.keys())

    with engine.connect() as conn:
        # Đọc tất cả phiên bản HIEU_LUC của các món cần update
        rows = conn.execute(
            sa.select(
                tbl.c.maPhienBan,
                tbl.c.maMon,
                tbl.c.tenMon,
                tbl.c.huongDanCheBien,
            ).where(
                sa.and_(
                    tbl.c.maMon.in_(mon_ids),
                    tbl.c.trangThaiPhienBan == "HIEU_LUC",
                )
            ).order_by(tbl.c.maMon)
        ).fetchall()

    print(f"Tìm thấy {len(rows)} bản phiên bản HIEU_LUC cho {len(mon_ids)} maMon được yêu cầu.")
    print()

    # Kiểm tra món nào không tìm thấy
    found_ids = {row.maMon for row in rows}
    missing = set(mon_ids) - found_ids
    if missing:
        print(f"⚠️  Không tìm thấy HIEU_LUC cho các maMon: {sorted(missing)}")
        print()

    updates = []
    for row in rows:
        ma_mon = row.maMon
        meta = DISH_META[ma_mon]
        new_content = build_new_content(meta, row.huongDanCheBien)
        updates.append({
            "maPhienBan": row.maPhienBan,
            "maMon": ma_mon,
            "tenMon": row.tenMon,
            "old": row.huongDanCheBien,
            "new": new_content,
        })

    # Preview
    sep = "─" * 70
    for u in updates:
        print(sep)
        print(f"maMon={u['maMon']} | maPhienBan={u['maPhienBan']} | {u['tenMon']}")
        print()
        print("  [TRƯỚC]")
        old_preview = (u["old"] or "(rỗng)")[:300]
        for line in old_preview.splitlines():
            print(f"    {line}")
        print()
        print("  [SAU]")
        new_preview = u["new"][:500]
        for line in new_preview.splitlines():
            print(f"    {line}")
        print()

    print(sep)
    print(f"Tổng cộng: {len(updates)} bản sẽ được cập nhật.")
    print()

    if not apply:
        print(">>> Dry run — không có gì được ghi vào DB.")
        print("    Chạy lại với --apply để commit.")
        return

    # Apply
    print("Đang apply updates...")
    with engine.begin() as conn:
        for u in updates:
            conn.execute(
                tbl.update()
                .where(tbl.c.maPhienBan == u["maPhienBan"])
                .values(huongDanCheBien=u["new"])
            )
            print(f"  ✓ maMon={u['maMon']} maPhienBan={u['maPhienBan']} — đã update")

    print()
    print(f"✅ Hoàn tất: {len(updates)} bản phiên bản đã được cập nhật huongDanCheBien.")


if __name__ == "__main__":
    main()
