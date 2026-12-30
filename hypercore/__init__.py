"""小狗HyperFrames puppy-hyper：关键帧/缓动/时间轴动效。"""
from .core import VERSION, Scene, Element, Track, make_template, render_frames, EASINGS
from .extras import (register_templates, decode_image_bytes, load_image, TRANSITIONS,
                     blend_frames, render_sequence, Cue, parse_srt, parse_vtt,
                     export_srt, export_vtt, compose_with_audio, compose_gif)
register_templates()
__version__=VERSION
__all__=["VERSION","__version__","Scene","Element","Track","make_template","render_frames","EASINGS","decode_image_bytes","load_image","TRANSITIONS","blend_frames","render_sequence","Cue","parse_srt","parse_vtt","export_srt","export_vtt","compose_with_audio","compose_gif"]
