"""小狗HyperFrames CLI。"""
import argparse, json, os, sys
from .core import *
def main(argv=None):
    p=argparse.ArgumentParser(prog="puppy-hyper",description="小狗HyperFrames：关键帧/缓动/时间轴动效视频（纯标准库渲染）")
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("templates",help="列模板"); sub.add_parser("easings",help="列缓动函数")
    r=sub.add_parser("render",help="渲染模板为帧序列，可选合成MP4/GIF")
    r.add_argument("--template",default="title"); r.add_argument("--title",default="HELLO")
    r.add_argument("--subtitle",default="PUPPY HYPER"); r.add_argument("--text",default="SUBTITLE")
    r.add_argument("--out",default="hyper_frames"); r.add_argument("--format",choices=["png","ppm"],default="png")
    r.add_argument("--duration",type=float,default=3.0); r.add_argument("--video",default="",help="如 out.mp4/out.gif（需ffmpeg）")
    b=sub.add_parser("batch",help="参数化批量（标题列表）"); b.add_argument("--titles",required=True,help="逗号分隔"); b.add_argument("--out",default="hyper_batch")
    d=sub.add_parser("demo",help="演示渲染标题模板少量帧"); d.add_argument("--out",default="hyper_demo")
    i=sub.add_parser("info",help="场景信息"); i.add_argument("--template",default="title")
    args=p.parse_args(argv)
    try:
        if args.cmd=="templates": print("\n".join(sorted(TEMPLATES))); return 0
        if args.cmd=="easings": print("\n".join(sorted(EASINGS))); return 0
        if args.cmd=="info":
            s=make_template(args.template); print(json.dumps({"name":s.name,"frames":s.frame_count,"fps":s.fps,"elements":len(s.elements)},ensure_ascii=False)); return 0
        if args.cmd=="demo":
            s=template_title(duration=1.0); paths=render_frames(s,args.out); print(f"已渲染 {len(paths)} 帧到 {args.out}"); return 0
        if args.cmd=="batch":
            vars=[{"title":t.strip()} for t in args.titles.split(",") if t.strip()]
            print(json.dumps(render_batch("title",vars,args.out),ensure_ascii=False,indent=2)); return 0
        if args.cmd=="render":
            kw={"duration":args.duration}
            if args.template=="title": kw.update(title=args.title,subtitle=args.subtitle)
            elif args.template=="subtitle": kw.update(text=args.text)
            scene=make_template(args.template,**kw)
            paths=render_frames(scene,args.out,args.format); print(f"已渲染 {len(paths)} 帧到 {args.out}")
            if args.video:
                res=compose_video(args.out,args.video,scene.fps)
                print(json.dumps(res,ensure_ascii=False))
                return 0 if res["ok"] else 2
            return 0
    except Exception as e:
        print(f"错误：{e}",file=sys.stderr); return 1
    return 0
if __name__=="__main__": raise SystemExit(main())
