"""Real isolated integration tests. Never opens a user's artwork."""
from pathlib import Path
from studio import BASE,read,sha,bridge
import workshop,pro
from PIL import Image
import sys

def run(root):
    root.mkdir(parents=True,exist_ok=False)
    before=bridge(root,"info")
    def go(name,plan,files=()):
        folder=root/name
        result,=workshop.execute(name,files,[plan],folder,jpg=True)
        assert result["psd_matches_png"]
        return folder/name
    card=go("名片",read(BASE/"示例-图文名片.json"))
    psd=card.with_suffix(".psd")
    png=card.with_suffix(".png")
    assert len(pro.analysis(psd)["layers"])==16
    plan={"canvas":[600,440],"steps":[["rect","背景",0,0,600,440,"DBEBE7"],["rect","主图",100,100,400,240,"BD331C"],["smart","主图"]]}
    template=go("模板",plan).with_suffix(".psd")
    saved=sha(template)
    out=go("样机",{"source":1,"steps":[["replace","主图",2]]},[template,png])
    assert sha(template)==saved
    assert pro.analysis(out.with_suffix(".psd"))["layers"][0]["kind"]=="smartobject"
    with Image.open(out.with_suffix(".png")) as im:
        assert im.getpixel((280,200))[:3]!=(189,51,28)
        assert im.getpixel((20,20))[:3]==(219,235,231)
        assert im.getpixel((465,200))[:3]==(21,73,55)
    for kind in ("gradient","shadow","stroke","glow"):
        steps=[["rect","底",0,0,400,300,"35394A"],["rect","图形",80,75,240,150,"F14B23"],
               ["style","图形",kind,"FDFFCC","2299EE" if kind=="gradient" else 14,100]]
        out=go(kind,{"canvas":[400,300],"steps":steps})
        info=pro.analysis(out.with_suffix(".psd"))
        assert info["layers"][0]["effects"],info
        print(info["layers"][0]["effects"])
    ops=[]
    for i,args in enumerate([["levels",20,244,116],["balance",[0,0,0],[10,0,-10],[0,0,0]],
                            ["hue",15,5,0],["curves",[[0,0],[128,156],[255,255]]],["blur",4]]):
        ops.append(["tone",[1],"效果"+str(i),*args])
    toned=go("调色",{"source":1,"steps":ops},[png])
    assert len(pro.analysis(toned.with_suffix(".psd"))["layers"])==6
    assert pro.parts(template,root/"分层")["count"]==2
    mask=go("抠图",{"canvas":[400,300],"steps":[["matte","主体",1,0,0,400,300,"contain"]]},[out.with_suffix(".png")])
    with Image.open(mask.with_suffix(".png")) as im:
        assert im.mode=="RGBA" and im.getpixel((200,150))[3]>180 and im.getpixel((4,4))[3]<40
    assert bridge(root,"info")==before
    print("PASS",before[0],flush=True)

if __name__=="__main__":run(Path(sys.argv[1]).resolve())
