"""Local candidate discovery. Candidate groups require pairwise evidence."""
from collections import defaultdict
import re
import unicodedata

import numpy as np
import retrieval


# Common prompts whose paraphrases often share almost no words.
_INTENTS=(
    (r'\b(?:introduce yourself|self introduction|tell (?:me|us) (?:a (?:little|bit) )?about yourself|give (?:me |us )?(?:a )?(?:brief )?introduction of yourself)\b|自我介绍|介绍一下你?自己','自我介绍'),
    (r'\bresearch (?:interests?|focus|areas?|directions?)\b|what (?:do you study|are you interested in researching|do you want to (?:research|study))|研究(?:兴趣|方向)|对什么研究感兴趣','研究方向'),
    (r'\bwhy\b.*\b(?:ph ?d|doctorate|doctoral degree)\b|motivat\w*.*(?:ph ?d|doctorate)|为什么.*(?:读博|博士)|读博.*动机','读博动机'),
    (r'\b(?:career (?:goals?|plans?)|professional goals?)\b|职业(?:规划|目标)|未来.*职业','职业规划'),
)
_CONTRAST=(
    (r'\b(?:strengths?|advantages?|benefits?|pros|success\w*|best)\b|优点|优势|成功|长处',
     r'\b(?:weakness\w*|limitations?|disadvantages?|drawbacks?|cons|fail\w*|worst)\b|弱点|劣势|不足|缺点|局限|失败|短处'),
    (r'\b(?:training|train|trained)\b|训练',r'\b(?:test\w*|validat\w*|evaluat\w*)\b|测试|验证|评估'),
    (r'\b(?:why|reasons?|motivation)\b|为什么|动机',r'\b(?:how|steps?)\b|怎么|如何'),
    (r'\b(?:past|previous|did|have you|completed)\b|过去|之前|做过',r'\b(?:future|will|would|plan\w*)\b|计划|未来|将来'),
    (r'\boverfit\w*|过拟合',r'\bunderfit\w*|欠拟合'),
    (r'\b(?:education\w*|academic)\b|教育|学历|学业',r'\bresearch\b|研究|科研'),
)
_NOISE=set('share briefly us give describe talk explain yourself please quick short research question main'.split())
_IGNORE=re.compile(r'^(?:请问|请你|请|你能否|你能|能否|可以|能不能|能|简单|简要|谈谈|说说|介绍一下|介绍|一下|你们|你的|您|你)+|(?:吗|呢|么)$')
_SYNONYMS={word:group.split()[0] for group in (
    'role responsibility contribution', 'method approach technique methodology',
    'limitation drawback disadvantage shortcoming', 'advantage benefit',
    'publication paper article', 'important significant major key', 'goal aim objective',
    'validate validated validation verify verified evaluate evaluated evaluation assess assessed',
    'choose chose chosen select selected', 'model modelling modeling',
    'challenge challenging difficult difficulty hard hardest') for word in group.split()}
_CJK=re.compile(r'[\u4e00-\u9fff]')


def features(q):
    text=unicodedata.normalize('NFKC',q).casefold().replace('ph.d.','phd').replace('ph.d','phd')
    text=' '.join(re.findall(r'\w+',text))
    intent=next((name for pattern,name in _INTENTS if re.search(pattern,text)),None)
    if intent=='读博动机' and re.search(r'\b(?:lab|group|university|school|supervisor|here|this|our|program)\b|本校|导师|课题组',text):
        intent=None
    contrast=tuple((bool(re.search(a,text)),bool(re.search(b,text))) for a,b in _CONTRAST)
    neg=bool(re.search(r'\b(?:not|never|without|cannot|can t|don t|didn t)\b|不想|为何不|没有|不选择',text))
    digits=set(re.findall(r'\d+',text))
    normalized=re.sub(r'如何|怎么|怎样','',_IGNORE.sub('',text))
    normalized=re.sub('验证|评测|检验|测试','评估',normalized)
    words={_SYNONYMS.get(t,t) for t in retrieval.tokens(normalized) if t not in _NOISE}
    names={s.casefold() for s in re.findall(r'\b[A-Z][A-Za-z0-9-]+\b',q[1:]) if s not in ('I','PhD')}
    return text,intent,contrast,neg,digits,words,names


def compare(x,y,semantic):
    a,ia,ca,na,da,ta,names_a=x
    b,ib,cb,nb,db,tb,names_b=y
    if not a or not b or na!=nb or da!=db:
        return None
    if a==b:
        return 1.,'仅格式不同'
    quantity=r'\b(?:how many|how much|how often|how long|number of|count of)\b|多少|多久|几篇|几个|几次|多长时间'
    if bool(re.search(quantity,a))!=bool(re.search(quantity,b)):
        return None
    if names_a-names_b and names_b-names_a:
        return None
    if any(p!=q and p!=(False,False) and q!=(False,False) for p,q in zip(ca,cb)):
        return None
    if ia and ib and ia!=ib:
        return None
    shared=len(ta&tb)
    dice=2*shared/max(1,len(ta)+len(tb))
    if ia==ib and ia and max(len(ta),len(tb))<=6:
        return .96,ia+' · 相同意图'
    if _CJK.search(a+b):
        # The bundled English encoder can give unrelated Chinese prompts identical vectors.
        semantic=0.
    if shared>=2 and dice>=.82 or shared==1 and ta==tb and len(next(iter(ta)))>=4:
        return max(.87,dice*.98),'关键词重合'
    if ta-tb and tb-ta and semantic<.90:
        return None
    if semantic>=.85 and (shared or semantic>=.9) or semantic>=.72 and dice>=.57:
        return semantic,'语义接近'
    return None


def suggest(rows,matrix=None,cancelled=lambda:False):
    """Use bounded batches, not a full quadratic similarity table or single-link chains."""
    n=len(rows)
    if n<2:
        return []
    data=[features(q) for _,q,_ in rows]
    bykey=defaultdict(list)
    neighbors=[set() for _ in rows]
    for i,(text,intent,_,_,_,terms,_) in enumerate(data):
        if cancelled():
            return []
        for k in [('exact',text),('words',tuple(sorted(terms))),('intent',intent)]+[('word',s) for s in sorted(terms)]:
            if not k[1]:
                continue
            prev=bykey[k]
            if k[0]!='word' or len(prev)<24:
                neighbors[i].update(prev[-12:])
            prev.append(i)
    scores={}
    if matrix is not None:
        vectors=matrix[:n]
        for offset in range(0,n,64):
            if cancelled():
                return []
            block=vectors[offset:offset+64] @ vectors.T
            for i,r in enumerate(block,offset):
                top=np.argpartition(r,-min(n,14))[-14:]
                for j in top:
                    if j!=i and r[j]>=.72:
                        neighbors[max(i,int(j))].add(min(i,int(j)))
    for i,nearby in enumerate(neighbors):
        if cancelled():
            return []
        for j in nearby:
            semantic=float(matrix[i]@matrix[j]) if matrix is not None else 0.
            hit=compare(data[i],data[j],semantic)
            if hit:
                scores[j,i]=hit
    links=defaultdict(set)
    for a,b in scores:
        links[a].add(b)
        links[b].add(a)
    used=set()
    groups=[]
    for a,b in sorted(scores,key=lambda ij:(-scores[ij][0],ij)):
        if a in used or b in used:
            continue
        group=[a,b]
        for c in sorted((links[a]&links[b])-used):
            if all(c in links[j] for j in group):
                group.append(c)
        used.update(group)
        groups.append((scores[a,b][1],[rows[i] for i in sorted(group)]))
    return groups
