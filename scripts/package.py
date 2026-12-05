#!/usr/bin/env python3
"""Build allowlisted program archives and separately distributed corpus archives."""
import argparse
import collections
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bioqa import __version__
from bioqa.storage import digest, read_json, write_json, safe_relative
from bioqa.text import terms

PUBLIC_DIRS = ('bioqa','config','skills','scripts','tests','docs','prompts','.github')
PUBLIC_FILES = ('README.md','CHANGELOG.md','SOURCE_NOTES.md','LICENSE','kb.py','install.py','install.ps1','install.sh','.gitignore')
SENSITIVE = {'key','pass_ticket','uin','exportkey','sessionid','wxtoken','access_token','token','auth','authorization'}
URL = re.compile(r'(?:https?://|(?<![\w/])/mp/)[^\s<>"\x27)]+')


def clean_url(match):
    text = match.group(0)
    try:
        value = urlsplit(html.unescape(text))
        query = parse_qsl(value.query,keep_blank_values=True)
        if value.hostname == 'mp.weixin.qq.com' and value.path in ('/s','/mp/appmsgalbum'):
            keep = {'__biz','mid','idx','sn'} if value.path == '/s' else {'__biz','album_id','action'}
            query = [(k,v) for k,v in query if k in keep]
        else:
            query = [(k,v) for k,v in query if k.lower() not in SENSITIVE]
        return urlunsplit((value.scheme,value.netloc,value.path,urlencode(query),value.fragment))
    except ValueError:
        return text


def sanitize(text):
    return URL.sub(clean_url,text)


def sanitize_tree(value):
    if isinstance(value, str):
        return sanitize(value)
    if isinstance(value, list):
        return [sanitize_tree(v) for v in value]
    if isinstance(value, dict):
        return {k:sanitize_tree(v) for k,v in value.items()}
    return value


def finish(directory, output, meta_name, metadata):
    files = {}
    for path in sorted(directory.rglob('*')):
        if path.is_file() and path.name != meta_name:
            relative = path.relative_to(directory).as_posix()
            safe_relative(relative)
            files[relative] = digest(path)
    write_json(directory/meta_name,dict(metadata,files=files))
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(directory.rglob('*')):
            if path.is_file():
                z.write(path,path.relative_to(directory).as_posix())
    checksum = digest(output)
    output.with_suffix(output.suffix+'.sha256').write_text(checksum+'  '+output.name+'\n',encoding='utf-8')
    return {'archive':str(output),'sha256':checksum,'bytes':output.stat().st_size,'files':len(files)+1}


