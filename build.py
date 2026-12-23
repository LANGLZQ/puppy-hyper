#!/usr/bin/env python3
import subprocess, sys
cmd=[sys.executable,"-m","PyInstaller","--noconfirm","--onefile","--windowed","--name","puppy-hyper","--collect-all","hypercore","puppy_hyper.py"]
print("Running:"," ".join(cmd)); raise SystemExit(subprocess.call(cmd))
