#!/usr/bin/env python3
import argparse
import json
import sys

def main():
    from bioqa.encoding import configure_utf8_streams
    configure_utf8_streams()
    parser=argparse.ArgumentParser(description='生信小白本地知识库：构建、检索、读取与 MCP stdio')
    sub=parser.add_subparsers(dest='command',required=True)
    search=sub.add_parser('search',help='检索原文片段与截图OCR')
    search.add_argument('query');search.add_argument('--limit',type=int,default=6)
    search.add_argument('--topic');search.add_argument('--kind',choices=['markdown','ocr'])
    search.add_argument('--include-promotional',action='store_true')
    search.add_argument('--format',choices=['json','text'],default='json')
    read=sub.add_parser('read',help='读取一条知识条目，含完整原文代码')
    read.add_argument('entry_id')
    article=sub.add_parser('article',help='按行读取来源文章')
    article.add_argument('article_id');article.add_argument('--start-line',type=int,default=1);article.add_argument('--line-count',type=int,default=120)
    sub.add_parser('status');sub.add_parser('topics');sub.add_parser('mcp',help='启动 MCP stdio；stdout仅输出JSON-RPC')
    args=parser.parse_args()
    if args.command=='mcp':
        from bioqa.server import serve
        serve();return
    if args.command=='status':
        from bioqa.storage import status
        value=status()
    else:
        from bioqa.retrieval import KnowledgeBase
        kb=KnowledgeBase()
        try:
            if args.command=='search':value=kb.search(args.query,args.limit,args.topic,args.include_promotional,args.kind)
            elif args.command=='read':value=kb.read_entry(args.entry_id)
            elif args.command=='article':value=kb.read_article(args.article_id,args.start_line,args.line_count)
            elif args.command=='topics':value=kb.list_topics()
            else:value=kb.stats
        finally:kb.close()
    if args.command=='search' and args.format=='text':
        print('检索状态：'+value['evidence_status'])
        for i,row in enumerate(value['results'],1):
            print('\n[%d] %s / %s'%(i,row['title'],row['section']))
            print('ID: '+row['entry_id']+' | '+row['kind']+' | '+row['published_at'])
            print(row['excerpt']);print('来源：'+row['citation']['url'])
    else:print(json.dumps(value,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as error:
        print(str(error),file=sys.stderr);sys.exit(2)
