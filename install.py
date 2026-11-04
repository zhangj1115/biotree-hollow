#!/usr/bin/env python3
"""biotree-hollow installer. Standard library only; Python 3.9+, SQLite FTS5."""
import argparse
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

from bioqa import __version__
from bioqa.encoding import configure_utf8_streams
from bioqa.storage import PROJECT, check_outer_hash, extract_verified, import_data, read_json, state_dir, status, write_json
from bioqa.clients import CLIENTS, backup, configure, uninstall


def preflight():
    if sys.version_info < (3,9):
        raise ValueError('需要 Python 3.9+；推荐 Python 3.12。请阅读 docs/INSTALL.md。')
    with sqlite3.connect(':memory:') as conn:
        conn.execute('CREATE VIRTUAL TABLE probe USING fts5(text)')


def update(archive, expected, state):
    check_outer_hash(archive, expected)
    if state.is_relative_to(PROJECT):
        raise ValueError('更新时状态目录必须位于程序目录之外')
    if (PROJECT / '.git').exists():
        raise ValueError('当前是 Git 工作目录；请下载新发行包到新目录，再运行 install 重新配置。')
    with tempfile.TemporaryDirectory(prefix='.biotree-update-',dir=PROJECT.parent) as temp:
        unpack = Path(temp) / 'new'
        unpack.mkdir()
        manifest = extract_verified(archive, unpack, 'RELEASE_MANIFEST.json')
        if manifest.get('name') != 'biotree-hollow' or manifest.get('package_schema') != 1:
            raise ValueError('不是兼容的 biotree-hollow 程序包')
        if any(n.startswith(('data/','sources/','.git/')) for n in manifest['files']):
            raise ValueError('程序更新包不可包含数据或 Git 目录')
        old_manifest = read_json(PROJECT / 'RELEASE_MANIFEST.json')
        staged = Path(temp) / 'staged'
        shutil.copytree(PROJECT, staged, ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        for name in set(old_manifest['files']) - set(manifest['files']):
            (staged / name).unlink(missing_ok=True)
        shutil.copytree(unpack, staged, dirs_exist_ok=True)
        # Check the new program before replacing working files; data is stored separately.
        subprocess.run([sys.executable,'-X','utf8',str(staged/'install.py'),'--version'],check=True,capture_output=True)
        saved = backup(PROJECT, state)
        try:
            for name in set(old_manifest['files']) - set(manifest['files']):
                (PROJECT / name).unlink(missing_ok=True)
            shutil.copytree(staged, PROJECT, dirs_exist_ok=True)
            for cache in PROJECT.rglob('__pycache__'):
                shutil.rmtree(cache)
        except Exception:
            shutil.copytree(saved, PROJECT, dirs_exist_ok=True)
            raise
    return {'program_version':manifest['version'],'backup':str(saved),'data':'preserved',
            'next':'重新运行 install --client 原客户端，刷新 Skill 和连接配置。'}


def migrate(legacy, state):
    """Only disable an explicitly selected old skill. Preserve old data and MCP."""
    legacy = Path(legacy).expanduser().resolve()
    if legacy.name != 'bio-beginner-qa' or not (legacy/'SKILL.md').is_file():
        raise ValueError('请指定旧 bio-beginner-qa Skill 文件夹')
    text = (legacy/'SKILL.md').read_text(encoding='utf-8')
    if 'search_bio_qa' not in text:
        raise ValueError('不是可识别的旧版 Skill，未修改')
    saved = backup(legacy,state)
    shutil.rmtree(legacy)
    return {'old_skill_backup':str(saved),'old_data':'preserved',
            'next':'新版本验证成功后，可在旧客户端移除 bio-beginner-kb MCP；不会自动删除原资料。'}


def main():
    configure_utf8_streams()
    parser = argparse.ArgumentParser(description='biotree-hollow 安装、导入、自检、更新与卸载')
    parser.add_argument('--version',action='version',version=__version__)
    sub = parser.add_subparsers(dest='action',required=True)
    setup = sub.add_parser('install',help='配置选定客户端，可同时导入数据')
    setup.add_argument('--client',choices=CLIENTS,required=True)
    setup.add_argument('--configure-only',action='store_true',help='仅生成配置和技能包，不修改客户端')
    setup.add_argument('--replace-existing',action='store_true',help='备份后替换同名配置或 Skill')
    setup.add_argument('--skill-dir',type=Path,help='指定 Skill 父目录')
    setup.add_argument('--mcp-config',type=Path,help='明确指定 MCP JSON 配置文件')
    setup.add_argument('--workspace',type=Path,help='Cursor 规则安装到此项目')
    setup.add_argument('--archive',type=Path)
    setup.add_argument('--sha256')
    imp = sub.add_parser('import-data')
    imp.add_argument('--archive',type=Path,required=True)
    imp.add_argument('--sha256',required=True,help='可信 SHA256 文件路径或 64 位摘要')
    sub.add_parser('check')
    sub.add_parser('status')
    remove = sub.add_parser('uninstall')
    remove.add_argument('--client',choices=CLIENTS,required=True)
    upgrade = sub.add_parser('update')
    upgrade.add_argument('--archive',type=Path,required=True)
    upgrade.add_argument('--sha256',required=True)
    old = sub.add_parser('migrate-legacy')
    old.add_argument('--skill-path',type=Path,required=True)
    for child in sub.choices.values():
        child.add_argument('--state-dir',type=Path,help='默认 ~/.biotree-hollow；测试可使用隔离目录')
    args = parser.parse_args()
    state = state_dir(args.state_dir)
    os.environ['BIOTREE_HOLLOW_HOME'] = str(state)
    preflight()
    if args.action == 'install':
        if bool(args.archive) != bool(args.sha256):
            raise ValueError('--archive 和 --sha256 必须同时提供')
        result = {'program_version':__version__}
        if args.archive:
            result['import'] = import_data(args.archive,args.sha256,state)
        result['client'] = configure(args.client,state,not args.configure_only,args.replace_existing,
                                     args.skill_dir,args.mcp_config,args.workspace)
        result['data'] = status()
        result['next'] = '按 docs/CLIENTS.md 完成导入/启用后，新开聊天做实际工具调用；运行 install.py check 做独立自检。'
        write_json(state/'reports'/('install-'+args.client+'.json'),result)
    elif args.action == 'import-data':
        result = import_data(args.archive,args.sha256,state)
    elif args.action == 'check':
        from bioqa.diagnostics import check
        result = check(state)
    elif args.action == 'uninstall':
        result = uninstall(args.client,state)
    elif args.action == 'update':
        result = update(args.archive,args.sha256,state)
    elif args.action == 'migrate-legacy':
        result = migrate(args.skill_path,state)
    else:
        result = status()
    import json
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError,OSError,KeyError,sqlite3.Error,subprocess.SubprocessError,zipfile.BadZipFile) as error:
        print('安装未完成：'+str(error),file=sys.stderr)
        sys.exit(2)
