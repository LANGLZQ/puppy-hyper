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
