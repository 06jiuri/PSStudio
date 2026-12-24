"""Compile a declarative drawing to Photoshop paths. No raster drawing backend."""
import math
import random
import re

BRUSH_MODES={"native":"原生画笔 · 自然笔触","current":"原生画笔 · PS 当前笔刷","classic":"经典 · 精确路径"}

TOKEN = re.compile(r"[MLQCZ]|-?(?:\d+(?:\.\d*)?|\.\d+)")
def path(text):
    if not isinstance(text,str) or len(text)>12000 or TOKEN.sub("",text).strip(" ,\r\n\t"):
        raise ValueError("路径限绝对坐标 M L Q C Z")
    it = iter(TOKEN.findall(text))
    def pair():
        p=complex(float(next(it)),float(next(it)))
        if abs(p)>50000: raise ValueError("路径坐标超限")
        return p
    nodes=[]
    try:
        a=next(it)
        if a!="M": raise ValueError("路径必须以 M 开头")
        p=pair()
        nodes.append([p,p,p])
        for a in it:
            if a=="Z":
                if next(it,None) is not None: raise ValueError("每条路径仅一个子路径")
                if nodes[-1][0]!=nodes[0][0]: nodes.append(nodes[0].copy())
                break
            if a=="Q":
                q,end=pair(),pair()
                u,v=p+(q-p)*2/3,end+(q-end)*2/3
            elif a=="C": u,v,end=pair(),pair(),pair()
            elif a=="L": end=pair(); u,v=p,end
            else: raise ValueError("每段都要写 L Q 或 C")
            nodes[-1][2]=u
            nodes.append([end,v,end])
            p=end
    except StopIteration:
        raise ValueError("路径参数缺失") from None
    if not 2<=len(nodes)<=260: raise ValueError("路径节点数异常")
    return nodes

def oval(x,y,rx,ry,deg=0):
    if min(rx,ry)<=0: raise ValueError("半径必须为正")
    turn=complex(math.cos(math.radians(deg)),math.sin(math.radians(deg)))
    result=[]
    for i in range(4):
        z=1j**i
        p=complex(x,y)+complex(rx*z.real,ry*z.imag)*turn
        t=complex(-rx*z.imag,ry*z.real)*turn*0.55228475
        result.append([p,p-t,p+t])
    return result

def flatten(nodes):
    pts=[nodes[0][0]]
    for n,m in zip(nodes,nodes[1:]):
        p,a,b,q=n[0],n[2],m[1],m[0]
        subs=min(180,max(2,math.ceil((abs(p-a)+abs(a-b)+abs(b-q))/6)))
        for i in range(1,subs+1):
            t=i/subs;s=1-t
            v=p*s**3+3*a*s*s*t+3*b*s*t*t+q*t**3
            if abs(v-pts[-1])>.04: pts.append(v)
    if len(pts)<2 or len(pts)>1700: raise ValueError("线段太短或过长，请分段")
    return pts

def simplify(points,tolerance):
    # Preserve corners while keeping subpaths below CC 2018's point limit.
    keep={0,len(points)-1}
    todo=[(0,len(points)-1)]
    while todo:
        a,b=todo.pop()
        if a+1>=b: continue
        start=points[a]; d=points[b]-start
        def distance(i):
            v=points[i]-start
            return abs(v-d*min(1,max(0,(v/d).real))) if d else abs(v)
        error,index=max((distance(i),i) for i in range(a+1,b))
        if error>tolerance:
            keep.add(index)
            todo.extend([(a,index),(index,b)])
    return [points[i] for i in sorted(keep)]

def widths(width):
    profile=width if isinstance(width,list) else [width]
    if not profile or not all(type(x) in (float,int) and 0<x<=300 for x in profile):
        raise ValueError("笔宽范围 (0,300]")
    return profile

