"""Edit the mxfile embedded in the user's original PNG; no runtime/DB writes."""
from pathlib import Path
from PIL import Image
import urllib.parse,xml.etree.ElementTree as E,json,copy,heapq,math

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path('C:/Users/ADMIN/Downloads/ĐATN-To be.drawio.png')
OUT=ROOT/'docs/01-analysis/tobe-original-updated-20261108'
OUT.mkdir(parents=True,exist_ok=True)
tree=E.fromstring(urllib.parse.unquote(Image.open(SOURCE).info['mxfile']))
diagram=tree.find('diagram');model=diagram.find('mxGraphModel');root=model.find('root')
prefix='QtsscjH-TvJNUOYbWYjK-'
def oid(n):return prefix+str(n)
cells={c.get('id'):c for c in root}
pool=cells[oid(133)];sv=cells[oid(134)];sy=cells[oid(222)]
taskstyle=cells[oid(136)].get('style')
servicestyle=cells[oid(231)].get('style')
manualstyle=cells[oid(153)].get('style')
gatestyle=cells[oid(145)].get('style')
endstyle=cells[oid(158)].get('style')
startstyle=cells[oid(135)].get('style')
WIDTH=7100;SVH=850;SYH=850;SYY=880;HEIGHT=1730
pool.find('mxGeometry').attrib.update(x='30',y='30',width=str(WIDTH),height=str(HEIGHT))
sv.find('mxGeometry').attrib.update(width=str(WIDTH),height=str(SVH),y='30')
sy.find('mxGeometry').attrib.update(width=str(WIDTH),height=str(SYH),y=str(SYY))
model.attrib.update(page='1',pageScale='1',pageWidth=str(WIDTH+60),pageHeight='1950',dx='1600',dy='900')
diagram.set('name','To be - cập nhật hệ thống')
# Reuse original semantic node IDs, BPMN shapes and the two original lanes.
# Reflow is necessary because additional business checks do not fit the old gaps.
spec=[
(135,0,70,130,'start','Bắt đầu'),(136,0,180,110,'user','Truy cập\nhệ thống'),
(137,0,180,350,'user','Nhập email\nvà mật khẩu'),(223,1,180,90,'service','Kiểm tra xác thực, trạng thái tài khoản và tạm khóa'),
(224,1,260,310,'gateway','Đăng nhập\nhợp lệ?'),(226,1,50,510,'service','Thông báo lỗi đăng nhập hoặc thời gian tạm khóa'),
(299,0,520,590,'gateway','Mở kế hoạch\nđã lưu?'),(138,0,650,110,'user','Xem hồ sơ\năn uống'),
(300,0,950,130,'gateway','Cần bổ sung hoặc\ncập nhật hồ sơ?'),(141,0,870,350,'user','Cấu hình ngân sách, số người, dụng cụ, chế độ ăn và nguyên liệu tránh'),
(142,0,1200,110,'user','Chọn tuần, bữa tự nấu và số món từng bữa'),(143,0,1480,110,'user','Chọn loại món và\ncấu hình cơm kèm'),
(227,1,1220,90,'service','Kiểm tra hồ sơ và\ncấu hình lập kế hoạch'),(301,1,1500,110,'gateway','Thông tin\nhợp lệ?'),
(230,1,1220,350,'service','Thông báo nội dung\ncần điều chỉnh'),(231,1,1740,90,'service','Ghép món và tính dự toán theo hồ sơ, ngân sách ngày và tuần'),
(232,1,2020,110,'gateway','Có phương án\nphù hợp?'),(234,1,1740,350,'service','Thông báo thiếu món, thiếu loại hoặc vượt ngân sách'),
(170,0,1550,590,'gateway','Tiếp tục\nđiều chỉnh?'),(164,0,1420,350,'user','Điều chỉnh cấu hình\nhoặc cập nhật hồ sơ'),
(172,0,1370,630,'end','Hủy lập kế hoạch'),(144,0,2030,110,'user','Xem trước thực đơn\nvà dự toán'),
(145,0,2340,130,'gateway','Chọn cách\nxử lý?'),(147,0,2240,350,'user','Chọn món thay thế\nphù hợp'),
(313,1,2240,90,'service','Lấy và kiểm tra\nmón thay thế'),(244,1,2500,90,'service','Tính lại cơm kèm\nvà dự toán'),
(309,1,2780,110,'gateway','Món đổi và\ndự toán hợp lệ?'),('swap_error',1,2500,350,'service','Báo không có lựa chọn hợp lệ; giữ phương án trước đó'),
(148,0,2570,630,'end','Hủy lập kế hoạch'),('confirm',0,2660,110,'user','Xác nhận lưu\nkế hoạch tuần'),
('check_save',1,2900,350,'service','Kiểm tra lại bản xem trước, dữ liệu hiện hành và kế hoạch của tuần'),
('save_ok',1,3200,370,'gateway','Đủ điều kiện\nlưu?'),('save_error',1,2900,600,'service','Thông báo lỗi; giữ bản xem trước để kiểm tra hoặc tạo lại'),
(235,1,3370,350,'service','Lưu kế hoạch và\nsnapshot nguyên liệu\ntrong một giao dịch'),
(161,0,3100,590,'user','Mở thực đơn\nđã xác nhận'),(304,0,3490,610,'gateway','Chọn\nthao tác?'),
(149,0,3650,110,'user','Xem các đợt mua\ncủa tuần'),(150,0,3960,130,'gateway','Tạo mới hay\nchọn đợt đã có?'),
(152,0,3860,350,'user','Chọn các bữa\nchưa phân bổ'),(165,0,4180,350,'user','Chọn đợt mua\nđã có'),
('check_batch',1,3860,90,'service','Kiểm tra bữa thuộc kế hoạch, chưa phân bổ và nguồn đầy đủ'),
('batch_ok',1,4160,110,'gateway','Có thể tạo\nđợt mua?'),('batch_error',1,3860,350,'service','Thông báo lỗi; tải lại bữa hoặc kiểm tra dữ liệu nguồn'),
(237,1,4350,90,'service','Nhóm nguyên liệu và\ncộng thành tiền snapshot'),
(236,1,4630,90,'service','Lưu đợt mua, checklist và phân bổ bữa đồng thời'),
('load_batch',1,4350,350,'service','Tải chi tiết\nđợt mua đã có'),
(166,0,4650,110,'user','Xem danh sách nguyên liệu, nguồn và dự kiến cần mua thêm'),
(168,0,4960,130,'gateway','Chọn\nthao tác?'),(153,0,4850,350,'manual','Mua thực phẩm'),
(167,0,5150,350,'user','Chọn trạng thái\nCần mua / Đã có / Đã mua'),
('save_state',1,5150,90,'service','Lưu trạng thái\nnguyên liệu'),('state_ok',1,5450,110,'gateway','Lưu thành\ncông?'),
('state_error',1,5150,350,'service','Báo lỗi; khôi phục\ntrạng thái trước thao tác'),
('extra',1,5600,90,'service','Cập nhật bộ lọc, số đếm và dự kiến cần mua thêm'),
(154,0,5600,350,'user','Nhập hoặc sửa tổng tiền thực tế và ngày mua'),
(238,1,5600,350,'service','Kiểm tra tiền nguyên không âm và ngày mua hợp lệ'),
(239,1,5900,370,'gateway','Thông tin\nhợp lệ?'),(241,1,5600,600,'service','Thông báo lỗi; giữ tiền và ngày đang nhập'),
(242,1,6100,350,'service','Lưu tổng thực chi\nvà ngày mua của đợt'),(243,1,6380,350,'service','Tải lại thông tin\nthực chi của đợt'),
(155,0,6280,130,'gateway','Tiếp tục\nthao tác?'),(157,0,6530,350,'user','Chọn thống kê\ntheo tuần hoặc tháng'),
('stats',1,6530,600,'service','Tổng hợp thống kê\ntheo kỳ đã chọn'),('view_stats',0,6530,600,'user','Xem số liệu, biểu đồ\nvà đối chiếu chi tiêu'),
(158,0,6910,630,'end','Kết thúc'),
]
keep={oid(n) if isinstance(n,int) else n for n,*_ in spec}|{'0','1',oid(133),oid(134),oid(222)}
removed=[]
for c in list(root):
    if c.get('id') not in keep:
        removed.append(c.get('id'));root.remove(c)
