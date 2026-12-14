"""Small, plain-text speaking units. Emphasis is presentation only."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Passage:
    text: str
    # Offsets are Python string indices, not Qt UTF-16 cursor positions.
    spans: tuple = ()
    role: str = 'speech'


_BREAK = re.compile(r'(?<=[.!?])\s+(?=\S)|(?<=[。！？])\s*(?=\S)')
_ABBR = re.compile(r'(?:\b(?:dr|prof|mr|mrs|ms|vs|e\.g|i\.e|b\.eng|m\.eng|b\.sc|m\.sc|ph\.d|fig|no|approx)|\b[A-Z]|\b(?:[A-Z]\.)+[A-Z])\.$',re.I)
_NOTES = re.compile(r'^(?:中文(?:要点|提示|总结|概括|思路|摘要|关键词)?|回答要点|要点|关键点|提示|总结)\s*[:：]')
_STRONG = re.compile(r'(?<![\w*])\*\*(?=\S)([^*\n]+?)\*\*(?!\*)')
_VALUE = re.compile(r'(?<!\w)(?:\d+(?:[.,]\d+)*\s?(?:%|％|×|[xX]\b)|\d{4}\b|\d+(?:\.\d+)?\s+(?:years?|months?|papers?|participants?|patients?|samples?|datasets?|projects?|studies|experiments?)\b)',re.I)
_ENTITY = re.compile(r"\b(?:[A-Z][\w-]*(?:[A-Z]\w+|\d+)|[A-Z]{2,}\d*|(?:[A-Z][a-z]+[ -]){1,3}[A-Z][a-z]+)\b")
_VERB = re.compile(r'\b(?:stud(?:y|ied)|developed|designed|built|implemented|created|led|proposed|published|used|improved|explore|investigate|focus(?:es)? on|interested in|specialize in|combines?|work(?:ed)? on|aim to|plan to|goal is to|contribution was|compare|predict|validate|identify|reduce|model|tested|research on)\s+(?:(?:a|an|the|my|our|how to)\s+)?',re.I)
_STOP = set('on to for that as from and or using by of with at during in through when while which into where between than before after against is are was were can would will could so how why whether without me my it this these those a an the i we'.split())


def _plain(line,streaming):
    """Read only **emphasis**, never interpret HTML, links or images."""
    out,marks,pos='',[],0
    for m in _STRONG.finditer(line):
        out+=line[pos:m.start()]
        marks.append((len(out),len(out)+len(m[1])))
        out+=m[1]
        pos=m.end()
    tail=line[pos:]
    if streaming:
        # A marker and even the closing pair may arrive in separate chunks.
        unfinished=re.search(r'(?<![\w*])\*\*([^*\n]*)\*?$',tail)
        if unfinished:
            start=len(out)+unfinished.start()
            tail=tail[:unfinished.start()]+unfinished[1]
            if unfinished[1]:
                marks.append((start,start+len(unfinished[1])))
        elif tail.endswith('*') and (len(tail)==1 or tail[-2].isspace()):
            tail=tail[:-1]
    return out+tail,marks


def _pieces(line,marks):
    # Do not split qualifications, initials or a marked phrase at a full stop.
    start=0
    for b in _BREAK.finditer(line):
        before=line[start:b.start()]
        if _ABBR.search(before) or re.fullmatch(r'\d+\.',before) or any(a<b.start()<z for a,z in marks):
            continue
        yield start,b.start()
        start=b.end()
    if start<len(line):
        yield start,len(line)


def _split_clause(text):
    if len(text.split())<29:
        return None
    # Give long compound sentences a pause without chopping names or lists.
    cuts=[m.end() for m in re.finditer(r'(?:;\s+|,\s+(?=(?:and|but|so|where|which|while|because|although)\b))',text,re.I)
          if len(text[:m.end()].split())>=8 and len(text[m.end():].split())>=7]
    return min(cuts,key=lambda n:abs(n-len(text)/2),default=None)


def _fallback(text):
    """Conservative cues for unmarked local answers and plain model output."""
    role=re.search(r'\b(?:first[- ]author|co[- ]author|lead author|principal investigator|doctoral candidate|doctoral training)\b',text,re.I)
    if role:
        return role.span()
    for m in _ENTITY.finditer(text):
        if m[0] not in ('AI','PhD','Ph.D') and m[0].split()[0] not in ('The','My','This','As','At','In','After','For'):
            return m.span()
    for verb in _VERB.finditer(text):
        start=end=verb.end()
        for m in re.finditer(r"[\w][\w'-]*",text[start:]):
            if m[0].lower() in _STOP or text[end:start+m.start()].strip():
                break
            end=start+m.end()
            if len(text[start:end].split())==4:
                break
        if 3<=end-start<=42:
            return start,end
    return None


def _cues(text,marks,preferred,complete):
    if preferred and preferred in text:
        i=text.index(preferred)
        marks=[(i,i+len(preferred))]
    spans=[]
    for start,end in marks:
        phrase=text[start:end]
        if len(phrase)<=56 and len(phrase.split())<=6 and phrase.strip():
            spans.append((start,end,'value' if _VALUE.fullmatch(phrase) else 'key'))
        if len(spans)>=2:
            break
    if not spans and complete:
        key=_fallback(text)
        if key:
            spans.append((*key,'key'))
    if len(spans)<2 and not any(role=='value' for _,_,role in spans):
        for m in _VALUE.finditer(text):
            if all(m.end()<=a or m.start()>=b for a,b,_ in spans):
                spans.append((*m.span(),'value'))
                break
    return tuple(sorted(spans))


def passages(raw,preferred='',outline=False,streaming=False):
    result=[]
    for line in raw.strip().splitlines():
        if not line.strip():
            continue
        line,marks=_plain(line.strip(),streaming)
        if not line:
            continue
        if _NOTES.match(line):
            result.append(Passage(line,role='note'))
            continue
        if line.startswith(('[服务异常','[已停止','[已达到')):
            result.append(Passage(line,role='status'))
            continue
        for start,end in _pieces(line,marks):
            cut=_split_clause(line[start:end])
            if cut and not any(a<start+cut<b for a,b in marks):
                ranges=((start,start+cut-1),(start+cut,end))
            else:
                ranges=((start,end),)
            for a,b in ranges:
                text=line[a:b].rstrip()
                if not text:
                    continue
                local=[(i-a,j-a) for i,j in marks if a<=i<j<=b]
                spans=_cues(text,local,preferred,not streaming or text.endswith(('.','!','?','。','！','？')))
                result.append(Passage(text,spans))
    if outline:
        speech=[p for p in result if p.role=='speech']
        if speech:
            result=[outline_cue(p) for p in speech[:6]]
    return tuple(result)


def outline_cue(p):
    if len(p.text)<=45:
        return Passage('•  '+p.text,tuple((a+3,b+3,k) for a,b,k in p.spans),'bullet')
    words=[p.text[a:b] for a,b,_ in p.spans]
    if not words:
        words=[s for s in re.findall(r"[A-Za-z][\w'-]{3,}|[\u4e00-\u9fff]{2,9}",p.text)
               if s.lower() not in _STOP][:4]
    return Passage('•  '+('  ·  '.join(words) or p.text.split('，')[0]),role='bullet')
