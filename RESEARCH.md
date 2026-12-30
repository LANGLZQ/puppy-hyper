# RESEARCH — puppy-hyper 同类调研

> 调研方式：browser.search 广搜（2026-12-23）。列举实际搜到的竞品、抽取优点、做了什么、没做什么及原因。全部自研实现，未复制任何竞品代码。
> 与已有 puppy-cut 的区别：puppy-cut 是场景脚本剪辑定位；本项目突出**关键帧轨道 + 缓动曲线 + 时间轴求值**（任意时刻 t 可求值、确定性逐帧渲染）。

## 搜了谁、抽什么优点、做了什么

| 竞品 | 抽取的优点 | 本项目做了什么 |
|---|---|---|
| HyperFrames（HeyGen，Apache-2.0） | HTML/CSS+可 seek 动画→确定性 MP4、agent 友好、逐帧捕获+ffmpeg 编码 | 确定性逐帧渲染（t 求值）+ ffmpeg 合成 MP4/GIF；无 ffmpeg 诚实提示 |
| Remotion（source-available，>3人付费） | React 组件写视频、数据驱动参数化、spring/interpolate、逐帧精确 | 参数化批量 render_batch（同模板多组参数）、Track 插值求值 |
| Motion Canvas（MIT） | TS 生成器时间轴、实时编辑器预览、配音同步讲解 | GUI 预览画布播放/暂停、时间轴 t 显示 |
| Revideo（MIT，Motion Canvas 分叉） | headless renderVideo API、流水线渲染、React player | CLI render/batch 无头渲染，库 API 可编程 |
| Manim Community（MIT） | Python Scene 类、数学讲解、形状变换 | Python Scene/Element 类、形状/数据条模板 |
| GSAP（免费） | 时间轴编排、power/back/bounce/elastic/sine/expo/circ 缓动族、stagger 交错入场、seek | 自研 20 种缓动（含 GSAP 命名 power2/3/4_out）、databar stagger 交错、任意 t seek |
| ffmpeg 动效 | 帧序列编码 MP4/GIF 的工业标准 | 有 ffmpeg 时合成，无则返回明确原因不假装成功 |
| Motion / react-spring（搜索中提及） | 弹簧物理自然运动 | back/elastic 过冲缓动近似弹簧感（未做物理积分，见下） |

## 没做什么、为什么

- **HTML/CSS/React 渲染**：需无头 Chrome，违背纯标准库定位；用自研像素渲染器。
- **中文点阵字**：纯标准库无字体文件，ASCII 用 5x7 点阵真渲染，中文以描边框占位（GUI 预览用系统字体真显示中文）；诚实标注，不假装。
- **外部图片解码贴图**：标准库无 JPEG 解码；image 元素为占位框+斜线，待后续。
- **音频/配音同步、3D、运动模糊、转场特效库**：工程量与定位原因，v1.0 聚焦关键帧/缓动/时间轴三件套。
- **弹簧物理积分**：back/elastic 缓动已覆盖多数观感。

## 合规
自研代码；竞品仅名称引用致谢。无广告、无捆绑、无会员坑；不使用 Remotion 等付费许可代码。

## 本轮优化调研（2026-12-23，助手四）

> 本轮 browser.search 共 8 轮查询：①Remotion/HyperFrames/Motion Canvas/Revideo 代码视频（转场/字幕/音频）②GitHub Python 程序化视频（Manim/MoviePy/ffmpeg 字幕转场）③剪映 CapCut 转场/字幕轨/音频轨/模板 ④After Effects/Lottie/Rive 缓动关键帧与 GIF 导出优化 ⑤ffmpeg palettegen/paletteuse GIF 两遍调色板 ⑥SRT/WebVTT 字幕格式 ⑦Ken Burns 照片推拉摇移+交叉淡化 ⑧纯 Python PNG 解码（zlib+Paeth 反滤波）。全部自写实现，只学思路。

