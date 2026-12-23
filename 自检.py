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
    for row in (["bad","H"],["eye","L", "ink",0,"M1 0 L10 10"],["eye","F","BAD","M1 1 L20 30 Z"],
                ["eye","F","ink","M1 1 L20 30 run()"]):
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
