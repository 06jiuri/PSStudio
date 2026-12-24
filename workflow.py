"""Declarative Photoshop operations. Only validated data reaches the JSX engine."""
import math
import re

# Shared by the desktop presets, custom plans and the optional text planner.
PROTOCOL = """只输出单个 JSON 对象。新画布用 {"canvas":[宽,高],"steps":[]}，
编辑素材副本用 {"source":1,"steps":[]}。素材编号从 1 开始。画布边长 64~12000 像素。
steps 为下列数组，按顺序执行，新层放在最上方。坐标为左上角像素，颜色为六位 RGB。
["rect","层名",x,y,宽,高,"RRGGBB"]
["text","层名","单行文字",x,y,栏宽,字号,"RRGGBB","bold","left"] 字体 regular 或 bold，对齐 left/center/right，过长自动缩小
["place","层名",素材编号,x,y,宽,高,"contain"] 等比放入 contain、居中裁满 cover 或拉伸 stretch
["cutout","层名",素材编号,x,y,宽,高,容差] 取素材左上角连通底色做蒙版，容差 0~255
["edit","目标层","text","文字"] 修改已有文字，或 name 改名、visible 布尔显隐、opacity 0~100 不透明度、move dx dy 相对移动
["edit","目标层","copy","新层名"] 复制图层，或 rotate 角度(-360~360)、scale 百分比(1~400)、blend 混合模式(normal/multiply/screen/overlay/softlight/difference)
["filter","目标层","新层名","smooth",强度] 在像素层副本处理，强度 1~100，可选 smooth 保边柔肤、sharpen 锐化、bright 提亮、contrast 增强对比、mono 黑白
["resize",宽,高] 精确尺寸；["fit",长边] 等比缩小；["crop",x,y,宽,高] 裁画布。
目标层可用唯一层名或从上往下的序号路径如 [1]、[2,1]，从 1 开始。新建文档至少放置一层。
["smart","目标层"] 将普通图层转为嵌入智能对象，["replace","智能对象名",素材编号] 替换嵌入内容。
["tone","目标像素层","副本名","levels",黑点,白点,伽马百分比] 或 curves,[[0,0],[128,156],[255,255]] 或 balance,[阴影三值],[中间调三值],[高光三值] 或 hue,色相,饱和度,明度 或 blur,半径。
["style","目标层","stroke","RRGGBB",宽度,不透明度] 或 shadow、glow、gradient，覆盖该层已有图层效果；渐变用第二颜色代替宽度。
["matte","层名",素材编号,x,y,宽,高,"contain"] 用本地 AI 去背景，仅 JPG、PNG。
不允许其他操作、路径、文件名、代码、注释或 Markdown。"""

def number(x,lo,hi):
    return type(x) is int and lo<=x<=hi

def string(s,limit=100):
    return isinstance(s,str) and 0<len(s)<=limit and s.strip() and all(c.isprintable() for c in s)

def title_ok(title):
    if (not string(title,48) or title!=title.strip() or title.lower()=="_verify" or not re.fullmatch(r"[\w ·-]+",title)
            or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])",title)):
        raise ValueError("订单名限 1~48 个字，可用汉字、字母、数字、空格、·、- 或下划线")

def dimensions(size):
    return (isinstance(size,list) and len(size)==2 and all(number(i,64,12000) for i in size)
            and size[0]*size[1]<=60000000)

def target(t):
    return string(t,255) or (isinstance(t,list) and 1<=len(t)<=12 and all(number(i,1,30000) for i in t))

def color(c):
    return isinstance(c,str) and re.fullmatch("[a-fA-F0-9]{6}",c)

def box(b,size):
    x,y,w,h=b
    return (all(number(i,0,24000) for i in b) and w and h
            and x+w<=size[0] and y+h<=size[1])

