"""Portable entry point shared by the local shell and AI hosts."""
import sys
from pathlib import Path
import runpy
import tempfile
from studio import BASE, read

def doctor():
    import PIL
    import 自检
    import workshop
    print("Python",sys.version.split()[0],"Pillow",PIL.__version__,"目录",BASE,flush=True)
    自检.check()
    自检.photoshop()
    with tempfile.TemporaryDirectory(dir=BASE,prefix="PS-check-") as folder:
        root=Path(folder)
        result,=workshop.execute("样稿",[],[read(BASE/"示例-图文名片.json")],root/"card",jpg=True)
        if len(result["layers"])!=16:raise RuntimeError("图层数量错误")
        result,=workshop.execute("改稿",[root/"card/样稿.psd"],[
            {"source":1,"steps":[["edit","品牌","text","云野"]]}],root/"edit",
            extension=(BASE/"extensions/柔光效果.jsx").read_text("utf-8"))
        if not any(l["text"]=="云野" for l in result["layers"]) or result["layers"][0]["kind"]!="group":
            raise RuntimeError("文字或扩展验证失败")
        print("通过 · Photoshop",result["photoshop"],"· 板绘、改字、原生扩展、图层及像素均已核验")

def main():
    command=sys.argv[1] if len(sys.argv)>1 else "help"
    if command=="trace":
        sys.argv.pop(1)
        return runpy.run_path(str(BASE/"assist.py"),run_name="__main__")
    if command=="mcp":
        from connector import serve
        return serve()
    if command in ("host","analyze","parts"):
        import pro
        return pro.main(command)
    if command=="doctor":return doctor()
    if command in ("gui","draw"):
        sys.argv.pop(1)
        runpy.run_path(str(BASE/("app.py" if command=="gui" else "studio.py")),run_name="__main__")
    else:
        import workshop
        if command=="help":
            print("PS Studio 3.0 · Windows x64\n"
                  "ps.cmd trace IMAGE --vtracer --lineart --linefiller --out NEW_PLAN.json\nps.cmd mcp | host | analyze FILE.psd | parts FILE.psd --out NEW_DIR\nps.cmd gui | doctor | layers FILE.psd | help\n"
                  "ps.cmd check PLAN.json [--input FILE ...] [--each]\n"
                  "ps.cmd run PLAN.json --out NEW_DIR [--input FILE ...] [--title NAME] [--jpg] [--each] [--jsx TRUSTED.jsx]\n"
                  "ps.cmd draw check PLAN.json | draw render PLAN.json --out NEW_DIR [--close] [--no-video]\n")
            if len(sys.argv)==1:sys.argv.append("help")
        workshop.main()

if __name__=="__main__":main()
