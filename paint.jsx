// Photoshop ExtendScript ES3. JOB is a JSON literal provided by studio.py.
(function(j) {
    var oldUnit=app.preferences.rulerUnits, oldDialogs=app.displayDialogs;
    var doc, root=j.root+"/", opNo=0;
    function check() {
        if (File(root+"STOP").exists) throw Error("STOP");
        if (!app.documents.length || app.activeDocument.id!==doc.id) throw Error("document changed");
        if (doc.width.as("px")!==j.w || doc.height.as("px")!==j.h) throw Error("size changed");
    }
    function log(line) {
        var f=new File(root+"events.tsv");
        f.encoding="UTF-8";
        if (!f.open("a")) throw Error("Cannot append log");
        f.writeln((new Date()).getTime()+"\t"+doc.id+"\t"+line);
        f.close();
    }
    function dest(path) {
        var f=new File(root+path);
        if (f.exists) throw Error("Refusing overwrite "+path);
        return f;
    }
    var S=stringIDToTypeID, C=charIDToTypeID, previousTool, previousBrush, previousColor;
    function brushOptions() {
        var r=new ActionReference();
        r.putProperty(S("property"),S("tool"));
        r.putEnumerated(S("application"),S("ordinal"),S("targetEnum"));
        return executeActionGet(r).getObjectValue(S("currentToolOptions"));
    }
    function applyBrush(o) {
        var r=new ActionReference(), d=new ActionDescriptor();
        r.putClass(S("paintbrushTool"));
        d.putReference(S("null"),r);
        d.putObject(S("to"),S("currentToolOptions"),o);
        executeAction(S("set"),d,DialogModes.NO);
    }
    function percent(o,key,v) {
        o.putUnitDouble(S(key),S("percentUnit"),v);
    }
    function dynamics(o,key,control,jitter,minimum) {
        var d=new ActionDescriptor();
        d.putInteger(C("bVTy"),control);
        d.putInteger(C("fStp"),25);
        percent(d,"jitter",jitter);
        percent(d,"minimum",minimum);
        o.putObject(key,C("brVr"),d);
    }
    function nativeStroke(path,c,pen) {
        if (!previousTool) {
            previousTool=app.currentTool;
            previousColor=app.foregroundColor;
            app.currentTool="paintbrushTool";
            previousBrush=brushOptions();
        }
        var o=new ActionDescriptor(), b=new ActionDescriptor(), type=S("computedBrush");
        o.fromStream(previousBrush.toStream());
        if (pen.mode==="current") {
            b=o.getObjectValue(S("brush"));
            type=o.getObjectType(S("brush"));
        } else {
            var broad=pen.diameter>=16;
            percent(b,"hardness",pen.dry?88:(broad?70:82));
            percent(b,"roundness",pen.dry?43:(broad?73:84));
            b.putUnitDouble(S("angle"),S("angleUnit"),-32);
            percent(b,"spacing",broad?12:9);
            b.putBoolean(S("interfaceIconFrameDimmed"),true);
            var off=["useScatter","useTexture","useColorDynamics","wetEdges","useBrushPose",
                     "repeat","usePressureOverridesSize","usePressureOverridesOpacity","brushProjection"];
            for(var i=0;i<off.length;i++)o.putBoolean(S(off[i]),false);
            var dual=new ActionDescriptor();
            dual.putBoolean(S("useDualBrush"),false);
            o.putObject(S("dualBrush"),S("dualBrush"),dual);
            o.putBoolean(S("useTipDynamics"),true);
            o.putBoolean(S("usePaintDynamics"),true);
            o.putBoolean(S("noise"),true);
            percent(o,"minimumDiameter",pen.pressure?16:100);
            dynamics(o,C("szVr"),pen.pressure?2:0,broad?17:11,pen.pressure?16:100);
            dynamics(o,S("angleDynamics"),0,6,0);
            dynamics(o,S("roundnessDynamics"),0,9,0);
            dynamics(o,C("opVr"),0,12,0);
            dynamics(o,C("prVr"),0,8,0);
            percent(o,"flow",pen.dry?32:(broad?68:85));
        }
        b.putUnitDouble(S("diameter"),S("pixelsUnit"),pen.diameter);
        o.putObject(S("brush"),type,b);
        o.putEnumerated(S("mode"),S("blendMode"),S("normal"));
        percent(o,"opacity",pen.opacity);
        applyBrush(o);
        app.foregroundColor=c;
        path.strokePath(ToolType.BRUSH,pen.pressure);
    }
    function restoreBrush() {
        if (!previousTool) return;
        try {
            if (previousBrush) applyBrush(previousBrush);
        } finally {
            try {app.foregroundColor=previousColor;}
            finally {app.currentTool=previousTool;}
        }
    }
    function makePath(nodes,closed,name) {
        var parts=[];
        for (var k=0;k<nodes.length;k++) {
            var pp=[], sp=new SubPathInfo();
            sp.operation=ShapeOperation.SHAPEADD;
            sp.closed=closed;
            for (var i=0;i<nodes[k].length;i++) {
                var a=nodes[k][i], pt=new PathPointInfo();
                pt.kind=PointKind.CORNERPOINT;
                pt.anchor=[a[0],a[1]];
                // The CC 2018 scripting DOM uses leftDirection for the outgoing handle.
                pt.leftDirection=a.length>4?[a[4],a[5]]:pt.anchor;
                pt.rightDirection=a.length>2?[a[2],a[3]]:pt.anchor;
                pp.push(pt);
            }
            sp.entireSubPath=pp;
            parts.push(sp);
        }
        return doc.pathItems.add(name+opNo,parts);
    }
    function paint(op) {
        var layer=doc.artLayers.getByName(j.names[op[0]]);
        if (doc.activeLayer.id!==layer.id) doc.activeLayer=layer;
        if (op[1]==="hide") {layer.visible=false;return;}
        var c=new SolidColor(); c.rgb.hexValue=op[1];
        var pen=op[4], path=makePath(op[2],pen?pen.closed:true,"_drawing_");
        try {
            if(!pen || pen.fill)path.fillPath(c,ColorBlendMode.NORMAL,op[3],false,0,true);
            if(pen && pen.edges) {
                var edge=makePath(pen.edges,false,"_edge_");
                try {nativeStroke(edge,c,{diameter:pen.diameter*2.3,pressure:true,opacity:72});}
                finally {edge.remove();}
            } else if(pen)nativeStroke(path,c,pen);
            if(pen && pen.marks) {
                var tint=new SolidColor();
                var value=c.hsb.brightness, chroma=c.hsb.saturation;
                tint.hsb.hue=(c.hsb.hue+(value>72?348:10))%360;
                tint.hsb.saturation=Math.min(100,chroma*(value>72?1.12:.78));
                tint.hsb.brightness=value>72?value-18:value+26;
                path.makeSelection(0,true,SelectionType.REPLACE);
                try {
                    var marks=makePath(pen.marks,false,"_texture_");
                    try {nativeStroke(marks,tint,{diameter:pen.markSize,pressure:true,dry:true,opacity:22});}
                    finally {marks.remove();}
                } finally {doc.selection.deselect();}
            }
        }
        finally {path.remove();}
    }
    function snapshot(n) {
        check();
        log("snapshot");
        var jpg=new JPEGSaveOptions(); jpg.quality=10; jpg.embedColorProfile=true;
        doc.saveAs(dest("frames/"+("0000"+n).slice(-4)+".jpg"),jpg,true,Extension.LOWERCASE);
        log("frame\t"+n);
    }
    function psd(name,asCopy) {
        check();
        var opt=new PhotoshopSaveOptions();
        opt.layers=true;opt.embedColorProfile=true;opt.maximizeCompatibility=true;
        doc.saveAs(dest(name+".psd"),opt,asCopy,Extension.LOWERCASE);
        log("psd\t"+name);
    }
    function png(name) {
        check();
        var opt=new PNGSaveOptions();opt.interlaced=false;opt.compression=4;
        doc.saveAs(dest(name+".png"),opt,true,Extension.LOWERCASE);
        log("png\t"+name);
    }
    function inspect() {
        var names=[];
        for(var n=0;n<doc.layers.length;n++) names.push((doc.layers[n].visible?"+":"-")+doc.layers[n].name);
        return names.join("|");
    }
    try {
        if (j.action==="info") return "OK\t"+app.version+"\t"+app.path.fsName+"\t"+app.documents.length;
        if (File(root+"STOP").exists) throw Error("STOP");
        app.preferences.rulerUnits=Units.PIXELS;
        app.displayDialogs=DialogModes.NO;
        if(j.action==="create"){
            doc=app.documents.add(UnitValue(j.w,"px"),UnitValue(j.h,"px"),72,j.token,
                NewDocumentMode.RGB,DocumentFill.TRANSPARENT,1,BitsPerChannelType.EIGHT,"sRGB IEC61966-2.1");
            check();
            for (var i=0;i<j.keys.length;i++) {
                var lyr=i===0?doc.activeLayer:doc.artLayers.add();
                lyr.name=j.names[j.keys[i]];
            }
            doc.activeLayer=doc.layers[doc.layers.length-1];
            log("create\t"+app.version+"\t"+j.w+"x"+j.h+"\t"+inspect());
            return "OK\t"+doc.id;
        }
        if (j.action==="reopen"){
            var source=File(root+j.title+".psd");
            doc=app.open(source);
            if (doc.fullName.fsName!==source.fsName) throw Error("wrong PSD");
            check();
            png("verify");
            log("reopened\t"+inspect());
            return "OK\t"+doc.id+"\t"+inspect();
        }
        doc=app.activeDocument;
        if(j.action==="closeVerified"){
            check();
            if(doc.id!==j.id || !doc.saved || doc.fullName.fsName!==File(root+j.title+".psd").fsName) throw Error("changed since verification");
            doc.close(SaveOptions.DONOTSAVECHANGES);
            return "OK";
        }
        if(doc.id!==j.id || doc.name!==j.token || doc.layers.length!==j.keys.length) throw Error("target changed");
        check();
        if(j.action==="draw") {
            log("phase\t"+j.label);
            var frame=j.frame;
            for(var k=0;k<j.ops.length;k++){
                check();
                opNo=j.offset+k;
                paint(j.ops[k]);
                var pen=j.ops[k][4];
                log("draw\t"+opNo+"\t"+j.ops[k][0]+"\t"+j.ops[k][1]+
                    (pen?"\tstrokePath\t"+pen.mode+"\t"+pen.diameter+"\t"+pen.pressure+(pen.marks?"\ttexture":""):""));
                if ((k+1)%j.every===0 || k===j.ops.length-1) snapshot(++frame);
            }
            if(j.save) psd("checkpoints/"+j.save,true);
            return "OK\t"+frame;
        }
        if(j.action==="preview") {png("preview"+j.rev); return "OK";}
        if(j.action==="finish"){
            doc.activeLayer=doc.layers[0];
            png(j.title);
            psd(j.title,false);
            if(!doc.saved) throw Error("PSD not saved");
            var result=inspect();
            log("saved\t"+result);
            if(j.close && doc.saved && doc.id===j.id) doc.close(SaveOptions.DONOTSAVECHANGES);
            return "OK\t"+result;
        }
        throw Error("unsupported job");
    } catch(e) {return "ERROR "+e+" at "+e.line+" op "+opNo;}
    finally {
        try {restoreBrush();}
        finally {app.preferences.rulerUnits=oldUnit;app.displayDialogs=oldDialogs;}
    }
})(JOB);
