"""Entirely synthetic corpus. No source articles or real screenshots."""
import base64
import collections
import json
from pathlib import Path
import sqlite3

from bioqa.text import terms
from bioqa.storage import write_json
from scripts.package import finish


def make_dataset(root):
    (root/'data').mkdir(parents=True)
    (root/'sources/demo').mkdir(parents=True)
    body='# 测试细胞矩阵\n\n合成案例：矩阵 TEST_MATRIX 的列名需要唯一。\n\n![合成像素](pixel.png)\n'
    (root/'sources/demo/article.md').write_text(body,encoding='utf-8')
    (root/'sources/demo/pixel.png').write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1EAAAAASUVORK5CYII='))
    payload={'entry_id':'demo:m:1','article_id':'demo','title':'测试细胞矩阵 TEST_MATRIX',
        'section':'合成案例','source_url':'https://example.org/synthetic','published_at':'2026-01-01',
        'markdown_path':'demo/article.md','line_start':1,'line_end':5,'image_paths':['demo/pixel.png'],
        'tags':['test'],'version_mentions':[],'review_flags':[],'kind':'markdown','content_class':'technical'}
    db=sqlite3.connect(root/'data/kb.sqlite3')
    db.executescript('''CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
    CREATE TABLE articles(article_id TEXT PRIMARY KEY,payload TEXT,markdown TEXT);
    CREATE TABLE entries(rowid INTEGER PRIMARY KEY,entry_id TEXT,article_id TEXT,kind TEXT,content_class TEXT,body TEXT,payload TEXT);
    CREATE VIRTUAL TABLE entries_fts USING fts5(title,section,body);
    CREATE TABLE term_stats(term TEXT PRIMARY KEY,df INTEGER);''')
    stats={'version':'0.1.0','source_root':'sources','articles':1,'entries':1,'retrieval':'synthetic FTS5'}
    db.execute('INSERT INTO metadata VALUES(?,?)',('stats',json.dumps(stats)))
    db.execute('INSERT INTO articles VALUES(?,?,?)',('demo',json.dumps(payload),body))
    db.execute('INSERT INTO entries VALUES(?,?,?,?,?,?,?)',(1,'demo:m:1','demo','markdown','technical',body,json.dumps(payload)))
    fields=[terms(payload['title']),terms(payload['section']),terms(body)]
    db.execute('INSERT INTO entries_fts(rowid,title,section,body) VALUES(?,?,?,?)',(1,*(' '.join(sorted(x)) for x in fields)))
    db.executemany('INSERT INTO term_stats VALUES(?,?)',[(t,1) for t in set.union(*fields)])
    db.commit();db.close()
    write_json(root/'DATASET.json',{'data_version':'0.1.0','schema_version':1,'compatible_program_series':'0.1','articles':1,'entries':1})


def pack(root,zip_path):
    meta=json.loads((root/'DATASET.json').read_text(encoding='utf-8'))
    return finish(root,zip_path,'DATASET.json',meta)
