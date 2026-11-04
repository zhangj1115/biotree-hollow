import collections
import base64
import json
import math
from pathlib import Path
import re
import sqlite3

from .text import normalize, terms
from .storage import dataset_dir, PROJECT


class KnowledgeBase:
    def __init__(self,project=None):
        self.project=Path(project or dataset_dir()).resolve();self.db=self.project/'data/kb.sqlite3'
        if not self.db.exists():raise ValueError('知识库未导入或索引缺失，请使用 install.py import-data 导入完整数据包')
        self.conn=sqlite3.connect(self.db.as_uri()+'?mode=ro',uri=True)
        self.conn.row_factory=sqlite3.Row
        self.aliases=json.loads((PROJECT/'config/aliases.json').read_text(encoding='utf-8'))
        self.stats=json.loads(self.conn.execute("SELECT value FROM metadata WHERE key='stats'").fetchone()[0])
        self.source=(self.project/self.stats['source_root']).resolve()
        if not self.source.is_relative_to(self.project):
            self.conn.close();raise ValueError('Invalid source root')
        self.dfs=dict(self.conn.execute('SELECT term,df FROM term_stats'))

    def close(self):self.conn.close()

    def citation(self,payload):
        p=(self.source/payload['markdown_path']).resolve()
        # Database paths are relative corpus paths; never interpret caller-supplied paths.
        if not p.is_relative_to(self.source):raise ValueError('Invalid stored source path')
        return {'article_id':payload['article_id'],'title':payload['title'],
                'published_at':payload['published_at'],'url':payload['source_url'],
                'local_markdown':str(p),'line_start':payload['line_start'],'line_end':payload['line_end'],
                'images':[str((self.source/i).resolve()) for i in payload.get('image_paths',[])]}

    def search(self,query,limit=6,topic=None,include_promotional=False,kind=None):
        if not isinstance(query,str) or not 1<=len(query.strip())<=2000:raise ValueError('query must contain 1–2000 characters')
        if isinstance(limit,bool) or not isinstance(limit,int) or not 1<=limit<=12:raise ValueError('limit must be an integer from 1 to 12')
        if kind not in (None,'markdown','ocr'):raise ValueError('kind must be markdown or ocr')
        primary=terms(query);expanded=set();matched_aliases=[];nq=normalize(query)
        for rule in self.aliases:
            if any(normalize(trigger) in nq for trigger in rule['triggers']):
                matched_aliases.extend(rule['terms']);expanded.update(terms(' '.join(rule['terms'])))
        existing=[t for t in primary|expanded if t in self.dfs]
        query_terms=sorted(existing,key=lambda t:(t not in primary,self.dfs[t]))[:90]
        base={'query':query,'retrieval_method':self.stats['retrieval'],'expanded_terms':list(dict.fromkeys(matched_aliases)),
              'score_note':'排序分数和词项覆盖率均不是答案正确率；需读取原文确认适用条件。',
              'evidence_status':'insufficient','results':[]}
        english={t for t in primary if t.startswith('e')}
        anchors={t for t in english if t in self.dfs and self.dfs[t]<self.stats['entries']*0.25}
        if english and not any(t in self.dfs for t in english):return base
        if not query_terms:return base
        expression=' OR '.join('"'+t+'"' for t in query_terms)
        if anchors:expression='('+' OR '.join('"'+t+'"' for t in sorted(anchors))+') AND ('+expression+')'
        where=[];params=[expression]
        if not include_promotional:where.append("e.content_class='technical'")
        if kind:where.append('e.kind=?');params.append(kind)
        sql='''SELECT e.*,bm25(entries_fts,5.0,3.0,1.0) AS bm
          FROM entries_fts JOIN entries e ON entries_fts.rowid=e.rowid WHERE entries_fts MATCH ?'''
        if where:sql+=' AND '+' AND '.join(where)
        sql+=' ORDER BY bm LIMIT 220'
        rows=self.conn.execute(sql,params).fetchall()
        n=self.stats['entries'];weight=lambda t:math.log(1+n/(self.dfs.get(t,0)+1))*(3 if t.startswith('e') else 2 if t.startswith('y') else 1)
        denominator=sum(weight(t) for t in primary) or 1.0
        ranked=[]
        for row in rows:
            p=json.loads(row['payload'])
            if topic and topic not in p['tags']:continue
            whole=terms(p['title']+'\n'+p['section']+'\n'+row['body'])
            overlap=primary&whole;coverage=sum(weight(t) for t in overlap)/denominator
            minimum=0.08 if anchors&overlap else 0.17
            if coverage<minimum or (len(primary)>2 and len(overlap)<2):continue
            title_overlap=primary&terms(p['title']);section_overlap=primary&terms(p['section'])
            relevance=sum(weight(t) for t in overlap)+2.5*sum(weight(t) for t in title_overlap)+2*sum(weight(t) for t in section_overlap)
            body_overlap=primary&terms(row['body'])
            relevance+=2.0*sum(weight(t) for t in body_overlap)
            relevance+=2.5*sum(weight(t) for t in anchors&body_overlap)
            relevance+=0.3*sum(weight(t) for t in expanded&whole)
            relevance+=2*math.log1p(abs(row['bm']))
            if p['kind']=='ocr':relevance*=0.78
            position=0
            needles=re.findall(r'[A-Za-z][\w.:-]{2,}|[\u3400-\u9fff]{2,5}',query)
            for needle in needles:
                at=normalize(row['body']).find(normalize(needle))
                if at>=0:position=max(0,at-100);break
            ranked.append((relevance,{'entry_id':p['entry_id'],'article_id':p['article_id'],'title':p['title'],
                 'section':p['section'],'kind':p['kind'],'tags':p['tags'],
                 'published_at':p['published_at'],'version_mentions':p['version_mentions'],
                 'review_flags':p['review_flags'],'score':round(relevance,3),'query_term_coverage':round(coverage,3),'body_query_term_coverage':round(sum(weight(t) for t in body_overlap)/denominator,3),
                 'excerpt':row['body'][position:position+650],
                 'citation':self.citation(p)}))
        counts=collections.Counter()
        for score,row in sorted(ranked,key=lambda x:x[0],reverse=True):
            if counts[row['article_id']]>=2:continue
            counts[row['article_id']]+=1;base['results'].append(row)
            if len(base['results'])>=limit:break
        if base['results']:base['evidence_status']='retrieval_candidates'
        return base

    def read_entry(self,entry_id):
        if not isinstance(entry_id,str) or len(entry_id)>180:raise ValueError('Invalid entry_id')
        row=self.conn.execute('SELECT body,payload FROM entries WHERE entry_id=?',(entry_id,)).fetchone()
        if not row:raise ValueError('Unknown entry_id; retrieve a valid ID using search_bio_qa first')
        payload=json.loads(row['payload']);payload['body']=row['body'];payload['citation']=self.citation(payload)
        payload['evidence_notice']='原文经验资料，不代表已核对当前官方版本；截图 OCR 未人工校对，原文代码未在本机执行。'
        return payload

    def read_article(self,article_id,start_line=1,line_count=120):
        if not isinstance(article_id,str):raise ValueError('Invalid article_id')
        if isinstance(start_line,bool) or not isinstance(start_line,int) or start_line<1:raise ValueError('start_line must be positive')
        if isinstance(line_count,bool) or not isinstance(line_count,int) or not 1<=line_count<=200:raise ValueError('line_count must be 1–200')
        row=self.conn.execute('SELECT payload,markdown FROM articles WHERE article_id=?',(article_id,)).fetchone()
        if not row:raise ValueError('Unknown article_id')
        meta=json.loads(row['payload']);lines=row['markdown'].splitlines();end=min(len(lines),start_line-1+line_count)
        if start_line>len(lines):raise ValueError('start_line exceeds article length')
        return dict(meta,start_line=start_line,end_line=end,total_lines=len(lines),
                    next_line=end+1 if end<len(lines) else None,
                    content='\n'.join('%d: %s'%(i+1,lines[i]) for i in range(start_line-1,end)),
                    local_markdown=str(self.source/meta['markdown_path']))

    def list_topics(self):
        counts=collections.Counter()
        for row in self.conn.execute("SELECT payload FROM entries WHERE content_class='technical'"):
            counts.update(json.loads(row[0])['tags'])
        return {'topics':[{'topic':k,'entries':v} for k,v in counts.most_common()]}

    def read_image(self,entry_id,image_index=0):
        entry=self.read_entry(entry_id)
        if isinstance(image_index,bool) or not isinstance(image_index,int) or not 0<=image_index<len(entry['image_paths']):
            raise ValueError('image_index is outside the images listed in this entry')
        path=(self.source/entry['image_paths'][image_index]).resolve()
        if not path.is_relative_to(self.source):raise ValueError('Invalid stored image path')
        data=path.read_bytes()
        if len(data)>10*1024*1024:raise ValueError('Image exceeds 10 MiB; inspect the local image path instead')
        if data.startswith(b'\x89PNG\r\n'):mime='image/png'
        elif data.startswith(b'\xff\xd8\xff'):mime='image/jpeg'
        elif data.startswith((b'GIF87a',b'GIF89a')):mime='image/gif'
        elif data.startswith(b'RIFF') and data[8:12]==b'WEBP':mime='image/webp'
        else:raise ValueError('This image format requires viewing the returned local image path')
        return {'type':'image','mimeType':mime,'data':base64.b64encode(data).decode('ascii')}
