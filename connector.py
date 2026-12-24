"""Local MCP stdio; no arbitrary script, shell, output path or network tools."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy
import psd_tools
import json
import sys
import subprocess
import threading
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from photoshop_mcp_server.registry import register_tool
import workshop,workflow,pro
from studio import BASE,render,read,compile_plan

server=FastMCP("PSStudio3",instructions="使用 studio_guide 查看动作，素材按输入顺序编号。不得传脚本。")
lock=threading.Lock()

def asset(name,extensions=(".psd",".png",".jpg",".jpeg")):
    p=(BASE/name).resolve(strict=True)
    rel=p.relative_to(BASE)
    if len(rel.parts)<2 or rel.parts[0] not in ("素材","orders") or not p.is_file() or p.suffix.lower() not in extensions or ":" in str(rel):
        raise ValueError("仅支持项目素材和 orders 内的指定文件")
    return p

def output(job):
    workflow.title_ok(job)
    p=BASE/"orders"/job
    if (BASE/"orders").resolve()!=BASE/"orders" or p.resolve()!=p:raise ValueError("不支持重定向目录")
    if p.exists():raise FileExistsError("任务已存在。请先查看原结果，修改请另取新版本名。")
    return p

def guide()->str:
    """Supported Photoshop workflow JSON and input numbering. No execution."""
    return workflow.PROTOCOL

async def status()->dict:
    """Read the Photoshop version and count of open documents via COM."""
    with lock:
        return pro.host()

def inspect_psd(file:str)->dict:
    """Read layers, text, bounds, masks and effects of a PSD in 素材 or orders."""
    return pro.analysis(asset(file,(".psd",)))

def check(plan:dict,files:list[str],each:bool=False)->dict:
    """Validate a workflow before Photoshop. No files are created."""
    sizes=workshop.inputs([asset(n) for n in files])
    plans=workshop.expand(plan,sizes,each)
    return {"items":len(plans),"sizes":[workflow.validate(p,sizes) for p in plans]}

def run(job:str,plan:dict,files:list[str],each:bool=False,jpg:bool=False)->dict:
    """Run validated JSON on copies. job must be new. Saves PSD and PNG, optionally JPG."""
    with lock:
        out=output(job)
        paths=[asset(n) for n in files]
        plans=workshop.expand(plan,workshop.inputs(paths),each)
        results=workshop.execute(job,paths,plans,out,jpg=jpg,progress=lambda _:None)
        return {"directory":str(out),"verified":[dict(title=r["title"],layers=len(r["layers"]),size=r["size"],
            files=list(r["sha256"])) for r in results]}

def export_layers(job:str,file:str)->dict:
    """Export individual full-canvas layer PNG files to a new job."""
    with lock:return pro.parts(asset(file,(".psd",)),output(job))

def draw(job:str,plan:dict)->dict:
    """Render a studio drawing plan (示例.json format), preserving the original palette and brush selection."""
    with lock:
        out=output(job)
        p=dict(plan,title=job)
        compile_plan(p,read(BASE/"brushes.json"))
        r=render(p,out,close=True,video=False,progress=lambda _:None)
        return {"directory":str(out),"size":r["size"],"layers":r["layers"],"review":r["review"]}

def preview(file:str):
    """Return an exported PNG to the model for visual review, only with the user's permission."""
    from mcp.server.fastmcp.utilities.types import Image as MCPImage
    from PIL import Image
    import io
    p=asset(file,(".png",))
    if p.relative_to(BASE).parts[0]!="orders":raise ValueError("只可预览输出 PNG")
    with Image.open(p) as im:
        im.thumbnail((1152,1152))
        buf=io.BytesIO()
        im.save(buf,format="PNG")
    return MCPImage(data=buf.getvalue(),format="png")

def serve():
    for fn in [guide,status,inspect_psd,check,run,export_layers,draw,preview]:
        register_tool(server,fn,namespace="studio",debug=False)
    server.run(transport="stdio")
