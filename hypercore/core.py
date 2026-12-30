"""小狗HyperFrames核心：代码定义动效场景，关键帧+缓动+时间轴，纯标准库渲染帧。
与 puppy-cut（场景脚本剪辑定位）不同：这里突出可求值的关键帧轨道与缓动曲线。
"""
import json, math, os, shutil, struct, subprocess, zlib
VERSION="1.0.0"

# ---------- 缓动（GSAP/Remotion 常见命名习惯的自研实现） ----------
def _clamp01(t): return max(0.0,min(1.0,float(t)))
def _bounce_out(t):
    n1,d1=7.5625,2.75
    if t<1/d1: return n1*t*t
    if t<2/d1: t-=1.5/d1; return n1*t*t+0.75
    if t<2.5/d1: t-=2.25/d1; return n1*t*t+0.9375
    t-=2.625/d1; return n1*t*t+0.984375
EASINGS={
 "linear":lambda t:t,
 "ease_in_quad":lambda t:t*t, "ease_out_quad":lambda t:1-(1-t)**2,
 "ease_in_out_quad":lambda t:2*t*t if t<0.5 else 1-((-2*t+2)**2)/2,
 "ease_in_cubic":lambda t:t**3, "ease_out_cubic":lambda t:1-(1-t)**3,
 "ease_in_out_cubic":lambda t:4*t**3 if t<0.5 else 1-((-2*t+2)**3)/2,
 "ease_out_quart":lambda t:1-(1-t)**4, "ease_out_expo":lambda t:1 if t>=1 else 1-2**(-10*t),
 "ease_in_expo":lambda t:0 if t<=0 else 2**(10*t-10),
 "ease_in_out_sine":lambda t:-(math.cos(math.pi*t)-1)/2,
 "ease_out_sine":lambda t:math.sin(t*math.pi/2),
 "ease_out_circ":lambda t:math.sqrt(max(0,1-(t-1)**2)),
 "ease_out_back":lambda t:1+2.70158*((t-1)**3)+1.70158*((t-1)**2),
 "ease_in_back":lambda t:2.70158*t**3-1.70158*t**2,
 "ease_out_bounce":_bounce_out,
 "ease_out_elastic":lambda t:1 if t>=1 else (0 if t<=0 else 2**(-10*t)*math.sin((t*10-0.75)*(2*math.pi/3))+1),
 "power2_out":lambda t:1-(1-t)**3, "power3_out":lambda t:1-(1-t)**4,
 "power4_out":lambda t:1-(1-t)**5,
}
def apply_easing(name:str,t:float)->float:
    if name not in EASINGS: raise ValueError(f"未知缓动：{name}，可选 {sorted(EASINGS)}")
    return EASINGS[name](_clamp01(t))

# ---------- 关键帧轨道 ----------
class Track:
    """单属性关键帧轨道：[(time,value,easing_to_next),...]"""
    def __init__(self,keyframes):
        if not keyframes: raise ValueError("轨道至少一个关键帧")
        self.keyframes=sorted([(float(k[0]),float(k[1]),k[2] if len(k)>2 else "linear") for k in keyframes])
    def value_at(self,t:float)->float:
        kf=self.keyframes
        if t<=kf[0][0]: return kf[0][1]
        if t>=kf[-1][0]: return kf[-1][1]
        for i in range(len(kf)-1):
            t0,v0,ease=kf[i]; t1,v1,_=kf[i+1]
            if t0<=t<=t1:
                local=0 if t1==t0 else (t-t0)/(t1-t0)
                return v0+(v1-v0)*apply_easing(ease,local)
        return kf[-1][1]
    def to_dict(self): return [list(k) for k in self.keyframes]

