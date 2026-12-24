"""Local reference analysis in a separate Python environment. Only emits path data."""
import io, json, sys, re
from xml.etree import ElementTree
from PIL import Image, ImageOps
import numpy as np
import cv2


def reference(filename,view):
    with Image.open(filename) as source:
        if source.width*source.height>60000000:raise ValueError("参考图超过 6000 万像素")
        im=ImageOps.exif_transpose(source).convert("RGBA")
    scale=min(640/max(view),1.5)
    width,height=[max(4,round(d*scale)) for d in view]
    im=ImageOps.contain(im,(width,height),Image.Resampling.LANCZOS)
    paper=Image.new("RGB",(width,height),"white")
    paper.paste(im,((width-im.width)//2,(height-im.height)//2),im)
    return np.array(paper),1/scale


def hexcolor(rgb):
    return bytes(int(v) for v in rgb).hex().upper()


def pair(q):
    return "%.2f %.2f"%(q.real,q.imag)


def contours(rgb,scale,overlay):
    import vtracer
    from svgpathtools import parse_path, CubicBezier
    config=vtracer.Config.poster()
    config.max_colors=20
    config.filter_speckle=7
    config.color_precision=4
    config.optimize=0
    data=io.BytesIO()
    Image.fromarray(rgb).save(data,format="PNG")
    svg=ElementTree.fromstring(vtracer.convert_bytes(data.getvalue(),config,format="png"))
    paths=[]
    for el in svg.iter("{http://www.w3.org/2000/svg}path"):
        color=el.get("fill","").strip("#")
        if not re.fullmatch("[a-fA-F0-9]{6}",color):continue
        transform=el.get("transform","")
        offset=0j
        if transform:
            match=re.fullmatch(r"translate\(\s*(-?[\d.]+)[, ]+(-?[\d.]+)\s*\)",transform)
            if not match:raise ValueError("VTracer 坐标变换无法识别")
            offset=complex(*map(float,match.groups()))
        for sub in parse_path(el.get("d")).continuous_subpaths():
            if not 2<=len(sub)<=155:continue
            def pt(z):return pair((z+offset)*scale)
            raw="M"+pt(sub.start)
            for s in sub:
                if isinstance(s,CubicBezier):raw+=" C"+pt(s.control1)+" "+pt(s.control2)+" "+pt(s.end)
                else:raw+=" L"+pt(s.end)
            xs=[s.start.real+offset.real for s in sub]
            ys=[s.start.imag+offset.imag for s in sub]
            area=(max(xs)-min(xs))*(max(ys)-min(ys))
            if area<65:continue
            if overlay:
                if area>rgb.shape[0]*rgb.shape[1]*.38:continue
                row=["L",color,round(1.85*scale,2),raw+" Z",{"opacity":28}]
            else:row=["F",color,raw+" Z"]
            paths.append((area,row))
    # Preserve stacking order after capping the number of paths.
    keep=sorted(range(len(paths)),key=lambda i:-paths[i][0])[:20 if overlay else 160]
    return [paths[i][1] for i in sorted(keep)]


def strokes(rgb,ink,scale,overlay):
    from lineart_trace import trace_mask
    result=trace_mask(ink,error=1.12,prune=4,smooth=5,min_loop=6)
    paths=[]
    for s in result.strokes:
        if not 1<=len(s.curves)<=110:continue
        curves=np.asarray(s.curves)
        length=float(np.linalg.norm(curves[:,3]-curves[:,0],axis=1).sum())
        if length<12:continue
        def pt(p):return pair(complex(*p)*scale)
        raw="M"+pt(curves[0,0])+"".join(" C"+" ".join(map(pt,c[1:])) for c in curves)
        if s.closed:raw+=" Z"
        x,y=curves[0,0].astype(int)
        patch=rgb[max(0,y-2):y+3,max(0,x-2):x+3].reshape(-1,3)
        color=hexcolor(patch[np.argmin(patch.sum(1))]) if len(patch) else "352838"
        width=round(min(3.8,max(1.2,s.width))*(.69 if overlay else .92)*scale,3)
        paths.append((length,["L",color,width,raw,{"opacity":46 if overlay else 88}]))
    return [row for _,row in sorted(paths,key=lambda p:-p[0])[:38 if overlay else 215]]


def regions(rgb,ink,scale,overlay):
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from linefiller import trappedball_fill as tb
    ratio=min(1,380/max(ink.shape))
    small=cv2.resize(ink.astype("uint8")*255,None,fx=ratio,fy=ratio,interpolation=cv2.INTER_AREA)
    colors=cv2.resize(rgb,small.shape[::-1],interpolation=cv2.INTER_AREA)
    rest=np.where(small>48,0,255).astype("uint8")
    fills=[]
    for radius in (3,2,1):
        if not tb.exclude_area(rest,radius).any():continue
        parts=tb.trapped_ball_fill_multi(rest,radius,method="max" if radius==3 else "mean",max_iter=500)
        fills.extend(parts)
        rest=tb.mark_fill(rest,parts)
    fills.extend(tb.flood_fill_multi(rest,max_iter=520))
    labels=tb.build_fill_map(rest,fills)
    paths=[]
    for i in np.argsort(-np.bincount(labels.ravel())):
        if not i:continue
        mask=(labels==i).astype("uint8")
        count=int(mask.sum())
        if count<70:break
        if count>mask.size*.56:continue
        loops,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        if not loops:continue
        loop=max(loops,key=cv2.contourArea)
        if cv2.contourArea(loop)>count*1.2:continue
        pts=cv2.approxPolyDP(loop,1.1,True).reshape(-1,2)
        if not 3<=len(pts)<145:continue
        color=hexcolor(np.median(colors[mask>0],axis=0))
        if not overlay and min(bytes.fromhex(color))>240:
            color=("EEC99E","AFC7C0","D8C5DD","BAC9E4")[len(paths)%4]
        d="M"+" L".join(pair(complex(x+.5,y+.5)*scale/ratio) for x,y in pts)+" Z"
        paths.append(["F",color,d,{"opacity":11 if overlay else 82}])
        if len(paths)>=(16 if overlay else 90):break
    return paths


def analyze(job):
    rgb,scale=reference(job["image"],job["view"])
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    mono=np.mean(np.ptp(rgb,axis=2)>22)<.04 and np.mean(gray>220)>.58
    if mono:ink=(gray<175).astype("uint8")
    else:ink=cv2.Canny(cv2.GaussianBlur(gray,(3,3),.8),49,123)//255
    out={}
    for key in job["tools"]:
        if key=="vtracer":rows=contours(rgb,scale,job["overlay"])
        elif key=="linefiller":rows=regions(rgb,ink,scale,job["overlay"])
        elif key=="lineart":rows=strokes(rgb,ink,scale,job["overlay"])
        else:raise ValueError("未知工具")
        out[key]=rows
    return out


if __name__=="__main__":
    cv2.setNumThreads(1)
    job=json.loads(sys.stdin.buffer.read())
    sys.stdout.buffer.write(json.dumps(analyze(job),allow_nan=False).encode("utf8"))
