function tone(a){
        var src=find(a[1]);
        if(src.typename!=="ArtLayer" || src.kind!==LayerKind.NORMAL || !src.visible)throw Error("请选择普通可见像素层");
        var l=src.duplicate();doc.activeLayer=l;l.name=a[2];
        switch(a[3]){
            case "levels":l.adjustLevels(a[4],a[5],a[6]/100,0,255);break;
            case "curves":l.adjustCurves(a[4]);break;
            case "balance":l.adjustColorBalance(a[4],a[5],a[6],true);break;
            case "blur":l.applyGaussianBlur(a[4]);break;
            case "hue":__amDo("hueSaturation",[["adjustment",["l",[["o",["hueSatAdjustmentV2",[
                ["hue",["i",a[4]]],["saturation",["i",a[5]]],["lightness",["i",a[6]]]
            ]]]]]]]);break;
            default:throw Error("未知调色参数");
        }
    }
    function smart(a){
        var l=find(a[1]),name=l.name;
        doc.activeLayer=l;
        if(a[0]==="smart"){
            if(l.kind===LayerKind.SMARTOBJECT)throw Error("已经是智能对象");
            __amDo("newPlacedLayer",[]);
        }else{
            if(l.kind!==LayerKind.SMARTOBJECT)throw Error("目标不是智能对象");
            var ref=new ActionReference(),s=stringIDToTypeID;
            ref.putEnumerated(s("layer"),s("ordinal"),s("targetEnum"));
            var o=executeActionGet(ref).getObjectValue(s("smartObject"));
            if(o.hasKey(s("linked")) && o.getBoolean(s("linked")))throw Error("请先在副本中嵌入链接对象");
            var details=executeActionGet(ref).getObjectValue(s("smartObjectMore"));
            var size=details.getObjectValue(s("size"));
            var w=Math.round(size.getDouble(s("width"))), h=Math.round(size.getDouble(s("height")));
            if(w*h>60000000 || w<1 || h<1)throw Error("智能对象内部画布超限");
            var dpi=72;
            if(details.hasKey(s("resolution"))){
                try{dpi=details.getUnitDoubleValue(s("resolution"));}catch(ignore){dpi=details.getDouble(s("resolution"));}
            }
            var src=openCopy(j.assets[a[2]-1]);
            var temp=remember(src.duplicate("Replace",true));
            closeDoc(src);
            app.activeDocument=temp;
            if(temp.activeLayer.isBackgroundLayer)temp.activeLayer.isBackgroundLayer=false;
            var scale=Math.min(w/num(temp.width),h/num(temp.height));
            temp.resizeImage(px(Math.max(1,Math.round(num(temp.width)*scale))),px(Math.max(1,Math.round(num(temp.height)*scale))),dpi,ResampleMethod.BICUBIC);
            temp.resizeCanvas(px(w),px(h),AnchorPosition.MIDDLECENTER);
            var normalized=dest("_fit-"+step+".png");
            temp.saveAs(normalized,new PNGSaveOptions(),true,Extension.LOWERCASE);
            closeDoc(temp);
            guard(doc);
            doc.activeLayer=l;
            var d=new ActionDescriptor();
            d.putPath(charIDToTypeID("null"),normalized);
            executeAction(s("placedLayerReplaceContents"),d,DialogModes.NO);
        }
        doc.activeLayer.name=name;
        if(doc.activeLayer.kind!==LayerKind.SMARTOBJECT)throw Error("智能对象处理失败");
    }
    function style(a){
        var s=stringIDToTypeID,l=find(a[1]),kind=a[2],color=a[3],n=a[4],amount=a[5];
        doc.activeLayer=l;
        function col(h){return ["o",["RGBColor",[["@Rd  ",["d",parseInt(h.substr(0,2),16)]],["@Grn ",["d",parseInt(h.substr(2,2),16)]],["@Bl  ",["d",parseInt(h.substr(4,2),16)]]]]];}
        function pct(v){return ["u",v,"@#Prc"];}
        function pix(v){return ["u",v,"@#Pxl"];}
        function stop(h,i){return ["o",["colorStop",[["color",col(h)],["type",["e",["colorStopType","userStop"]]],["location",["i",i]],["midpoint",["i",50]]]]];}
        function alpha(i){return ["o",["transferSpec",[["opacity",pct(100)],["location",["i",i]],["midpoint",["i",50]]]]];}
        var key={stroke:"frameFX",shadow:"dropShadow",glow:"outerGlow",gradient:"gradientFill"}[kind];
        var fields=[["enabled",["b",true]],["mode",["e",["blendMode","normal"]]],["opacity",pct(amount)]];
        if(kind==="gradient"){
            fields.push(["gradient",["o",["gradientClassEvent",[["name",["s","Studio"]],["gradientForm",["e",["gradientForm","customStops"]]],["interpolation",["d",4096]],["colors",["l",[stop(color,0),stop(n,4096)]]],["transparency",["l",[alpha(0),alpha(4096)]]]]]]]);
            fields.push(["angle",["u",90,"@#Ang"]],["type",["e",["gradientType","linear"]]],["scale",pct(100)]);
        }else{
            fields.push(["color",col(color)]);
            if(kind==="stroke")fields.push(["style",["e",["frameStyle","outsetFrame"]]],["paintType",["e",["frameFill","solidColor"]]],["size",pix(n)]);
            else{
                fields.push(["blur",pix(n)]);
                if(kind==="shadow")fields.push(["useGlobalAngle",["b",false]],["localLightingAngle",["u",120,"@#Ang"]],["distance",pix(n)]);
            }
        }
        __amDo("set",[["null",["r",[["prop","property","layerEffects"],["enum","layer","ordinal","targetEnum"]]]],["to",["o",["layerEffects",[[key,["o",[key,fields]]]]]]]]);
        var ref=new ActionReference();
        ref.putEnumerated(s("layer"),s("ordinal"),s("targetEnum"));
        if(!executeActionGet(ref).getObjectValue(s("layerEffects")).hasKey(s(key)))throw Error("图层效果未生效");
    }
    // Adapted from Nikola Odic's ExportLayers.jsx, MIT. Isolate on a disposable copy.
    function enableGroups(parent){
        for(var i=0;i<parent.layers.length;i++){
            var layer=parent.layers[i];
            if(layer.typename==="LayerSet"){layer.visible=true;enableGroups(layer);}
            else layer.visible=false;
        }
    }
    function exportParts(){
        var parts=[];
        walk(doc,[],function(l,p){if(l.typename!=="LayerSet")parts.push([l,p.join("-")]);});
        enableGroups(doc);
        for(var i=0;i<parts.length;i++){
            guard(doc);
            parts[i][0].visible=true;
            png("layer-"+parts[i][1]);
            parts[i][0].visible=false;
        }
    }