class Element:
    KINDS=("text","rect","circle","line","bar","image")
    def __init__(self,kind,x=0,y=0,w=100,h=40,text="",color=(255,255,255),opacity=1.0,
                 font_size=32,tracks=None,z=0,image_path=""):
        if kind not in self.KINDS: raise ValueError(f"未知元素类型 {kind}")
        self.kind=kind; self.base={"x":float(x),"y":float(y),"w":float(w),"h":float(h),
            "opacity":float(opacity),"font_size":float(font_size),"rotation":0.0,"scale":1.0}
        self.text=text; self.color=tuple(color); self.z=z; self.image_path=image_path
        self.tracks={k:(v if isinstance(v,Track) else Track(v)) for k,v in (tracks or {}).items()}
    def state_at(self,t):
        s=dict(self.base)
        for k,tr in self.tracks.items(): s[k]=tr.value_at(t)
        s.update(kind=self.kind,text=self.text,color=self.color,z=self.z,image_path=self.image_path)
        return s
    def to_dict(self):
        return {"kind":self.kind,**self.base,"text":self.text,"color":list(self.color),
                "z":self.z,"image_path":self.image_path,
                "tracks":{k:v.to_dict() for k,v in self.tracks.items()}}
    @classmethod
    def from_dict(cls,d):
        tracks=d.get("tracks",{})
        return cls(d["kind"],x=d.get("x",0),y=d.get("y",0),w=d.get("w",100),h=d.get("h",40),
                   text=d.get("text",""),color=tuple(d.get("color",(255,255,255))),
                   opacity=d.get("opacity",1),font_size=d.get("font_size",32),
                   tracks=tracks,z=d.get("z",0),image_path=d.get("image_path",""))

class Scene:
    def __init__(self,width=640,height=360,duration=3.0,fps=24,background=(18,20,28),elements=None,name="scene"):
        if width<=0 or height<=0 or duration<=0 or fps<=0: raise ValueError("场景参数必须为正")
        self.width=int(width); self.height=int(height); self.duration=float(duration)
        self.fps=int(fps); self.background=tuple(background); self.elements=list(elements or []); self.name=name
    @property
    def frame_count(self): return max(1,int(round(self.duration*self.fps)))
    def add(self,el): self.elements.append(el); return el
    def state_at(self,t):
        return [e.state_at(t) for e in sorted(self.elements,key=lambda e:e.z)]
    def to_dict(self):
        return {"name":self.name,"width":self.width,"height":self.height,"duration":self.duration,
                "fps":self.fps,"background":list(self.background),
                "elements":[e.to_dict() for e in self.elements]}
    @classmethod
    def from_dict(cls,d):
        return cls(d.get("width",640),d.get("height",360),d.get("duration",3),d.get("fps",24),
                   tuple(d.get("background",(18,20,28))),
                   [Element.from_dict(e) for e in d.get("elements",[])],d.get("name","scene"))
    def save_json(self,path):
        with open(path,"w",encoding="utf-8") as f: json.dump(self.to_dict(),f,ensure_ascii=False,indent=2)
        return path
    @classmethod
    def load_json(cls,path):
        with open(path,encoding="utf-8") as f: return cls.from_dict(json.load(f))

