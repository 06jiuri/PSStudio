// 作用于当前任务副本。合并可见内容的副本放入新组，原图层仍可单独编辑。
api.check();
var stamp;
var temp=doc.duplicate("PSStudio-Effect",true);
try {
    if(temp.activeLayer.isBackgroundLayer)temp.activeLayer.isBackgroundLayer=false;
    stamp=temp.activeLayer.duplicate(doc,ElementPlacement.PLACEATBEGINNING);
} finally {
    temp.close(SaveOptions.DONOTSAVECHANGES);
}
app.activeDocument=doc;
api.check();
var group=doc.layerSets.add();
group.name="柔光效果";
stamp.move(group,ElementPlacement.INSIDE);
doc.activeLayer=stamp;
stamp.name="柔光 · 高斯模糊";
stamp.applyGaussianBlur(6);
stamp.blendMode=BlendMode.SOFTLIGHT;
stamp.opacity=42;
