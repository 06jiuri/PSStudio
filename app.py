"""Desktop entry point for painting and local Photoshop workflows."""
from datetime import datetime
import os, sys, threading, queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import design
from studio import BASE,read,save,render,emergency
from tools_ui import ToolsPanel

class Window:
    def __init__(self,root):
        self.root=root
        root.title("PS 工作室 2.0  ·  设计、修图与板绘")
        root.configure(bg="#f4f7fa");root.minsize(618,540)
        root.option_add("*Font",("Microsoft YaHei UI",10))
        style=ttk.Style()
        style.theme_use("clam")
        style.configure(".",font=("Microsoft YaHei UI",10),background="#f4f7fa",foreground="#213449")
        style.configure("TButton",padding=(10,6),background="#E2EAF3",borderwidth=0)
        style.configure("Draw.TButton",background="#185E87",foreground="white",padding=(20,9))
        style.map("Draw.TButton",background=[("active","#114765"),("disabled","#667A8F")])
        style.configure("TEntry",padding=5)
        style.configure("TCombobox",padding=5)
        style.configure("TNotebook.Tab",padding=(16,7))
        style.map("TNotebook.Tab",background=[("selected","#185E87")],foreground=[("selected","white")])
        main=ttk.Frame(root,padding=(20,12));main.pack(expand=True,fill="both")
        header=ttk.Frame(main);header.pack(fill="x",pady=(0,8))
        ttk.Label(header,text="PS 工作室",font=("Microsoft YaHei UI",17,"bold")).pack(side="left")
        ttk.Label(header,text="本机 Photoshop   /   Ctrl + Alt + F10 停止",foreground="#486987").pack(side="right")
        self.tabs=ttk.Notebook(main);self.tabs.pack(fill="both",expand=True)
        self.tools=ToolsPanel(self.tabs,self)
        self.tabs.add(self.tools,text="设计与修图")
        pane=ttk.Frame(self.tabs,padding=(14,10))
        self.tabs.add(pane,text="板绘画室")
        pane.columnconfigure(1,weight=1)
        def caption(i,label):
            ttk.Label(pane,text=label,width=11).grid(row=i,column=0,sticky="w",pady=6)
        caption(1,"订单名")
        self.title=tk.StringVar(value="晴空比耶")
        ttk.Entry(pane,textvariable=self.title).grid(row=1,column=1,sticky="ew")
        dim=ttk.Frame(pane);dim.grid(row=1,column=2,padx=(12,0),sticky="e")
        self.w=tk.StringVar(value="1500");self.h=tk.StringVar(value="1500")
        for var,label in ((self.w," × "),(self.h," px")):
            ttk.Entry(dim,textvariable=var,width=6).pack(side="left")
            ttk.Label(dim,text=label).pack(side="left")
        caption(2,"绘制模式")
        modes=["本机 · 少年头像","本机 · 读取绘图方案"]
        if (BASE/"director.py").is_file():modes.append("AI 新订单 · Codex 联网")
        self.mode=ttk.Combobox(pane,state="readonly",values=modes)
        self.mode.grid(row=2,column=1,sticky="ew")
        self.mode.current(0); self.mode.bind("<<ComboboxSelected>>",self.change)
        self.palettes=read(BASE/"colors.json")
        self.colors=ttk.Combobox(pane,state="readonly",values=list(self.palettes),width=15)
        self.colors.current(0);self.colors.grid(row=2,column=2,sticky="e")
        caption(3,"订单资料")
        self.file=tk.StringVar()
        self.filelabel=ttk.Label(pane,textvariable=self.file,foreground="#375877",width=28)
        self.filelabel.grid(row=3,column=1,sticky="w")
        self.pick=ttk.Button(pane,text="选择资料",command=self.choose)
        self.pick.grid(row=3,column=2,sticky="e")
        caption(4,"指定画风")
        self.style=ttk.Entry(pane)
        self.style.insert(0,"日系 Q 版 · 清新平涂和赛璐璐阴影")
        self.style.grid(row=4,column=1,columnspan=2,sticky="ew")
        caption(5,"需求和修改")
        self.text=tk.Text(pane,height=4,width=48,wrap="word",borderwidth=0,padx=8,pady=6)
        self.text.grid(row=5,column=1,columnspan=2,sticky="ew")
        self.tip=ttk.Label(pane,foreground="#506980",wraplength=564)
        self.tip.grid(row=6,column=0,columnspan=3,sticky="w",pady=(9,6))
        buttons=ttk.Frame(main);buttons.pack(fill="x",pady=(12,4))
        self.draw=ttk.Button(buttons,text="开始处理",style="Draw.TButton",command=self.start)
        self.draw.pack(side="left")
        self.stop=ttk.Button(buttons,text="停止",command=self.cancel,state="disabled");self.stop.pack(side="left",padx=10)
        ttk.Button(buttons,text="打开订单目录",command=self.browse).pack(side="right")
        self.last=None
        self.output=ttk.Button(buttons,text="查看本次成品",state="disabled",command=self.show_output)
        self.output.pack(side="right",padx=8)
        self.log=tk.Text(main,width=65,height=5,relief="flat",font=("Microsoft YaHei UI",9),bg="#E5EDF4",fg="#24415D",padx=10,pady=8,wrap="word",state="disabled")
        self.log.pack(fill="x",pady=(4,0))
        self.q=queue.Queue();self.busy=False;self.targets=[];self.refs=[]
        self.change()
        self.tabs.bind("<<NotebookTabChanged>>",self.tab_changed)
        self.message("订单目录  "+str((BASE/"orders").resolve()))
        root.protocol("WM_DELETE_WINDOW",self.onclose)
        root.after(150,self.pump)
    def tab_changed(self,*_):
        self.draw.configure(text="开始处理" if self.tabs.index("current")==0 else "开始绘制")
    def change(self,*_):
        mode=self.mode.current()
        self.refs=[];self.file.set(["内置头像 · 无需参考图","请选择 plan.json","可选多张参考图"][mode])
        self.colors.configure(state="disabled" if mode else "readonly")
        self.pick.configure(state="normal" if mode else "disabled",text="选择方案" if mode==1 else "选择参考图")
        self.style.configure(state="normal" if mode==2 else "disabled")
        self.text.configure(state="normal" if mode==2 else "disabled",bg="white" if mode==2 else "#E6ECF2")
        self.tip.configure(text=["本机重绘内置构图，可改配色和尺寸。自由文字、换人物或姿势请用 AI 新订单。",
             "读取已有绘图方案。选定文件后自动填入原尺寸和名称，可再调整。不会读取或覆盖原 PSD。",
             "将使用 Codex 规划和复核，并消耗账户额度。确认客户许可后才可发送资料。"][mode])
    def choose(self):
        if self.mode.current()==1:
            file=filedialog.askopenfilename(filetypes=[("绘图方案","*.json")])
            if not file:return
            try:
                p=read(file);w,h=p["size"];self.w.set(w);self.h.set(h);self.title.set(p["title"])
                self.refs=[file];self.file.set(Path(file).name)
            except Exception as e:messagebox.showerror("无法读取方案",str(e))
        else:
            self.refs=list(filedialog.askopenfilenames(filetypes=[("参考图","*.jpg *.png *.jpeg *.webp")]))
            self.file.set(f"已选 {len(self.refs)} 张图片" if self.refs else "可选多张参考图")
    def browse(self):
        out=BASE/"orders";out.mkdir(exist_ok=True);os.startfile(out)
    def show_output(self):
        try:os.startfile(self.last)
        except OSError as e:messagebox.showwarning("无法打开成品",str(e))
    def message(self,s):
        self.log.configure(state="normal");self.log.insert("end",s+"\n");self.log.see("end");self.log.configure(state="disabled")
    def pump(self):
        while not self.q.empty():
            item=self.q.get()
            if item is None:
                self.busy=False;self.draw.configure(state="normal");self.stop.configure(state="disabled")
                self.tools.lock(False)
            elif isinstance(item,Path):
                self.last=item;self.output.configure(state="normal")
            elif callable(item):item()
            else:self.message(item)
        self.root.after(150,self.pump)
    def cancel(self):
        self.cancelled.set()
        for f in self.targets[:]:
            try:f.touch()
            except FileNotFoundError:pass
        self.message("已请求停止。当前 PS 操作结束后生效。")
    def onclose(self):
        if self.busy:self.cancel()
        else:self.root.destroy()
    def start(self):
        if self.busy:return
        if self.tabs.index("current")==0:return self.tools.start()
        mode=self.mode.current()
        try:
            w,h=int(self.w.get()),int(self.h.get())
            if not 128<=min(w,h)<=max(w,h)<=6000:raise ValueError()
            if mode==1 and not self.refs:raise ValueError()
            if mode==2 and not self.text.get("1.0","end").strip():raise ValueError()
        except ValueError:
            return messagebox.showwarning("检查订单","边长需为 128 至 6000 像素。请选好方案，或在 AI 模式下填写需求。")
        if mode==2 and not messagebox.askokcancel("确认本次 AI 委托",
            "确认客户允许 AI 辅助和联网处理？将通过本机 Codex 账户发送订单文字、所选参考图和 PS 预览给模型规划与复核，可能消耗额度。不会自动交付给客户。\n\n"+"\n".join(self.refs)):return
        data=dict(title=self.title.get().strip(),size=[w,h],style=self.style.get(),request=self.text.get("1.0","end").strip())
        self.begin(self.work,mode,data,self.refs[:],self.colors.get())
    def begin(self,fn,*args):
        if self.busy:return
        self.draw.configure(state="disabled");self.stop.configure(state="normal")
        self.output.configure(state="disabled");self.tools.lock(True)
        self.busy=True;self.cancelled=threading.Event();self.targets=[]
        def task():
            try:fn(*args)
            except Exception as e:self.q.put("已停止 · "+str(e))
            finally:self.q.put(None)
        threading.Thread(target=task,daemon=False).start()
    def work(self,mode,brief,refs,colors):
        log=self.q.put
        try:
            folder=BASE/"orders"/datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            review=None
            if mode==2:
                import director
                folder.mkdir(parents=True)
                save(folder/"brief.json",brief)
                log("AI 正在分析订单和参考资料，完成后会在 PS 新建画布。")
                def stopped():return self.cancelled.is_set() or (folder/"STOP").exists()
                with emergency(folder):p=director.plan_order(brief,refs,stopped)
                if stopped():raise RuntimeError("STOP")
                review=director.reviewer(refs,stopped,log)
                folder=folder/"drawing"
            elif mode==1:
                p=read(refs[0]);p.setdefault("view",p["size"])
            else:
                p=design.build();p["palette"].update(self.palettes[colors])
            if self.cancelled.is_set():raise RuntimeError("STOP")
            p.update(title=brief["title"],size=brief["size"])
            render(p,folder,progress=log,stop=self.targets,review=review)
            log("已保存到 "+str(folder))
            log(folder)
        except Exception as e:log("已停止 · "+str(e))

if __name__=="__main__":
    root=tk.Tk()
    app=Window(root)
    if "--check" in sys.argv:
        root.withdraw()
        for i,name in enumerate(app.tools.mode["values"]):
            app.tools.mode.current(i)
            app.tools.change()
            root.update()
            print(name,root.winfo_reqwidth(),root.winfo_reqheight())
        app.tabs.select(1)
        for i in range(len(app.mode["values"])):
            app.mode.current(i);app.change();root.update()
        assert app.draw["text"]=="开始绘制"
        root.destroy()
    else:root.mainloop()
