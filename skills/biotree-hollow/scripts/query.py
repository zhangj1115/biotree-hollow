#!/usr/bin/env python3
"""CLI fallback for a skill installed outside the program folder."""
import json
import os
from pathlib import Path
import subprocess
import sys

skill = Path(__file__).resolve().parents[1]
location = skill / 'references/location.json'
if location.is_file():
    info = json.loads(location.read_text(encoding='utf-8'))
    project = Path(info['project'])
    python = info.get('python', sys.executable)
    os.environ['BIOTREE_HOLLOW_HOME'] = info['state']
else:
    project = Path(os.environ.get('BIOTREE_HOLLOW_PROJECT', str(skill.parents[1])))
    python = sys.executable
if not (project/'kb.py').is_file():
    sys.exit('Skill 已安装但找不到程序，请先按仓库 README 安装程序并导入数据。')
sys.exit(subprocess.call([python, '-X', 'utf8', str(project/'kb.py')] + sys.argv[1:]))
