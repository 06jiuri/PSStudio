"""Local workflow panel. Photoshop work stays off Tk's main thread."""
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

from studio import BASE, read
from workflow import MODES, EDITS, FILTERS, THEMES, preset, title_ok, validate
import workshop

from workflow import LOOKS,STYLES
HINTS={
    "effects":"输入唯一图层名和六位色值。渐变使用第二色，其他效果填像素宽度 1~200。该层原有样式会在副本中被替换。",
    "split":"逐个导出非组图层。透明 PNG 保持画布尺寸，包含隐藏层。调整层或剪贴层单独导出时可能为空。",
    "matte":"本地 U²-Net 轻量模型。可多选 JPG 或 PNG，透明 PNG 和独立蒙版另存，检查细发与空隙。",
    "mockup":"第一份素材放 PSD 模板，其余为等比例替换图。输入唯一智能对象图层名，保留透视变换。",
    "grade":"选择一张照片或顶层为普通像素的 PSD，在新副本层调色。",
    "product":"主图等比居中，保留商品全貌。标题、卖点和价格分别存为文字层。",
    "poster":"主图居中裁满上半部分。请检查人物边缘、活动日期和小字。",
    "card":"可选一张照片或标识。版式按屏幕像素设计，印刷前请核对出血和色彩。",
    "photo":"选一张照片。在顶层普通像素的副本上处理，用不透明度控制效果。柔肤作用于全图。",
    "cutout":"先添加主体，再按需添加背景图。取左上角连通底色生成蒙版，适合纯色底。复杂发丝需复核。",
    "psd":"选择一份 PSD，读取清单后双击目标层。锁定层、已栅格化的文字请先检查。",
    "batch":"多选素材，按顺序分别输出。长边只缩不放，原稿不变。每份均另存 PSD 和 PNG。",
    "custom":"按方案中的素材编号依次添加文件。只接受受支持的 JSON 动作。可直接运行随附名片示例。",
    "ai":"联网需单独确认。默认只发送文字与素材宽高。请写明素材编号、成品尺寸及要修改的图层名。"
}

