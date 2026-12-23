"""Compile a declarative drawing to Photoshop paths. No raster drawing backend."""
import math
import re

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

def stroke(nodes,width):
    """Sample the centreline by arc length, then construct a variable-width ribbon."""
    profile=width if isinstance(width,list) else [width]
    if not profile or not all(type(x) in (float,int) and 0<x<=300 for x in profile):
        raise ValueError("笔宽范围 (0,300]")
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

def compile_plan(plan,brushes):
    w,h=plan["size"];vw,vh=plan.get("view",plan["size"])
    if any(type(i)!=int or not 128<=i<=6000 for i in (w,h,vw,vh)):raise ValueError("画布边长应为 128 至 6000")
    scale=min(w/vw,h/vh)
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
        opacity=100
        if args and isinstance(args[-1],dict):opacity=float(args.pop().get("opacity",100))
        if not 0<opacity<=100:raise ValueError("透明度超限")
        if kind=="B":return [layer,color,[[[0,0],[w,0],[w,h],[0,h]]],opacity]
        if kind=="O":nodes=oval(*args)
        elif kind=="F":
            nodes=path(args[0])
            if nodes[0][0]==nodes[-1][0]:nodes[0][1]=nodes.pop()[1]
        elif kind=="L":
            width,line=args
            parts=stroke(path(line),brushes[width] if isinstance(width,str) else width)
            return [layer,color,[[ps_point(n) for n in nodes] for nodes in parts],opacity]
        else:raise ValueError("未知绘画操作 "+kind)
        if len(nodes)<2:raise ValueError("空轮廓")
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