def program(output):
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in PUBLIC_FILES:
            shutil.copy2(ROOT/name,stage/name)
        for name in PUBLIC_DIRS:
            shutil.copytree(ROOT/name,stage/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.DS_Store','*.local.*'))
        # Refuse private corpus files even if accidentally placed under an allowed directory.
        for path in stage.rglob('*'):
            if path.is_file() and (path.suffix.lower() in ('.sqlite3','.sqlite','.db','.jsonl') or path.stat().st_size > 2*1024**2):
                raise ValueError('Public package contains unexpected data: '+path.relative_to(stage).as_posix())
        return finish(stage,output,'RELEASE_MANIFEST.json',{'name':'biotree-hollow','version':__version__,'package_schema':1})


def corpus(project,output,public=False):
    project = Path(project).resolve()
    old = sqlite3.connect((project/'data/kb.sqlite3').as_uri()+'?mode=ro',uri=True)
    stats = json.loads(old.execute("SELECT value FROM metadata WHERE key='stats'").fetchone()[0])
    source = (project/stats['source_root']).resolve()
    with tempfile.TemporaryDirectory(prefix='biotree-data-') as tmp:
        stage = Path(tmp)
        (stage/'data').mkdir()
        new = sqlite3.connect(stage/'data/kb.sqlite3')
        old.backup(new)
        mapping = {}
        docs = []
        for article_id,payload,markdown in old.execute('SELECT article_id,payload,markdown FROM articles'):
            p = json.loads(payload)
            folder = (source/p['markdown_path']).parent
            dest = stage/'sources'/article_id
            dest.mkdir(parents=True)
            for path in sorted(folder.rglob('*')):
                if not path.is_file() or path.name == '.DS_Store':
                    continue
                name = Path('article.md') if path == source/p['markdown_path'] else path.relative_to(folder)
                target = dest/name
                target.parent.mkdir(parents=True,exist_ok=True)
                mapping[path.relative_to(source).as_posix()] = (Path(article_id)/name).as_posix()
                if path.suffix.lower() == '.json':
                    write_json(target,sanitize_tree(read_json(path)))
                elif path.suffix.lower() in ('.md','.html','.txt'):
                    target.write_text(sanitize(path.read_text(encoding='utf-8')),encoding='utf-8')
                else:
                    shutil.copy2(path,target)
            p['markdown_path'] = mapping[p['markdown_path']]
            p['source_url'] = sanitize(p['source_url'])
            p['sha256'] = digest(stage/'sources'/p['markdown_path'])
            clean = sanitize(markdown)
            assert clean == (stage/'sources'/p['markdown_path']).read_text(encoding='utf-8')
            new.execute('UPDATE articles SET payload=?,markdown=? WHERE article_id=?',(json.dumps(p,ensure_ascii=False),clean,article_id))
            docs.append(p)
        dfs = collections.Counter()
        for rowid,raw,body in old.execute('SELECT rowid,payload,body FROM entries'):
            p = sanitize_tree(json.loads(raw))
            p['markdown_path'] = mapping[p['markdown_path']]
            p['image_paths'] = [mapping[i] for i in p['image_paths']]
            clean = sanitize(body)
            new.execute('UPDATE entries SET payload=?,body=? WHERE rowid=?',(json.dumps(p,ensure_ascii=False),clean,rowid))
            fields = [terms(p['title']),terms(p['section']),terms(clean)]
            new.execute('UPDATE entries_fts SET title=?,section=?,body=? WHERE rowid=?',(*(' '.join(sorted(t)) for t in fields),rowid))
            dfs.update(set.union(*fields))
        new.execute('DELETE FROM term_stats')
        new.executemany('INSERT INTO term_stats VALUES(?,?)',dfs.items())
        stats.update(version=__version__,data_version=__version__,source_root='sources')
        new.execute("UPDATE metadata SET value=? WHERE key='stats'",(json.dumps(stats,ensure_ascii=False),))
        new.commit()
        new.execute('VACUUM')
        new.close()
        old.close()
        write_json(stage/'data/build_report.json',stats)
        write_json(stage/'sources/catalog.json',docs)
        # Preserve original OCR output for maintenance; recipients use the ready index.
        if (project/'data/ocr_cache').exists():
            for path in sorted((project/'data/ocr_cache').glob('*.json')):
                target = stage/'data/ocr_cache'/path.name
                target.parent.mkdir(parents=True,exist_ok=True)
                write_json(target,sanitize_tree(read_json(path)))
        shutil.copy2(ROOT/'SOURCE_NOTES.md',stage/'SOURCE_NOTES.md')
        meta = {'name':'biotree-hollow-data','data_version':__version__,'schema_version':1,
                'compatible_program_series':'0.1','articles':stats['articles'],'entries':stats['entries'],
                'rights':'third_party_sources_not_covered_by_program_license','public_distribution':public}
        return finish(stage,output,'DATASET.json',meta)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('kind',choices=['program','data','private-data'])
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--source-project',type=Path)
    args=parser.parse_args()
    if args.kind in ('data','private-data') and not args.source_project:
        parser.error('--source-project is required')
    print(json.dumps(program(args.output) if args.kind=='program' else corpus(args.source_project,args.output,public=args.kind=='data'),ensure_ascii=False,indent=2))
