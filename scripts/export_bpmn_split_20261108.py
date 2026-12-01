"""Create editable BPMN review copies. No app or Database changes."""
from pathlib import Path
import xml.etree.ElementTree as E
import json, textwrap, html

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/01-analysis/bpmn-to-be-20261108'
OUT.mkdir(parents=True,exist_ok=True)
# id, lane (0=actor, 1=system), row, kind, label
PAGES=[
('01-dang-nhap','01. Đăng nhập và phân quyền','Người dùng',[
('s',0,0,'start','Cần truy cập hệ thống'),('a',0,1,'task','Nhập email và mật khẩu'),('b',1,2,'task','Kiểm tra tài khoản, mật khẩu và thời gian tạm khóa'),('g',1,3,'gateway','Xác thực hợp lệ?'),('err',0,3,'task','Xem lỗi; sửa thông tin hoặc chờ hết thời gian khóa'),('c',1,4,'task','Tạo phiên; xác định vai trò'),('d',1,5,'task','Mở giao diện theo vai trò và tình trạng hồ sơ'),('e',0,6,'end','Đã truy cập hệ thống')],
[('s','a',''),('a','b',''),('b','g',''),('g','err','Không'),('err','a','Thử lại'),('g','c','Có'),('c','d',''),('d','e','')],
'UC 1. Đăng ký là thao tác tạo tài khoản riêng; không tự đăng nhập sau đăng ký. Mật khẩu sai 5 lần liên tiếp: tạm khóa 15 phút. Nếu không tải được hồ sơ, không kết luận hồ sơ thiếu.'),
('02-ho-so','02. Cấu hình hồ sơ ăn uống','Sinh viên',[
('s',0,0,'start','Cần khai báo hoặc đổi hồ sơ'),('a',0,1,'task','Chọn nhóm cấu hình và nhập thông tin'),('b',1,2,'task','Kiểm tra ngân sách, số người hoặc lựa chọn danh mục'),('g',1,3,'gateway','Dữ liệu hợp lệ?'),('err',0,3,'task','Xem lỗi và điều chỉnh'),('c',1,4,'task','Lưu nhóm cấu hình; giữ nguyên các nhóm khác'),('d',0,5,'task','Xem hồ sơ vừa cấu hình'),('e',0,6,'end','Hồ sơ được cập nhật')],
[('s','a',''),('a','b',''),('b','g',''),('g','err','Không'),('err','a','Sửa lại'),('g','c','Có'),('c','d',''),('d','e','')],
'UC 2.1–2.4. Ngân sách là tổng cho cả nhóm. Các nhóm: ngân sách + số người; dụng cụ; chế độ ăn + lịch chay; dị ứng + không muốn ăn. Lịch chay mặc định mùng 1 và 15 âm lịch, cho phép bỏ chọn. Không sửa kế hoạch đã xác nhận.'),
('03-lap-thuc-don','03. Lập và xác nhận thực đơn','Sinh viên',[
('s',0,0,'start','Cần lập kế hoạch tuần'),('a',1,1,'task','Kiểm tra hồ sơ ăn uống'),('g0',1,2,'gateway','Hồ sơ đầy đủ?'),('fix',0,2,'task','Bổ sung hồ sơ ăn uống'),('b',0,3,'task','Chọn tuần, bữa, số món, loại món và cơm kèm'),('c',1,4,'task','Ghép món; tính định lượng và kiểm tra ngân sách ngày, tuần'),('g1',1,5,'gateway','Có phương án phù hợp?'),('err',0,5,'task','Xem nguyên nhân; điều chỉnh cấu hình hoặc hồ sơ'),('d',0,6,'task','Xem trước thực đơn và dự toán'),('g2',0,7,'gateway','Chọn thao tác?'),('swap',1,7,'task','Lọc món thay thế; đổi món và tính lại dự toán'),('confirm',0,8,'task','Xác nhận lưu kế hoạch'),('check',1,9,'task','Kiểm tra lại dữ liệu, điều kiện và tuần chưa có kế hoạch'),('g3',1,10,'gateway','Đủ điều kiện lưu?'),('stale',0,10,'task','Xem lỗi; kiểm tra kế hoạch đã lưu hoặc tạo lại phương án'),('save',1,11,'task','Lưu kế hoạch và snapshot nguyên liệu đồng thời'),('e',0,12,'end','Xem thực đơn đã xác nhận'),('cancel',0,9,'end','Hủy; không lưu kế hoạch')],
[('s','a',''),('a','g0',''),('g0','fix','Không'),('fix','a','Kiểm tra lại'),('g0','b','Có'),('b','c',''),('c','g1',''),('g1','err','Không'),('err','b','Điều chỉnh'),('g1','d','Có'),('d','g2',''),('g2','swap','Đổi món'),('swap','d','Cập nhật'),('g2','b','Điều chỉnh'),('g2','confirm','Lưu'),('g2','cancel','Hủy'),('confirm','check',''),('check','g3',''),('g3','stale','Không'),('g3','save','Có'),('save','e','')],
'UC 3.1, 3.3. Món chính cùng bữa khác loại. Lượng món theo số người hồ sơ; gạo nhập cho cả nhóm. Cơm mặc định 1 lon, không thêm nếu có MON_TINH_BOT/MON_NUOC. Bản xem trước chưa là kế hoạch DB. Một tài khoản/tối đa một kế hoạch mỗi tuần. Không ghi đè kế hoạch đã xác nhận.'),
('04-tao-dot-mua','04. Tạo đợt mua','Sinh viên',[
('s',0,0,'start','Cần chuẩn bị nguyên liệu'),('a',0,1,'task','Chọn tuần có thực đơn xác nhận'),('b',1,2,'task','Lấy các bữa chưa được phân bổ'),('g0',1,3,'gateway','Còn bữa chưa phân bổ?'),('none',0,3,'end','Xem đợt đã có hoặc chọn tuần khác'),('c',0,4,'task','Chọn các bữa cho đợt mua'),('d',1,5,'task','Kiểm tra bữa thuộc kế hoạch, chưa phân bổ và nguồn đầy đủ'),('g1',1,6,'gateway','Dữ liệu hợp lệ?'),('err',0,6,'task','Xem lỗi; tải lại danh sách hoặc kiểm tra dữ liệu nguồn'),('save',1,7,'task','Tạo đợt; phân bổ bữa và lập checklist trong một giao dịch'),('e',0,8,'end','Mở chi tiết đợt mua')],
[('s','a',''),('a','b',''),('b','g0',''),('g0','none','Không'),('g0','c','Có'),('c','d',''),('d','g1',''),('g1','err','Không'),('err','c','Chọn lại khi hợp lệ'),('g1','save','Có'),('save','e','')],
'UC 4.1. Tên đợt tự sinh; không nhập ngày dự kiến mua. Một bữa/tối đa một đợt. Checklist mặc định Cần mua. Tổng hợp từ snapshot, có cả cơm kèm; không định giá lại. Chỉ cộng lượng cùng đơn vị; khác đơn vị thì giữ chi tiết nguồn.'),
('05-di-cho-thuc-chi','05. Đi chợ và ghi nhận thực chi','Sinh viên',[
('s',0,0,'start','Mở một đợt mua'),('a',1,1,'task','Hiển thị nguyên liệu, nguồn và dự kiến cần mua thêm'),('b',0,2,'task','Kiểm tra nguyên liệu; mua thực phẩm khi cần'),('c',0,3,'task','Chọn trạng thái Cần mua, Đã có hoặc Đã mua'),('d',1,4,'task','Lưu trạng thái; cập nhật số đếm và dự kiến cần mua thêm'),('g',0,5,'gateway','Ghi hoặc sửa thực chi?'),('end0',1,5,'end','Chỉ cập nhật checklist'),('f',0,6,'task','Nhập tổng tiền thực tế và ngày mua'),('v',1,7,'task','Kiểm tra tiền nguyên không âm; ngày mua không sau hôm nay'),('g2',1,8,'gateway','Dữ liệu hợp lệ?'),('err',0,8,'task','Xem lỗi và sửa dữ liệu'),('save',1,9,'task','Lưu hoặc thay thế thực chi và ngày mua của đợt'),('e',0,10,'end','Xem thông tin đã cập nhật')],
[('s','a',''),('a','b',''),('b','c',''),('c','d',''),('d','g',''),('g','end0','Không'),('g','f','Có'),('f','v',''),('v','g2',''),('g2','err','Không'),('err','f','Sửa lại'),('g2','save','Có'),('save','e','')],
'UC 4.2. Đã có = đủ toàn bộ lượng của dòng/đợt, không quản lý tồn kho. Dự kiến cần mua thêm loại trừ Đã có; Đã mua không làm giảm khoản này. Thực chi nhập tổng theo đợt, không theo mặt hàng, không tự suy ra từ checklist. Lưu lỗi: giữ trạng thái/số tiền hiển thị trước thao tác.'),
('06-thong-ke','06. Xem thống kê chi tiêu','Sinh viên',[
('s',0,0,'start','Cần theo dõi chi tiêu'),('a',0,1,'task','Chọn xem theo tuần hoặc tháng'),('g',1,2,'gateway','Chế độ thống kê?'),('w',0,3,'task','Tuần: lấy ngân sách chốt, dự toán và thực chi các đợt của kế hoạch'),('m',1,3,'task','Tháng: lấy đợt đã ghi tiền theo ngày mua thực tế'),('show',1,4,'task','Hiển thị số liệu, biểu đồ và danh sách đối chiếu'),('view',0,5,'task','Xem kết quả; đối chiếu tình trạng ghi nhận'),('e',0,6,'end','Hoàn tất xem thống kê')],
[('s','a',''),('a','g',''),('g','w','Theo tuần'),('g','m','Theo tháng'),('w','show',''),('m','show',''),('show','view',''),('view','e','')],
'UC 5. Không có thực chi khác với thực chi 0 VNĐ. Tuần tính theo kế hoạch, tháng tính theo ngày mua. Không tính ngân sách tháng. Có lỗi tải thì báo lỗi, không thay bằng 0. Muốn xem kỳ khác: chọn lại bộ lọc.'),
('07-de-xuat-mon','07. Gửi đề xuất món ăn','Sinh viên',[
('s',0,0,'start','Có công thức muốn đề xuất'),('a',0,1,'task','Nhập món, số người, lượng cả công thức, dụng cụ và cách nấu'),('b',1,2,'task','Tính chi phí cả công thức; kiểm tra và chuẩn hóa lượng về 1 người'),('g',1,3,'gateway','Đề xuất hợp lệ?'),('err',0,3,'task','Sửa trường thiếu, lượng, đơn vị hoặc dòng trùng'),('c',1,4,'task','Lưu đề xuất Chờ duyệt và người gửi'),('g2',1,5,'gateway','Đủ điều kiện dùng riêng?'),('private',0,6,'task','Tạo món riêng cho người gửi trong cùng giao dịch'),('pending',1,6,'task','Chỉ lưu đề xuất chờ chuẩn hóa'),('e',0,7,'end','Nhận kết quả gửi; chờ duyệt công khai')],
[('s','a',''),('a','b',''),('b','g',''),('g','err','Không'),('err','a','Sửa lại'),('g','c','Có'),('c','g2',''),('g2','private','Có'),('g2','pending','Không'),('private','e',''),('pending','e','')],
'UC 3.2. Công thức đủ điều kiện dùng riêng khi có loại món, nguyên liệu danh mục và đủ giá/quy đổi. Nguyên liệu mới chỉ lưu dạng đề xuất, chưa thêm vào danh mục. Không tự làm tròn lượng khi chia về 1 người. Chưa duyệt thì không công khai.'),
('08-xet-duyet','08. Xét duyệt đề xuất món ăn','Quản trị viên',[
('s',0,0,'start','Có đề xuất chờ duyệt'),('a',0,1,'task','Mở và xem xét đề xuất'),('g',0,2,'gateway','Quyết định xử lý?'),('normalize',0,3,'task','Liên kết từng dòng nguồn; hoàn thiện công thức cho 1 người'),('reason',1,3,'task','Nhập lý do từ chối'),('check',1,4,'task','Kiểm tra trạng thái, danh mục, mapping và dự toán'),('g2',1,5,'gateway','Đủ điều kiện duyệt?'),('err',0,5,'task','Xem lỗi; bổ sung danh mục hoặc sửa công thức'),('approve',1,6,'task','Công khai món; lưu Đã duyệt và phiên bản sau duyệt'),('reject',0,6,'task','Kiểm tra Chờ duyệt và lý do; lưu Từ chối'),('notify',1,7,'task','Tạo thông báo trong ứng dụng sau khi lưu kết quả'),('e',0,8,'end','Xem kết quả; quay lại danh sách')],
[('s','a',''),('a','g',''),('g','normalize','Duyệt'),('g','reason','Từ chối'),('normalize','check',''),('check','g2',''),('g2','err','Không'),('err','normalize','Hoàn thiện'),('g2','approve','Có'),('reason','reject','Lý do hợp lệ'),('reject','notify',''),('approve','notify',''),('notify','e','')],
'UC 6.3. Công thức nguồn đã về 1 người, không chia lần hai. Có món riêng: dùng lại mã món; đổi công thức thì tạo phiên bản mới. Từ chối không xóa món riêng hợp lệ. Đề xuất đã xử lý: từ chối xử lý lặp. Lỗi tạo thông báo không hoàn tác kết quả duyệt.'),
]

