#!/usr/bin/env python3
"""入口：无参数开GUI，有参数走CLI。"""
import sys
if __name__=="__main__":
    if len(sys.argv)>1:
        from hypercore.cli import main; raise SystemExit(main(sys.argv[1:]))
    from hypercore.gui import main; raise SystemExit(main())
