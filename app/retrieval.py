"""On-device interview retrieval. No network, file reads or conversation cache."""
from collections import Counter
from dataclasses import dataclass
import math
import re
import unicodedata


INTRO=re.compile(r'\b(?:tell (?:me|us) (?:a (?:little|bit) )?about yourself|introduce yourself|walk (?:me|us) through your background|self[- ]introduction|who are you)\b|自我介绍|介绍一下自己',re.I)
FOLLOW=re.compile(r"\b(?:it|its|they|them|their|those|these|there|former|latter|you mentioned|you just said)\b"
    r"|\bthat(?:[?.!, ]*$| (?:method|model|approach|result|choice|step|work|project|idea|technique)\b)"
    r"|\bthis\b(?!\s+(?:university|school|department|position|program|lab|ph\.?d|group|city|country))"
    r"|^(?:and |but |so )?(?:why|how so|what else|in what way|what about|can you elaborate|could you elaborate|tell me more|give me an example)\b(?:[?.!, ]*$| on (?:this|that))"
    r"|^(?:(?:and |so )?(?:what|any)(?: are| about)? (?:the )?(?:limitations?|drawbacks?|trade.?offs?|alternatives?|disadvantages?|weaknesses?|advantages?|other examples?)\b)"
    r"|\b(?:give (?:me|us) (?:an example|more details)|expand on (?:this|that)|elaborate further)\b"
    r"|它|这个|这种|该方法|刚才|上述|如何改进|有什么局限|能否展开|为什么呢",re.I)
RESET=re.compile(r'^(?:next question|moving on|new topic|on another note|let.s (?:move|talk|switch)|换个话题|下一个问题)',re.I)
QUESTION=re.compile(
    r'\?|？|\b(?:tell me|explain|describe|walk me through)\b|^\s*'
    r'(?:(?:how|where|what|when|why|who|could|can|would|do|did|have|which|give me|please|elaborate)\b'
    r'|(?:is|are|was|were|does|has|had|will|should|couldn[’\x27]t)\s+'
    r'(?:you|your|it|this|that|these|those|the|a|an|there|we|they|any|our)\b)',re.I)
TOPICS={
    '基本信息':r'\b(?:name|yourself|based)\b|姓名',
    '教育背景':r'\b(?:degree|education|university|school|major|gpa|course\w*|academic\w*|background)\b|成绩|教育|专业|学位',
    '研究方向':r'\b(?:research|interests?|focus|field)\b|研究|方向',
    '项目经历':r'\b(?:projects?|challenges?|contribut\w*|role|team|difficult\w*|fail\w*|experience|experiment\w*)\b|项目|经历|挑战|团队',
    '技能方法':r'\b(?:skills?|methods?|approach\w*|tools?|software|technical|models?|techniques?|programming|algorithm\w*)\b|技能|方法|模型',
    '论文成果':r'\b(?:publi\w*|papers?|author\w*|results?|award\w*|journals?|conference\w*)\b|论文|成果|发表',
    '申请动机':r'motivat|\bfit\b|\blab\b|supervisor|why .{0,25}(?:ph\.?d|program|apply)|申请|动机|为什么读|导师',
    '未来计划':r'\b(?:plans?|goals?|future|propos\w*|career|pursue)\b|计划|未来|目标',
    '其他经历':r'volunteer|leadership|internship|实习|志愿'}
