"""Dependency-free MCP stdio server, protocol versions through 2025-11-25."""
import json
import sys

from .retrieval import KnowledgeBase
from .encoding import configure_utf8_streams
from . import __version__
from .storage import status

def schema(properties=None,required=None):
    return {'type':'object','properties':properties or {},'required':required or [],'additionalProperties':False}

STRING={'type':'string'}
TOOLS=[
 {'name':'search_bio_qa','description':'检索本地生信教程与历史问答。支持中文问题、报错标识符、章节、OCR截图；返回来源和日期。先搜索再读取，排序分数不是正确率。',
  'inputSchema':schema({'query':{'type':'string','minLength':1,'maxLength':2000},'limit':{'type':'integer','minimum':1,'maximum':12},
     'topic':STRING,'kind':{'type':'string','enum':['markdown','ocr']},'include_promotional':{'type':'boolean'}},['query'])},
 {'name':'read_bio_entry','description':'读取检索返回的具体知识条目、完整代码、原图路径和引用位置。OCR未人工校对；原文代码未执行。',
  'inputSchema':schema({'entry_id':STRING},['entry_id'])},
 {'name':'read_bio_article','description':'按行读取一篇完整来源文章，用于核对问题上下文、适用条件及相邻步骤。',
  'inputSchema':schema({'article_id':STRING,'start_line':{'type':'integer','minimum':1},'line_count':{'type':'integer','minimum':1,'maximum':200}},['article_id'])},
 {'name':'read_bio_image','description':'查看知识条目关联的原始截图，用于核对OCR中的报错、代码和参数；仅接受已检索条目ID及图片序号，不接受文件路径。',
  'inputSchema':schema({'entry_id':STRING,'image_index':{'type':'integer','minimum':0}},['entry_id'])},
 {'name':'list_bio_topics','description':'列出本地生信知识库的主题标签及条目数。','inputSchema':schema()},
 {'name':'get_bio_kb_status','description':'查看知识库文章、问答片段、OCR覆盖情况、版本和检索方法。','inputSchema':schema()}
]
for tool in TOOLS:
    tool['annotations']={'readOnlyHint':True,'destructiveHint':False,'idempotentHint':True,'openWorldHint':False}

def validate(arguments,definition):
    if not isinstance(arguments,dict):raise ValueError('arguments must be an object')
    spec=definition['inputSchema'];properties=spec['properties']
    if set(arguments)-set(properties):raise ValueError('Unknown arguments: '+', '.join(sorted(set(arguments)-set(properties))))
    for name in spec['required']:
        if name not in arguments:raise ValueError('Missing required argument: '+name)
    for name,value in arguments.items():
        rule=properties[name];kind=rule['type']
        valid=(isinstance(value,str) if kind=='string' else isinstance(value,bool) if kind=='boolean' else isinstance(value,int) and not isinstance(value,bool))
        if not valid:raise ValueError(name+' must be '+kind)
        if 'enum' in rule and value not in rule['enum']:raise ValueError('Unsupported '+name)
        if kind=='integer' and (value<rule.get('minimum',value) or value>rule.get('maximum',value)):raise ValueError(name+' outside allowed range')
        if kind=='string' and (len(value)<rule.get('minLength',0) or len(value)>rule.get('maxLength',10000)):raise ValueError('Invalid '+name+' length')

def serve():
    configure_utf8_streams()
    initialized=False;ready=False;kb=None
    def send(payload):
        sys.stdout.write(json.dumps(payload,ensure_ascii=False)+'\n');sys.stdout.flush()
    for line in sys.stdin:
        request_id=None
        try:
            try:request=json.loads(line)
            except json.JSONDecodeError:
                send({'jsonrpc':'2.0','id':None,'error':{'code':-32700,'message':'Parse error'}});continue
            if not isinstance(request,dict) or request.get('jsonrpc')!='2.0' or not isinstance(request.get('method'),str):
                send({'jsonrpc':'2.0','id':request.get('id') if isinstance(request,dict) else None,'error':{'code':-32600,'message':'Invalid Request'}});continue
            method=request['method'];request_id=request.get('id');params=request.get('params',{})
            if 'id' not in request:
                if method=='notifications/initialized':ready=initialized
                continue
            if not isinstance(params,dict):
                send({'jsonrpc':'2.0','id':request_id,'error':{'code':-32602,'message':'params must be an object'}});continue
            if method=='initialize':
                version=params.get('protocolVersion','2025-11-25')
                if version not in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25']:version='2025-11-25'
                result={'protocolVersion':version,'capabilities':{'tools':{'listChanged':False}},
                        'serverInfo':{'name':'biotree-hollow','version':__version__},
                        'instructions':'先 search_bio_qa，再 read_bio_entry 核对原文并引用。来源是历史经验；OCR未人工核对；原始代码未执行。'}
                initialized=True
            elif method=='ping':result={}
            elif not ready:
                send({'jsonrpc':'2.0','id':request_id,'error':{'code':-32002,'message':'Initialize and send notifications/initialized first'}});continue
            elif method=='tools/list':result={'tools':TOOLS}
            elif method=='tools/call':
                definition=next((t for t in TOOLS if t['name']==params.get('name')),None)
                if definition is None:
                    send({'jsonrpc':'2.0','id':request_id,'error':{'code':-32602,'message':'Unknown tool'}});continue
                try:
                    arguments=params.get('arguments',{});validate(arguments,definition)
                    name=definition['name']
                    if kb is None and name!='get_bio_kb_status':kb=KnowledgeBase()
                    if name=='search_bio_qa':value=kb.search(**arguments)
                    elif name=='read_bio_entry':value=kb.read_entry(**arguments)
                    elif name=='read_bio_article':value=kb.read_article(**arguments)
                    elif name=='read_bio_image':value=kb.read_image(**arguments)
                    elif name=='list_bio_topics':value=kb.list_topics()
                    else:value=status()
                    result={'content':[value] if name=='read_bio_image' else [{'type':'text','text':json.dumps(value,ensure_ascii=False)}],'isError':False}
                except (ValueError,TypeError,KeyError) as error:
                    result={'content':[{'type':'text','text':str(error)}],'isError':True}
            else:
                send({'jsonrpc':'2.0','id':request_id,'error':{'code':-32601,'message':'Method not found'}});continue
            send({'jsonrpc':'2.0','id':request_id,'result':result})
        except Exception as error:
            print('biotree-hollow: '+str(error),file=sys.stderr)
            send({'jsonrpc':'2.0','id':request_id,'error':{'code':-32603,'message':'Internal server error; see stderr'}})
    if kb:kb.close()
