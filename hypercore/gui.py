"""小狗HyperFrames GUI：预览画布播放（中文）。"""
def main():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    from .core import make_template, render_frames, compose_video, TEMPLATES
    from .extras import register_templates; register_templates()
    root=tk.Tk(); root.title("小狗HyperFrames — 关键帧动效 v1.0.0"); root.geometry("760x560")
    tpl=tk.StringVar(value="title"); title=tk.StringVar(value="HELLO")
    bar=ttk.Frame(root); bar.pack(fill="x",padx=8,pady=6)
    ttk.Label(bar,text="模板").pack(side="left"); ttk.Combobox(bar,textvariable=tpl,values=sorted(TEMPLATES),width=12).pack(side="left",padx=4)
    ttk.Label(bar,text="标题").pack(side="left"); ttk.Entry(bar,textvariable=title,width=20).pack(side="left",padx=4)
    canvas=tk.Canvas(root,width=640,height=360,bg="#12141c"); canvas.pack(padx=8,pady=4)
    state={"scene":None,"t":0.0,"playing":False}
    def build():
        kw={}
        if tpl.get()=="title": kw={"title":title.get() or "HELLO"}
        elif tpl.get() in ("subtitle","kinetic"): kw={"text":title.get() or "SUBTITLE"}
        elif tpl.get() in ("lower_third","kenburns"): kw={"title":title.get() or "HELLO"}
        state["scene"]=make_template(tpl.get(),**kw); state["t"]=0.0; draw()
    def hexcol(c): return "#%02x%02x%02x"%tuple(c)
    def draw():
        s=state["scene"]
        if not s: return
        canvas.delete("all"); canvas.configure(bg=hexcol(s.background))
        for e in s.state_at(state["t"]):
            if e["opacity"]<=0: continue
            x,y,w,h=e["x"],e["y"],e["w"]*e["scale"],e["h"]*e["scale"]; col=hexcol(e["color"])
            if e["kind"] in ("rect","bar","image"): canvas.create_rectangle(x,y,x+w,y+h,fill=col,outline="")
            elif e["kind"]=="circle": canvas.create_oval(x,y,x+w,y+h,fill=col,outline="")
            elif e["kind"]=="line": canvas.create_line(x,y,x+w,y+h,fill=col,width=3)
            elif e["kind"]=="text": canvas.create_text(x,y,anchor="nw",text=e["text"],fill=col,font=("TkDefaultFont",max(10,int(e["font_size"]*e["scale"]*0.7))))
        canvas.create_text(8,344,anchor="sw",text=f"t={state['t']:.2f}s / {s.duration}s",fill="#aaaaaa")
    def tick():
        if state["playing"] and state["scene"]:
            state["t"]+=1/state["scene"].fps
            if state["t"]>state["scene"].duration: state["t"]=0
            draw(); root.after(42,tick)
    def play():
        state["playing"]=not state["playing"]
        if state["playing"]: tick()
    def export():
        if not state["scene"]: build()
        d=filedialog.askdirectory(title="选择帧序列输出目录")
        if d:
            paths=render_frames(state["scene"],d); messagebox.showinfo("完成",f"已渲染 {len(paths)} 帧 PNG 到 {d}")
    ttk.Button(bar,text="生成场景",command=build).pack(side="left",padx=2)
    ttk.Button(bar,text="播放/暂停",command=play).pack(side="left",padx=2)
    ttk.Button(bar,text="导出帧序列",command=export).pack(side="left",padx=2)
    ttk.Label(root,text="关键帧轨道 + 缓动曲线 + 时间轴求值；无广告、无捆绑、无会员。合成MP4/GIF需本机ffmpeg。").pack(fill="x",padx=8)
    build(); root.mainloop(); return 0
if __name__=="__main__": raise SystemExit(main())