| 搜了谁 | 学到的优点 | 本轮落地 |
|---|---|---|
| HyperFrames（HeyGen） | 内置 captions 转场块、音频混音 ducking、确定性逐帧 | 字幕轨（SRT/VTT 导入导出+烧录）、音频轨混入 ffmpeg |
| Remotion | transitions/captions 官方包、TransitionSeries 重叠转场、参数化模板 | 多场景序列重叠转场（crossfade/wipe/slide/fadeblack 等）、新模板 |
| Motion Canvas / Revideo | 旁白音频同步时间轴、headless 批量渲染、音频支持 | compose_with_audio（音量/淡入淡出/-shortest）、CLI 无头序列渲染 |
| GenMotion / Shotstack / Creatomate（搜索中提及） | 桌面时间轴拖拽、模板批量变体 | 未做 GUI 拖拽（定位外）；批量已有，本轮补模板扩充 |
| Manim Community | add_subcaption 字幕、多场景 stitch、ffmpeg 音频 mux | 字幕 cue 模型+多场景 sequence 拼接渲染 |
| MoviePy | CrossFadeIn/Out、CompositeVideoClip、音频 ducking、GIF 生成 | 帧级 blend 转场、音频混入、GIF 调色板优化 |
| FFmpeg-wizard / Hacktune（GitHub） | SRT/VTT 生成、fade/zoom/slide/dip-to-black 转场、Ken Burns+sigmoid crossfade、逐词字幕 | 转场种类、SRT/VTT 双格式、kinetic 逐词模板、kenburns 模板 |
| 剪映 CapCut | 自动字幕轨+样式、转场库（淡入淡出/滑动/缩放/闪白）、音频淡入淡出、关键帧、模板复用、画中画 | 字幕条烧录、fadewhite 转场、音频淡入淡出、lower_third 下三分之一模板；AI 识别/抠像未做（需模型） |
| After Effects / Lottie / Rive | 关键帧插值（linear/hold/bezier）、wiggle 表达式、Essential Graphics 可编辑模板、导出体积优化（帧率/关键帧精简） | 已有缓动不重复；本轮做 GIF 体积杠杆（fps/宽度/max_colors/dither） |
| ffmpeg palettegen/paletteuse 资料（DEV/FrameKit 等） | 两遍调色板保色、stats_mode=diff、bayer 抖动更小、fps 与宽度才是体积主杠杆、max_colors 可降至 64/128 | compose_gif 调色板版（split 单命令、bayer、max_colors/宽度/fps 可调）替代朴素 GIF |
| SRT vs WebVTT 规范资料 | SRT 逗号毫秒+序号（通用交付）、VTT WEBVTT 头+点毫秒（网页 track）、UTF-8 | 双格式解析/导出严格区分逗号/点与文件头 |
| Ken Burns 资料（ffmpeg zoompan/xfade、Remotion 照片幻灯） | 慢推拉摇移、scale≥1.05 防露边、easeInOutSine、0.4–0.6s crossfade、方向轮换不重复 | kenburns 模板（缩放+漂移）、序列默认 crossfade |
| 纯 Python PNG 解码资料（centerline-svg/zerodep/PyPNG 思路） | 签名→chunk→IDAT zlib 解压→5 种行滤波反滤（None/Sub/Up/Average/Paeth）、PLTE/tRNS | 自写 PNG 解码器（灰度/RGB/调色板/灰度+alpha/RGBA，8/16 位，非隔行）+PPM/BMP，image 元素真贴图 |

### 本轮没做什么、为什么
- **JPEG 解码**：纯标准库自写基线 JPEG 工程量大且易错；本轮先 PNG/PPM/BMP 真贴图，JPEG 诚实报错提示转 PNG。
- **AI 自动字幕/抠像/节拍检测（剪映）**：需语音/视觉模型，违背纯标准库离线定位；提供手动字幕轨导入导出。
- **3D/HTML 渲染**：同首版理由。
- **中文点阵字**：仍占位（字幕烧录中文同理），SRT/VTT 文件本身完整保存中文，播放器可正确显示。
