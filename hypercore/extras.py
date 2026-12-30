"""小狗HyperFrames 扩展（2026-12-23 本轮优化，自研纯标准库）。

学竞品思路落地：外部图片真贴图（PNG/PPM/BMP 解码）、多场景转场、
字幕轨 SRT/VTT、音频混入与 GIF 调色板优化、Ken Burns/下三分之一/
逐词动效模板、运动模糊采样。无广告、无捆绑、无会员坑。
"""
import os, re, shutil, struct, subprocess, zlib
from .core import Element, FrameBuffer, Scene, TEMPLATES, apply_easing, render_frame

# ---------- 图片解码（纯标准库） ----------
class DecodedImage:
    """RGBA 像素图：rgba 为 bytes，行优先，每像素 4 字节。"""
    def __init__(self, width, height, rgba):
        if width <= 0 or height <= 0 or len(rgba) != width * height * 4:
            raise ValueError("图片尺寸与像素数据不匹配")
        self.width, self.height, self.rgba = int(width), int(height), bytes(rgba)
    def pixel(self, x, y):
        i = (y * self.width + x) * 4
        return tuple(self.rgba[i:i + 4])

def _paeth(a, b, c):
    p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)

def decode_png(data: bytes) -> DecodedImage:
    """解码 PNG：8/16 位，灰度/RGB/调色板/灰度+alpha/RGBA，非隔行。
    Adam7 隔行与 1/2/4 位深诚实报错，不假装支持。"""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("不是 PNG 文件（签名不符）")
    pos, idat, plte, trns, ihdr = 8, bytearray(), None, None, None
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype, chunk = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]
        if len(chunk) < length:
            raise ValueError("PNG 文件截断")
        if ctype == b"IHDR": ihdr = chunk
        elif ctype == b"PLTE": plte = chunk
        elif ctype == b"tRNS": trns = chunk
        elif ctype == b"IDAT": idat += chunk
        elif ctype == b"IEND": break
        pos += 12 + length
    if ihdr is None or not idat:
        raise ValueError("PNG 缺少 IHDR/IDAT")
    w, h, depth, ctype, _comp, _filt, interlace = struct.unpack(">IIBBBBB", ihdr[:13])
    if interlace:
        raise ValueError("暂不支持 Adam7 隔行 PNG，请另存为非隔行 PNG")
    if depth not in (8, 16):
        raise ValueError(f"暂不支持 {depth} 位深 PNG（支持 8/16 位），请转换后重试")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None:
        raise ValueError(f"未知 PNG 颜色类型 {ctype}")
    if ctype == 3 and not plte:
        raise ValueError("调色板 PNG 缺少 PLTE")
    sample = depth // 8               # 每采样字节数
    bpp = channels * sample           # 反滤波的左邻偏移
    stride = w * bpp
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as e:
        raise ValueError(f"PNG 数据损坏：{e}") from e
    if len(raw) < h * (stride + 1):
        raise ValueError("PNG 像素数据不足")
    rows, prev = [], bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride): line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(a, prev[i], c)) & 0xFF
        elif f != 0:
            raise ValueError(f"未知 PNG 行滤波类型 {f}")
        rows.append(bytes(line)); prev = line
    rgba = bytearray(w * h * 4)
    for y in range(h):
        row = rows[y]
        for x in range(w):
            o = (y * w + x) * 4
            s = [row[(x * channels + k) * sample] for k in range(channels)]  # 16位取高字节
            if ctype == 0:   r = g = b = s[0]; a = 255
            elif ctype == 2: r, g, b = s; a = 255
            elif ctype == 3:
                idx = s[0]
                if idx * 3 + 2 >= len(plte): raise ValueError("PNG 调色板索引越界")
                r, g, b = plte[idx * 3:idx * 3 + 3]
                a = trns[idx] if trns and idx < len(trns) else 255
            elif ctype == 4: r = g = b = s[0]; a = s[1]
            else:            r, g, b, a = s
            rgba[o:o + 4] = bytes((r, g, b, a))
    return DecodedImage(w, h, bytes(rgba))

