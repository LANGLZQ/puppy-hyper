import os, struct, sys, tempfile, unittest, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from hypercore.core import Element, FrameBuffer, Scene, render_frame, template_title
from hypercore import extras as ex

def make_png(w, h, rows_rgba, ctype=6, depth=8, plte=None, trns=None, filters=None):
    """测试用 PNG 编码器：可指定每行滤波，验证解码器反滤波。"""
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw_rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            px = rows_rgba[y][x]
            if ctype == 6: row += bytes(px)
            elif ctype == 2: row += bytes(px[:3])
            elif ctype == 0: row += bytes([px[0]])
            elif ctype == 4: row += bytes([px[0], px[3]])
            elif ctype == 3: row += bytes([px])  # px 为索引
        raw_rows.append(bytes(row))
    filters = filters or [0] * h
    out = bytearray(); prev = bytes(len(raw_rows[0]))
    for y, row in enumerate(raw_rows):
        f = filters[y]; enc = bytearray(len(row))
        for i, v in enumerate(row):
            a = row[i - ch] if i >= ch else 0
            b = prev[i]; c = prev[i - ch] if i >= ch else 0
            pred = {0: 0, 1: a, 2: b, 3: (a + b) // 2, 4: ex._paeth(a, b, c)}[f]
            enc[i] = (v - pred) & 0xFF
        out += bytes([f]) + enc; prev = row
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, ctype, 0, 0, 0))
    if plte: data += chunk(b"PLTE", plte)
    if trns: data += chunk(b"tRNS", trns)
    return data + chunk(b"IDAT", zlib.compress(bytes(out))) + chunk(b"IEND", b"")

class TestImageDecode(unittest.TestCase):
    def test_png_rgba_all_filters(self):
        px = [[(255, 0, 0, 255), (0, 255, 0, 128), (0, 0, 255, 255)],
              [(10, 20, 30, 255), (40, 50, 60, 255), (70, 80, 90, 0)],
              [(1, 2, 3, 255), (4, 5, 6, 255), (7, 8, 9, 255)],
              [(200, 100, 50, 255), (25, 75, 125, 255), (0, 0, 0, 255)],
              [(9, 9, 9, 255), (8, 8, 8, 255), (7, 7, 7, 255)]]
        img = ex.decode_png(make_png(3, 5, px, filters=[0, 1, 2, 3, 4]))
        self.assertEqual((img.width, img.height), (3, 5))
        for y in range(5):
            for x in range(3):
                self.assertEqual(img.pixel(x, y), px[y][x])
    def test_png_rgb_gray_palette(self):
        img = ex.decode_png(make_png(2, 1, [[(9, 8, 7, 255), (6, 5, 4, 255)]], ctype=2))
        self.assertEqual(img.pixel(0, 0), (9, 8, 7, 255))
        img = ex.decode_png(make_png(1, 1, [[(77, 0, 0, 255)]], ctype=0))
        self.assertEqual(img.pixel(0, 0), (77, 77, 77, 255))
        img = ex.decode_png(make_png(2, 1, [[0, 1]], ctype=3,
                                     plte=bytes([255, 0, 0, 0, 0, 255]), trns=bytes([128])))
        self.assertEqual(img.pixel(0, 0), (255, 0, 0, 128))
        self.assertEqual(img.pixel(1, 0), (0, 0, 255, 255))
    def test_png_rejects(self):
        with self.assertRaises(ValueError): ex.decode_png(b"not png")
        with self.assertRaises(ValueError): ex.decode_image_bytes(b"\xff\xd8\xff\xe0jpeg")
    def test_ppm_and_bmp(self):
        img = ex.decode_ppm(b"P6\n# comment\n2 1\n255\n" + bytes([255, 0, 0, 0, 255, 0]))
        self.assertEqual(img.pixel(1, 0), (0, 255, 0, 255))
        img = ex.decode_ppm(b"P3 1 1 100 100 50 0")
        self.assertEqual(img.pixel(0, 0), (255, 127, 0, 255))
        # 1x1 24位 BMP（底朝上，行填充4字节）
        bmp = bytearray(58); bmp[:2] = b"BM"
        struct.pack_into("<I", bmp, 10, 54); struct.pack_into("<I", bmp, 14, 40)
        struct.pack_into("<ii", bmp, 18, 1, 1); struct.pack_into("<HH", bmp, 26, 1, 24)
        bmp[54:57] = bytes([30, 20, 10])  # BGR
        self.assertEqual(ex.decode_bmp(bytes(bmp)).pixel(0, 0), (10, 20, 30, 255))
    def test_image_element_real_blit(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "pic.png")
            with open(p, "wb") as f:
                f.write(make_png(2, 2, [[(255, 0, 0, 255)] * 2, [(255, 0, 0, 255)] * 2]))
            s = Scene(40, 40, 1, 24, (0, 0, 0),
                      [Element("image", 0, 0, 40, 40, image_path=p)])
            fb = render_frame(s, 0)
            self.assertEqual(tuple(fb.px[0:3]), (255, 0, 0))  # 真贴图非占位斜线
            s2 = Scene(40, 40, 1, 24, (0, 0, 0),
                       [Element("image", 0, 0, 40, 40, color=(1, 2, 3), image_path=os.path.join(d, "no.png"))])
            fb2=render_frame(s2, 0); i=(5*40+20)*3
            self.assertEqual(tuple(fb2.px[i:i+3]), (1, 2, 3))  # 缺图回退占位底色（避开斜线）不崩