def stroke(nodes,width):
    """Sample the centreline by arc length, then construct a variable-width ribbon."""
    profile=widths(width)
    pts=flatten(nodes)
    dist=[0]
    for p,q in zip(pts,pts[1:]):dist.append(dist[-1]+abs(q-p))
    def radius(d):
        u=(len(profile)-1)*d/dist[-1]
        i=min(int(u),len(profile)-1)
        return .5*(profile[i]*(1-u+i)+profile[min(i+1,len(profile)-1)]*(u-i))
    # At a cusp the two sides of one ribbon would cross. Union round-ended
    # pieces at that point instead, so Photoshop leaves no pinholes.
    cuts=[0]
    for i in range(1,len(pts)-1):
        ratio=(pts[i+1]-pts[i])/(pts[i]-pts[i-1])
        if ratio.real/abs(ratio)<.72:cuts.append(i)
    if len(cuts)==1 and pts[0]==pts[-1] and len(pts)>4:
        # Separate the two caps so a closed contour cannot punch out its own seam.
        cuts.append(len(pts)//2)
    cuts.append(len(pts)-1)
    def cap(center,start):
        return [center+(start-center)*complex(math.cos(i*math.pi/8),-math.sin(i*math.pi/8)) for i in range(1,8)]
    parts=[]
    for a,b in zip(cuts,cuts[1:]):
        A,B=[],[]
        for i in range(a,b+1):
            p=pts[i]
            delta=pts[min(i+1,b)]-pts[max(a,i-1)]
            if abs(delta)<1e-6:continue
            v=1j*delta/abs(delta)*radius(dist[i])
            A.append(p+v); B.append(p-v)
        poly=A+cap(pts[b],A[-1])+B[::-1]+cap(pts[a],B[0])
        eps=.14
        while True:
            reduced=simplify(poly,eps)
            if len(reduced)<900:break
            eps*=1.5
        if len(reduced)>=3:parts.append([[p,p,p] for p in reduced])
    if not parts:raise ValueError("无有效笔触")
    return parts

def freehand(nodes,closed,amount):
    """Small correlated drift normal to the curve. Pin corners and endpoints."""
    if not amount:return nodes
    pts=flatten(nodes+[nodes[0]] if closed else nodes)
    rnd=random.Random(str(nodes))
    phases=[rnd.uniform(0,2*math.pi) for _ in range(3)]
    dist=[0]
    for p,q in zip(pts,pts[1:]):dist.append(dist[-1]+abs(q-p))
    loose=[pts[0]]
    for i,d in enumerate(dist[1:-1],1):
        u,v=pts[i]-pts[i-1],pts[i+1]-pts[i]
        tangent=u/abs(u)+v/abs(v)
        if abs(tangent)<1.91:
            loose.append(pts[i])
            continue
        drift=sum(a*math.sin(d/b+phase) for a,b,phase in zip((.65,.36,.2),(19,7,3.3),phases))
        fade=min(1,d/12,(dist[-1]-d)/12)
        loose.append(pts[i]+1j*tangent/abs(tangent)*amount*drift*fade)
    loose.append(pts[-1])
    simplified=simplify(loose,.12)
    if len(simplified)>890 or len(simplified)<(4 if closed else 2):return nodes
    if closed:simplified.pop()
    return [[p,p,p] for p in simplified]

def dry_marks(points,scale,canvas):
    """Loose strokes across a large flat, clipped to its actual contour by PS."""
    xs,ys=zip(*[(p.real,p.imag) for p in points])
    w,h=max(xs)-min(xs),max(ys)-min(ys)
    if min(w,h)*scale<max(36,canvas*.058):return None
    rnd=random.Random(str(points))
    center=complex(min(xs)+w/2,min(ys)+h/2)
    angle=rnd.uniform(-.76,-.17)+(math.pi/2 if h>w*1.3 else 0)
    axis=complex(math.cos(angle),math.sin(angle))
    length=max(w,h)*.64
    span=min(w,h)
    marks=[]
    for _ in range(15):
        y=span*rnd.uniform(-.6,.6)
        x=rnd.uniform(-1,.38)
        a=center+axis*complex(length*x,y)
        b=center+axis*complex(length*(x+rnd.uniform(.25,1.55)),y+span*rnd.uniform(-.24,.24))
        mid=(a+b)/2+axis*1j*span*rnd.uniform(-.12,.12)
        marks.append([[a,a,mid],[b,mid,b]])
    return min(420,round(span*scale*.23,2)),marks

def edge_marks(nodes,edge):
    pts=[n[0] for n in nodes]+[nodes[0][0]]
    rnd=random.Random(str(pts))
    parts=[]
    for _ in range(9):
        start=rnd.randrange(len(pts)-1)
        count=max(3,int(len(pts)*rnd.uniform(.026,.13)))
        offset=complex(rnd.uniform(-1,1),rnd.uniform(-1,1))*edge
        part=[pts[(start+i)%(len(pts)-1)]+offset*(1-i/count) for i in range(count)]
        parts.append([[p,p,p] for p in simplify(part,.34)])
    return parts

def compile_plan(plan,brushes):
    w,h=plan["size"];vw,vh=plan.get("view",plan["size"])
    if any(type(i)!=int or not 128<=i<=6000 for i in (w,h,vw,vh)):raise ValueError("画布边长应为 128 至 6000")
    scale=min(w/vw,h/vh)
    default_mode=plan.get("brushMode","classic")
    if default_mode not in BRUSH_MODES:raise ValueError("未知画笔模式")
    delta=complex((w-vw*scale)/2,(h-vh*scale)/2)
    names=plan["layers"]
    if not 2<=len(names)<=48 or len(set(names.values()))!=len(names):raise ValueError("图层名重复或数量异常")
    if any(not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,25}",k) or k in ('constructor','prototype','toString') or not re.fullmatch(r"[^|\\/\t\r\n]{1,80}",v) for k,v in names.items()):raise ValueError("图层标识或名称错误")
    def coord(z):
        p=z*scale+delta
        if not abs(p)<max(w,h)*6:raise ValueError("点超出工作范围")
        return [round(p.real,2),round(p.imag,2)]
    def ps_point(t):
        p,a,b=t
        return coord(p) if a==p==b else coord(p)+coord(a)+coord(b)
    def op(row):
        layer,kind,*args=row
        if layer not in names: raise ValueError("未知图层 "+layer)
        if kind=="H":return [layer,"hide"]
        key,*args=args
        color=plan["palette"].get(key,key).lstrip("#").upper()
        if not re.fullmatch("[0-9A-F]{6}",color): raise ValueError("未知色号 "+key)
        settings=args.pop() if args and isinstance(args[-1],dict) else {}
        opacity=float(settings.get("opacity",100))
        if not 0<opacity<=100:raise ValueError("透明度超限")
        mode=settings.get("brush",default_mode)
        if mode not in BRUSH_MODES:raise ValueError("未知画笔模式")
        native=mode!="classic"
        texture=settings.get("texture",True)
        if type(texture)!=bool:raise ValueError("texture 须为布尔值")
        def brush(points,diameter,closed,pressure,alpha):
            px=round(max(1,diameter*scale),2)
            if px>5000:raise ValueError("画笔超过 5000 像素")
            return [layer,color,[[ps_point(n) for n in points]],opacity,
                    dict(mode=mode,diameter=px,closed=closed,fill=kind!="L",pressure=pressure,opacity=alpha)]
        if kind=="B":return [layer,color,[[[0,0],[w,0],[w,h],[0,h]]],opacity]
        if kind=="O":nodes=oval(*args)
        elif kind=="F":
            nodes=path(args[0])
            if nodes[0][0]==nodes[-1][0]:nodes[0][1]=nodes.pop()[1]
        elif kind=="L":
            width,line=args
            width=brushes[width] if isinstance(width,str) else width
            nodes=path(line)
            if native:
                diameter=max(widths(width))
                closed=nodes[0][0]==nodes[-1][0]
                pressure=settings.get("pressure",not closed)
                if type(pressure)!=bool:raise ValueError("pressure 须为布尔值")
                if closed:nodes[0][1]=nodes.pop()[1]
                if len(nodes)<2:raise ValueError("空笔触")
                points=freehand(nodes,closed,min(1.6,diameter*.093))
                return brush(points,diameter,closed,pressure,opacity)
            parts=stroke(nodes,width)
            return [layer,color,[[ps_point(n) for n in nodes] for nodes in parts],opacity]
        else:raise ValueError("未知绘画操作 "+kind)
        if len(nodes)<2:raise ValueError("空轮廓")
        if native:
            pts=[n[0] for n in nodes]
            span=abs(complex(max(p.real for p in pts)-min(p.real for p in pts),
                             max(p.imag for p in pts)-min(p.imag for p in pts)))
            if span*scale>=16:
                edge=min(span*.042,min(vw,vh)*.005)
                loose=freehand(nodes,True,edge*.55)
                result=brush(loose,edge,True,False,opacity*.63)
                if mode=="native" and opacity==100 and texture and color not in ("FFFFFF","000000"):
                    marks=dry_marks([n[0] for n in loose],scale,min(w,h))
                    if marks:
                        diameter,lines=marks
                        result[4]["edges"]=[[ps_point(n) for n in part] for part in edge_marks(loose,edge)]
                        result[4].update(markSize=diameter,marks=[[ps_point(n) for n in line] for line in lines])
                return result
        return [layer,color,[[ps_point(n) for n in nodes]],opacity]
    result=[]
    for stage in plan["stages"]:
        batch=[]
        for i,row in enumerate(stage["ops"]):
            try: batch.append(op(row))
            except Exception as e:raise ValueError(f"{stage['title']} 操作 {i+1} {str(row)[:80]} · {e}") from e
        if batch:result.append((stage["title"],batch))
    if not result or sum(len(b) for _,b in result)>2200:raise ValueError("绘画操作数量异常")
    return result