def decode_ppm(data: bytes) -> DecodedImage:
    """解码 PPM P6（二进制）/P3（文本），支持注释与非 255 maxval 缩放。"""
    tokens, i, n = [], 0, len(data)
    while len(tokens) < 4:
        while i < n and data[i:i + 1].isspace(): i += 1
        if i < n and data[i:i + 1] == b"#":
            while i < n and data[i:i + 1] not in b"\r\n": i += 1
            continue
        j = i
        while j < n and not data[j:j + 1].isspace(): j += 1
        if j == i: raise ValueError("PPM 头不完整")
        tokens.append(data[i:j]); i = j
    magic = tokens[0]
    if magic not in (b"P6", b"P3"):
        raise ValueError("不是 PPM P6/P3 文件")
    w, h, maxval = int(tokens[1]), int(tokens[2]), int(tokens[3])
    if w <= 0 or h <= 0 or maxval <= 0:
        raise ValueError("PPM 参数不合法")
    if magic == b"P6":
        i += 1  # 头后单个空白分隔符
        body = data[i:i + w * h * 3]
        if len(body) < w * h * 3: raise ValueError("PPM 像素数据不足")
        vals = list(body)
    else:
        vals = [int(v) for v in data[i:].split()[:w * h * 3]]
        if len(vals) < w * h * 3: raise ValueError("PPM 像素数据不足")
    rgba = bytearray(w * h * 4)
    for p in range(w * h):
        for k in range(3):
            rgba[p * 4 + k] = vals[p * 3 + k] * 255 // maxval
        rgba[p * 4 + 3] = 255
    return DecodedImage(w, h, bytes(rgba))