class ToolsPanel(ttk.Frame):
    def __init__(self,parent,host):
        super().__init__(parent,padding=(14,10))
        self.host=host
        self.files=[]
        self.widgets=[]
        self.columnconfigure(1,weight=1)
        self.columnconfigure(2,weight=1)
        self.label(0,"任务类型")
        self.modes=[key for key in MODES if key!="ai" or (BASE/"director.py").is_file()]
        self.mode=ttk.Combobox(self,values=[MODES[key] for key in self.modes],state="readonly",width=15)
        self.mode.grid(row=0,column=1,sticky="ew",pady=3)
        self.mode.current(0)
        self.mode.bind("<<ComboboxSelected>>",self.change)
        name=ttk.Frame(self)
        name.grid(row=0,column=2,sticky="ew")
        ttk.Label(name,text="订单名").pack(side="left",padx=(16,8))
        self.title=tk.StringVar()
        ttk.Entry(name,textvariable=self.title,width=18).pack(side="left",fill="x",expand=True)
        self.label(1,"素材顺序")
        row=ttk.Frame(self)
        row.grid(row=1,column=1,columnspan=2,sticky="ew",pady=5)
        self.assets=ttk.Combobox(row,state="readonly",width=22)
        self.assets.pack(side="left",fill="x",expand=True)
        for text,fn in [("添加",self.add),("上移",self.up),("移除",self.remove),("清空",self.clear)]:
            b=ttk.Button(row,text=text,width=5,command=fn)
            b.pack(side="left",padx=(5,0))
            self.widgets.append(b)
        self.options=ttk.Frame(self)
        self.options.grid(row=2,column=0,columnspan=3,sticky="new")
        self.options.columnconfigure(1,weight=1)
        self.hint=ttk.Label(self,wraplength=595,foreground="#42637D",justify="left")
        self.hint.grid(row=3,column=0,columnspan=3,sticky="w",pady=(8,5))
        self.jpg=tk.BooleanVar(value=False)
        self.footer=footer=ttk.Frame(self)
        footer.grid(row=4,column=0,columnspan=3,sticky="ew")
        ttk.Label(footer,text="另存 PSD + PNG",foreground="#185E87").pack(side="left")
        ttk.Checkbutton(footer,text="同时导出 JPG（透明处铺白）",variable=self.jpg).pack(side="right")
        self.change()

    def label(self,row,text):
        ttk.Label(self,text=text,width=11).grid(row=row,column=0,sticky="w")

    @property
    def key(self):
        return self.modes[self.mode.current()]

    def lock(self,busy):
        self.mode.configure(state="disabled" if busy else "readonly")
        for w in self.widgets:w.configure(state="disabled" if busy else "normal")

    def sync(self,index=0):
        values=[f"{i+1}   {path.name}" for i,path in enumerate(self.files)]
        self.assets.configure(values=values or ["尚未添加素材"])
        self.assets.current(min(index,max(0,len(values)-1)))
        if self.key=="psd":self.fields["layer"].set("")

    def add(self):
        multiple=self.key in ("cutout","batch","custom","ai","matte","mockup")
        pattern="*.psd" if self.key in ("psd","split","effects") else "*.psd *.png *.jpg *.jpeg"
        paths=filedialog.askopenfilenames(title="按素材编号添加，可分次选择",filetypes=[("本机素材",pattern)])
        if not paths:return
        if not multiple and len(paths)>1:
            return messagebox.showwarning("检查素材","此任务只需要一张图。")
        if not multiple:self.files.clear()
        self.files.extend(Path(path) for path in paths)
        self.sync(len(self.files)-1)

    def remove(self):
        if self.files:
            self.files.pop(self.assets.current())
            self.sync()

    def up(self):
        i=self.assets.current()
        if i>0:
            self.files[i-1],self.files[i]=self.files[i],self.files[i-1]
            self.sync(i-1)

    def clear(self):
        self.files.clear()
        self.sync()

    def change(self,*_):
        mode=self.key
        self.title.set(MODES[mode])
        if mode=="split":self.footer.grid_remove()
        else:self.footer.grid()
        self.hint.configure(text=HINTS[mode])
        for widget in self.options.winfo_children():widget.destroy()
        self.fields={}
        def field(key,text,value,values=None,button=None):
            row=len(self.fields)
            var=tk.StringVar(value=value)
            self.fields[key]=var
            ttk.Label(self.options,text=text,width=11).grid(row=row,column=0,sticky="w",pady=4)
            if values:
                widget=ttk.Combobox(self.options,textvariable=var,values=list(values),state="readonly")
            else:
                widget=ttk.Entry(self.options,textvariable=var)
            widget.grid(row=row,column=1,columnspan=1 if button else 2,sticky="ew",pady=3)
            if button:
                ttk.Button(self.options,text=button[0],command=button[1]).grid(row=row,column=2,padx=(6,0))
            return widget
        if mode in ("product","poster","card"):
            dims={"card":"1200 × 720","poster":"1080 × 1440","product":"1200 × 1200"}
            field("size","宽 × 高",dims[mode])
            field("theme","主题色",next(iter(THEMES)),THEMES)
            field("heading","主标题","")
            field("subtitle","副标题","")
            field("tag",{"card":"联系方式","poster":"日期地点","product":"价格文案"}[mode],"")
        elif mode=="cutout":
            field("tolerance","容差 0–255","28")
            field("background","底色留空透明","",button=("选择底色",self.color))
        elif mode=="photo":
            field("effect","效果",FILTERS["smooth"],FILTERS.values())
            field("strength","强度 1–100","50")
        elif mode=="mockup":
            field("target","智能对象名","主图")
        elif mode=="effects":
            field("target","图层名","主图")
            selector=field("style","效果",next(iter(STYLES)),STYLES)
            field("color","颜色","FCBD57")
            field("second","宽度 / 第二色","10")
            field("amount","不透明度","85")
            selector.bind("<<ComboboxSelected>>",lambda *_:self.fields["second"].set("306A91" if self.fields["style"].get()=="渐变叠加" else "10"))
        elif mode=="grade":
            field("look","调色预设",next(iter(LOOKS)),LOOKS)
        elif mode=="batch":
            field("edge","长边上限 px","1600")
        elif mode=="psd":
            field("layer","图层名或 @号","",button=("读取图层",self.inspect))
            selector=field("action","操作",EDITS["text"],EDITS.values())
            field("value","新的值","")
            def guide(*_):
                action=self.fields["action"].get()
                tip={"显隐":"填写 显示 或 隐藏","移动":"填写水平、垂直位移（像素），例如 12,-8",
                     "不透明度":"填写 0~100 的整数","替换文字":"填写单行新文字","重命名":"填写新图层名",
                     "复制":"填写副本图层名","旋转":"填写 -360 到 360 的整数角度","缩放":"填写 1 到 400 的缩放百分比",
                     "混合模式":"填写 normal、multiply、screen、overlay、softlight 或 difference"}
                self.hint.configure(text=tip[action]+"。"+HINTS[mode])
            selector.bind("<<ComboboxSelected>>",guide)
            guide()
        elif mode=="custom":
            self.plan=BASE/"示例-图文名片.json"
            entry=field("plan","本机方案",self.plan.name,button=("选择 JSON",self.pick_plan))
            entry.configure(state="readonly")
        elif mode=="ai":
            ttk.Label(self.options,text="任务描述",width=11).grid(row=0,column=0,sticky="nw")
            self.request=tk.Text(self.options,width=45,height=6,relief="flat",wrap="word",padx=8,pady=6)
            self.request.grid(row=0,column=1,sticky="ew",pady=4)
            self.send_images=tk.BooleanVar(value=False)
            ttk.Checkbutton(self.options,text="同时发送本单全部 JPG / PNG 供 AI 看图规划（可选）",
                            variable=self.send_images).grid(row=1,column=1,sticky="w")
        self.clear()

    def color(self):
        value=colorchooser.askcolor(title="选择抠图背景色")[1]
        if value:self.fields["background"].set(value[1:].upper())

    def pick_plan(self):
        path=filedialog.askopenfilename(filetypes=[("工作室方案","*.json")])
        if path:
            self.plan=Path(path)
            self.fields["plan"].set(self.plan.name)

    def inspect(self):
        if self.host.busy:return
        if not self.files:return messagebox.showwarning("读取图层","请先选择一份 PSD")
        file=self.files[0]
        def work():
            self.host.q.put("正在用 Photoshop 读取副本图层…")
            layers=workshop.inspect(file,self.host.targets,self.host.cancelled)
            self.host.q.put(lambda:self.pick_layer(file,layers))
        self.host.begin(work)

    def pick_layer(self,file,layers):
        popup=tk.Toplevel(self)
        popup.title("选择目标图层  ·  "+file.name)
        popup.transient(self.winfo_toplevel())
        tree=ttk.Treeview(popup,columns=("path","name","kind","text"),show="headings",selectmode="browse")
        for key,title,width in [("path","序号",85),("name","图层名",180),("kind","类型",100),("text","当前文字",260)]:
            tree.heading(key,text=title)
            tree.column(key,width=width)
        scroll=ttk.Scrollbar(popup,command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        tree.pack(fill="both",expand=True)
        for layer in layers:
            tree.insert("","end",iid=layer["path"],values=[layer[k] for k in ("path","name","kind","text")])
        def select(*_):
            if tree.selection() and self.key=="psd" and self.files==[file]:
                self.fields["layer"].set(tree.selection()[0])
                popup.destroy()
        tree.bind("<Double-1>",select)
        ttk.Button(popup,text="使用选中图层",command=select).pack(pady=8)
        popup.grab_set()

    def start(self):
        title=self.title.get().strip()
        files=self.files[:]
        mode=self.key
        brief=""
        send_images=False
        try:
            title_ok(title)
            sizes=workshop.inputs(files)
            data={k:v.get().strip() for k,v in self.fields.items()}
            for key in ("edge","strength","tolerance"):
                if key in data:data[key]=int(data[key])
            if "size" in data:
                data["size"]=list(map(int,data["size"].lower().replace("×","x").replace("*","x").split("x")))
            for key,values in (("action",EDITS),("effect",FILTERS)):
                if key in data:data[key]=next(k for k,v in values.items() if v==data[key])
            if "background" in data:data["background"]=data["background"].lstrip("#")
            if mode=="split":
                if len(files)!=1 or files[0].suffix.lower()!=".psd":raise ValueError("请添加一份 PSD")
                out=BASE/"orders"/title/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                def split():
                    from pro import parts
                    self.host.q.put("正在导出独立图层")
                    result=parts(files[0],out,self.host.targets,self.host.cancelled)
                    self.host.q.put(f"完成 · {result['count']} 个图层")
                    self.host.q.put(out)
                return self.host.begin(split)
            if mode=="custom":plans=[read(self.plan)]
            elif mode=="ai":
                brief=self.request.get("1.0","end").strip()
                if not brief:raise ValueError("请填写需要执行的操作")
                send_images=self.send_images.get()
                self.send_images.set(False)
                if send_images and (not 1<=len(files)<=8 or any(f.suffix.lower() not in (".jpg",".jpeg",".png") for f in files)):
                    raise ValueError("看图模式请添加 1 到 8 张 JPG 或 PNG，不发送 PSD。")
                disclosure=("将发送下列图片原始内容，可能带有位置等元数据。\n"+"\n".join(map(str,files))
                            if send_images else "不附加任何素材文件。")
                if not messagebox.askokcancel("本单确认联网",
                    "确认客户允许 AI 与联网处理？将通过 Codex CLI 发送你填写的任务描述和素材尺寸，消耗账户额度。"
                    "生成方案通过检查后直接在本机副本上执行。\n\n"+disclosure):return
                plans=[]
            else:plans=preset(mode,sizes,**data)
            for plan in plans:validate(plan,sizes)
        except Exception as e:
            return messagebox.showwarning("请检查任务",str(e))
        out=BASE/"orders"/title/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        jpg=self.jpg.get()
        def work():
            workshop.execute(title,files,plans,out,mode=mode,jpg=jpg,progress=self.host.q.put,
                             stop=self.host.targets,cancelled=self.host.cancelled,brief=brief,send_images=send_images)
            self.host.q.put(out)
        self.host.begin(work)