nodes={};boxes={}
for n,l,x,y,kind,label in spec:
    identity=oid(n) if isinstance(n,int) else n
    c=cells.get(identity)
    if c is None:c=E.SubElement(root,'mxCell',id=identity)
    style={'user':taskstyle,'manual':manualstyle,'service':servicestyle,'gateway':gatestyle,'end':endstyle,'start':startstyle}[kind]
    style=style.replace('fontSize=26','fontSize=22')
    if kind=='gateway':style+='verticalLabelPosition=bottom;verticalAlign=top;align=center;labelWidth=210;spacingTop=8;'
    w,h=(240,160) if kind in ('user','manual','service') else ((64,64) if kind=='gateway' else (52,52))
    c.attrib.update(value=label,style=style,vertex='1',parent=oid(134 if l==0 else 222))
    for child in list(c):c.remove(child)
    E.SubElement(c,'mxGeometry',x=str(x),y=str(y),width=str(w),height=str(h),attrib={'as':'geometry'})
    nodes[n]=identity;boxes[n]=(x,y+(30 if l==0 else SYY),w,h,kind,label,l)

flows=[
(135,136,''),(136,137,''),(137,223,''),(223,224,''),(224,226,'Không'),(226,137,'Thử lại'),(224,299,'Có'),
(299,161,'Có'),(299,138,'Không'),(138,300,''),(300,141,'Có'),(300,142,'Không'),(141,142,''),(142,143,''),(143,227,''),
(227,301,''),(301,230,'Không'),(230,164,''),(301,231,'Có'),(231,232,''),(232,234,'Không'),(234,170,''),
(170,164,'Có'),(170,172,'Không'),(164,300,'Kiểm tra lại'),(232,144,'Có'),(144,145,''),
(145,147,'Đổi món'),(145,164,'Sửa cấu hình'),(145,148,'Hủy'),(145,'confirm','Lưu'),(147,313,''),(313,244,''),(244,309,''),
(309,144,'Có'),(309,'swap_error','Không'),('swap_error',144,''),('confirm','check_save',''),('check_save','save_ok',''),
('save_ok','save_error','Không'),('save_error',144,'Xem lại'),('save_ok',235,'Có'),(235,161,''),(161,304,''),
(304,149,'Đi chợ'),(304,157,'Xem chi tiêu'),(149,150,''),(150,152,'Tạo mới'),(150,165,'Chọn đợt có sẵn'),
(152,'check_batch',''),('check_batch','batch_ok',''),('batch_ok','batch_error','Không'),('batch_error',152,'Chọn lại'),
('batch_ok',237,'Có'),(237,236,''),(236,166,''),(165,'load_batch',''),('load_batch',166,''),(166,168,''),
(168,153,'Mua thực phẩm'),(153,167,''),(168,167,'Cập nhật trạng thái'),(167,'save_state',''),('save_state','state_ok',''),
('state_ok','state_error','Không'),('state_error',166,''),('state_ok','extra','Có'),('extra',166,''),
(168,154,'Ghi / sửa thực chi'),(154,238,''),(238,239,''),(239,241,'Không'),(241,154,'Sửa lại'),(239,242,'Có'),(242,243,''),(243,155,''),
(168,155,'Thao tác khác'),(155,149,'Đợt mua khác'),(155,157,'Xem chi tiêu'),(155,158,'Kết thúc'),(157,'stats',''),('stats','view_stats',''),('view_stats',158,'')]