def validate(plan,sizes):
    if not isinstance(plan,dict) or set(plan) not in ({"source","steps"},{"canvas","steps"}):
        raise ValueError("方案只能包含 source 或 canvas 之一及 steps")
    def asset(i):
        return number(i,1,len(sizes))
    if "source" in plan:
        if not asset(plan["source"]):raise ValueError("原稿编号不存在")
        size=sizes[plan["source"]-1]
    else:
        size=plan["canvas"]
        if not dimensions(size):raise ValueError("画布边长 64~12000，面积不超过 6000 万像素")
    steps=plan["steps"]
    if not isinstance(steps,list) or len(steps)>150:raise ValueError("steps 应为最多 150 项的数组")
    has_layer="source" in plan
    for i,row in enumerate(steps,1):
        error=ValueError(f"第 {i} 步无效，请检查动作、素材号、参数及画布范围")
        if not isinstance(row,list) or len(row)<2:raise error
        op,a,*v=row
        if op in ("rect","text","place","cutout","matte"):
            if not string(a):raise error
            has_layer=True
            if op=="rect":
                ok=len(v)==5 and box(v[:4],size) and color(v[4])
            elif op=="text":
                ok=(len(v)==8 and string(v[0],500) and number(v[4],4,1296)
                    and box(v[1:5],size) and color(v[5]) and v[6] in ("bold","regular")
                    and v[7] in ("left","center","right"))
            else:
                ok=(len(v)==6 and asset(v[0]) and box(v[1:5],size)
                    and (number(v[5],0,255) if op=="cutout" else v[5] in ("cover","stretch","contain")))
        elif not has_layer:
            raise error
        elif op=="edit":
            ok=target(a) and (
                len(v)==2 and ((v[0] in ("text","name","copy") and string(v[1],500 if v[0]=="text" else 100))
                or (v[0]=="rotate" and number(v[1],-360,360))
                or (v[0]=="scale" and number(v[1],1,400))
                or (v[0]=="blend" and v[1] in ("normal","multiply","screen","overlay","softlight","difference"))
                or (v[0]=="visible" and type(v[1]) is bool) or (v[0]=="opacity" and number(v[1],0,100)))
                or (len(v)==3 and v[0]=="move" and all(number(x,-24000,24000) for x in v[1:])))
        elif op=="smart":
            ok=target(a) and not v
        elif op=="replace":
            ok=target(a) and len(v)==1 and asset(v[0])
        elif op=="style":
            ok=(target(a) and len(v)==4 and color(v[1]) and number(v[3],1,100) and
                ((v[0] in ("stroke","shadow","glow") and number(v[2],1,200)) or (v[0]=="gradient" and color(v[2]))))
        elif op=="tone":
            if len(v)<3 or not target(a) or not string(v[0]):raise error
            kind,args=v[1],v[2:]
            if kind=="levels":
                ok=len(args)==3 and all(number(x,0,255) for x in args[:2]) and args[0]<args[1] and number(args[2],10,999)
            elif kind=="curves":
                pts=args[0]
                ok=(len(args)==1 and isinstance(pts,list) and 2<=len(pts)<=16 and
                    all(isinstance(p,list) and len(p)==2 and all(number(x,0,255) for x in p) for p in pts)
                    and all(p[0]<q[0] for p,q in zip(pts,pts[1:])))
            elif kind=="balance":
                ok=len(args)==3 and all(isinstance(q,list) and len(q)==3 and all(number(x,-100,100) for x in q) for q in args)
            elif kind=="hue":ok=len(args)==3 and number(args[0],-180,180) and all(number(x,-100,100) for x in args[1:])
            elif kind=="blur":ok=len(args)==1 and number(args[0],1,250)
            else:ok=False
        elif op=="filter":
            ok=(target(a) and len(v)==3 and string(v[0]) and v[1] in ("smooth","sharpen","bright","contrast","mono")
                and number(v[2],1,100))
        elif op in ("resize","crop"):
            ok=(len(row)==3 if op=="resize" else len(row)==5 and box(row[1:],size)) and dimensions(row[-2:])
            if ok:size=row[-2:]
        elif op=="fit":
            ok=not v and number(a,64,12000)
            if ok and max(size)>a:
                scale=a/max(size)
                size=[max(1,math.floor(x*scale+.5)) for x in size]  # ExtendScript Math.round
        else:
            raise error
        if not ok:raise error
    if not has_layer:raise ValueError("新画布至少需要一层内容")
    return size

MODES={
    "product":"电商主图", "poster":"活动海报", "card":"图文名片",
    "photo":"人像与照片", "cutout":"抠图换底", "psd":"PSD 改稿",
    "matte":"AI 抠图","mockup":"智能对象套图","grade":"照片调色","effects":"图层样式","split":"分层导出","batch":"批量导出", "custom":"组合方案", "ai":"AI 自由委托"
}
FILTERS={"smooth":"保边柔肤","bright":"提亮","contrast":"对比度","sharpen":"锐化","mono":"黑白"}
EDITS={"text":"替换文字","name":"重命名","visible":"显隐","opacity":"不透明度","move":"移动",
       "copy":"复制","rotate":"旋转","scale":"缩放","blend":"混合模式"}
THEMES={"松石绿":("EFF4EF","123F3C","167568"),"海盐蓝":("F2F5FC","152C55","345CCD"),
        "柿子橙":("FFF5E9","472E27","BE4A20"),"深夜紫":("F6F2FC","30233F","7646A0")}

