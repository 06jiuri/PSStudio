"""Studio 3 local-only functions, shared between desktop, CLI and MCP."""
import os,sys,json,functools,contextlib
from pathlib import Path
from PIL import Image,ImageOps,ImageChops
from studio import BASE,sha,save,bridge,emergency

@functools.lru_cache(maxsize=1)
def segmenter():
    from setup_model import MODEL as model, DIGEST
    if not model.is_file() or sha(model)!=DIGEST:
        raise ValueError("抠图模型不完整，请运行 setup_model.py 检查")
    os.environ["NUMBA_DISABLE_JIT"]="1"
    os.environ["U2NET_HOME"]=str(model.parent)
    from rembg.sessions.u2netp import U2netpSession
    import onnxruntime as ort
    class Local(U2netpSession):
        @classmethod
        def download_models(cls,*args,**kwargs):
            return str(model)
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    return Local("u2netp",opt,providers=["CPUExecutionProvider"])

def prepare(plan,paths,folder):
    if not any(r[0]=="matte" for r in plan["steps"]):return plan,paths
    local=list(paths)
    steps=[]
    for i,row in enumerate(plan["steps"],1):
        if row[0]!="matte":
            steps.append(row)
            continue
        source=Path(paths[row[2]-1])
        if source.suffix.lower() not in (".png",".jpg",".jpeg"):raise ValueError("AI 抠图请传 JPG 或 PNG")
        with Image.open(source) as im:
            rgba=ImageOps.exif_transpose(im).convert("RGBA")
        mask=segmenter().predict(rgba.convert("RGB"))[0]
        mask=ImageChops.multiply(mask,rgba.getchannel("A"))
        if not mask.getbbox():raise ValueError("未检测到主体")
        mask.save(folder/f"mask-{i}.png")
        rgba.putalpha(mask)
        out=folder/f"subject-{i}.png"
        rgba.save(out)
        local.append(out.as_posix())
        steps.append(["place",row[1],len(local),*row[3:]])
    return dict(plan,steps=steps),local

def analysis(path):
    from psd_tools import PSDImage
    psd=PSDImage.open(path)
    def walk(group,prefix):
        for i,layer in enumerate(reversed(list(group)),1):
            pos=prefix+str(i)
            yield dict(path=pos,name=layer.name,kind=layer.kind,visible=layer.visible,
                       bounds=list(layer.bbox),opacity=layer.opacity,mask=layer.has_mask(),
                       effects=[e.__class__.__name__ for e in layer.effects],
                       text=layer.text if layer.kind=="type" else "")
            if layer.is_group():yield from walk(layer,pos+".")
    return dict(size=list(psd.size),depth=psd.depth,layers=list(walk(psd,"@")))

def parts(path,out,targets=None,cancelled=None):
    from workshop import inputs,stage,layers
    path=Path(path).resolve(strict=True);out=Path(out).resolve()
    if path.suffix.lower()!=".psd" or "%" in str(out):raise ValueError("请使用 PSD 和普通输出路径")
    size=inputs([path])[0]
    out.mkdir(exist_ok=False,parents=True)
    if targets is not None:targets.append(out/"STOP")
    if cancelled and cancelled.is_set():raise RuntimeError("STOP")
    assets=stage(out,[path],lambda:None)
    with emergency(out):
        bridge(out,"workshop",plan={"source":1},assets=[assets[0]["file"]],parts=True,stop=(out/"STOP").as_posix())
    report=[]
    for layer in layers(out/"layers.tsv"):
        if layer["kind"]=="group":continue
        file=out/("layer-"+layer["path"][1:].replace(".","-")+".png")
        with Image.open(file) as im:
            im.load()
            if list(im.size)!=size:raise RuntimeError("图层尺寸不一致")
        report.append(dict(layer,file=file.name))
    if sha(path)!=assets[0]["sha256"]:raise RuntimeError("源文件发生变化")
    save(out/"index.json",report)
    return dict(count=len(report),folder=str(out))

def host():
    import photoshop.api as ps
    app=ps.Application()
    return {"photoshop":str(app.version),"documents":len(app.documents)}

def main(action):
    import argparse
    p=argparse.ArgumentParser()
    if action in ("analyze","parts"):p.add_argument("file",type=Path)
    if action=="parts":p.add_argument("--out",required=True,type=Path)
    a=p.parse_args(sys.argv[2:])
    if action=="analyze":report=analysis(a.file)
    elif action=="parts":report=parts(a.file,a.out)
    elif action=="host":report=host()
    else:raise ValueError(action)
    print(json.dumps(report,ensure_ascii=False,indent=2))
