import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__),".."))
from hypercore.core import *
class TestHyper(unittest.TestCase):
    def test_easings_endpoints(self):
        for name in EASINGS:
            self.assertAlmostEqual(apply_easing(name,0),0,places=5,msg=name)
            self.assertAlmostEqual(apply_easing(name,1),1,places=5,msg=name)
    def test_easing_shape(self):
        self.assertLess(apply_easing("ease_in_cubic",0.5),0.5)
        self.assertGreater(apply_easing("ease_out_cubic",0.5),0.5)
        self.assertGreater(apply_easing("ease_out_back",0.7),1.0)  # 过冲
    def test_unknown_easing(self):
        with self.assertRaises(ValueError): apply_easing("nope",0.5)
    def test_track_interpolation(self):
        tr=Track([(0,0,"linear"),(2,100)])
        self.assertEqual(tr.value_at(-1),0); self.assertEqual(tr.value_at(1),50); self.assertEqual(tr.value_at(9),100)
    def test_track_eased(self):
        tr=Track([(0,0,"ease_out_cubic"),(1,100)])
        self.assertGreater(tr.value_at(0.5),50)
    def test_element_state(self):
        e=Element("rect",x=0,tracks={"x":[(0,0,"linear"),(1,50)],"opacity":[(0,0,"linear"),(1,1)]})
        s=e.state_at(0.5); self.assertEqual(s["x"],25); self.assertEqual(s["opacity"],0.5)
    def test_scene_frame_count(self):
        self.assertEqual(Scene(duration=3,fps=24).frame_count,72)
    def test_templates(self):
        for name in TEMPLATES:
            s=make_template(name); self.assertGreater(len(s.elements),0); self.assertGreater(s.frame_count,0)
    def test_databar_stagger(self):
        s=template_databar(values=[0.5,1.0])
        bars=[e for e in s.elements if e.kind=="bar"]
        self.assertLess(bars[0].state_at(0.3)["w"],bars[0].state_at(2)["w"])
    def test_render_frame_changes(self):
        s=template_title(duration=2)
        a=render_frame(s,0).px; b=render_frame(s,1.5).px
        self.assertNotEqual(bytes(a),bytes(b))
    def test_png_and_ppm(self):
        fb=render_frame(template_title(),1.0)
        self.assertTrue(fb.to_png().startswith(b"\x89PNG"))
        self.assertTrue(fb.to_ppm().startswith(b"P6"))
    def test_render_frames_files(self):
        with tempfile.TemporaryDirectory() as d:
            paths=render_frames(template_title(duration=0.5),d)
            self.assertEqual(len(paths),12); self.assertTrue(os.path.getsize(paths[0])>100)
    def test_scene_json_roundtrip(self):
        s=template_databar()
        with tempfile.TemporaryDirectory() as d:
            p=os.path.join(d,"s.json"); s.save_json(p); s2=Scene.load_json(p)
            self.assertEqual(s2.name,"databar"); self.assertEqual(len(s2.elements),len(s.elements))
    def test_batch(self):
        with tempfile.TemporaryDirectory() as d:
            res=render_batch("title",[{"title":"AAA","duration":0.25},{"title":"BBB","duration":0.25}],d)
            self.assertEqual(len(res),2); self.assertTrue(all(r["frames"]==6 for r in res))
    def test_compose_honest(self):
        with tempfile.TemporaryDirectory() as d:
            render_frames(template_title(duration=0.25),d)
            res=compose_video(d,os.path.join(d,"out.mp4"),24)
            if ffmpeg_available(): self.assertTrue(res["ok"],res["reason"])
            else: self.assertFalse(res["ok"]); self.assertIn("ffmpeg",res["reason"])
    def test_text_render_pixels(self):
        fb=FrameBuffer(200,60,(0,0,0)); fb.text(0,0,"HI",(255,255,255),1,35)
        self.assertTrue(any(fb.px))
    def test_cli(self):
        from hypercore.cli import main
        self.assertEqual(main(["templates"]),0); self.assertEqual(main(["easings"]),0)
        self.assertEqual(main(["info","--template","title"]),0)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(main(["demo","--out",d]),0)
            self.assertTrue(os.listdir(d))
    def test_gui_import(self):
        import hypercore.gui as g; self.assertTrue(callable(g.main))
if __name__=="__main__": unittest.main()
