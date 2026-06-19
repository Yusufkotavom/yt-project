#!/usr/bin/env python3
import sys
from _bootstrap import ensure_src_path
ensure_src_path()
from yt_project.cli import main

if __name__ == '__main__':
    raise SystemExit(main(['footage', 'add', *sys.argv[1:]]))