STOP=set("""i am me my we our us you your yourself the a an for in on to and by of with or into at from as be
is are was were been does do did doing will would should could can may have has had give talk tell explain
why how what when where who which here go please about describe briefly more now us so any there that this
it its they them their these those such some one also just then using use used choose chose chosen want
walk through if than between specifically say really detail details""".split())
GENERIC=set('project model research method approach work problem study question example idea background'.split())
# Expansion is applied only when initial retrieval is sparse.
GROUPS=(
    'limit limited limitation weakness drawback disadvantage shortcoming tradeoff constraint risk 局限 缺点 不足',
    'improve improved improving improvement refine mitigate address overcome solve 改进 提升',
    'evaluation evaluate evaluated evaluating validate validated validating validation verify verified verifying verification test tested testing benchmark benchmarked assess assessed assessment 验证 评估',
    'reason motivation motivated rationale 动机 原因',
    'approach method technique methodology 方法 技术',
    'advantage benefit strength 优势 优点',
    'performance accuracy error metric result 指标 精度 误差',
    'paper publication publish published article journal 论文 发表',
    'contribution role responsible contributed 贡献 职责',
    'generalization generalisation generalize generalise unseen 泛化',
    'ablation remove removing 消融',
    'frequency spectral spectrum 频谱 频域',
    'network neural 神经 网络',
    'turbulence turbulent 湍流',
    'loss objective 损失',
    'simulation numerical computational 模拟 仿真',
    'cfd computational fluid dynamics 流体 力学',
)
RELATED={term:set(group.split())-{term} for group in GROUPS for term in group.split()}


def tokens(text):
    text=unicodedata.normalize('NFKC',text).replace('’',"'")
    # Speech recognition often separates abbreviations or adds a hyphen.
    text=re.sub(r'\b(?:[A-Z][ .-]){2,}[A-Z]\b',lambda m:re.sub('[ .-]','',m[0]),text)
    text=re.sub(r'\b([A-Za-z0-9]{2,})[ -](Net|CNN|LSTM)\b',r'\1\2',text).casefold()
    text=re.sub(r"\b(?:i'm|i've|i'd|you've|you'd|it's|that's)\b",' ',text)
    out=[]
    for word in re.finditer(r'[a-z0-9]+|(?=([\u4e00-\u9fff]{2}))',text):
        s=word[0] or word[1]
        if s in STOP or len(s)<2:
            continue
        if s.endswith('ies') and len(s)>5:
            s=s[:-3]+'y'
        elif s.endswith('s') and not s.endswith(('ss','is','us','ics')) and len(s)>4:
            s=s[:-1]
        out.append(s)
    return tuple(out)


def is_followup(question):
    q=question.strip()
    return not (INTRO.search(q) or RESET.search(q)) and bool(FOLLOW.search(q))


def previous_questions(turns,turn,epoch):
    """Only earlier finalized interview questions in this uninterrupted permission scope."""
    if not turn.get('interview') or turn.get('epoch')!=epoch or not is_followup(turn['q']):
        return ()
    result=[]
    for i in range(turn['row']-1,max(-1,turn['row']-6),-1):
        p=turns[i]
        if p.get('epoch')!=epoch or not p.get('interview') or p.get('practice'):
            break
        q=p['q'].strip()
        if not QUESTION.search(q):
            if len(q.split())<=4 and not RESET.search(q):
                continue
            break
        result.append(q[:400])
        if len(result)==3 or not is_followup(q):
            break
    return tuple(reversed(result))


class Query:
    def __init__(self,question,history=()):
        self.question=question.strip()
        self.history=tuple(history)
        self.intro=bool(INTRO.search(question))
        self.text=' '.join((self.question,*history))[:1800]
        self.parts=tokens(self.text)
        self.terms=set(self.parts)
        self.direct=set(tokens(question))
        self.related_intent=set().union(*(RELATED.get(t,()) for t in self.direct))
        self.vector=None
        self.topics={name for name,pattern in TOPICS.items() if re.search(pattern,self.text,re.I)}
        self.specific=self.terms-GENERIC
        self.expanded=set().union(*(RELATED.get(t,()) for t in self.terms))-self.terms
        technical=bool(re.search(r'\b(?:[A-Z]{2,}[a-zA-Z0-9]*|[a-zA-Z]+\d+[a-zA-Z]+|[A-Z][a-z]+[A-Z]\w*)\b',self.text))
        complex_question=bool(history or (technical and len(self.terms)>2) or len(self.specific)>=5 or question.count('?')>1
                              or re.search(r'\b(?:compare|contrast|trade.?offs?|limitations?|justify|alternative\w*|ablation|versus)\b|对比|比较|局限|消融',question,re.I))
        self.limit=8 if self.intro else 12 if complex_question else 5 if len(self.terms)<=1 else 8
        self.budget={5:1500,8:2400,12:3600}[self.limit]