class TestTransitions(unittest.TestCase):
    def _fb(self, color):
        fb = FrameBuffer(10, 10, color); return fb
    def test_blend_kinds(self):
        a, b = self._fb((0, 0, 0)), self._fb((200, 200, 200))
        self.assertEqual(ex.blend_frames(a, b, "crossfade", 0.5).px[0], 100)
        self.assertEqual(ex.blend_frames(a, b, "fadeblack", 0.25).px[0], 0)
        self.assertEqual(ex.blend_frames(a, b, "fadewhite", 0.5).px[0], 255)
        wipe = ex.blend_frames(a, b, "wipeleft", 0.5)
        self.assertEqual(wipe.px[0], 200); self.assertEqual(wipe.px[(0 * 10 + 9) * 3], 0)
        slide = ex.blend_frames(a, b, "slideleft", 0.5)
        self.assertEqual(slide.px[(0 * 10 + 9) * 3], 200)
        with self.assertRaises(ValueError): ex.blend_frames(a, b, "nope", 0.5)
    def test_sequence(self):
        scenes = [template_title(title="AAA", duration=2), template_title(title="BBB", duration=2)]
        self.assertAlmostEqual(ex.sequence_duration(scenes, 0.5), 3.5)
        mid = ex.sequence_frame(scenes, 1.75, "crossfade", 0.5)
        self.assertEqual((mid.w, mid.h), (640, 360))
        with tempfile.TemporaryDirectory() as d:
            paths = ex.render_sequence([template_title(duration=0.5), template_title(duration=0.5)],
                                       d, "wipeleft", 0.25)
            self.assertEqual(len(paths), 18)  # (0.5+0.5-0.25)*24
        with self.assertRaises(ValueError):
            ex.sequence_duration([Scene(100, 100, 1), Scene(200, 100, 1)], 0.2)

class TestSubtitles(unittest.TestCase):
    def test_srt_vtt_roundtrip_chinese(self):
        cues = ex.cues_from_lines(["第一句 hello", "第二句"], total_duration=4)
        srt = ex.export_srt(cues)
        self.assertIn("00:00:00,000 -->", srt); self.assertIn("第一句", srt)
        back = ex.parse_srt(srt)
        self.assertEqual(len(back), 2); self.assertEqual(back[1].text, "第二句")
        vtt = ex.export_vtt(cues)
        self.assertTrue(vtt.startswith("WEBVTT")); self.assertIn("00:00:00.000 -->", vtt)
        self.assertEqual(len(ex.parse_vtt(vtt)), 2)
        with self.assertRaises(ValueError): ex.parse_vtt(srt)
    def test_cue_at_and_burn(self):
        cues = [ex.Cue(0, 1, "HELLO"), ex.Cue(1, 2, "WORLD")]
        self.assertEqual(ex.cue_at(cues, 1.5).text, "WORLD")
        self.assertIsNone(ex.cue_at(cues, 5))
        fb = FrameBuffer(320, 180, (30, 30, 30))
        before = bytes(fb.px); ex.draw_subtitle(fb, cues[0])
        self.assertNotEqual(bytes(fb.px), before)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.srt"); ex.save_subtitles(cues, p)
            self.assertEqual(len(ex.load_subtitles(p)), 2)
            paths = ex.render_frames_with_subtitles(template_title(duration=0.25), cues, d)
            self.assertEqual(len(paths), 6)