# ---------- 5x7 点阵字（ASCII；中文以描边框占位，GUI预览用系统字体） ----------
_FONT={
"A":["01110","10001","10001","11111","10001","10001","10001"],"B":["11110","10001","10001","11110","10001","10001","11110"],
"C":["01110","10001","10000","10000","10000","10001","01110"],"D":["11100","10010","10001","10001","10001","10010","11100"],
"E":["11111","10000","10000","11110","10000","10000","11111"],"F":["11111","10000","10000","11110","10000","10000","10000"],
"G":["01110","10001","10000","10111","10001","10001","01111"],"H":["10001","10001","10001","11111","10001","10001","10001"],
"I":["01110","00100","00100","00100","00100","00100","01110"],"J":["00111","00010","00010","00010","00010","10010","01100"],
"K":["10001","10010","10100","11000","10100","10010","10001"],"L":["10000","10000","10000","10000","10000","10000","11111"],
"M":["10001","11011","10101","10101","10001","10001","10001"],"N":["10001","11001","10101","10011","10001","10001","10001"],
"O":["01110","10001","10001","10001","10001","10001","01110"],"P":["11110","10001","10001","11110","10000","10000","10000"],
"Q":["01110","10001","10001","10001","10101","10010","01101"],"R":["11110","10001","10001","11110","10100","10010","10001"],
"S":["01111","10000","10000","01110","00001","00001","11110"],"T":["11111","00100","00100","00100","00100","00100","00100"],
"U":["10001","10001","10001","10001","10001","10001","01110"],"V":["10001","10001","10001","10001","10001","01010","00100"],
"W":["10001","10001","10001","10101","10101","10101","01010"],"X":["10001","01010","00100","00100","00100","01010","10001"],
"Y":["10001","01010","00100","00100","00100","00100","00100"],"Z":["11111","00001","00010","00100","01000","10000","11111"],
"0":["01110","10001","10011","10101","11001","10001","01110"],"1":["00100","01100","00100","00100","00100","00100","01110"],
"2":["01110","10001","00001","00110","01000","10000","11111"],"3":["11111","00010","00100","00010","00001","10001","01110"],
"4":["00010","00110","01010","10010","11111","00010","00010"],"5":["11111","10000","11110","00001","00001","10001","01110"],
"6":["00110","01000","10000","11110","10001","10001","01110"],"7":["11111","00001","00010","00100","01000","01000","01000"],
"8":["01110","10001","10001","01110","10001","10001","01110"],"9":["01110","10001","10001","01111","00001","00010","01100"],
" ":["00000"]*7,".":["00000","00000","00000","00000","00000","01100","01100"],
"-":["00000","00000","00000","01110","00000","00000","00000"],":":["00000","01100","01100","00000","01100","01100","00000"],
"%":["11001","11010","00010","00100","01000","01011","10011"],"/":["00001","00010","00010","00100","01000","01000","10000"],
"!":["00100","00100","00100","00100","00100","00000","00100"],"+":["00000","00100","00100","01110","00100","00100","00000"],
}

class FrameBuffer:
    def __init__(self,w,h,bg):
        self.w=w; self.h=h; self.px=bytearray(bytes(bg)*(w*h))
    def set_px(self,x,y,color,opacity=1.0):
        x=int(x); y=int(y)
        if 0<=x<self.w and 0<=y<self.h:
            i=(y*self.w+x)*3; a=max(0.0,min(1.0,opacity))
            for c in range(3): self.px[i+c]=int(self.px[i+c]*(1-a)+color[c]*a)
    def rect(self,x,y,w,h,color,opacity=1.0):
        x0,y0,x1,y1=max(0,int(x)),max(0,int(y)),min(self.w,int(x+w)),min(self.h,int(y+h))
        if x1<=x0 or y1<=y0: return
        if opacity>=1.0:  # 快路径：整行切片赋值（大分辨率明显提速）
            row=bytes(color)*(x1-x0)
            for yy in range(y0,y1):
                i=(yy*self.w+x0)*3; self.px[i:i+len(row)]=row
            return
        for yy in range(y0,y1):
            for xx in range(x0,x1): self.set_px(xx,yy,color,opacity)
    def circle(self,cx,cy,r,color,opacity=1.0):
        for yy in range(int(cy-r),int(cy+r+1)):
            for xx in range(int(cx-r),int(cx+r+1)):
                if (xx-cx)**2+(yy-cy)**2<=r*r: self.set_px(xx,yy,color,opacity)
    def line(self,x0,y0,x1,y1,color,opacity=1.0,width=3):
        steps=max(1,int(max(abs(x1-x0),abs(y1-y0))))
        for i in range(steps+1):
            x=x0+(x1-x0)*i/steps; y=y0+(y1-y0)*i/steps
            self.rect(x-width/2,y-width/2,width,width,color,opacity)
    def text(self,x,y,text,color,opacity=1.0,font_size=32):
        scale=max(1,int(font_size/7)); cx=x
        for ch in text:
            glyph=_FONT.get(ch.upper())
            if glyph:
                for row,bits in enumerate(glyph):
                    for col,bit in enumerate(bits):
                        if bit=="1": self.rect(cx+col*scale,y+row*scale,scale,scale,color,opacity)
                cx+=6*scale
            elif ch=="\n": cx=x; y+=8*scale
            else:  # 中文等：描边框+哈希内纹占位（诚实限制，见README）
                s=7*scale
                for i in range(s):
                    self.set_px(cx+i,y,color,opacity); self.set_px(cx+i,y+s-1,color,opacity)
                    self.set_px(cx,y+i,color,opacity); self.set_px(cx+s-1,y+i,color,opacity)
                seed=ord(ch)
                for i in range(1,s-1):
                    if (seed>>((i)%12))&1: self.set_px(cx+i,y+i,color,opacity)
                    if (seed>>((i+5)%12))&1: self.set_px(cx+s-1-i,y+i,color,opacity)
                cx+=s+scale
        return cx-x
    def to_ppm(self):
        return f"P6\n{self.w} {self.h}\n255\n".encode()+bytes(self.px)
    def to_png(self):
        raw=b"".join(b"\x00"+bytes(self.px[y*self.w*3:(y+1)*self.w*3]) for y in range(self.h))
        def chunk(typ,data):
            c=typ+data; return struct.pack(">I",len(data))+c+struct.pack(">I",zlib.crc32(c)&0xffffffff)
        return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",self.w,self.h,8,2,0,0,0))
                +chunk(b"IDAT",zlib.compress(raw,6))+chunk(b"IEND",b""))

