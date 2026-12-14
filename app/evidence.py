"""Local inspection of a single answer request. Show the exact bounded payload."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QScrollArea, QWidget
from pilot import label, row, box, card, button


class EvidenceDialog(QDialog):
    def __init__(self,owner,turn):
        super().__init__(owner)
        data,details=turn['materials']
        self.setWindowTitle('本题依据 · PhD Pilot')
        self.resize(775,630)
        layout=box(self,pad=18)
        layout.addLayout(row(label('本题依据','title'),label(f"Q{turn['row']+1:02}",'accent'),None,
                             label(turn['context_note'],'muted')))
        status='本次请求附带的内容，模型未必逐条采用。'
        if turn.get('ai_busy'):
            status='正在生成，下方显示本次请求准备的内容。'
        elif '[服务异常' in turn.get('ai','') or '[已停止]' in turn.get('ai',''):
            status='本次请求未完成，下方显示准备的内容，不代表服务已收到。'
        layout.addWidget(label(status+' 来源文件名和匹配说明仅本机可见。','muted',True))
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sheet=QWidget()
        scroll.setWidget(sheet)
        body=box(sheet,pad=5)
        layout.addWidget(scroll,1)

        head=card(body)
        previous=data.get('prior_questions',[])
        if previous:
            head.addWidget(label('关联前问  ·  从早到晚','accent'))
            for i,q in enumerate(previous,1):
                head.addWidget(label(f'{i}.   {q}','muted',True))
        head.addWidget(label('当前问题','accent'))
        head.addWidget(label(data['question'],'heading',True))
        if data.get('lab_context'):
            head.addWidget(label('导师背景 · 不属于个人经历','accent'))
            head.addWidget(label(data['lab_context'],'',True))

        facts=data.get('profile',[])
        why=details['why']
        basic=sum(f['role']=='background' for f in facts)
        expanded=sum(s[2] for s in why)+sum(q[1] for q in details['qa_why'])
        limit=details['limit']
        desc={5:'简单',8:'普通',12:'复杂'}[limit]
        group=card(body)
        group.addLayout(row(label('个人资料','heading'),None,label(
            f'{desc}问题   ·   {len(facts)} / {limit} 条   ·   含 {basic} 条背景' if 'profile' in data else '未授权','accent')))
        if 'profile' not in data:
            group.addWidget(label('本次生成未启用个人资料共享。','muted',True))
        elif len(facts)==basic:
            group.addWidget(label('未找到更多相关资料。可在个人资料库补充该主题，或将追问中的代词换成具体名称。','muted',True))
        pairs=list(zip(facts,why))
        for n,(record,(source,reason,broad)) in enumerate(pairs[basic:],1):
            tag=('扩展检索 · ' if broad else '')+reason
            group.addWidget(label(f"{n:02}   {record['category']}   ·   {tag}   /   {source}",'accent',True))
            group.addWidget(label(record['fact'],'',True))
        if basic:
            group=card(body)
            group.addWidget(label('精简背景','heading'))
            for record,(source,_,_) in pairs[:basic]:
                group.addWidget(label(f"{record['category']}   /   {source}",'accent',True))
                group.addWidget(label(record['fact'],'',True))

        group=card(body)
        refs=data.get('references',[])
        group.addLayout(row(label('面试问答','heading'),None,label(
            f'{len(refs)} / 3 条' if 'references' in data else '未授权','accent')))
        if not refs:
            group.addWidget(label('已拓宽检索，仍无匹配问答。' if 'references' in data else '本次生成未启用问答共享。','muted',True))
        for n,(pair,(reason,broad)) in enumerate(zip(refs,details['qa_why']),1):
            tag=('扩展检索 · ' if broad else '')+reason
            group.addWidget(label(f'{n:02}   {tag}','accent',True))
            group.addWidget(label('Q   '+pair['q'],'heading',True))
            group.addWidget(label('A   '+pair['a'],'',True))
        if 'technical_context' in data:
            group=card(body)
            examples=data['technical_context']
            group.addWidget(label(f"专业技术库 · {details.get('technical_subject','')} · {len(examples)} / 2 条 · 通用示例，不属于个人经历",'heading',True))
            if not examples:
                group.addWidget(label('未匹配到相关技术条目。','muted'))
            for item,(name,url) in zip(examples,details['technical_sources']):
                group.addWidget(label(item['topic'],'accent',True))
                group.addWidget(label(item['question'],'heading',True))
                group.addWidget(label(item['example'],'',True))
                if item.get('qualification'):
                    group.addWidget(label(item['qualification'],'accent',True))
                if name or url:
                    group.addWidget(label('延伸阅读 · '+name+'\n'+url,'muted',True))
        body.addStretch()
        foot=f'扩展匹配 {expanded} 条，请核对关联性。' if expanded else '仅保留在当前会话，清空会话后移除。'
        layout.addLayout(row(label(foot,'muted'),None,button('关闭',self.accept,'cta')))
