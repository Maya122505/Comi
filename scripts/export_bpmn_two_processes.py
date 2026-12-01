"""Two business processes requested by the user; preserve previous diagrams."""
from pathlib import Path
import xml.etree.ElementTree as E
import json,zipfile

ROOT=Path(__file__).resolve().parents[1]
source=(ROOT/'scripts/export_bpmn_split_20261108.py').read_text(encoding='utf-8')
prefix,tail=source.split("combined=E.Element",1)
ns={'__file__':str(ROOT/'scripts/export_bpmn_split_20261108.py')}
exec(compile(prefix,'bpmn-builder','exec'),ns)
old=ns['PAGES'][2]
nodes=[(i,l,r+(1 if r else 0),k,v) for i,l,r,k,v in old[3]]
nodes.append(('auth',0,1,'task','Đăng nhập và truy cập chức năng lập thực đơn'))
edges=[('s','auth',''),('auth','a','')]+[e for e in old[4] if e!=('s','a','')]
first=('01-lap-va-xac-nhan-thuc-don','01. Lập và xác nhận thực đơn','Sinh viên',nodes,edges,
'Đầu ra: thực đơn tuần đã xác nhận, dùng làm đầu vào cho Quy trình 02. Bao gồm đăng nhập, kiểm tra/bổ sung hồ sơ, lập phương án, đổi món và lưu. Ngân sách cho cả nhóm; món cùng bữa khác loại. Gạo nhập cho cả nhóm; không thêm khi có món tinh bột/món nước. Không ghi đè kế hoạch đã chốt.')
second=('02-di-cho-va-theo-doi-chi-tieu','02. Đi chợ và theo dõi chi tiêu','Sinh viên',[
('s',0,0,'start','Đã có thực đơn xác nhận từ Quy trình 01'),
('a',0,1,'task','Mở tuần và chọn tạo đợt mua hoặc đợt đã có'),
('g',0,2,'gateway','Tạo đợt mới?'),
('select',0,3,'task','Chọn các bữa chưa phân bổ'),
('existing',1,3,'task','Tải chi tiết đợt mua đã chọn'),
('check',1,4,'task','Kiểm tra phân bổ bữa và dữ liệu nguyên liệu đã chốt'),
('valid',1,5,'gateway','Dữ liệu hợp lệ?'),
('err',0,5,'task','Xem lỗi; tải lại và kiểm tra lựa chọn'),
('create',1,6,'task','Lưu đợt mua, phân bổ bữa và checklist đồng thời'),
('list',1,7,'task','Hiển thị danh sách nguyên liệu và dự kiến cần mua thêm'),
('buy',0,8,'task','Kiểm tra nguyên liệu sẵn có và mua thực phẩm khi cần'),
('state',0,9,'task','Cập nhật Cần mua, Đã có hoặc Đã mua'),
('update',1,10,'task','Lưu trạng thái; cập nhật số đếm và dự kiến cần mua thêm'),
('record',0,11,'gateway','Ghi hoặc sửa thực chi?'),
('amount',0,12,'task','Nhập tổng tiền thực tế và ngày mua'),
('validate',1,13,'task','Kiểm tra và lưu thực chi, ngày mua của đợt'),
('stats',0,14,'task','Chọn xem chi tiêu theo tuần hoặc tháng'),
('report',1,15,'task','Tổng hợp số liệu và biểu đồ theo kỳ được chọn'),
('view',0,16,'task','Đối chiếu thực chi, dự toán và tình trạng ghi nhận'),
('e',0,17,'end','Hoàn tất theo dõi chi tiêu')],
[('s','a',''),('a','g',''),('g','select','Có'),('g','existing','Không'),('select','check',''),('check','valid',''),('valid','err','Không'),('err','select','Chọn lại khi dữ liệu hợp lệ'),('valid','create','Có'),('create','list',''),('existing','list',''),('list','buy',''),('buy','state',''),('state','update',''),('update','record',''),('record','amount','Có'),('record','stats','Không'),('amount','validate',''),('validate','stats','Lưu thành công'),('stats','report',''),('report','view',''),('view','e','')],
'Đầu vào: thực đơn đã xác nhận. Một bữa/tối đa một đợt; chỉ cộng lượng cùng đơn vị snapshot. Đã có = đủ lượng cho đợt; Đã mua không giảm dự kiến cần mua thêm. Thực chi nhập tổng theo đợt, ngày không sau hôm nay; lỗi lưu thì giữ nội dung để sửa/thử lại. Tuần theo kế hoạch; tháng theo ngày mua. Chưa ghi tiền khác 0 VNĐ.')
out=ROOT/'docs/01-analysis/bpmn-to-be-20261108/hai-quy-trinh'
second[4][:]=[(a,b,'Chọn lại' if label=='Chọn lại khi dữ liệu hợp lệ' else label) for a,b,label in second[4]]
out.mkdir(parents=True,exist_ok=True)
ns.update(PAGES=[first,second],OUT=out)
exec(compile("combined=E.Element"+tail,'bpmn-export','exec'),ns)
for diagram in ns['combined']:
    if diagram.get('id') != second[0]:continue
    for flow in diagram.findall('.//mxCell'):
        pair=(flow.get('source'),flow.get('target'))
        if pair not in [('existing','list'),('record','stats')]:continue
        right=pair[0]=='existing';side='1' if right else '0';gutter=1110 if right else 130
        flow.set('style',flow.get('style')+f'exitX={side};exitY=0.5;entryX={side};entryY=0.5;')
        geom=flow.find('mxGeometry');arr=E.SubElement(geom,'Array',attrib={'as':'points'})
        rows={n[0]:n[2] for n in second[3]}
        for node in pair:
            kind=next(n[3] for n in second[3] if n[0]==node)
            E.SubElement(arr,'mxPoint',x=str(gutter),y=str(145+58+rows[node]*112+(42 if kind=='gateway' else 33)))
    single=E.Element('mxfile',host='app.diagrams.net',pages='1');single.append(E.fromstring(E.tostring(diagram)))
    E.ElementTree(single).write(out/(second[0]+'.drawio'),encoding='utf-8',xml_declaration=True)
E.ElementTree(ns['combined']).write(out/'MamPlan-BPMN-ToBe-TachQuyTrinh.drawio',encoding='utf-8',xml_declaration=True)
for helper in ('preview_bpmn_split.py','raster_bpmn_preview.py'):
    code=(ROOT/'.tmp'/helper).read_text(encoding='utf-8')
    code=code.replace("bpmn-to-be-20261108'","bpmn-to-be-20261108/hai-quy-trinh'")
    exec(compile(code,helper,'exec'),{'__file__':str(ROOT/'.tmp'/helper)})
with zipfile.ZipFile(out/'MamPlan-BPMN-2-QuyTrinh.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in out.iterdir():
        if f.suffix in ('.drawio','.svg','.png','.json'):z.write(f,f.name)