def render_frame(scene:Scene,t:float)->FrameBuffer:
    fb=FrameBuffer(scene.width,scene.height,scene.background)
    for s in scene.state_at(t):
        op=max(0.0,min(1.0,s["opacity"])); sc=s.get("scale",1.0)
        x,y,w,h=s["x"],s["y"],s["w"]*sc,s["h"]*sc; color=tuple(s["color"])
        if op<=0: continue
        if s["kind"] in ("rect","bar","image"):
            drawn=False
            if s["kind"]=="image" and s.get("image_path") and os.path.isfile(s["image_path"]):
                try:  # 真贴图：纯标准库解码 PNG/PPM/BMP（extras），失败回退占位不崩
                    from .extras import load_image, blit_image
                    blit_image(fb,load_image(s["image_path"]),x,y,w,h,op); drawn=True
                except Exception:
                    drawn=False
            if not drawn:
                fb.rect(x,y,w,h,color,op)
                if s["kind"]=="image":  # 无图/解码失败占位：边框+斜线（诚实，见不足）
                    fb.line(x,y,x+w,y+h,(255,255,255),op*0.7,2); fb.line(x+w,y,x,y+h,(255,255,255),op*0.7,2)
        elif s["kind"]=="circle": fb.circle(x+w/2,y+h/2,min(w,h)/2,color,op)
        elif s["kind"]=="line": fb.line(x,y,x+w,y+h,color,op,3)
        elif s["kind"]=="text": fb.text(x,y,s["text"],color,op,s["font_size"]*sc)
    return fb

def render_frames(scene:Scene,out_dir:str,fmt:str="png")->list:
    os.makedirs(out_dir,exist_ok=True); paths=[]
    for i in range(scene.frame_count):
        fb=render_frame(scene,i/scene.fps)
        path=os.path.join(out_dir,f"frame_{i:04d}.{fmt}")
        with open(path,"wb") as f: f.write(fb.to_png() if fmt=="png" else fb.to_ppm())
        paths.append(path)
    return paths

def ffmpeg_available(): return shutil.which("ffmpeg") is not None
def compose_video(frame_dir:str,out_path:str,fps:int=24)->dict:
    """有ffmpeg合成MP4/GIF；无则诚实返回失败原因，不假装成功。"""
    exe=shutil.which("ffmpeg")
    if not exe:
        return {"ok":False,"reason":"未找到 ffmpeg，请先安装 ffmpeg 或直接使用帧序列 PNG/PPM","output":None}
    pattern=os.path.join(frame_dir,"frame_%04d.png")
    if out_path.lower().endswith(".gif"):
        cmd=[exe,"-y","-framerate",str(fps),"-i",pattern,"-vf","fps=15,scale=480:-1:flags=lanczos",out_path]
    else:
        cmd=[exe,"-y","-framerate",str(fps),"-i",pattern,"-c:v","libx264","-pix_fmt","yuv420p",out_path]
    p=subprocess.run(cmd,capture_output=True,text=True)
    return {"ok":p.returncode==0,"reason":"" if p.returncode==0 else p.stderr[-2000:],
            "output":out_path if p.returncode==0 else None}

