# 小狗HyperFrames puppy-hyper v1.0.0

用代码定义动效场景：文字/形状/图片占位元素 + **关键帧轨道 + 缓动曲线 + 时间轴求值**，确定性逐帧渲染为 PNG/PPM 帧序列，有 ffmpeg 时合成 MP4/GIF。纯 Python 标准库 + tkinter，中文 UI，无广告、无捆绑、无会员坑。

> 与 puppy-cut 区别：cut 是场景脚本剪辑；hyper 突出关键帧/缓动/时间轴，任意时刻 t 可 seek 求值。

## 功能
- 元素：text/rect/circle/line/bar/image(占位)；属性 x/y/w/h/opacity/scale/font_size 均可挂关键帧轨道
- 20 种缓动：linear、quad/cubic/quart/expo/sine/circ、back（过冲）、bounce、elastic、power2/3/4_out
- 模板：title 标题动画、databar 数据条（stagger 交错入场）、subtitle 字幕条、countdown 倒计时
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
python -m unittest discover -s tests -v
```

## 不足（诚实）
帧渲染中文字体为描边框占位（ASCII 点阵真渲染；GUI 预览用系统字体显示中文）；image 元素未解码外部图片；无音频/3D/运动模糊；像素级 Python 渲染大分辨率慢。详见 RESEARCH.md。
