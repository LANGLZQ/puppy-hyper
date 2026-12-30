# CHANGELOG

## 未发布优化 (2026-12-23 本轮，小优化不升版)
- 新增 hypercore/extras.py：PNG（灰度/RGB/调色板/alpha、8/16位、5种行滤波）/PPM/BMP 纯标准库解码，image 元素真贴图+缓存+alpha 混合，缺图回退占位。
- 多场景序列转场（crossfade/fadeblack/fadewhite/wipe/slide/cut）与 sequence CLI；字幕轨 SRT/WebVTT 导入导出、自动排轨与烧录，subtitles CLI。
- ffmpeg 音频轨混入（音量/淡入淡出/-shortest）；GIF 调色板优化（palettegen stats_mode=diff + paletteuse bayer，fps/宽度/max_colors 可调）。
- 新模板 lower_third/kinetic/kenburns（共7模板）；运动模糊多采样；FrameBuffer.rect 整行快路径提速；GUI 模板列表同步。
- 新增 tests/test_extras.py 15 测试，总计 33 测试全过；RESEARCH.md 追加本轮 8 轮竞品搜索记录。

## v1.0.0 (2026-12-23)
- 首版：关键帧轨道/20种缓动/时间轴求值、文字与形状元素、PNG/PPM 帧渲染、ffmpeg 合成 MP4/GIF、4 模板、参数化批量、场景 JSON、CLI、GUI 预览播放。
