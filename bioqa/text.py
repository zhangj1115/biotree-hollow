import re
import unicodedata

STOP_ZH = set('什么 怎么 如何 为什么 这个 那个 一个 这样 那样 请问 谢谢 问题 我的 你的 可以 是否 时候 需要 还有 进行 使用 出现 没有 一下 里面 这里 文章 老师 觉得 现在 结果'.split())
STOP_EN = set('a an the this that how why what when where which can could would should does do did is are was were be been being my your it its of in on at to from for with and or not as by error warning found please help r python'.split())
TOPICS = {
 'r-packages': ('R包','安装','install.packages','Bioconductor','libstdc','CXXABI','conda'),
 'single-cell': ('单细胞','Seurat','scanpy','AnnData','h5ad','doublet','CellRanger'),
 'data-io': ('h5ad','格式转换','读取','metadata','meta.data','Read10X','表型'),
 'enrichment': ('富集','KEGG','GSEA','GSVA','msigdbr','基因集'),
 'cell-annotation': ('注释','marker','标记基因','亚群','细胞类型'),
 'trajectory': ('拟时序','Monocle','pseudotime','轨迹'),
 'cell-communication': ('CellChat','细胞通讯','配体','受体'),
 'bulk-rna': ('DESeq2','edgeR','limma','bulk','差异基因','芯片'),
 'linux': ('Linux','服务器','shell','bash','ssh','终端'),
 'plotting': ('ggplot','绘图','热图','小提琴','散点图','PCA','UMAP'),
 'statistics': ('统计','P值','p值','显著','生物学重复','样本量','比例','配对'),
}

def normalize(text):
    return unicodedata.normalize('NFKC', text).casefold().replace('\\_', '_')

def terms(text):
    text=normalize(text)
    out=set()
    for year in re.findall(r'(?<![0-9])20[0-9]{2}(?![0-9])',text):out.add('y'+year)
    for word in re.findall(r'[a-z][a-z0-9_]*(?:[.:-][a-z0-9_]+)*', text):
        if word not in STOP_EN:
            out.add('e'+word.encode().hex())
            # Index identifiers both intact and in components, e.g. SeuratObject::GetAssayData.
            for part in re.split(r'[._:-]+',word):
                if len(part)>2 and part not in STOP_EN:out.add('e'+part.encode().hex())
    for run in re.findall(r'[\u3400-\u9fff]+', text):
        for size in (2,3):
            for i in range(len(run)-size+1):
                word=run[i:i+size]
                if word not in STOP_ZH:out.add('c'+word.encode().hex())
    return out

def tags(text):
    n=normalize(text)
    return [k for k,values in TOPICS.items() if any(normalize(v) in n for v in values)]

def versions(text):
    pattern=r'\b(SeuratObject|Seurat|scanpy|igraph|monocle[23]?|GSVA|R|Python|Bioconductor)\s*(?:v|版本|==|=)?\s*(\d+\.\d+(?:\.\d+)*)'
    return sorted(set(a+' '+b for a,b in re.findall(pattern,text,re.I)))

def code_blocks(text):
    blocks=[];opening=None;buf=[]
    for line in text.splitlines():
        m=re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$',line)
        if opening is None and m:
            opening=(m[1][0],len(m[1]),m[2].strip());buf=[]
        elif opening and m and m[1][0]==opening[0] and len(m[1])>=opening[1] and not m[2].strip():
            blocks.append({'language':opening[2],'code':'\n'.join(buf),'execution_status':'source_unexecuted'})
            opening=None
        elif opening:buf.append(line)
    return blocks

def heading(line):
    s=re.sub(r'^\s*(?:>\s*)?(?:\d+[.、)]\s*)?', '', line).strip()
    m=re.match(r'^(#{1,6})\s+(.+)',s)
    if m:return len(m[1]),re.sub(r'\*\*','',m[2]).strip()
    if re.match(r'^(?:\*\*)?(?:Q\s*[:：]|问题\s*\d*\s*[:：]|【[^】]+】)',s,re.I):
        return 3,re.sub(r'\*\*','',s).strip()
    return None

def atoms(lines):
    """Yield indivisible fenced code or paragraph blocks with 1-based line ranges."""
    buf=[];start=None;fence=None
    for i,line in enumerate(lines,1):
        m=re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$',line)
        if fence:
            buf.append(line)
            if m and m[1][0]==fence[0] and len(m[1])>=fence[1] and not m[2].strip():
                yield start,i,'\n'.join(buf);buf=[];start=None;fence=None
            continue
        if m:
            if buf:yield start,i-1,'\n'.join(buf)
            buf=[line];start=i;fence=(m[1][0],len(m[1]));continue
        if heading(line):
            if buf:yield start,i-1,'\n'.join(buf)
            yield i,i,line;buf=[];start=None;continue
        if not line.strip():
            if buf:yield start,i-1,'\n'.join(buf);buf=[];start=None
        else:
            if start is None:start=i
            buf.append(line)
    if buf:yield start,len(lines),'\n'.join(buf)

def markdown_chunks(text,target=1800):
    lines=text.splitlines();stack=[];buf=[];start=None;end=None;promo=False
    # Export metadata and top-level article title are represented separately.
    body_start=next((i+1 for i,l in enumerate(lines) if l.strip()=='---'),0)
    for a,b,block in atoms(lines):
        if b<=body_start:continue
        h=heading(block) if a==b else None
        if h or (buf and sum(len(x) for x in buf)+len(block)>target):
            if buf:yield start,end,'\n\n'.join(buf),list(stack),promo
            buf=[];start=None
        if h:
            level,label=h
            if re.match(r'^(友情转发|转发[：:]?$|往期精彩|欢迎报名|课程推荐|欢迎一键三连)',label):promo=True
            while stack and stack[-1][0]>=level:stack.pop()
            stack.append((level,label))
        if re.match(r'^\s*(?:>\s*)?(友情转发|转发[：:]\s*$|欢迎一键三连|如果上面的内容对你有用)',block):
            if buf:yield start,end,'\n\n'.join(buf),list(stack),promo
            buf=[];start=None;promo=True
        if start is None:start=a
        end=b;buf.append(block)
    if buf:yield start,end,'\n\n'.join(buf),list(stack),promo