# Correct lane attribution: automated tasks always belong to the system.
for slug,title,actor,nodes,edges,note in PAGES:
    if slug == '03-lap-thuc-don':
        nodes.append(('not_saved',0,11,'end','Chưa lưu; cần kiểm tra lại kế hoạch'))
        edges.append(('stale','not_saved',''))
    for i,n in enumerate(nodes):
        if n[0] in ('w','private','reject') and slug in ('06-thong-ke','07-de-xuat-mon','08-xet-duyet'):
            # Side branches use a dedicated lower position instead of occupying another participant's lane.
            pass

COLORS={'task':'#ffffff','gateway':'#fff4d6','start':'#edf7ee','end':'#edf7ee'}
def build(page):
    slug,title,actor,nodes,edges,note=page
    # Two lanes, each 470 px; task placement is explicitly recorded in the spec.
    # Automated branch tasks are a visual exception corrected below with lane-safe offsets.
    if slug=='06-thong-ke':
        nodes=[(i,1 if i=='w' else l,r,k,v) for i,l,r,k,v in nodes]
    if slug=='07-de-xuat-mon':
        nodes=[(i,1 if i=='private' else l,r,k,v) for i,l,r,k,v in nodes]
    if slug=='08-xet-duyet':
        nodes=[(i,0 if i=='reason' else (1 if i=='reject' else l),r,k,v) for i,l,r,k,v in nodes]
    # Allow two side-by-side tasks inside a system/actor lane on forked rows.
    occupied={}
    for n in nodes: occupied.setdefault((n[1],n[2]),[]).append(n[0])
    height=260+(max(n[2] for n in nodes)+1)*112
    model=E.Element('mxGraphModel',dx='1200',dy='900',grid='1',gridSize='10',page='1',pageScale='1',pageWidth='1180',pageHeight=str(height),connect='1',arrows='1')
    root=E.SubElement(model,'root');E.SubElement(root,'mxCell',id='0');E.SubElement(root,'mxCell',id='1',parent='0')
    def cell(i,value,style,parent,x,y,w,h):
        c=E.SubElement(root,'mxCell',id=i,value=value,style=style,vertex='1',parent=parent)
        E.SubElement(c,'mxGeometry',x=str(x),y=str(y),width=str(w),height=str(h),attrib={'as':'geometry'})
        return c
    cell('title',title,'text;html=0;align=left;fontSize=24;fontStyle=1;fontColor=#163b51;','1',30,18,1100,42)
    cell('subtitle','BPMN To-Be | MămPlan | Các luồng nghiệp vụ chính và nhánh điều chỉnh','text;html=0;align=left;fontSize=13;fontColor=#52636e;','1',30,66,1100,25)
    pool=cell('pool','MĂMPLAN','swimlane;html=0;horizontal=1;startSize=35;fillColor=#e7eef3;strokeColor=#607d8b;fontSize=15;fontStyle=1;','1',30,110,1120,height-220)
    laneh=height-255
    cell('lane0',actor,'swimlane;html=0;horizontal=1;startSize=34;fillColor=#edf4f8;swimlaneFillColor=#ffffff;strokeColor=#b5c8d2;fontSize=15;fontStyle=1;','pool',0,35,560,laneh)
    cell('lane1','Hệ thống','swimlane;html=0;horizontal=1;startSize=34;fillColor=#edf4f8;swimlaneFillColor=#ffffff;strokeColor=#b5c8d2;fontSize=15;fontStyle=1;','pool',560,35,560,laneh)
    positions={}
    svg=[]
    for i,l,r,k,v in nodes:
        siblings=occupied[(l,r)]; ix=siblings.index(i)
        w,h=(230,66) if k=='task' else ((104,84) if k=='gateway' else (40,40))
        cx=280 if len(siblings)==1 else (140+280*ix)
        x=cx-w/2;y=58+r*112
        style='html=0;whiteSpace=wrap;fontSize=14;fontFamily=Arial;strokeColor=#385a6b;strokeWidth=1.5;fillColor='+COLORS[k]+';'
        if k=='task':style+='rounded=1;arcSize=16;'
        elif k=='gateway':style+='shape=rhombus;'
        else:style+='ellipse;perimeter=ellipsePerimeter;'+('strokeWidth=3;' if k=='end' else '')
        cell(i,v if k not in ('start','end') else '',style,'lane'+str(l),x,y,w,h)
        if k in ('start','end'):cell(i+'_label',v,'text;html=0;whiteSpace=wrap;align=center;fontSize=13;fontFamily=Arial;','lane'+str(l),cx-125,y+43,250,38)
        positions[i]=(30+560*l+x,145+y,w,h,k,v)
    for j,(s,t,label) in enumerate(edges):
        x,y,w,h,_,_=positions[s];xx,yy,ww,hh,_,_=positions[t]
        back=yy<y
        style='edgeStyle=orthogonalEdgeStyle;rounded=0;html=0;endArrow=block;endFill=1;strokeColor=#526873;fontSize=12;fontFamily=Arial;labelBackgroundColor=#ffffff;jettySize=24;'
        if back:style+='exitX=0;exitY=0.5;entryX=0;entryY=0.5;'
        elif yy==y:style+='exitX=1;exitY=0.5;entryX=0;entryY=0.5;'
        else:style+='exitX=0.5;exitY=1;entryX=0.5;entryY=0;'
        if s=='g2' and t=='cancel':
            style+='exitX=0;exitY=0.5;entryX=0;entryY=0.5;'
        c=E.SubElement(root,'mxCell',id='flow'+str(j),value=label,style=style,edge='1',parent='1',source=s,target=t)
        g=E.SubElement(c,'mxGeometry',relative='1',attrib={'as':'geometry'})
        if back:
            gutter=55 if x<590 else 605
            arr=E.SubElement(g,'Array',attrib={'as':'points'})
            for px,py in [(gutter,y+h/2),(gutter,yy+hh/2)]:E.SubElement(arr,'mxPoint',x=str(px),y=str(py))
        elif s=='g2' and t=='cancel':
            arr=E.SubElement(g,'Array',attrib={'as':'points'})
            for px,py in [(130,y+h/2),(130,yy+hh/2)]:E.SubElement(arr,'mxPoint',x=str(px),y=str(py))
    cell('note',note,'shape=note;html=0;whiteSpace=wrap;align=left;verticalAlign=middle;spacing=12;fontSize=13;fillColor=#fffbe9;strokeColor=#ccb978;','1',30,height-95,1120,80)
    return model,positions,height,nodes

