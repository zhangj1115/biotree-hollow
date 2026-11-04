"""Local state and versioned datasets; no network access at runtime."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import zipfile

from . import __version__

PROJECT = Path(__file__).resolve().parents[1]


def state_dir(value=None):
    return Path(value or os.environ.get('BIOTREE_HOLLOW_HOME') or Path.home() / '.biotree-hollow').expanduser().resolve()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def dataset_dir():
    explicit = os.environ.get('BIOTREE_HOLLOW_DATA')
    if explicit:
        return Path(explicit).expanduser().resolve()
    current = state_dir() / 'current.json'
    if not current.is_file():
        raise ValueError('程序已安装，知识库未导入。请运行 install.py import-data --archive 数据.zip --sha256 校验文件。')
    return Path(read_json(current)['dataset']).resolve()


def status():
    try:
        path = dataset_dir()
        meta = read_json(path / 'DATASET.json')
        return {'program_version': __version__, 'data_status': 'imported',
                'data_version': meta['data_version'], 'articles': meta['articles'],
                'entries': meta['entries'], 'dataset': str(path)}
    except (ValueError, OSError, KeyError):
        return {'program_version': __version__, 'data_status': 'not_imported',
                'message': '程序已安装，知识库未导入'}


def check_outer_hash(archive, expected):
    if len(expected) == 64 and re.fullmatch('[0-9a-fA-F]{64}', expected):
        wanted = expected.lower()
    else:
        wanted = Path(expected).read_text(encoding='utf-8-sig').split()[0].lower()
    if not re.fullmatch('[0-9a-f]{64}', wanted) or digest(archive) != wanted:
        raise ValueError('ZIP SHA256 校验失败，未导入或修改任何现有数据。')
    return wanted


def safe_relative(name):
    parts = name.split('/')
    if (not name or '\\' in name or any(p in ('', '.', '..') for p in parts)
            or any(re.search(r'[<>:"|?*\x00-\x1f]', p) or p.endswith((' ', '.')) for p in parts)
            or any(p.split('.')[0].upper() in {'CON','PRN','AUX','NUL',
                    *('COM%d' % n for n in range(1,10)), *('LPT%d' % n for n in range(1,10))} for p in parts)):
        raise ValueError('不安全或不兼容 Windows 的包内路径: ' + name)
    return Path(*parts)


def extract_verified(archive, destination, manifest_name):
    """Reject traversal, symlinks, duplicates and unlisted files before extraction."""
    with zipfile.ZipFile(archive) as z:
        names = set()
        folded = set()
        total = 0
        for info in z.infolist():
            if info.is_dir():
                safe_relative(info.filename.rstrip('/'))
                continue
            safe_relative(info.filename)
            if stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError('ZIP 不允许符号链接')
            key = info.filename.casefold()
            if key in folded:
                raise ValueError('ZIP 有重复或大小写冲突路径')
            folded.add(key)
            names.add(info.filename)
            total += info.file_size
        if total > 4 * 1024 ** 3:
            raise ValueError('解压内容超过 4 GiB 限额')
        if manifest_name not in names or z.getinfo(manifest_name).file_size > 8 * 1024 ** 2:
            raise ValueError('缺少有效的发行清单；请下载 Release 附件，不要使用 GitHub Source code.zip')
        manifest = json.loads(z.read(manifest_name).decode('utf-8'))
        hashes = manifest['files']
        if not isinstance(hashes, dict) or set(hashes) != names - {manifest_name}:
            raise ValueError('包内文件与发行清单不一致')
        for name in hashes:
            safe_relative(name)
        for info in z.infolist():
            if info.is_dir():
                continue
            target = destination / safe_relative(info.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as source, target.open('wb') as out:
                shutil.copyfileobj(source, out)
            if info.filename != manifest_name and digest(target) != hashes[info.filename]:
                raise ValueError('包内文件校验失败: ' + info.filename)
    return manifest


def validate_dataset(root):
    from .retrieval import KnowledgeBase
    meta = read_json(root / 'DATASET.json')
    if meta.get('schema_version') != 1 or meta.get('compatible_program_series') != '0.1':
        raise ValueError('数据版本不兼容当前程序')
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?', meta.get('data_version', '')):
        raise ValueError('无效数据版本')
    kb = KnowledgeBase(root)
    try:
        if kb.conn.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise ValueError('数据库完整性检查失败')
        counts = {table: kb.conn.execute('SELECT count(*) FROM ' + table).fetchone()[0]
                  for table in ('articles', 'entries')}
        if any(counts[t] != meta[t] or counts[t] != kb.stats[t] for t in counts):
            raise ValueError('数据条目数与清单不一致')
        paths = set()
        for row in kb.conn.execute('SELECT payload FROM articles'):
            paths.add(json.loads(row[0])['markdown_path'])
        for row in kb.conn.execute('SELECT payload FROM entries'):
            paths.update(json.loads(row[0]).get('image_paths', []))
        for relative in paths:
            safe_relative(relative)
            path = (kb.source / relative).resolve()
            if not path.is_relative_to(kb.source) or not path.is_file():
                raise ValueError('缺少原文或图片: ' + relative)
        return dict(counts, source_files_checked=len(paths), data_version=meta['data_version'])
    finally:
        kb.close()


def import_data(archive, expected, state):
    archive = Path(archive).resolve()
    package_hash = check_outer_hash(archive, expected)
    base = state_dir(state)
    datasets = base / 'datasets'
    datasets.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.import-', dir=datasets) as work:
        stage = Path(work) / 'dataset'
        stage.mkdir()
        meta = extract_verified(archive, stage, 'DATASET.json')
        result = validate_dataset(stage)
        target = datasets / (meta['data_version'] + '-' + package_hash[:12])
        if target.exists():
            old = read_json(target / 'DATASET.json')
            if old != meta or any(not (target / n).is_file() or digest(target / n) != h for n,h in meta['files'].items()):
                raise ValueError('已有同版本数据被修改；请保留并另选安装位置')
        else:
            stage.rename(target)
        current = base / 'current.json'
        if current.exists():
            previous = read_json(current)
            if previous.get('dataset') != str(target):
                write_json(base / 'previous-dataset.json', previous)
        write_json(current, {'dataset': str(target), 'sha256': package_hash, 'data_version':meta['data_version']})
    return dict(result, dataset=str(target), sha256=package_hash)
