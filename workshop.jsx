// Photoshop CC ExtendScript. Accepts only validated plans from workshop.py.
(function(j) {
    var root=j.root+"/", oldUnits=app.preferences.rulerUnits, dialogs=app.displayDialogs;
    var before=app.documents.length?app.activeDocument:null, doc, step=0, owned=[];
    function guard(d) {
        if(File(j.stop).exists) throw Error("STOP");
        if(d && (!app.documents.length || app.activeDocument.id!==d.id)) throw Error("文档已切换");
    }
    function remember(d) { owned.push(d);return d; }
    function closeDoc(d) {
        for(var i=owned.length-1;i>=0;i--) if(owned[i]===d) {
            d.close(SaveOptions.DONOTSAVECHANGES);
            owned.splice(i,1);
            return;
        }
    }
    function openCopy(path) {
        guard();
        var file=File(path), count=app.documents.length;
        if(!file.exists) throw Error("找不到素材副本");
        var d=app.open(file);
        if(app.documents.length!==count+1 || d.fullName.fsName!==file.fsName)
            throw Error("素材副本已打开或路径不一致");
        remember(d);
        if(d.mode!==DocumentMode.RGB || d.bitsPerChannel!==BitsPerChannelType.EIGHT)
            throw Error("仅支持 RGB 8 位副本");
        return d;
    }
    function dest(name) {
        var f=File(root+name);
        if(f.exists) throw Error("拒绝覆盖 "+name);
        return f;
    }
    function walk(group,prefix,fn) {
        for(var i=0;i<group.layers.length;i++){
            var layer=group.layers[i], path=prefix.concat([i+1]);
            fn(layer,path);
            if(layer.typename==="LayerSet")walk(layer,path,fn);
        }
    }
    function inventory(name) {
        var rows=[];
        walk(doc,[],function(l,p){
            var kind=l.typename==="LayerSet"?"group":String(l.kind).replace("LayerKind.","");
            rows.push([p.join("."),encodeURIComponent(l.name),kind,l.visible?1:0,Math.round(l.opacity),
                kind==="TEXT"?encodeURIComponent(l.textItem.contents):""].join("\t"));
        });
        var f=dest(name);
        f.encoding="UTF-8";
        if(!f.open("w"))throw Error("无法写入图层清单");
        try {f.write(rows.join("\n"));} finally {f.close();}
    }
    function find(target) {
        var found=[];
        walk(doc,[],function(l,p){
            if(typeof target==="string"?l.name===target:p.join(".")===target.join("."))found.push(l);
        });
        if(found.length!==1) throw Error("目标层不存在或重名，请用清单序号定位 "+target);
        return found[0];
    }
    function px(v){return UnitValue(v,"px");}
    function num(v){return v.as("px");}
    function rgb(hex){var c=new SolidColor();c.rgb.hexValue=hex;return c;}
    function topLayer(name){
        var old=doc.layers[0], l;
        if(!step && !j.plan.source && doc.layers.length===1)l=old;
        else {
            doc.activeLayer=old;
            l=doc.artLayers.add();
            if(doc.layers[0].id!==l.id)l.move(old,ElementPlacement.PLACEBEFORE);
        }
        l.name=name;
        return l;
    }
    function rect(a) {
        topLayer(a[1]);
        var x=a[2],y=a[3],r=x+a[4],b=y+a[5];
        doc.selection.select([[x,y],[r,y],[r,b],[x,b]]);
        try {doc.selection.fill(rgb(a[6]));} finally {doc.selection.deselect();}
    }
    function textLayer(a) {
        var l=topLayer(a[1]);l.kind=LayerKind.TEXT;
        var t=l.textItem,x=a[3],y=a[4],width=a[5],font=a[8]==="bold"?"MicrosoftYaHei-Bold":"MicrosoftYaHei";
        t.font=font;
        if(t.font!==font)throw Error("需要安装微软雅黑 "+font);
        t.size=UnitValue(a[6]*72/doc.resolution,"pt");
        t.position=[px(x),px(y+a[6])];
        t.color=rgb(a[7]);
        t.contents=a[2];
        l.name=a[1];
        var b=l.bounds,w=num(b[2])-num(b[0]),h=num(b[3])-num(b[1]);
        if(w<1 || h<1)throw Error("文字没有可见内容");
        var ratio=Math.min(1,width/w,a[6]/h);
        if(ratio<1){
            t.size=UnitValue(a[6]*72/doc.resolution*ratio*.99,"pt");
            b=l.bounds;w=num(b[2])-num(b[0]);
        }
        var offset=(a[9]==="center"?.5:(a[9]==="right"?1:0))*(width-w);
        l.translate(px(Math.round(x+offset-num(b[0]))),px(y-num(b[1])));
        b=l.bounds;
        if(num(b[0])<x-1 || num(b[2])>x+width+1 || num(b[3])>num(doc.height)+1)throw Error("文字越界，请缩短文案");
    }
    function resize(d,w,h) {
        if(num(d.width)!==w || num(d.height)!==h)d.resizeImage(px(w),px(h),null,ResampleMethod.BICUBIC);
    }
    function maskCorner(d,tolerance) {
        var c=charIDToTypeID, s=stringIDToTypeID, sel=new ActionDescriptor(),ref=new ActionReference();
        ref.putProperty(c("Chnl"),c("fsel"));
        sel.putReference(c("null"),ref);
        var point=new ActionDescriptor();
        point.putUnitDouble(c("Hrzn"),c("#Pxl"),0);
        point.putUnitDouble(c("Vrtc"),c("#Pxl"),0);
        sel.putObject(c("T   "),c("Pnt "),point);
        sel.putInteger(c("Tlrn"),tolerance);
        sel.putBoolean(c("AntA"),true);
        sel.putBoolean(c("Cntg"),true);
        sel.putBoolean(s("sampleAllLayers"),false);
        executeAction(c("setd"),sel,DialogModes.NO);
        d.selection.invert();
        try {var b=d.selection.bounds;} catch(e){throw Error("主体为空，请检查左上角或降低容差");}
        var mask=new ActionDescriptor(),channel=new ActionReference();
        mask.putClass(c("Nw  "),c("Chnl"));
        channel.putEnumerated(c("Chnl"),c("Chnl"),c("Msk "));
        mask.putReference(c("At  "),channel);
        mask.putEnumerated(c("Usng"),c("UsrM"),c("RvlS"));
        executeAction(c("Mk  "),mask,DialogModes.NO);
        d.selection.deselect();
    }
    function place(a) {
        var src=openCopy(j.assets[a[2]-1]),temp=remember(src.duplicate("PS-Source",true));
        closeDoc(src);
        app.activeDocument=temp;
        if(temp.activeLayer.isBackgroundLayer)temp.activeLayer.isBackgroundLayer=false;
        var x=a[3],y=a[4],w=a[5],h=a[6],sw=num(temp.width),sh=num(temp.height),fit=a[7];
        if(a[0]==="cutout"){maskCorner(temp,a[7]);fit="contain";}
        if(fit==="cover"){
            var scale=Math.max(w/sw,h/sh),cw=Math.max(1,Math.round(w/scale)),ch=Math.max(1,Math.round(h/scale));
            var left=Math.floor((sw-cw)/2),top=Math.floor((sh-ch)/2);
            temp.crop([px(left),px(top),px(left+cw),px(top+ch)]);
        }else if(fit==="contain"){
            var k=Math.min(w/sw,h/sh),nw=Math.max(1,Math.round(sw*k)),nh=Math.max(1,Math.round(sh*k));
            x+=Math.floor((w-nw)/2);y+=Math.floor((h-nh)/2);w=nw;h=nh;
        }
        resize(temp,w,h);
        var b=temp.activeLayer.bounds;
        x+=num(b[0]);y+=num(b[1]);
        var l=temp.activeLayer.duplicate(doc,ElementPlacement.PLACEATBEGINNING);
        closeDoc(temp);
        app.activeDocument=doc;
        guard(doc);
        doc.activeLayer=l;
        l.name=a[1];
        b=l.bounds;
        if(num(b[2])<=num(b[0]) || num(b[3])<=num(b[1]))throw Error("素材无可见像素");
        l.translate(px(x-num(b[0])),px(y-num(b[1])));
        if(!step && !j.plan.source)doc.layers[doc.layers.length-1].remove();
    }
    function filter(a) {
        var src=find(a[1]);
        if(src.typename!=="ArtLayer" || src.kind!==LayerKind.NORMAL || !src.visible)throw Error("请选可见的普通像素层");
        var l=src.duplicate();
        doc.activeLayer=l;
        l.name=a[2];
        if(a[3]==="smooth"){
            var d=new ActionDescriptor();
            d.putUnitDouble(charIDToTypeID("Rds "),charIDToTypeID("#Pxl"),Math.max(2,Math.round(Math.min(num(doc.width),num(doc.height))/160)));
            d.putInteger(charIDToTypeID("Thsh"),18);
            executeAction(stringIDToTypeID("surfaceBlur"),d,DialogModes.NO);
        }else if(a[3]==="sharpen")l.applyUnSharpMask(110,1,3);
        else if(a[3]==="mono")l.desaturate();
        else if(a[3]==="bright")l.adjustLevels(0,255,1.34,0,255);
        else if(a[3]==="contrast")l.adjustLevels(20,235,1,0,255);
        else throw Error("未知滤镜");
        l.opacity=a[4];
    }
    function edit(a){
        var l=find(a[1]),original=l.name;
        if(a[2]==="visible")l.visible=a[3];
        else if(a[2]==="name")l.name=a[3];
        else if(a[2]==="opacity")l.opacity=a[3];
        else if(a[2]==="copy"){var copy=l.duplicate();copy.name=a[3];}
        else if(a[2]==="rotate")l.rotate(a[3],AnchorPosition.MIDDLECENTER);
        else if(a[2]==="scale")l.resize(a[3],a[3],AnchorPosition.MIDDLECENTER);
        else if(a[2]==="blend"){
            var modes={normal:BlendMode.NORMAL,multiply:BlendMode.MULTIPLY,screen:BlendMode.SCREEN,
                       overlay:BlendMode.OVERLAY,softlight:BlendMode.SOFTLIGHT,difference:BlendMode.DIFFERENCE};
            l.blendMode=modes[a[3]];
        }
        else if(a[2]==="move")l.translate(px(a[3]),px(a[4]));
        else if(a[2]==="text"){
            if(l.typename!=="ArtLayer" || l.kind!==LayerKind.TEXT)throw Error("目标不是可编辑文字层");
            l.textItem.contents=a[3];l.name=original;
            if(l.textItem.contents!==a[3])throw Error("文字替换失败");
        }else throw Error("未知图层操作");
    }
    function apply(a){
        switch(a[0]){
            case "tone":tone(a);break;
            case "smart":case "replace":smart(a);break;
            case "style":style(a);break;
            case "rect":rect(a);break;
            case "text":textLayer(a);break;
            case "place":case "cutout":place(a);break;
            case "filter":filter(a);break;
            case "edit":edit(a);break;
            case "resize":resize(doc,a[1],a[2]);break;
            case "fit":
                var w=num(doc.width),h=num(doc.height),k=a[1]/Math.max(w,h);
                if(k<1)resize(doc,Math.max(1,Math.round(w*k)),Math.max(1,Math.round(h*k)));
                break;
            case "crop":doc.crop([px(a[1]),px(a[2]),px(a[1]+a[3]),px(a[2]+a[4])]);break;
            default:throw Error("未知动作");
        }
    }
    function png(name){
        guard(doc);
        var o=new PNGSaveOptions();o.compression=4;o.interlaced=false;
        doc.saveAs(dest(name+".png"),o,true,Extension.LOWERCASE);
    }
    function jpeg(){
        var copy=remember(doc.duplicate("PS-JPEG",true)),o=new JPEGSaveOptions();
        copy.flatten();
        o.quality=11;o.embedColorProfile=true;
        copy.saveAs(dest(j.title+".jpg"),o,true,Extension.LOWERCASE);
        // This is the last export. Close both owned documents in reverse order in finally.
    }
    try {
        app.preferences.rulerUnits=Units.PIXELS;app.displayDialogs=DialogModes.NO;
        guard();
        var p=j.plan;
        if(p.source)doc=openCopy(j.assets[p.source-1]);
        else doc=remember(app.documents.add(px(p.canvas[0]),px(p.canvas[1]),72,"PS-Workshop",
            NewDocumentMode.RGB,DocumentFill.TRANSPARENT,1,BitsPerChannelType.EIGHT,"sRGB IEC61966-2.1"));
        guard(doc);
        if(j.parts){inventory("layers.tsv");exportParts();return "OK\t"+app.version;}
        if(j.inspect){inventory("layers.tsv");return "OK\t"+app.version;}
        if(p.source)doc.selection.deselect();
        for(step=0;step<p.steps.length;step++){
            guard(doc);
            apply(p.steps[step]);
        }
        guard(doc);
        if(j.extension){
            var previous=doc.id;
            PSStudioExtension(doc,{layer:find,px:px,rgb:rgb,check:function(){guard(doc);}});
            guard(doc);
            if(doc.id!==previous)throw Error("扩展切换了文档");
        }
        inventory("layers.tsv");
        png(j.title);
        guard(doc);
        var opt=new PhotoshopSaveOptions(),out=dest(j.title+".psd");
        opt.layers=true;opt.embedColorProfile=true;opt.maximizeCompatibility=true;
        doc.saveAs(out,opt,true,Extension.LOWERCASE);
        closeDoc(doc);
        doc=openCopy(out.fsName);
        inventory("reopened.tsv");
        png("_verify");
        var result="OK\t"+app.version+"\t"+num(doc.width)+"\t"+num(doc.height);
        if(j.jpg)jpeg();
        return result;
    }catch(e){return "ERROR 第 "+(step+1)+" 步 · "+e+" (JSX "+e.line+")";}
    finally{
        for(var n=owned.length-1;n>=0;n--)try{owned[n].close(SaveOptions.DONOTSAVECHANGES);}catch(ignore){}
        try{if(before)app.activeDocument=before;}catch(ignore2){}
        app.preferences.rulerUnits=oldUnits;app.displayDialogs=dialogs;
    }
})(JOB);