def decode_bmp(data: bytes) -> DecodedImage:
    """解码未压缩 BMP（24/32 位 BI_RGB，含 Windows 截图常见格式）。"""
    if data[:2] != b"BM" or len(data) < 54:
        raise ValueError("不是 BMP 文件")
    offset = struct.unpack("<I", data[10:14])[0]
    header = struct.unpack("<I", data[14:18])[0]
    if header < 40:
        raise ValueError("暂不支持旧版 BMP 头")
    w, h_signed = struct.unpack("<ii", data[18:26])
    planes, bpp = struct.unpack("<HH", data[26:30])
    compression = struct.unpack("<I", data[30:34])[0]
    if planes != 1 or bpp not in (24, 32) or compression != 0:
        raise ValueError(f"暂不支持该 BMP（{bpp}位/压缩{compression}），请转 PNG")
    top_down, h = h_signed < 0, abs(h_signed)
    if w <= 0 or h <= 0: raise ValueError("BMP 尺寸不合法")
    bytes_pp = bpp // 8
    row_size = ((bpp * w + 31) // 32) * 4
    rgba = bytearray(w * h * 4)
    for y in range(h):
        src_y = y if top_down else h - 1 - y
        base = offset + src_y * row_size
        if base + w * bytes_pp > len(data):
            raise ValueError("BMP 像素数据不足")
        for x in range(w):
            s = base + x * bytes_pp; o = (y * w + x) * 4
            rgba[o:o + 3] = bytes((data[s + 2], data[s + 1], data[s]))  # BGR→RGB
            rgba[o + 3] = data[s + 3] if bpp == 32 else 255
    return DecodedImage(w, h, bytes(rgba))

def decode_image_bytes(data: bytes) -> DecodedImage:
    if data[:8] == b"\x89PNG\r\n\x1a\n": return decode_png(data)
    if data[:2] in (b"P6", b"P3"): return decode_ppm(data)
    if data[:2] == b"BM": return decode_bmp(data)
    if data[:3] == b"\xff\xd8\xff":
        raise ValueError("暂不支持 JPEG 解码（纯标准库限制），请先转成 PNG/PPM/BMP")
    raise ValueError("未知图片格式（支持 PNG/PPM/BMP）")

_IMAGE_CACHE = {}
def load_image(path: str) -> DecodedImage:
    """按路径+修改时间缓存解码，避免逐帧重复解码。"""
    st = os.stat(path)
    key = (os.path.abspath(path), st.st_mtime_ns, st.st_size)
    if key not in _IMAGE_CACHE:
        if len(_IMAGE_CACHE) > 32: _IMAGE_CACHE.clear()
        with open(path, "rb") as f:
            _IMAGE_CACHE[key] = decode_image_bytes(f.read())
    return _IMAGE_CACHE[key]

def blit_image(fb: FrameBuffer, img: DecodedImage, x, y, w, h, opacity=1.0):
    """最近邻缩放贴图，alpha 与 opacity 共同混合；越界自动裁剪。"""
    x, y, w, h = int(x), int(y), int(w), int(h)
    if w <= 0 or h <= 0: return
    for dy in range(h):
        ty = y + dy
        if not 0 <= ty < fb.h: continue
        sy = min(img.height - 1, dy * img.height // h)
        for dx in range(w):
            tx = x + dx
            if not 0 <= tx < fb.w: continue
            sx = min(img.width - 1, dx * img.width // w)
            r, g, b, a = img.pixel(sx, sy)
            alpha = a / 255.0 * max(0.0, min(1.0, opacity))
            if alpha > 0:
                fb.set_px(tx, ty, (r, g, b), alpha)

# ---------- 多场景转场 ----------
TRANSITIONS = ("cut", "crossfade", "fadeblack", "fadewhite",
               "wipeleft", "wiperight", "wipeup", "wipedown", "slideleft", "slideright")

def blend_frames(a: FrameBuffer, b: FrameBuffer, kind="crossfade", progress=0.5) -> FrameBuffer:
    """两帧转场混合（学 Remotion TransitionSeries / 剪映转场库思路，自写像素实现）。"""
    if (a.w, a.h) != (b.w, b.h):
        raise ValueError("转场两帧尺寸必须一致")
    if kind not in TRANSITIONS:
        raise ValueError(f"未知转场 {kind}，可选 {list(TRANSITIONS)}")
    p = max(0.0, min(1.0, float(progress)))
    out = FrameBuffer(a.w, a.h, (0, 0, 0))
    if kind == "cut":
        out.px[:] = (b if p >= 0.5 else a).px; return out
    if kind in ("crossfade", "fadeblack", "fadewhite"):
        if kind == "crossfade": wa, wb = 1 - p, p
        elif p < 0.5: wa, wb = 1 - 2 * p, 0.0
        else: wa, wb = 0.0, 2 * p - 1
        base = 255 if kind == "fadewhite" else 0
        bg = base * (1 - wa - wb) if kind != "crossfade" else 0
        for i in range(len(out.px)):
            out.px[i] = int(a.px[i] * wa + b.px[i] * wb + bg)
        return out
    # wipe / slide：按列或行选源帧
    for yy in range(a.h):
        for xx in range(a.w):
            if kind == "wipeleft":   src = b if xx < a.w * p else a; sx, sy = xx, yy
            elif kind == "wiperight": src = b if xx >= a.w * (1 - p) else a; sx, sy = xx, yy
            elif kind == "wipeup":   src = b if yy < a.h * p else a; sx, sy = xx, yy
            elif kind == "wipedown": src = b if yy >= a.h * (1 - p) else a; sx, sy = xx, yy
            elif kind == "slideleft":  # b 从右推入，a 向左移出
                shift = int(a.w * p)
                if xx + shift < a.w: src, sx, sy = a, xx + shift, yy
                else: src, sx, sy = b, xx + shift - a.w, yy
            else:  # slideright：b 从左推入
                shift = int(a.w * p)
                if xx >= shift: src, sx, sy = a, xx - shift, yy
                else: src, sx, sy = b, xx - shift + a.w, yy
            o, s = (yy * a.w + xx) * 3, (sy * a.w + sx) * 3
            out.px[o:o + 3] = src.px[s:s + 3]
    return out

def _check_scenes(scenes, transition_duration):
    if not scenes: raise ValueError("至少一个场景")
    first = scenes[0]
    for s in scenes:
        if (s.width, s.height, s.fps) != (first.width, first.height, first.fps):
            raise ValueError("序列内场景尺寸/fps 必须一致")
    if transition_duration < 0: raise ValueError("转场时长不能为负")
    if len(scenes) > 1 and transition_duration >= min(s.duration for s in scenes):
        raise ValueError("转场时长必须小于每个场景时长")

def sequence_duration(scenes, transition_duration=0.5):
    _check_scenes(scenes, transition_duration)
    return sum(s.duration for s in scenes) - max(0, len(scenes) - 1) * transition_duration

def sequence_frame(scenes, t, transition="crossfade", transition_duration=0.5) -> FrameBuffer:
    """多场景时间轴任意 t 求值：转场区两场景重叠混合（确定性 seek）。"""
    _check_scenes(scenes, transition_duration)
    if transition not in TRANSITIONS:
        raise ValueError(f"未知转场 {transition}，可选 {list(TRANSITIONS)}")
    starts, acc = [], 0.0
    for s in scenes:
        starts.append(acc); acc += s.duration - transition_duration
    total = sequence_duration(scenes, transition_duration)
    t = max(0.0, min(float(t), total - 1e-9)) if total > 0 else 0.0
    for i in range(len(scenes) - 1):
        overlap_start = starts[i + 1]
        overlap_end = starts[i] + scenes[i].duration
        if overlap_start <= t < overlap_end and transition_duration > 0:
            p = (t - overlap_start) / transition_duration
            return blend_frames(render_frame(scenes[i], t - starts[i]),
                                render_frame(scenes[i + 1], t - starts[i + 1]),
                                transition, p)
    for i, s in enumerate(scenes):
        if starts[i] <= t < starts[i] + s.duration or i == len(scenes) - 1:
            return render_frame(s, min(t - starts[i], s.duration))
    return render_frame(scenes[-1], scenes[-1].duration)

def render_sequence(scenes, out_dir, transition="crossfade", transition_duration=0.5, fmt="png"):
    os.makedirs(out_dir, exist_ok=True)
    fps = scenes[0].fps
    count = max(1, int(round(sequence_duration(scenes, transition_duration) * fps)))
    paths = []
    for i in range(count):
        fb = sequence_frame(scenes, i / fps, transition, transition_duration)
        path = os.path.join(out_dir, f"frame_{i:04d}.{fmt}")
        with open(path, "wb") as f:
            f.write(fb.to_png() if fmt == "png" else fb.to_ppm())
        paths.append(path)
    return paths

# ---------- 字幕轨（SRT / WebVTT） ----------
class Cue:
    def __init__(self, start, end, text):
        if end <= start: raise ValueError("字幕结束时间必须大于开始时间")
        self.start, self.end, self.text = float(start), float(end), str(text)
    def __repr__(self): return f"Cue({self.start},{self.end},{self.text!r})"
    def to_dict(self): return {"start": self.start, "end": self.end, "text": self.text}

def _parse_ts(ts):
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3: h, m, s = parts
    elif len(parts) == 2: h, m, s = "0", parts[0], parts[1]
    else: raise ValueError(f"时间戳格式错误：{ts}")
    return int(h) * 3600 + int(m) * 60 + float(s)

def _fmt_ts(seconds, sep):
    ms = int(round(max(0.0, float(seconds)) * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"

_TIME_LINE = re.compile(r"(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}(?::\d{2})?[.,]\d{1,3})")

def _parse_cues(text):
    cues, lines = [], text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    i = 0
    while i < len(lines):
        m = _TIME_LINE.search(lines[i])
        if not m:
            i += 1; continue
        start, end = _parse_ts(m.group(1)), _parse_ts(m.group(2))
        i += 1; body = []
        while i < len(lines) and lines[i].strip():
            body.append(lines[i].strip()); i += 1
        if body:
            cues.append(Cue(start, end, "\n".join(body)))
    return sorted(cues, key=lambda c: c.start)

def parse_srt(text): return _parse_cues(text)
def parse_vtt(text):
    if not text.lstrip("\ufeff \n").startswith("WEBVTT"):
        raise ValueError("WebVTT 文件必须以 WEBVTT 头开头")
    return _parse_cues(text)

def export_srt(cues):
    return "\n".join(f"{i}\n{_fmt_ts(c.start, ',')} --> {_fmt_ts(c.end, ',')}\n{c.text}\n"
                     for i, c in enumerate(cues, 1))
def export_vtt(cues):
    return "WEBVTT\n\n" + "\n".join(
        f"{_fmt_ts(c.start, '.')} --> {_fmt_ts(c.end, '.')}\n{c.text}\n" for c in cues)

def load_subtitles(path):
    with open(path, encoding="utf-8-sig") as f: text = f.read()
    return parse_vtt(text) if path.lower().endswith(".vtt") else parse_srt(text)

def save_subtitles(cues, path):
    text = export_vtt(cues) if path.lower().endswith(".vtt") else export_srt(cues)
    with open(path, "w", encoding="utf-8", newline="\n") as f: f.write(text)
    return path

def cues_from_lines(lines, total_duration=None, per_line=2.0, gap=0.1):
    """把台词行均分/按行时长排成字幕轨（学剪映字幕轨/ Manim subcaption 思路）。"""
    lines = [str(x).strip() for x in lines if str(x).strip()]
    if not lines: raise ValueError("至少一行字幕")
    if total_duration:
        per_line = float(total_duration) / len(lines); gap = min(gap, per_line * 0.1)
    cues, t = [], 0.0
    for line in lines:
        cues.append(Cue(t, t + per_line - gap, line)); t += per_line
    return cues

def cue_at(cues, t):
    for c in cues:
        if c.start <= t < c.end: return c
    return None

def draw_subtitle(fb: FrameBuffer, cue, font_size=28):
    """底部半透明字幕条烧录（ASCII 点阵真渲染；中文仍描边框占位，SRT 文件保留原文）。"""
    if cue is None: return fb
    scale = max(1, int(font_size / 7))
    text = cue.text.replace("\n", " ")
    width = sum(6 * scale if ord(ch) < 128 else 8 * scale for ch in text)
    bar_h = 7 * scale + 20
    fb.rect(0, fb.h - bar_h, fb.w, bar_h, (0, 0, 0), 0.72)
    fb.text(max(8, (fb.w - width) // 2), fb.h - bar_h + 10, text, (255, 255, 255), 1.0, font_size)
    return fb

def render_frames_with_subtitles(scene, cues, out_dir, fmt="png"):
    os.makedirs(out_dir, exist_ok=True); paths = []
    for i in range(scene.frame_count):
        t = i / scene.fps
        fb = draw_subtitle(render_frame(scene, t), cue_at(cues, t))
        path = os.path.join(out_dir, f"frame_{i:04d}.{fmt}")
        with open(path, "wb") as f:
            f.write(fb.to_png() if fmt == "png" else fb.to_ppm())
        paths.append(path)
    return paths

# ---------- 音频混入 / GIF 调色板优化 ----------
def build_audio_cmd(exe, frame_dir, out_path, fps=24, audio_path="", volume=1.0,
                    fade_in=0.0, fade_out=0.0, duration=None):
    """构造 ffmpeg 命令：帧序列+音频轨（音量/淡入淡出，学剪映/Motion Canvas 音频轨）。"""
    pattern = os.path.join(frame_dir, "frame_%04d.png")
    cmd = [exe, "-y", "-framerate", str(fps), "-i", pattern]
    filters = []
    if volume != 1.0: filters.append(f"volume={float(volume):.3f}")
    if fade_in > 0: filters.append(f"afade=t=in:st=0:d={float(fade_in):.3f}")
    if fade_out > 0 and duration:
        filters.append(f"afade=t=out:st={max(0.0, duration - fade_out):.3f}:d={float(fade_out):.3f}")
    if audio_path:
        cmd += ["-i", audio_path, "-map", "0:v", "-map", "1:a"]
        if filters: cmd += ["-af", ",".join(filters)]
        cmd += ["-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", out_path]
    return cmd

def compose_with_audio(frame_dir, out_path, fps=24, audio_path="", volume=1.0,
                       fade_in=0.0, fade_out=0.0, duration=None):
    exe = shutil.which("ffmpeg")
    if not exe:
        return {"ok": False, "reason": "未找到 ffmpeg，请先安装 ffmpeg 或直接使用帧序列 PNG/PPM", "output": None}
    if audio_path and not os.path.isfile(audio_path):
        return {"ok": False, "reason": f"音频文件不存在：{audio_path}", "output": None}
    cmd = build_audio_cmd(exe, frame_dir, out_path, fps, audio_path, volume, fade_in, fade_out, duration)
    p = subprocess.run(cmd, capture_output=True, text=True)
    return {"ok": p.returncode == 0,
            "reason": "" if p.returncode == 0 else p.stderr[-2000:],
            "output": out_path if p.returncode == 0 else None}

def build_gif_cmd(exe, frame_dir, out_path, fps=24, gif_fps=12, width=480,
                  max_colors=128, dither="bayer"):
    """GIF 调色板优化：split+palettegen(stats_mode=diff)+paletteuse。
    体积杠杆是 gif_fps/width/max_colors；bayer 抖动比 sierra 更易压缩。"""
    if not 2 <= int(max_colors) <= 256: raise ValueError("max_colors 须在 2..256")
    if dither not in ("bayer", "sierra2_4a", "none"): raise ValueError(f"未知抖动 {dither}")
    pattern = os.path.join(frame_dir, "frame_%04d.png")
    vf = (f"fps={int(gif_fps)},scale={int(width)}:-1:flags=lanczos,split[s0][s1];"
          f"[s0]palettegen=max_colors={int(max_colors)}:stats_mode=diff[p];"
          f"[s1][p]paletteuse=dither={dither}" + (":bayer_scale=5" if dither == "bayer" else ""))
    return [exe, "-y", "-framerate", str(fps), "-i", pattern, "-filter_complex", vf, "-loop", "0", out_path]

def compose_gif(frame_dir, out_path, fps=24, gif_fps=12, width=480, max_colors=128, dither="bayer"):
    exe = shutil.which("ffmpeg")
    if not exe:
        return {"ok": False, "reason": "未找到 ffmpeg，请先安装 ffmpeg 或直接使用帧序列 PNG/PPM", "output": None}
    cmd = build_gif_cmd(exe, frame_dir, out_path, fps, gif_fps, width, max_colors, dither)
    p = subprocess.run(cmd, capture_output=True, text=True)
    return {"ok": p.returncode == 0,
            "reason": "" if p.returncode == 0 else p.stderr[-2000:],
            "output": out_path if p.returncode == 0 else None}

# ---------- 运动模糊 ----------
def render_frame_motion_blur(scene, t, samples=4, shutter=0.5):
    """快门时间内多采样平均，近似运动模糊（samples=1 时等同普通帧）。"""
    if samples < 1: raise ValueError("samples 至少 1")
    if samples == 1: return render_frame(scene, t)
    span = shutter / scene.fps
    acc = None
    for i in range(samples):
        tt = t - span / 2 + span * i / (samples - 1)
        fb = render_frame(scene, max(0.0, tt))
        if acc is None: acc = [int(v) for v in fb.px]
        else:
            for j, v in enumerate(fb.px): acc[j] += v
    out = FrameBuffer(scene.width, scene.height, scene.background)
    out.px[:] = bytes(v // samples for v in acc)
    return out

# ---------- 新模板 ----------
def template_lower_third(title="NAME", subtitle="TITLE", duration=3.0, w=640, h=360):
    """下三分之一人名条（剪映/AE Essential Graphics 常见）：色条+底板滑入、文字淡入、结尾滑出。"""
    s = Scene(w, h, duration, 24, (22, 26, 36), name="lower_third")
    y = h - 110; out_t = max(0.8, duration - 0.5)
    s.add(Element("rect", 0, y, w * 0.52, 76, color=(10, 12, 18), opacity=0.88,
                  tracks={"x": [(0, -w * 0.55, "ease_out_cubic"), (0.55, 0, "linear"),
                                (out_t, 0, "ease_in_cubic"), (duration, -w * 0.55)]}))
    s.add(Element("rect", 0, y, 8, 76, color=(90, 200, 255),
                  tracks={"x": [(0, -w * 0.55, "ease_out_cubic"), (0.55, 0, "linear"),
                                (out_t, 0, "ease_in_cubic"), (duration, -w * 0.55)]}))
    s.add(Element("text", 28, y + 10, 10, 10, text=title, color=(255, 255, 255), font_size=36,
                  tracks={"opacity": [(0.35, 0, "ease_out_quad"), (0.8, 1, "linear"),
                                      (out_t, 1, "linear"), (duration, 0)]}))
    s.add(Element("text", 28, y + 50, 10, 10, text=subtitle, color=(160, 200, 255), font_size=22,
                  tracks={"opacity": [(0.5, 0, "ease_out_quad"), (0.95, 1, "linear"),
                                      (out_t, 1, "linear"), (duration, 0)]}))
    return s

def template_kinetic(text="MAKE IT MOVE", duration=3.0, w=640, h=360):
    """逐词动效字幕（CapCut/Hacktune 逐词字幕思路）：每词弹跳缩放+淡入，stagger 排布。"""
    words = [x for x in str(text).split() if x] or ["HELLO"]
    s = Scene(w, h, duration, 24, (16, 16, 24), name="kinetic")
    per_row = 3
    for i, word in enumerate(words):
        row, col = divmod(i, per_row)
        x = w * (0.14 + col * 0.30); y = h * 0.32 + row * 84
        delay = 0.15 + i * 0.28
        s.add(Element("text", x, y, 10, 10, text=word.upper(), color=(255, 220, 120) if i % 2 else (255, 255, 255),
                      font_size=44,
                      tracks={"opacity": [(delay, 0, "ease_out_quad"), (delay + 0.25, 1)],
                              "scale": [(delay, 0.4, "ease_out_back"), (delay + 0.45, 1.0)],
                              "y": [(delay, y + 26, "ease_out_back"), (delay + 0.45, y)]}))
    return s

def template_kenburns(image_path="", title="", duration=4.0, w=640, h=360):
    """Ken Burns 照片推拉：图片慢缩放+漂移（ease_in_out_sine），标题淡入。"""
    s = Scene(w, h, duration, 24, (12, 12, 16), name="kenburns")
    s.add(Element("image", 0, 0, w, h, color=(60, 70, 90), image_path=image_path,
                  tracks={"scale": [(0, 1.06, "ease_in_out_sine"), (duration, 1.18)],
                          "x": [(0, 0, "ease_in_out_sine"), (duration, -w * 0.05)],
                          "y": [(0, 0, "ease_in_out_sine"), (duration, -h * 0.04)]}))
    if title:
        s.add(Element("rect", 0, h - 72, w, 52, color=(0, 0, 0), opacity=0.55,
                      tracks={"opacity": [(0.4, 0, "ease_out_quad"), (1.0, 0.55)]}))
        s.add(Element("text", w * 0.08, h - 60, 10, 10, text=title, color=(255, 255, 255), font_size=32,
                      tracks={"opacity": [(0.6, 0, "ease_out_quad"), (1.2, 1)]}))
    return s

EXTRA_TEMPLATES = {"lower_third": template_lower_third, "kinetic": template_kinetic,
                   "kenburns": template_kenburns}
def register_templates():
    for name, fn in EXTRA_TEMPLATES.items():
        TEMPLATES.setdefault(name, fn)
    return sorted(EXTRA_TEMPLATES)