def layout(mode,size,heading,subtitle,tag,theme,image=True):
    """Point text remains editable. All artwork is produced inside Photoshop."""
    if not dimensions(size) or min(size)<320 or not 0.4<=size[0]/size[1]<=3:
        raise ValueError("排版模板要求短边至少 320 像素，宽高比 0.4 至 3")
    paper,ink,accent=THEMES[theme]
    w,h=size
    u=min(w,h)
    ops=[]
    def rect(name,x,y,b,d,c):
        ops.append(["rect",name,round(w*x),round(h*y),round(w*b),round(h*d),c])
    def line(name,s,x,y,b,f,c,bold=False,align="left"):
        if s:ops.append(["text",name,s,round(x*w),round(y*h),round(b*w),min(1296,round(f*u)),c,
                         "bold" if bold else "regular",align])
    def pic(x,y,b,d,fit):
        ops.append(["place","主视觉",1,round(x*w),round(y*h),round(b*w),round(d*h),fit])
    rect("底纸",0,0,1,1,paper)
    if mode=="product":
        rect("商品展示区",.05,.225,.9,.615,"FFFFFF")
        pic(.07,.245,.86,.575,"contain")
        rect("底部色带",0,.865,1,.135,ink)
        rect("强调色",.05,.048,.012,.125,accent)
        line("主标题",heading,.085,.04,.86,.078,ink,True)
        line("卖点",subtitle,.087,.144,.85,.036,accent)
        line("价格或行动语",tag,.05,.903,.90,.051,"FFFFFF",True,"center")
    elif mode=="poster":
        rect("深色底",0,0,1,1,ink)
        pic(0,0,1,.595,"cover")
        rect("分隔线",0,.595,1,.009,accent)
        line("主标题",heading,.06,.66,.88,.09,paper,True)
        line("活动信息",subtitle,.065,.79,.87,.039,paper)
        if tag:
            rect("信息底",.06,.882,.52,.076,paper)
            line("日期地点",tag,.076,.90,.488,.032,ink,True,"center")
    else:
        rect("色块",.685,0,.315,1,accent)
        if image:pic(.62,.12,.32,.76,"cover")
        rect("短线",.065,.195,.075,.018,accent)
        line("姓名",heading,.06,.30,.51,.098,ink,True)
        line("职位",subtitle,.065,.49,.51,.049,accent)
        line("联系方式",tag,.065,.8,.51,.037,ink)
    return {"canvas":size,"steps":ops}

def preset(mode,sizes,**p):
    count=len(sizes)
    if mode in ("product","poster","card"):
        if count>1 or (not count and mode!="card"):raise ValueError("请选择一张主图，名片也可不选")
        if not p["heading"]:raise ValueError("请填写主标题")
        return [layout(mode,p["size"],p["heading"],p["subtitle"],p["tag"],p["theme"],bool(count))]
    if not count:raise ValueError("请先选择素材")
    if mode=="matte":
        return [{"canvas":size,"steps":[["matte","主体",i+1,0,0,*size,"contain"]]} for i,size in enumerate(sizes)]
    if mode=="mockup":
        if count<2 or not p["target"]:raise ValueError("先选模板，再选替换图，填写智能对象层名")
        return [{"source":1,"steps":[["replace",p["target"],i]]} for i in range(2,count+1)]
    if mode=="effects":
        if count!=1:raise ValueError("请选择一份 PSD")
        key=STYLES[p["style"]]
        second=p["second"].lstrip("#") if key=="gradient" else int(p["second"])
        return [{"source":1,"steps":[["style",p["target"],key,p["color"].lstrip("#"),second,int(p["amount"])]]}]
    if mode=="grade":
        if count!=1:raise ValueError("请选择一张照片")
        effect=LOOKS[p["look"]]
        return [{"source":1,"steps":[["tone",[1],p["look"],*effect]]}]
    if mode=="batch":
        return [{"source":i+1,"steps":[["fit",p["edge"]]]} for i in range(count)]
    if mode=="cutout":
        if count>2:raise ValueError("第一张是主体，第二张可选作背景")
        w,h=sizes[0]
        steps=[]
        if count==2:steps.append(["place","背景图",2,0,0,w,h,"cover"])
        elif p["background"]:steps.append(["rect","背景色",0,0,w,h,p["background"]])
        steps.append(["cutout","主体 · 蒙版",1,0,0,w,h,p["tolerance"]])
        return [{"canvas":[w,h],"steps":steps}]
    if count!=1:raise ValueError("该任务需要一份原稿")
    if mode=="photo":
        ops=[["filter",[1],FILTERS[p["effect"]],p["effect"],p["strength"]]]
    elif mode=="psd":
        layer=p["layer"]
        if re.fullmatch(r"@\d+(\.\d+)*",layer):layer=list(map(int,layer[1:].split(".")))
        action=p["action"]
        value=p["value"]
        if action=="visible":
            if value not in ("显示","隐藏"):raise ValueError("显隐请填写 显示 或 隐藏")
            values=[value=="显示"]
        elif action=="move":values=list(map(int,value.replace("，",",").split(",")))
        elif action in ("opacity","rotate","scale"):values=[int(value)]
        else:values=[value]
        ops=[["edit",layer,action,*values]]
    else:raise ValueError("未知模式")
    return [{"source":1,"steps":ops}]

LOOKS={"暖调":["balance",[0,0,0],[12,1,-12],[4,0,-6]],"明亮曲线":["curves",[[0,0],[120,153],[255,255]]],
       "清透色阶":["levels",10,246,105],"低饱和":["hue",0,-35,0],"柔焦":["blur",4]}

STYLES={"描边":"stroke","投影":"shadow","外发光":"glow","渐变叠加":"gradient"}
