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
    function paint(op) {
        var layer=doc.artLayers.getByName(j.names[op[0]]);
        if (doc.activeLayer.id!==layer.id) doc.activeLayer=layer;
        if (op[1]==="hide") {layer.visible=false;return;}
        var c=new SolidColor(); c.rgb.hexValue=op[1];
        var parts=[], nodes=op[2];
        for (var k=0;k<nodes.length;k++) {
            var pp=[], sp=new SubPathInfo();
            sp.operation=ShapeOperation.SHAPEADD;
            sp.closed=true;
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
        var path=doc.pathItems.add("_drawing_"+opNo,parts);
        try {path.fillPath(c,ColorBlendMode.NORMAL,op[3],false,0,true);}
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
                log("draw\t"+opNo+"\t"+j.ops[k][0]+"\t"+j.ops[k][1]);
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
    finally {app.preferences.rulerUnits=oldUnit;app.displayDialogs=oldDialogs;}
})(JOB);