combined=E.Element('mxfile',host='app.diagrams.net',pages=str(len(PAGES)),version='24.7.17')
for p in PAGES:
    model,pos,height,nodes=build(p)
    diagram=E.SubElement(combined,'diagram',id=p[0],name=p[1]);diagram.append(model)
    single=E.Element('mxfile',host='app.diagrams.net',pages='1');d=E.SubElement(single,'diagram',id=p[0],name=p[1]);d.append(E.fromstring(E.tostring(model)))
    E.indent(single);E.ElementTree(single).write(OUT/(p[0]+'.drawio'),encoding='utf-8',xml_declaration=True)
E.indent(combined);E.ElementTree(combined).write(OUT/'MamPlan-BPMN-ToBe-TachQuyTrinh.drawio',encoding='utf-8',xml_declaration=True)

# Structural checks catch broken editable diagrams before delivery.
checks=[]
for d in combined:
    cells=d.findall('.//mxCell'); ids={c.get('id') for c in cells}
    assert len(ids)==len(cells)
    flows=[c for c in cells if c.get('edge')=='1']
    assert all(c.get('source') in ids and c.get('target') in ids for c in flows)
    start=next(n[0] for p in PAGES if p[0]==d.get('id') for n in p[3] if n[3]=='start')
    reached={start}
    while True:
        nxt=reached|{f.get('target') for f in flows if f.get('source') in reached}
        if nxt==reached:break
        reached=nxt
    expected={n[0] for p in PAGES if p[0]==d.get('id') for n in p[3]}
    assert expected<=reached,(d.get('name'),expected-reached)
    checks.append({'page':d.get('name'),'nodes':len(expected),'flows':len(flows),'all_reachable':True})
(OUT/'validation.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'output':str(OUT),'pages':len(PAGES),'checks':checks},ensure_ascii=False))
