# 小狗HyperFrames puppy-hyper v1.0.0

用代码定义动效场景：文字/形状/图片占位元素 + **关键帧轨道 + 缓动曲线 + 时间轴求值**，确定性逐帧渲染为 PNG/PPM 帧序列，有 ffmpeg 时合成 MP4/GIF。纯 Python 标准库 + tkinter，中文 UI，无广告、无捆绑、无会员坑。

> 与 puppy-cut 区别：cut 是场景脚本剪辑；hyper 突出关键帧/缓动/时间轴，任意时刻 t 可 seek 求值。

## 功能
- 元素：text/rect/circle/line/bar/image（PNG/PPM/BMP 纯标准库真解码贴图，带缓存与 alpha 混合；无图/失败回退占位框）；属性 x/y/w/h/opacity/scale/font_size 均可挂关键帧轨道
- 20 种缓动：linear、quad/cubic/quart/expo/sine/circ、back（过冲）、bounce、elastic、power2/3/4_out
- 模板：title 标题动画、databar 数据条（stagger 交错入场）、subtitle 字幕条、countdown 倒计时、lower_third 下三分之一人名条、kinetic 逐词动效、kenburns 照片推拉摇移
- 多场景转场：sequence 序列重叠转场 crossfade/fadeblack/fadewhite/wipe 四向/slide 两向/cut，任意 t 可 seek
- 字幕轨：SRT/WebVTT 导入导出（中文完整保存）、台词行自动排轨、底部字幕条烧录
- 音频/GIF：ffmpeg 混入音频轨（音量/淡入淡出）；GIF 调色板优化（palettegen/paletteuse、fps/宽度/颜色数可调）
- 运动模糊：快门多采样平均（--motion-blur）
- 渲染：纯标准库写 PNG（zlib）/PPM 帧序列；ffmpeg 合成 MP4/GIF（无 ffmpeg 诚实报错）
- 参数化批量：一模板多组标题批量出片；场景 JSON 存取；CLI；GUI 预览画布播放

## 用法
```bash
python puppy_hyper.py                                   # GUI 预览播放
python puppy_hyper.py templates
python puppy_hyper.py easings
python puppy_hyper.py render --template title --title HELLO --out frames --video out.mp4
python puppy_hyper.py render --template databar --out frames
python puppy_hyper.py batch --titles AAA,BBB,CCC --out batch
python puppy_hyper.py demo --out demo_frames
python puppy_hyper.py transitions
python puppy_hyper.py sequence --templates title,databar,lower_third --transition wipeleft --out seq --video seq.mp4
python puppy_hyper.py subtitles --lines "第一句|第二句" --duration 4 --out sub.srt
python puppy_hyper.py render --template kenburns --image photo.png --title TRIP --subtitle-file sub.srt --out frames --video out.mp4 --audio bgm.mp3 --volume 0.6 --fade-out 0.5
python puppy_hyper.py render --template kinetic --text "MAKE IT MOVE" --out frames --video out.gif --gif-width 320 --gif-colors 64
python -m unittest discover -s tests -v
```

## 不足（诚实）
帧渲染中文字体为描边框占位（ASCII 点阵真渲染；GUI 预览用系统字体显示中文，SRT/VTT 文件保留中文原文）；JPEG/隔行 PNG 未解码（诚实报错，请转 PNG）；无 3D/AI 自动字幕；像素级 Python 渲染大分辨率仍慢（rect 已整行快路径）。详见 RESEARCH.md。
