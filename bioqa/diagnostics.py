"""Portable self-test of the real server process, independent of Agent UI."""
import base64
import json
import os
import platform
import subprocess
import sys

from . import __version__
from .retrieval import KnowledgeBase
from .storage import PROJECT, dataset_dir, state_dir, status, validate_dataset, write_json


def rpc(messages):
    result = subprocess.run([sys.executable, '-X', 'utf8', str(PROJECT / 'kb.py'), 'mcp'],
                            input=''.join(json.dumps(m, ensure_ascii=False)+'\n' for m in messages).encode('utf-8'),
                            capture_output=True, timeout=90, check=True)
    return {row['id']:row for row in map(json.loads, result.stdout.decode('utf-8').splitlines())}


def check(state=None):
    state = state_dir(state)
    os.environ['BIOTREE_HOLLOW_HOME'] = str(state)
    report = dict(status(), platform=platform.platform(), python=platform.python_version(),
                  agent_connection='not_verified', note='独立进程自检不证明当前 Agent 已连接。')
    messages = [
        {'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'biotree-self-test','version':__version__}}},
        {'jsonrpc':'2.0','method':'notifications/initialized'},
        {'jsonrpc':'2.0','id':2,'method':'tools/list'},
        {'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'get_bio_kb_status','arguments':{}}},
    ]
    if report['data_status'] != 'imported':
        answers = rpc(messages)
        assert len(answers[2]['result']['tools']) == 6
        assert json.loads(answers[3]['result']['content'][0]['text'])['data_status'] == 'not_imported'
        report.update(independent_search='not_tested_missing_data', protocol='passed')
    else:
        report['integrity'] = validate_dataset(dataset_dir())
        kb = KnowledgeBase()
        try:
            entry_id, raw = kb.conn.execute("SELECT entry_id,payload FROM entries LIMIT 1").fetchone()
            payload = json.loads(raw)
            images = [(r[0], json.loads(r[1])) for r in kb.conn.execute('SELECT entry_id,payload FROM entries')]
            image_entry = next(((eid,p) for eid,p in images if p.get('image_paths')), None)
            queries = [('BPCells NAMESPACE', 'wx-2247545554-1'), ('pthread_create() is 22', 'wx-2247547322-1')]
            if report['articles'] != 331:
                queries = [(payload['title'], payload['article_id'])]
            calls = [('read_bio_entry', {'entry_id':entry_id}),
                     ('read_bio_article', {'article_id':payload['article_id'], 'line_count':10}),
                     ('list_bio_topics', {})]
            if image_entry:
                calls.append(('read_bio_image', {'entry_id':image_entry[0]}))
            calls.extend(('search_bio_qa', {'query':query,'limit':6}) for query,_ in queries)
            calls.append(('read_bio_entry', {'entry_id':'../../invalid'}))
            for i,(name,arguments) in enumerate(calls,4):
                messages.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':name,'arguments':arguments}})
            answers = rpc(messages)
            assert len(answers[2]['result']['tools']) == 6
            results = []
            for i,(name,args) in enumerate(calls,4):
                result = answers[i]['result']
                if i == 3+len(calls):
                    assert result['isError'] is True
                    continue
                assert not result.get('isError'), (name,result)
                if name == 'read_bio_image':
                    assert base64.b64decode(result['content'][0]['data']) == (kb.source / image_entry[1]['image_paths'][0]).read_bytes()
                elif name == 'search_bio_qa':
                    value = json.loads(result['content'][0]['text'])
                    expected = dict(queries)[args['query']]
                    assert any(r['article_id'] == expected for r in value['results']), args['query']
                    for row in value['results']:
                        from pathlib import Path
                        path = Path(row['citation']['local_markdown'])
                        assert path.is_file() and path.is_relative_to(kb.source)
                    results.append({'query':args['query'], 'expected_article':expected, 'passed':True})
            report.update(independent_search='passed', protocol='passed', chinese_stdio_utf8=True,
                          tools_tested=6 if image_entry else 5, original_image_bytes=bool(image_entry),
                          invalid_entry_rejected=True, citations_local=True, cases=results)
        finally:
            kb.close()
    write_json(state / 'reports/self-test.json', report)
    return report