@dataclass(frozen=True)
class Hit:
    index: int
    score: float
    reason: str
    expanded: bool=False


class Corpus:
    """Reusable features, including the answer column of local Q/A records."""
    def __init__(self,rows):
        self.rows=rows
        self.features=[]
        self.df=Counter()
        for _,q,a in rows:
            title=tokens(q)
            words=title+tokens(a[:1600])
            terms=set(words)
            self.df.update(terms)
            self.features.append((set(title),terms,set(zip(words,words[1:]))))

    def rank(self,query,semantic=None,kinds=None):
        """Blend term rarity, phrase order, topic, and all MiniLM scores before limiting."""
        n=len(self.features)
        phrases=set(zip(query.parts,query.parts[1:]))
        weights={t:(1+math.log((n+1)/(1+self.df[t]))) * (.25 if t in GENERIC else 1)
                 for t in query.terms}
        total=sum(weights.values()) or 1
        strong,weak=[],[]
        for i,(title,terms,pairs) in enumerate(self.features):
            prompt=self.rows[i][1]
            if not kinds and query.question.casefold()==prompt.strip().casefold() and not query.history:
                strong.append(Hit(i,1.0,'原题一致'))
                continue
            sem=max(0.,float(semantic[i])) if semantic is not None else 0.
            matched=query.terms & terms
            salient=matched-GENERIC
            coverage=sum(weights[t] for t in matched)/total
            adjacent=bool(phrases & pairs)
            topic=bool(kinds and kinds[i] in query.topics)
            score=.46*coverage+.41*sem+.13*adjacent+.07*topic+.05*bool(query.direct & title)
            if not kinds:
                score=max(score,.88*sem)
            if salient:
                score+=.10+.06*bool(salient & title)
            intent=terms & (query.direct | query.related_intent)
            anchor=salient & (query.terms-query.direct)
            if query.history:
                if intent and anchor:
                    bonus=.52 if intent & query.direct else .45
                    score+=bonus*min(1.,(len(intent)+int(bool(intent & title)))/min(3,max(1,len(query.direct))))
                elif intent and not anchor:
                    score*=.65
            if query.intro and (kinds or INTRO.search(prompt)):
                score+=.44 if kinds else .75
                strong.append(Hit(i,min(.99,score),'自我介绍'))
                continue
            # A broad category alone must not displace specific facts.
            if salient or sem>=.48 or (not query.specific and (topic or matched)):
                if salient:
                    best=sorted(salient,key=lambda t:(t not in query.direct,-weights[t],t))[:3]
                    reason='命中 '+' / '.join(best)
                    if query.history and intent and anchor:
                        reason+=' · 关联追问'
                elif sem>=.48:
                    reason='语义相近'
                else:
                    reason='问题类别'
                if adjacent:
                    reason+=' · 短语一致'
                strong.append(Hit(i,min(.99,score),reason))
            else:
                related=query.expanded & terms
                if related or sem>=.32 or (topic and len(query.terms)<=1):
                    why='近义词 '+sorted(related)[0] if related else '拓宽语义匹配' if sem>=.32 else '相关类别'
                    weak.append(Hit(i,min(.69,score+.13*bool(related)),why,True))
        strong.sort(key=lambda h:-h.score)
        if len(strong)<2:
            strong.extend(sorted(weak,key=lambda h:-h.score)[:3])
        return strong


def rerank(hits,corpus,limit,budget=math.inf,seen=()):
    """Penalize near-duplicates instead of enforcing a quota for each category."""
    taken=[corpus.features[i][1] for i in seen]
    pool=[h for h in hits if h.index not in seen][:max(40,limit*4)]
    chosen=[]
    while pool and len(chosen)<limit:
        def utility(hit):
            terms=corpus.features[hit.index][1]
            overlap=max((len(terms & old)/max(1,len(terms | old)) for old in taken),default=0)
            return hit.score-.18*overlap-.12*hit.expanded
        best=max(pool,key=utility)
        pool.remove(best)
        size=len(corpus.rows[best.index][1])
        if size<=budget:
            chosen.append(best)
            taken.append(corpus.features[best.index][1])
            budget-=size
    return chosen
