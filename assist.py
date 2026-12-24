"""Prepare a replayable plan from local reference features, without changing brush settings."""
import sys,argparse,json,os,subprocess,time
from pathlib import Path
from studio import BASE,read,save,compile_plan,sha

TOOLS={"vtracer":"轮廓 · VTracer","linefiller":"分区 · LineFiller","lineart":"线稿 · Lineart Trace"}
PYTHON=Path(sys.executable)


def cached_tools(plan):
    counts=plan.get("assist",{}).get("counts",{})
    return [key for key in TOOLS if counts.get(key) and "aux_"+key in plan["layers"]]


def select_cached(plan,tools):
    """Reuse existing paths so toggling an analysis never needs the original file."""
    available=set(cached_tools(plan))
    if not available or not set(tools)<=available:raise ValueError("该方案缺少所选辅助数据，请从原方案重新提取")
    if not tools and not plan["assist"]["overlay"]:raise ValueError("独立参考图方案需保留至少一项")
    disabled={"aux_"+key for key in available-set(tools)}
    stages=[]
    for stage in plan["stages"]:
        ops=[row for row in stage["ops"] if row[0] not in disabled]
        if ops:stages.append(dict(stage,ops=ops))
    result=dict(plan,layers={k:v for k,v in plan["layers"].items() if k not in disabled},stages=stages)
    if tools:
        result["assist"]=dict(plan["assist"],counts={k:plan["assist"]["counts"][k] for k in tools})
    else:result.pop("assist")
    return result


def build(image,tools,plan=None,*,size=None,title=None,stopped=lambda:False,progress=print):
    if not tools:
        if plan is None:raise ValueError("请至少选一个辅助工具")
        return plan
    if not set(tools)<=TOOLS.keys():raise ValueError("未知辅助工具")
    if not PYTHON.is_file():raise RuntimeError("找不到板绘辅助环境，请检查 Python 安装")
    image=Path(image).resolve(strict=True)
    if image.suffix.lower() not in (".png",".jpg",".jpeg",".webp"):raise ValueError("请选择 PNG、JPEG 或 WebP")
    from PIL import Image,ImageOps
    with Image.open(image) as im:
        if im.width*im.height>60000000:raise ValueError("参考图超过 6000 万像素")
        dims=ImageOps.exif_transpose(im).size
    overlay=plan is not None
    if not overlay:
        size=size or [max(128,round(d*min(1,6000/max(dims)))) for d in dims]
        # Preserve the output canvas while bounding the curve sampler's working grid.
        unit=min(1,max(800/max(size),128/min(size)))
        view=[round(d*unit) for d in size]
        plan=dict(title=title or "参考图板绘",size=size,view=view,brushMode="native",palette={},
                  layers={"paper":"暖白纸"},stages=[dict(title="纸面",ops=[["paper","B","FFFAF0"]])])
    view=plan.get("view",plan["size"])
    if len(view)!=2 or not all(type(n)==int and 128<=n<=6000 for n in view):raise ValueError("参考坐标超限")
    job=dict(image=str(image),tools=[k for k in TOOLS if k in tools],view=view,overlay=overlay)
    progress("本机提取 · "+"、".join(job["tools"]))
    with subprocess.Popen([str(PYTHON),"-I","-B","-X","utf8",str(BASE/"trace_worker.py")],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW) as child:
        data=json.dumps(job).encode()
        start=time.monotonic()
        while True:
            try:
                out,err=child.communicate(data,timeout=.4)
                break
            except subprocess.TimeoutExpired:
                data=None
                if stopped() or time.monotonic()-start>150:
                    child.kill();child.communicate()
                    raise RuntimeError("STOP" if stopped() else "本地提取超时")
    if child.returncode:raise RuntimeError(err.decode("utf8","replace")[-600:])
    groups=json.loads(out)
    layers=plan["layers"].copy()
    stages=list(plan["stages"])
    counts={}
    for key,rows in groups.items():
        name=TOOLS[key]
        counts[key]=len(rows)
        progress(f"{name} · {len(rows)} 项")
        if not rows:continue
        layer="aux_"+key
        if layer in layers or name in layers.values():raise ValueError("已包含该辅助层，请选择原始方案")
        layers[layer]=name
        stages.append(dict(title=name,ops=[[layer,*row] for row in rows]))
    if not any(counts.values()):raise ValueError("没有提取到有效的分区或线条，请换图或换工具")
    result=dict(plan,layers=layers,stages=stages,assist=dict(counts=counts,source_sha256=sha(image),overlay=overlay))
    compile_plan(result,read(BASE/"brushes.json"))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("image",type=Path,nargs="?")
    parser.add_argument("--plan",type=Path)
    parser.add_argument("--out",required=True,type=Path)
    for k in TOOLS:parser.add_argument("--"+k,action="store_true")
    args=parser.parse_args()
    if args.out.exists():parser.error("输出方案已存在")
    tools=[k for k in TOOLS if getattr(args,k)]
    plan=read(args.plan) if args.plan else None
    if args.image:p=build(args.image,tools,plan)
    elif plan:p=select_cached(plan,tools)
    else:parser.error("请提供参考图或已有辅助层的方案")
    save(args.out,p)
