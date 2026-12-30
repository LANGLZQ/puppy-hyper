"""小狗HyperFrames CLI。"""
import argparse, json, os, sys
from .core import *
from . import extras
extras.register_templates()
def _scene_from_args(args):
    kw={"duration":args.duration}
    if args.template=="title": kw.update(title=args.title,subtitle=args.subtitle)
    elif args.template in ("subtitle","kinetic"): kw.update(text=args.text)
    elif args.template=="lower_third": kw.update(title=args.title,subtitle=args.subtitle)
    elif args.template=="kenburns": kw.update(image_path=args.image,title=args.title)
    return make_template(args.template,**kw)
def main(argv=None):
    p=argparse.ArgumentParser(prog="puppy-hyper",description="小狗HyperFrames：关键帧/缓动/时间轴动效视频（纯标准库渲染）")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("templates",help="列模板"); sub.add_parser("easings",help="列缓动函数")
    sub.add_parser("transitions",help="列场景转场")
    r=sub.add_parser("render",help="渲染模板为帧序列，可选合成MP4/GIF、混音频、烧字幕")
    r.add_argument("--template",default="title"); r.add_argument("--title",default="HELLO")
    r.add_argument("--subtitle",default="PUPPY HYPER"); r.add_argument("--text",default="SUBTITLE")
    r.add_argument("--image",default="",help="kenburns 图片路径 PNG/PPM/BMP")
    r.add_argument("--out",default="hyper_frames"); r.add_argument("--format",choices=["png","ppm"],default="png")
    r.add_argument("--duration",type=float,default=3.0); r.add_argument("--video",default="",help="如 out.mp4/out.gif（需ffmpeg）")
    r.add_argument("--audio",default="",help="音频轨文件（合成MP4时混入，需ffmpeg）")
    r.add_argument("--volume",type=float,default=1.0); r.add_argument("--fade-in",type=float,default=0.0)
    r.add_argument("--fade-out",type=float,default=0.0)
    r.add_argument("--subtitle-file",default="",help="SRT/VTT 字幕轨，烧录到底部")
    r.add_argument("--motion-blur",type=int,default=1,help="运动模糊采样数（1=关）")
    r.add_argument("--gif-fps",type=int,default=12); r.add_argument("--gif-width",type=int,default=480)
    r.add_argument("--gif-colors",type=int,default=128)
    b=sub.add_parser("batch",help="参数化批量（标题列表）"); b.add_argument("--titles",required=True,help="逗号分隔"); b.add_argument("--out",default="hyper_batch")
    d=sub.add_parser("demo",help="演示渲染标题模板少量帧"); d.add_argument("--out",default="hyper_demo")
    i=sub.add_parser("info",help="场景信息"); i.add_argument("--template",default="title")
    q=sub.add_parser("sequence",help="多模板场景序列+转场渲染")
    q.add_argument("--templates",required=True,help="逗号分隔，如 title,databar,subtitle")
    q.add_argument("--transition",default="crossfade"); q.add_argument("--transition-duration",type=float,default=0.5)
    q.add_argument("--duration",type=float,default=2.0,help="每场景时长")
    q.add_argument("--title",default="HELLO"); q.add_argument("--text",default="SUBTITLE")
    q.add_argument("--out",default="hyper_sequence"); q.add_argument("--video",default="")
    st=sub.add_parser("subtitles",help="由台词行生成 SRT/VTT 字幕轨")
    st.add_argument("--lines",required=True,help="竖线分隔台词，如 第一句|第二句")
    st.add_argument("--duration",type=float,default=0,help="总时长均分（0=每行2秒）")
    st.add_argument("--out",required=True,help="输出 .srt 或 .vtt")
    args=p.parse_args(argv)
    try:
        if args.cmd=="templates": print("\n".join(sorted(TEMPLATES))); return 0
        if args.cmd=="easings": print("\n".join(sorted(EASINGS))); return 0
        if args.cmd=="transitions": print("\n".join(extras.TRANSITIONS)); return 0
        if args.cmd=="info":
            s=make_template(args.template); print(json.dumps({"name":s.name,"frames":s.frame_count,"fps":s.fps,"elements":len(s.elements)},ensure_ascii=False)); return 0
        if args.cmd=="demo":
            s=template_title(duration=1.0); paths=render_frames(s,args.out); print(f"已渲染 {len(paths)} 帧到 {args.out}"); return 0
        if args.cmd=="batch":
            vars=[{"title":t.strip()} for t in args.titles.split(",") if t.strip()]
            print(json.dumps(render_batch("title",vars,args.out),ensure_ascii=False,indent=2)); return 0
        if args.cmd=="subtitles":
            cues=extras.cues_from_lines(args.lines.split("|"),total_duration=args.duration or None)
            extras.save_subtitles(cues,args.out); print(f"已写 {len(cues)} 条字幕到 {args.out}"); return 0
        if args.cmd=="sequence":
            scenes=[]
            for name in [x.strip() for x in args.templates.split(",") if x.strip()]:
                kw={"duration":args.duration}
                if name=="title": kw.update(title=args.title)
                elif name in ("subtitle","kinetic"): kw.update(text=args.text)
                elif name=="lower_third": kw.update(title=args.title)
                scenes.append(make_template(name,**kw))
            td=min(args.transition_duration,args.duration*0.4)  # 转场须短于场景，自动钳制
            paths=extras.render_sequence(scenes,args.out,args.transition,td)
            print(f"已渲染 {len(paths)} 帧到 {args.out}")
            if args.video:
                res=(extras.compose_gif(args.out,args.video,scenes[0].fps)
                     if args.video.lower().endswith(".gif")
                     else compose_video(args.out,args.video,scenes[0].fps))
                print(json.dumps(res,ensure_ascii=False)); return 0 if res["ok"] else 2
            return 0
        if args.cmd=="render":
            scene=_scene_from_args(args)
            if args.subtitle_file:
                cues=extras.load_subtitles(args.subtitle_file)
                paths=extras.render_frames_with_subtitles(scene,cues,args.out,args.format)
            elif args.motion_blur>1:
                os.makedirs(args.out,exist_ok=True); paths=[]
                for idx in range(scene.frame_count):
                    fb=extras.render_frame_motion_blur(scene,idx/scene.fps,args.motion_blur)
                    path=os.path.join(args.out,f"frame_{idx:04d}.{args.format}")
                    with open(path,"wb") as f: f.write(fb.to_png() if args.format=="png" else fb.to_ppm())
                    paths.append(path)
            else:
                paths=render_frames(scene,args.out,args.format)
            print(f"已渲染 {len(paths)} 帧到 {args.out}")
            if args.video:
                if args.video.lower().endswith(".gif"):
                    res=extras.compose_gif(args.out,args.video,scene.fps,gif_fps=args.gif_fps,
                                           width=args.gif_width,max_colors=args.gif_colors)
                elif args.audio:
                    res=extras.compose_with_audio(args.out,args.video,scene.fps,args.audio,
                                                  args.volume,args.fade_in,args.fade_out,scene.duration)
                else:
                    res=compose_video(args.out,args.video,scene.fps)
                print(json.dumps(res,ensure_ascii=False))
                return 0 if res["ok"] else 2
            return 0
    except Exception as e:
        print(f"错误：{e}",file=sys.stderr); return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