# Orthogonal routing around node bounds. Sequence flows stay inside one pool.
STEP=20
blocked=set()
for x,y,w,h,k,_,_ in boxes.values():
    bottom=y+h+(65 if k in ('gateway','end','start') else 0)
    for gx in range(math.floor((x-18)/STEP),math.ceil((x+w+18)/STEP)+1):
        for gy in range(math.floor((y-18)/STEP),math.ceil((bottom+18)/STEP)+1):blocked.add((gx,gy))
used={}
def ports(box):
    x,y,w,h,*_=box
    return {'L':(x,y+h/2),'R':(x+w,y+h/2),'T':(x+w/2,y),'B':(x+w/2,y+h)}
def route(a,b):
    pa,pb=ports(boxes[a]),ports(boxes[b]);best=None
    for sa,p in pa.items():
        for sb,q in pb.items():
            cost=abs(p[0]-q[0])+abs(p[1]-q[1])
            if sa=='B':cost+=90
            if sb=='B':cost+=120
            if sa=='R' and q[0]<p[0]:cost+=220
            if sa=='L' and q[0]>p[0]:cost+=220
            if best is None or cost<best[0]:best=(cost,sa,sb,p,q)
    _,sa,sb,p,q=best
    normals={'L':(-1,0),'R':(1,0),'T':(0,-1),'B':(0,1)}
    def outside(pt,side,box):
        nx,ny=normals[side];distance=100 if side=='B' and box[4] in ('gateway','end','start') else 40
        return (round((pt[0]+nx*distance)/STEP),round((pt[1]+ny*distance)/STEP))
    start,end=outside(p,sa,boxes[a]),outside(q,sb,boxes[b])
    local=blocked-{start,end};heap=[(0,0,start,-1)];dist={(start,-1):0};prev={};finish=None
    while heap:
        _,cost,pos,di=heapq.heappop(heap)
        if cost!=dist.get((pos,di)):continue
        if pos==end:finish=(pos,di);break
        for nd,(dx,dy) in enumerate(((1,0),(0,1),(-1,0),(0,-1))):
            nxt=(pos[0]+dx,pos[1]+dy)
            if not (2<=nxt[0]<=WIDTH//STEP-2 and 3<=nxt[1]<(HEIGHT-10)//STEP) or nxt in local:continue
            value=cost+1+(6 if di!=-1 and nd!=di else 0)+min(used.get(nxt,0),4)*.7
            state=(nxt,nd)
            if value<dist.get(state,1e30):
                dist[state]=value;prev[state]=(pos,di);heur=abs(nxt[0]-end[0])+abs(nxt[1]-end[1]);heapq.heappush(heap,(value+heur,value,nxt,nd))
    if finish:
        path=[];cur=finish
        while cur in prev:path.append(cur[0]);cur=prev[cur]
        path.append(start);path.reverse()
    else:path=[start,(end[0],start[1]),end]
    for pt in path:used[pt]=used.get(pt,0)+1
    raw=[p]+[(u*STEP,v*STEP) for u,v in path]+[q]
    # Make endpoint stubs orthogonal as well.
    raw.insert(1,(raw[1][0],p[1]) if sa in ('L','R') else (p[0],raw[1][1]))
    raw.insert(-1,(raw[-2][0],q[1]) if sb in ('L','R') else (q[0],raw[-2][1]))
    compact=[]
    for pt in raw:
        if compact and compact[-1]==pt:continue
        while len(compact)>1 and ((compact[-2][0]==compact[-1][0]==pt[0]) or (compact[-2][1]==compact[-1][1]==pt[1])):compact.pop()
        compact.append(pt)
    return sa,sb,compact

routing=[]
for idx,(a,b,label) in enumerate(flows,1):
    sa,sb,pts=route(a,b)
    coords={'L':(0,.5),'R':(1,.5),'T':(.5,0),'B':(.5,1)}
    ex,ey=coords[sa];ix,iy=coords[sb]
    style=f'edgeStyle=orthogonalEdgeStyle;rounded=0;html=0;endArrow=block;endFill=1;startArrow=none;strokeWidth=1.5;strokeColor=#000000;jumpStyle=arc;fontSize=22;fontFamily=Arial;labelBackgroundColor=#FFFFFF;exitX={ex};exitY={ey};entryX={ix};entryY={iy};'
    c=E.SubElement(root,'mxCell',id='updated-flow-'+str(idx),value=label,edge='1',parent=oid(133),source=nodes[a],target=nodes[b],style=style)
    g=E.SubElement(c,'mxGeometry',relative='1',attrib={'as':'geometry'});arr=E.SubElement(g,'Array',attrib={'as':'points'})
    for x,y in pts[1:-1]:E.SubElement(arr,'mxPoint',x=str(x),y=str(y))
    routing.append({'source':str(a),'target':str(b),'label':label,'points':pts})

# Rules remain annotations rather than extra compulsory process steps.
notes=[(60,1785,1650,'Hồ sơ: ngân sách tuần cho cả nhóm + số người + dụng cụ + chế độ ăn/lịch chay. Nguyên liệu tránh là tùy chọn. Ngày chay cấu hình trong hồ sơ, không thiết lập lại trong từng lần tạo.'),
(1770,1785,1650,'Lập thực đơn: món chính cùng bữa khác loại; kiểm tra ngân sách ngày và tuần. Cơm mặc định 1 lon cho cả nhóm, có thể tắt; không thêm nếu có món tinh bột hoặc món nước. Đổi món hợp lệ phải quay về xem trước, không tự lưu.'),
(3480,1785,1650,'Đợt mua: một bữa thuộc tối đa một đợt. Chỉ cộng lượng cùng đơn vị đã chốt; khác đơn vị thì xem chi tiết nguồn. Không định giá lại snapshot. Tên đợt tự sinh, không có ngày dự kiến mua.'),
(5190,1785,1880,'Đi chợ: Đã có nghĩa đủ toàn bộ lượng dòng/đợt. Dự kiến cần mua thêm không tính Đã có; Đã mua không làm giảm khoản này. Thực chi nhập tổng theo đợt và ngày mua, không nhập lượng thực mua. Thống kê tuần theo kế hoạch; tháng theo ngày mua.')]
for i,(x,y,w,value) in enumerate(notes):
    c=E.SubElement(root,'mxCell',id='rule-note-'+str(i),value=value,vertex='1',parent='1',style='shape=note;whiteSpace=wrap;html=0;align=left;spacing=14;fontSize=22;fontFamily=Arial;fillColor=#FFFBE6;strokeColor=#999999;')
    E.SubElement(c,'mxGeometry',x=str(x),y=str(y),width=str(w),height='145',attrib={'as':'geometry'})
tree.set('pages','1');E.indent(tree)
target=OUT/'DatN-ToBe-CapNhat-TrenBanGoc.drawio'
E.ElementTree(tree).write(target,encoding='utf-8',xml_declaration=True)
ids=[c.get('id') for c in root];assert len(ids)==len(set(ids))
for f in root:
    if f.get('edge')=='1':assert f.get('source') in ids and f.get('target') in ids
reach={135}
while True:
    n=reach|{b for a,b,_ in flows if a in reach}
    if n==reach:break
    reach=n
assert reach==set(nodes),(set(nodes)-reach)
for key,box in boxes.items():
    if box[4]!='end':assert any(a==key for a,b,_ in flows),key
assert not any(a==309 and b==235 for a,b,_ in flows)
assert any(a==309 and b==144 for a,b,_ in flows)
assert not any('lượng mua' in c.get('value','').lower() for c in root)
receipt={'source':str(SOURCE),'output':str(target),'source_page_id':diagram.get('id'),'pages':1,'lanes':2,'nodes':len(nodes),'sequence_flows':len(flows),'all_nodes_reachable':True,'no_dangling_edges':True,'original_semantic_nodes_reused':sum(isinstance(n,int) for n in nodes),'routing':routing}
(OUT/'validation.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'preview-data.json').write_text(json.dumps({'boxes':{str(k):v for k,v in boxes.items()},'flows':routing,'width':WIDTH,'height':HEIGHT,'notes':notes},ensure_ascii=False),encoding='utf-8')
print(json.dumps({k:v for k,v in receipt.items() if k!='routing'},ensure_ascii=False))
