"""Run without arguments to check drawings offline. --photoshop uses an isolated document."""
import argparse
import tempfile
from pathlib import Path
from studio import BASE, read, render, compile_plan, bridge
import design

def check():
    p=design.build()
    brushes=read(BASE/"brushes.json")
    for size in [[1500,1500],[750,750],[1600,1000]]:
        stages=compile_plan(dict(p,size=size),brushes)
        assert len(stages)>8
        assert all(len(part)<900 for _,ops in stages for op in ops if len(op)>2 for part in op[2])
        assert stages[-1][1][-1]==["sketch","hide"]
    original=compile_plan(p,brushes)
    assert original==compile_plan(dict(p,brushMode="classic"),brushes)
    for mode in ("native","current"):
        test=dict(p,brushMode=mode,size=[750,750],stages=[dict(title="笔触",ops=[
            ["eye","L","ink",[1,12,1],"M40 40 Q150 100 240 60"],
            ["eye","L","ink",5,"M10 10 L50 50",{"brush":"classic"}],
            ["eye","F","ink","M10 10 L400 10 L400 400 L10 400 Z"],
            ["eye","L","ink",5,"M10 10 L50 50 L50 10 Z"]])])
        line,legacy,flat,loop=compile_plan(test,brushes)[0][1]
        assert line[4]["mode"]==mode and line[4]["diameter"]==6 and line[4]["pressure"]
        assert len(legacy)==4 and flat[4]["fill"] and ("marks" in flat[4])==(mode=="native")
        assert loop[4]["closed"] and not loop[4]["fill"] and not loop[4]["pressure"]
        compile_plan(dict(p,brushMode=mode),brushes)
    for row in (["bad","H"],["eye","L", "ink",0,"M1 0 L10 10"],["eye","F","BAD","M1 1 L20 30 Z"],
                ["eye","F","ink","M1 1 L20 30 run()"],
                ["eye","L","ink",3,"M10 10 L20 30",{"brush":"unknown"}],
                ["eye","L","ink",3,"M10 10 L20 30",{"brush":"native","pressure":1}]):
        try:compile_plan(dict(p,stages=[dict(title="试验",ops=[row])]),brushes)
        except ValueError:pass
        else:raise AssertionError(row)
    print("离线校验通过")

def photoshop():
    with tempfile.TemporaryDirectory(prefix="ps_studio_test_") as temp:
        root=Path(temp)
        original=bridge(root,"info")
        test={"size":[360,300],"view":[360,300],"title":"反馈自检","palette":{"gold":"FFD566"},
              "layers":{"base":"底色","test":"笔触","fix":"修复"},
              "stages":[{"title":"底色和弧线","ops":[["base","B","F6FBFF"],
                         ["test","L","24577F",[2,17,5],"M50 170 Q180 290 310 170"]]}],
              "samples":[["上方金点",180,80,"gold",2]],
              "repairs":{"上方金点":[["fix","O","gold",180,80,32,32]]}}
        stopped=root/"stopped"
        stopped.mkdir();(stopped/"STOP").touch()
        try:bridge(stopped,"create",keys=["a"],names={"a":"a"},w=128,h=128,token="Guard")
        except RuntimeError as e:assert "STOP" in str(e)
        else:raise AssertionError("停止标记无效")
        job=root/"test"
        r=render(test,job,close=True,video=False)
        assert not r["review"] and r["psd_matches_png"] and r["operations"]==3
        assert read(job/"feedback0.json")["alerts"]==["上方金点"]
        assert read(job/"feedback1.json")["alerts"]==[]
        sample=dict(test,brushMode="native",repairs={},samples=[["蓝线",180,230,"24577F",30]])
        native=root/"native"
        result=render(sample,native,close=True,video=False)
        assert result["psd_matches_png"] and not result["review"]
        assert "strokePath\tnative" in (native/"events.tsv").read_text("utf-8-sig")
        try:render(test,job)
        except FileExistsError:pass
        else:raise AssertionError("已有目录写入保护异常")
        assert bridge(root,"info")==original
        print("PS 自检通过，停止、颜色修正、重开、已有目录保护、文档数量均符合预期")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--photoshop",action="store_true")
    args=parser.parse_args()
    check()
    if args.photoshop:photoshop()
