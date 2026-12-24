"""Windows Photoshop controller. Run with python studio.py render plan.json."""
import argparse, contextlib, ctypes, hashlib, json, re, shutil, subprocess, threading, time
from ctypes import wintypes
from pathlib import Path
from urllib.parse import unquote
from datetime import datetime
from PIL import Image, ImageChops
from geometry import BRUSH_MODES, compile_plan

BASE=Path(__file__).resolve().parent
def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))
def save(path,data):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
def sha(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def bridge(root,action,*,trusted_jsx=None,**params):
    job=dict(action=action,root=root.resolve().as_posix(),**params)
    content="var JOB="+json.dumps(job,ensure_ascii=True,separators=(",",":"),allow_nan=False)+";\n"
    script=root/"task.jsx"
    engine="workshop.jsx" if action=="workshop" else "paint.jsx"
    if trusted_jsx is not None:
        if action!="workshop":raise ValueError("原生扩展仅用于工作室任务")
        content+="var PSStudioExtension=function(doc,api){\n"+trusted_jsx+"\n};\n"
    if action=="workshop":content+=(BASE/"effects.jsx").read_text("utf-8")+"\n"
    body=(BASE/engine).read_text(encoding="utf-8")
    if action=="workshop":
        body=body.replace("    function apply(a){",(BASE/"ops3.jsx").read_text("utf8")+"\n    function apply(a){")
    script.write_text(content+body,encoding="utf-16")
    try:
        result=subprocess.run(["cscript.exe","//Nologo",str(BASE/"bridge.js"),str(script)],
                              stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        answer=unquote(result.stdout.decode("mbcs","replace").strip())
        if result.returncode or not answer.startswith("OK"): raise RuntimeError(answer or "Photoshop 没有返回结果")
        return answer.split("\t")[1:]
    except subprocess.TimeoutExpired:
        signal=Path(params["stop"]) if action=="workshop" else root/"STOP"
        signal.touch()
        raise RuntimeError("PS 响应超时，已发出停止请求。请检查 PS 对话框和最近的检查点。")
    finally:
        script.unlink(missing_ok=True)

@contextlib.contextmanager
def emergency(root):
    ready=threading.Event(); end=threading.Event()
    registered=[]
    def monitor():
        api=ctypes.windll.user32
        registered.append(bool(api.RegisterHotKey(None,1501,0x4003,0x79))) # Ctrl+Alt+F10
        ready.set()
        if not registered[0]:return
        try:
            event=wintypes.MSG()
            while not end.wait(.03):
                if api.PeekMessageW(ctypes.byref(event),None,0x312,0x312,1):
                    (root/"STOP").touch()
                    return
        finally: api.UnregisterHotKey(None,1501)
    worker=threading.Thread(target=monitor,daemon=True)
    worker.start()
    try:
        if not ready.wait(3) or not registered[0]:raise RuntimeError("无法注册 Ctrl+Alt+F10，已暂停启动。请关闭快捷键冲突或其他画室任务。")
        yield
    finally:
        end.set();worker.join(1)

def feedback(root,plan,rev):
    """Measure independent Photoshop composite. Anchors are supplied by the art director."""
    report={"preview":f"preview{rev}.png","points":[],"alerts":[]}
    with Image.open(root/report["preview"]) as im:
        if list(im.size)!=plan["size"]:raise ValueError("成品尺寸不符")
        if im.mode=="RGBA" and im.getchannel("A").getextrema()[0]<255:report["alerts"].append("画布含透明区域")
        w,h=im.size; vw,vh=plan.get("view",[w,h]); scale=min(w/vw,h/vh)
        for tag,x,y,key,tol in plan.get("samples",[]):
            pos=(int(w/2+(x-vw/2)*scale),int(h/2+(y-vh/2)*scale))
            v=im.getpixel(pos)[:3]
            target=bytes.fromhex(plan["palette"].get(key,key).lstrip("#"))
            err=max(abs(a-b) for a,b in zip(v,target))
            report["points"].append([tag,pos,bytes(v).hex(),key,err])
            if err>tol:report["alerts"].append(tag)
        if max(b-a for a,b in im.getextrema()[:3])<24:raise ValueError("画布接近空白")
    save(root/f"feedback{rev}.json",report)
    return report

def film(root,rate):
    if not shutil.which("ffmpeg"):return "未检测到 FFmpeg，原始过程帧已保存"
    movie=root/"process.mp4"
    cmd=["ffmpeg","-nostdin","-n","-loglevel","error","-framerate",str(rate),"-start_number","1",
         "-i",str(root/"frames"/"%04d.jpg"),"-vf","scale=trunc(iw/2)*2:trunc(ih/2)*2,tpad=stop_mode=clone:stop_duration=2,fps=24",
         "-an","-c:v","libx264","-preset","veryfast","-crf","15","-pix_fmt","yuv420p","-movflags","+faststart",str(movie)]
    p=subprocess.run(cmd,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    return "process.mp4" if not p.returncode else p.stderr.decode(errors="replace")[-500:]

def render(plan,out,*,every=5,close=False,video=True,progress=print,stop=None,review=None):
    brushes=read(BASE/"brushes.json")
    stages=compile_plan(plan,brushes)
    title=plan.get("title","Avatar")
    if not re.fullmatch(r"[\w一-龥 ·-]{1,36}",title) or not title.strip() or title.lower().startswith(("verify","preview")) or re.fullmatch("(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])",title):
        raise ValueError("请用 1 至 36 个汉字、字母或数字命名")
    if not 1<=every<=100:raise ValueError("every 超限")
    out=Path(out).resolve()
    if len(str(out))+len(title)>236:raise ValueError("请换一个短一些的输出路径")
    out.mkdir(parents=True,exist_ok=False)
    for sub in ["frames","checkpoints"]: (out/sub).mkdir()
    save(out/"plan.json",plan);save(out/"brushes.json",brushes)
    if stop is not None:stop.append(out/"STOP")
    progress(str(out))
    try:
        with emergency(out):
            version,location,docs=bridge(out,"info")
            save(out/"host.json",dict(version=version,location=location,documentsBefore=int(docs),
                 started=datetime.now().astimezone().isoformat(),source={name:sha(BASE/name) for name in ("geometry.py","paint.jsx","bridge.js","studio.py")}))
            progress("Photoshop "+version+" · Ctrl+Alt+F10 停止")
            names=plan["layers"]
            w,h=plan["size"]
            opts=dict(w=w,h=h,token="PS-"+sha(out/"plan.json")[:8]+"-"+str(time.time_ns())[-8:],
                      title=title,keys=list(names),names=names)
            opts["id"]=int(bridge(out,"create",**opts)[0])
            frame=offset=0
            def draw(batch,label,checkpoint=""):
                nonlocal frame,offset
                for n in range(0,len(batch),30):
                    group=batch[n:n+30]
                    last=n+30>=len(batch)
                    frame=int(bridge(out,"draw",**opts,ops=group,frame=frame,offset=offset,every=every,
                                     label=label,save=checkpoint if last else "")[0])
                    offset+=len(group)
            for i,(label,batch) in enumerate(stages,1):
                progress(f"{i}/{len(stages)}  {label}  ·  {len(batch)} 项操作")
                draw(batch,label,f"{i:02}" if (i%2==0 or i==1) else "")
            rev=0
            applied=[]
            pending_manual=[]
            while True:
                bridge(out,"preview",**opts,rev=rev)
                report=feedback(out,plan,rev)
                if report["alerts"]:progress("取样需复核 · "+"、".join(report["alerts"]))
                if rev>=2:break
                fixes=[]
                if rev==0:
                    for key,actions in plan.get("repairs",{}).items():
                        if key in report["alerts"]:fixes+=actions
                if review:
                    try:
                        response=review(out,rev,report,plan)
                        if response:
                            compile_plan(dict(plan,stages=[dict(title="AI 校正",ops=response)]),brushes)
                            fixes+=response
                    except Exception as e:
                        if (out/"STOP").exists() or "STOP" in str(e):raise
                        progress("联网复核未完成，保留当前工程并标记人工检查")
                        pending_manual.append("AI 复核失败")
                        save(out/"review_error.json",dict(message=str(e)))
                if not fixes:break
                rev+=1
                patch=dict(plan,stages=[dict(title="修正",ops=fixes)])
                save(out/f"patch{rev}.json",patch["stages"])
                applied.extend(patch["stages"])
                draw(compile_plan(patch,brushes)[0][1],"修正 "+str(rev),"fix"+str(rev))
            if applied:
                save(out/"replay.json",dict(plan,stages=plan["stages"]+applied,repairs={}))
            if (out/"art_review.json").exists() and read(out/"art_review.json").get("manual"):
                pending_manual.append("联网复核建议人工检查")
            report["alerts"].extend(pending_manual)
            progress("保存工程并重新打开核对图层和像素")
            layers=bridge(out,"finish",**opts,close=True)[0]
            ident,actual=bridge(out,"reopen",**opts)
            if actual!=layers or [v[1:] for v in actual.split("|")]!=list(names.values())[::-1]:
                raise RuntimeError("重新打开后图层不符")
            with Image.open(out/(title+".png")) as a,Image.open(out/"verify.png") as b:
                if a.size!=(w,h) or b.size!=a.size or a.mode!=b.mode or ImageChops.difference(a,b).getbbox(alpha_only=False):
                    raise RuntimeError("重开 PSD 后逐像素比对未通过")
            (out/"verify.png").unlink()
            if close:bridge(out,"closeVerified",**dict(opts,id=int(ident)))
        movie=film(out,3) if video else None
        files=[out/(title+".psd"),out/(title+".png"),out/"events.tsv",out/"plan.json",*sorted((out/"frames").glob("*.jpg"))]
        if (out/"process.mp4").exists():files.append(out/"process.mp4")
        result=dict(photoshop=version,size=[w,h],layers=actual.split("|"),operations=offset,
                    frames=frame,psd_matches_png=True,review=report["alerts"],movie=movie,
                    sha256={f.relative_to(out).as_posix():sha(f) for f in files})
        save(out/"result.json",result)
        progress(f"完成 · {offset} 项操作 · {frame} 帧 · 已核对分层与导出"+(" · 请检查反馈" if report["alerts"] else ""))
        return result
    except BaseException as e:
        (out/"STOP").touch()
        (out/"error.txt").write_text(str(e),encoding="utf-8")
        raise

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["render","check"])
    parser.add_argument("plan",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--every",type=int,default=5)
    parser.add_argument("--close",action="store_true")
    parser.add_argument("--no-video",action="store_true")
    parser.add_argument("--brush-mode",choices=BRUSH_MODES,help="覆盖方案的默认画笔，单笔设置仍优先")
    args=parser.parse_args()
    p=read(args.plan)
    if args.brush_mode:p["brushMode"]=args.brush_mode
    if args.action=="check":print([(a,len(b)) for a,b in compile_plan(p,read(BASE/"brushes.json"))])
    else:render(p,args.out or BASE/"orders"/datetime.now().strftime("%Y%m%d_%H%M%S_%f"),
                every=args.every,close=args.close,video=not args.no_video,progress=lambda x:print(x,flush=True))
