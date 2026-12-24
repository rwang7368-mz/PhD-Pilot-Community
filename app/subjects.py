"""Offline subject packs. No profile, QA, credential or session data in exports."""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

CFD='计算流体力学（CFD）'
GENERAL='通用研究方法'
EXAMPLES=[
    dict(cat='研究设计',en='Research question',cn='研究问题',
         q='How would you narrow down a research question?',
         a='I would define the phenomenon, population and outcome. Then I would check whether the available evidence can distinguish between competing explanations.',
         note='限定研究对象、可观察结果和证据范围。'),
    dict(cat='研究设计',en='Baseline comparison',cn='基准比较',
         q='How would you choose a baseline for comparison?',
         a='I would start with a simple established method and compare it with a competitive alternative under the same evaluation conditions.',
         note='说明比较对象、选择理由和共同的评价条件。'),
    dict(cat='结果评估',en='Robustness check',cn='稳健性检验',
         q='How would you test whether your conclusion is robust?',
         a='I would vary one assumption at a time and check whether the direction and practical importance of the result change.',
         note='检验结论对关键假设是否敏感。'),
    dict(cat='结果评估',en='Limitations',cn='研究局限',
         q='What limitations would you discuss when presenting results?',
         a='I would identify the main sources of uncertainty, explain which conclusions they affect and suggest a specific follow-up study.',
         note='说明局限影响哪些结论，并提出下一步验证方案。')]

def pack(name,rows):
    if not isinstance(name,str) or not 1<=len(name.strip())<=48 or not name.isprintable():
        raise ValueError('专业名称需为 1 至 48 个可显示字符。')
    if not isinstance(rows,list) or not 0<=len(rows)<=1000:
        raise ValueError('请提供 0 至 1000 张技术卡。')
    cards=[]
    seen=set()
    for i,r in enumerate(rows,1):
        if not isinstance(r,dict):
            raise ValueError(f'第 {i} 张卡片格式有误。')
        def field(key,limit,default=''):
            value=r.get(key,default)
            if not isinstance(value,str) or not value.strip() or len(value)>limit or '\x00' in value:
                raise ValueError(f'第 {i} 张的 {key} 不能为空，且不超过 {limit} 字符。')
            return value.strip()
        q=field('q',500)
        if q.casefold() in seen:
            raise ValueError(f'第 {i} 张与前面的问题重复。')
        seen.add(q.casefold())
        source=r.get('source',['',''])
        if (not isinstance(source,list) or len(source)!=2 or
                not all(isinstance(s,str) and len(s)<=1024 for s in source)):
            raise ValueError(f'第 {i} 张的 source 需包含文献名称和网址。')
        if source[1]:
            url=urlsplit(source[1])
            if url.scheme not in ('http','https') or not url.hostname:
                raise ValueError(f'第 {i} 张的文献网址应使用 http 或 https。')
        note=r.get('note','')
        if not isinstance(note,str) or len(note)>600:
            raise ValueError(f'第 {i} 张的 note 需为不超过 600 字符的文本。')
        en=field('en',160,q[:88])
        cards.append(dict(id=i,cat=field('cat',60,'未分类'),en=en,cn=field('cn',160,en),
                          q=q,a=field('a',2000),note=note.strip(),source=source))
    return name.strip(),cards

def read(path):
    if path.stat().st_size>8*1024*1024:
        raise ValueError('专业库文件超过 8 MB。')
    obj=json.loads(path.read_text(encoding='utf-8-sig'))
    if isinstance(obj,list):
        return pack(path.stem,obj)
    if not isinstance(obj,dict):
        raise ValueError('请使用导出的 JSON 模板。')
    return pack(obj.get('subject'),obj.get('cards'))

def encode(name,cards):
    return json.dumps(dict(subject=name,cards=cards),ensure_ascii=False,indent=2)

class Catalog:
    def __init__(self,settings):
        self.settings=settings
        self.folder=Path(settings.fileName()).parent/'subjects'
        self.packs={CFD:(json.loads(Path(__file__).with_name('cfd_cards.json').read_text(encoding='utf8'))),
                    GENERAL:pack(GENERAL,EXAMPLES)[1]}
        self.errors=[]
        self.paths={}
        self.originals=self.packs.copy()
        for name in self.originals:
            path=self.folder/'custom'/self.filename(name)
            if path.exists():
                try:
                    saved,rows=read(path)
                    if saved!=name:
                        raise ValueError('专业名称不匹配')
                    self.packs[name]=rows
                except (ValueError,OSError,RecursionError):
                    self.errors.append(path.name)
        for path in sorted(self.folder.glob('*.json')):
            try:
                name,cards=read(path)
                if name in self.packs:
                    raise ValueError('专业重名')
                self.paths[name]=path
                self.packs[name]=cards
            except (ValueError,OSError,RecursionError):
                self.errors.append(path.name)
        selected=settings.value('technical_subject',GENERAL)
        self.selected=selected if selected in self.packs else GENERAL


    @staticmethod
    def filename(name):
        return hashlib.sha256(name.encode()).hexdigest()+'.json'

    def install(self,name,cards):
        name,cards=pack(name,cards)
        if any(n.casefold()==name.casefold() for n in self.packs):
            raise ValueError('此专业已存在，请换个名称。')
        self.save(name,cards,new=True)

    def save(self,name,cards,new=False):
        from PySide6.QtCore import QSaveFile,QIODevice
        name,cards=pack(name,cards)
        data=encode(name,cards).encode('utf8')
        if len(data)>8*1024*1024:
            raise ValueError('专业库超过 8 MB，请拆分。')
        folder=self.folder/'custom' if name in self.originals else self.folder
        path=self.paths.get(name,folder/self.filename(name))
        if (new and path.exists()) or path.name in self.errors:
            raise ValueError('该专业文件已存在或读取失败，请先备份检查。')
        folder.mkdir(parents=True,exist_ok=True)
        f=QSaveFile(str(path))
        if not f.open(QIODevice.WriteOnly) or f.write(data)!=len(data) or not f.commit():
            raise OSError('写入失败，请检查磁盘和目录权限。')
        self.packs[name]=cards
        self.paths[name]=path