class TestCompose(unittest.TestCase):
    def test_audio_cmd_build(self):
        cmd = ex.build_audio_cmd("ffmpeg", "frames", "out.mp4", 24, "bgm.mp3",
                                 volume=0.5, fade_in=0.5, fade_out=1.0, duration=3)
        joined = " ".join(cmd)
        self.assertIn("bgm.mp3", joined); self.assertIn("volume=0.500", joined)
        self.assertIn("afade=t=in", joined); self.assertIn("afade=t=out:st=2.000", joined)
        self.assertIn("-shortest", cmd)
    def test_gif_cmd_palette(self):
        cmd = ex.build_gif_cmd("ffmpeg", "frames", "out.gif", 24, gif_fps=10, width=320, max_colors=64)
        joined = " ".join(cmd)
        self.assertIn("palettegen=max_colors=64:stats_mode=diff", joined)
        self.assertIn("paletteuse=dither=bayer", joined); self.assertIn("fps=10", joined)
        with self.assertRaises(ValueError): ex.build_gif_cmd("ffmpeg", "f", "o.gif", max_colors=999)
    def test_compose_honest_without_ffmpeg_or_audio(self):
        with tempfile.TemporaryDirectory() as d:
            res = ex.compose_with_audio(d, os.path.join(d, "o.mp4"), 24, os.path.join(d, "no.mp3"))
            self.assertFalse(res["ok"])  # 无ffmpeg或音频缺失都诚实失败
            res2 = ex.compose_gif(d, os.path.join(d, "o.gif"))
            if not __import__("shutil").which("ffmpeg"):
                self.assertFalse(res2["ok"]); self.assertIn("ffmpeg", res2["reason"])

class TestTemplatesBlurCli(unittest.TestCase):
    def test_new_templates(self):
        ex.register_templates()
        for name, kw in [("lower_third", {}), ("kinetic", {"text": "A B C"}), ("kenburns", {"title": "HI"})]:
            from hypercore.core import make_template
            s = make_template(name, **kw)
            self.assertGreater(len(s.elements), 0)
            self.assertNotEqual(bytes(render_frame(s, 0).px), bytes(render_frame(s, 1.5).px), name)
    def test_motion_blur(self):
        s = Scene(120, 40, 2, 24, (0, 0, 0),
                  [Element("rect", 0, 10, 20, 20, color=(255, 255, 255),
                           tracks={"x": [(0, 0, "linear"), (2, 100)]})])
        sharp = render_frame(s, 1.0); blurred = ex.render_frame_motion_blur(s, 1.0, samples=5)
        self.assertNotEqual(bytes(sharp.px), bytes(blurred.px))
        self.assertEqual(bytes(ex.render_frame_motion_blur(s, 1.0, samples=1).px), bytes(sharp.px))
    def test_cli_new_commands(self):
        from hypercore.cli import main
        self.assertEqual(main(["transitions"]), 0)
        with tempfile.TemporaryDirectory() as d:
            srt = os.path.join(d, "s.srt")
            self.assertEqual(main(["subtitles", "--lines", "HELLO|WORLD", "--duration", "2", "--out", srt]), 0)
            self.assertTrue(os.path.getsize(srt) > 0)
            out = os.path.join(d, "seq")
            self.assertEqual(main(["sequence", "--templates", "title,subtitle", "--duration", "0.5",
                                   "--transition", "crossfade", "--out", out]), 0)
            self.assertTrue(os.listdir(out))
            out2 = os.path.join(d, "kb")
            self.assertEqual(main(["render", "--template", "kenburns", "--title", "HI",
                                   "--duration", "0.25", "--subtitle-file", srt, "--out", out2]), 0)
            self.assertEqual(len(os.listdir(out2)), 6)

if __name__ == "__main__":
    unittest.main()
