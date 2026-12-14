"""Parse user-pasted interview pairs in memory, never saving clipboard data."""
import csv
import io
import json
import re
from question_bank import key, variants_for

# Accept plain Q/A, numbered Q1/A1 and commonly copied Markdown labels.
_MARKER = re.compile(
    r'^\s*(?:[-*•]\s+|\d+[.)、]\s*)?(?:\*\*)?'
    r'(question|answer|问题|回答|答案|问|答|q|a)(?:\s*\d+)?'
    r'(?:\*\*)?\s*[:：](?:\*\*)?\s*(.*)$', re.I)
_QUESTIONS = {'question', 'q', '问', '问题'}
_FENCE = re.compile(r'^\x60{3}(?:text|txt|plaintext|md|markdown|json|tsv)?[ \t]*\n(.+)\n\x60{3}$', re.I | re.S)


def _blocks(text):
    question, answer, start = None, None, 0
    for number, line in enumerate(text.splitlines(), 1):
        match = _MARKER.fullmatch(line)
        if match and match[1].lower() in _QUESTIONS:
            if question is not None:
                if not answer or not ''.join(answer).strip():
                    raise ValueError(f'第 {start} 行的问题缺少答案，请另起一行写 A:。')
                yield '\n'.join(question), '\n'.join(answer)
            question, answer, start = [match[2]], None, number
        elif match:
            if question is None or answer is not None:
                raise ValueError(f'请检查第 {number} 行，每个 A: 前需要一个对应的 Q:。')
            answer = [match[2]]
        elif question is None:
            if line.strip():
                raise ValueError(f'第 {number} 行未识别。请从 Q: 开始，或粘贴 Excel 两列。')
        elif line.strip().startswith('\x60\x60\x60'):
            raise ValueError('请只复制问答正文，移除多余的代码框标记。')
        else:
            (answer if answer is not None else question).append(line)
    if question is not None:
        if answer is None or not ''.join(answer).strip():
            raise ValueError(f'第 {start} 行的问题缺少答案，请另起一行写 A:。')
        yield '\n'.join(question), '\n'.join(answer)


def _rows(text):
    if text.startswith(('[','{')):
        try:
            parsed = json.loads(text)
        except (ValueError,RecursionError):
            raise ValueError('JSON 格式有误。请检查双引号、逗号和括号。') from None
        if isinstance(parsed,dict):
            parsed=[parsed]
        if not isinstance(parsed,list):
            raise ValueError('请粘贴包含 q 和 a 的 JSON 数组。')
        for n, record in enumerate(parsed,1):
            if not isinstance(record,dict) or not all(isinstance(record.get(k),str) for k in ('q','a')):
                raise ValueError(f'第 {n} 条 JSON 需要字符串字段 q 和 a。')
            forms=record.get('variants',[])
            if not isinstance(forms,list):
                raise ValueError(f'第 {n} 条的其他问法需要文本数组。')
            yield record['q'], record['a'], variants_for(record['q'],forms)
    elif '\t' in text.partition('\n')[0] and not _MARKER.match(text.partition('\n')[0]):
        reader=csv.reader(io.StringIO(text),delimiter='\t',strict=True)
        try:
            for fields in reader:
                if not fields or not any(x.strip() for x in fields):
                    continue
                if len(fields)!=2:
                    raise ValueError(f'第 {reader.line_num} 行不是两列，请只复制问题列和答案列。')
                if (reader.line_num==1 and fields[0].strip().lower() in _QUESTIONS
                        and fields[1].strip().lower() in ('answer','a','答案','回答','答')):
                    continue
                yield fields
        except csv.Error:
            raise ValueError(f'第 {reader.line_num} 行格式异常，请检查表格中的引号。') from None
    else:
        yield from _blocks(text)


def parse_pairs(text):
    text=text.replace('\r\n','\n').replace('\r','\n').lstrip('\ufeff').strip(' \n')
    if len(text)>2_000_000:
        raise ValueError('内容太长，请分批粘贴，每批不超过 200 万字符。')
    fence=_FENCE.fullmatch(text)
    if fence:
        text=fence[1].strip(' \n')
    pairs=[]
    for n,(q,a,*extra) in enumerate(_rows(text),1):
        if n>1000:
            raise ValueError('每次最多导入 1000 条，请分批粘贴。')
        if not q.strip() or not a.strip() or '\x00' in q+a:
            raise ValueError(f'第 {n} 条问答不完整，请检查问题和答案。')
        try:
            (q+a).encode('utf8')
        except UnicodeError:
            raise ValueError(f'第 {n} 条有无效字符，请检查。') from None
        pair=(q.strip(),a.strip())
        pairs.append((*pair,extra[0]) if extra and extra[0] else pair)
    if not pairs:
        raise ValueError('请先粘贴至少一组完整问答。')
    return pairs


def review_pairs(pairs, existing, variants=None):
    """Use the same ASCII-only case folding as the SQLite NOCASE index."""
    seen={key(q) for _,q,_ in existing}
    seen.update(key(q) for forms in (variants or {}).values() for q in forms)
    fresh, blocks = [], []
    for i,(q,a,*extra) in enumerate(pairs,1):
        forms=extra[0] if extra else []
        if key(q) in seen:
            flag='重复 · 跳过'
        else:
            flag='新增'
            if any(key(s) in seen for s in forms):
                raise ValueError(f'第 {i} 条的其他问法与已有题目重复，请核对后再导入。')
            fresh.append(pairs[i-1])
            seen.update(key(s) for s in [q,*forms])
        extra_text='\n其他问法：'+' / '.join(forms) if forms else ''
        blocks.append(f'{i:02d}  ·  {flag}\nQ: {q}'+extra_text+f'\nA: {a}')
    return fresh, '\n\n'.join(blocks)