# ---------- 模板 ----------
def template_title(title="HELLO",subtitle="PUPPY HYPER",duration=3.0,w=640,h=360):
    s=Scene(w,h,duration,24,(18,20,28),name="title")
    s.add(Element("rect",0,h*0.62,w,4,color=(90,200,255),tracks={"w":[(0.3,0,"ease_out_cubic"),(1.2,w)]}))
    s.add(Element("text",w*0.15,h*0.35,10,10,text=title,color=(255,255,255),font_size=56,
                  tracks={"y":[(0,h*0.55,"ease_out_back"),(0.9,h*0.35)],"opacity":[(0,0,"ease_out_quad"),(0.6,1)]}))
    s.add(Element("text",w*0.15,h*0.52,10,10,text=subtitle,color=(160,200,255),font_size=28,
                  tracks={"opacity":[(0.5,0,"ease_out_quad"),(1.2,1)],"x":[(0.5,w*0.05,"ease_out_cubic"),(1.2,w*0.15)]}))
    return s
def template_databar(labels=None,values=None,duration=3.0,w=640,h=360):
    labels=labels or ["A","B","C","D"]; values=values or [0.4,0.75,0.55,0.95]
    s=Scene(w,h,duration,24,(16,18,24),name="databar"); maxw=w*0.62
    for i,(lab,v) in enumerate(zip(labels,values)):
        y=50+i*70; delay=0.2+i*0.25  # stagger 交错入场（GSAP优点）
        s.add(Element("text",40,y,10,10,text=str(lab),color=(255,255,255),font_size=28))
        s.add(Element("bar",110,y,maxw*v,34,color=(80+i*35,190,255),
                      tracks={"w":[(delay,0,"ease_out_cubic"),(delay+0.9,maxw*float(v))]}))
        s.add(Element("text",120+maxw*float(v),y,10,10,text=f"{int(float(v)*100)}%",color=(255,220,120),font_size=24,
                      tracks={"opacity":[(delay+0.7,0,"linear"),(delay+1.0,1)]}))
    return s
def template_subtitle(text="SUBTITLE",duration=3.0,w=640,h=360):
    s=Scene(w,h,duration,24,(30,34,44),name="subtitle")
    s.add(Element("circle",w*0.5-40,h*0.25,80,80,color=(255,180,80),
                  tracks={"y":[(0,h*0.15,"ease_out_bounce"),(1.0,h*0.25)],"scale":[(0,0.4,"ease_out_back"),(0.8,1.0)]}))
    s.add(Element("rect",0,h-84,w,64,color=(0,0,0),opacity=0.75,
                  tracks={"y":[(0.2,h,"ease_out_cubic"),(0.8,h-84)]}))
    s.add(Element("text",w*0.12,h-68,10,10,text=text,color=(255,255,255),font_size=32,
                  tracks={"opacity":[(0.6,0,"linear"),(1.1,1)]}))
    return s
def template_countdown(start=3,duration=None,w=640,h=360):
    duration=duration or float(start+1); s=Scene(w,h,duration,24,(12,12,20),name="countdown")
    for i in range(start,0,-1):
        t0=start-i
        s.add(Element("text",w*0.46,h*0.38,10,10,text=str(i),color=(255,255,255),font_size=90,
                      tracks={"opacity":[(t0,0,"ease_out_quad"),(t0+0.2,1,"linear"),(t0+0.8,1,"ease_in_quad"),(t0+1.0,0)],
                              "scale":[(t0,0.6,"ease_out_back"),(t0+0.4,1.0)]}))
    return s
TEMPLATES={"title":template_title,"databar":template_databar,"subtitle":template_subtitle,"countdown":template_countdown}
def make_template(name,**kw):
    if name not in TEMPLATES: raise ValueError(f"未知模板 {name}，可选 {sorted(TEMPLATES)}")
    return TEMPLATES[name](**kw)

def render_batch(template:str,variations:list,out_root:str,fmt:str="png")->list:
    """参数化批量：variations=[{title:...},...] 每组一个子目录。"""
    results=[]
    for i,params in enumerate(variations):
        scene=make_template(template,**params)
        out=os.path.join(out_root,f"variant_{i:02d}")
        paths=render_frames(scene,out,fmt)
        results.append({"index":i,"params":params,"dir":out,"frames":len(paths)})
    return results
