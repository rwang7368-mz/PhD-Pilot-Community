"""Subject-specific technical examples, isolated from the applicant's SQLite data."""
import subjects
import re
from pathlib import Path

from PySide6.QtWidgets import (QCheckBox,QComboBox,QDialog,QLineEdit,QListWidget,QFileDialog,QMessageBox,
                               QPlainTextEdit,QWidget,QApplication)
import core
import retrieval
import pilot
from pilot import box,button,label,row


class Library:
    def __init__(self,settings):
        self.settings=settings
        self.enabled=False
        self.local=settings.value('cfd_local',True,type=bool)
        self.catalog=subjects.Catalog(settings)
        self.activate(self.catalog.selected)

    def activate(self,name):
        self.subject=name
        self.is_cfd=name==subjects.CFD
        self.cards=self.catalog.packs[name]
        self.answers={r['a'] for cards in self.catalog.packs.values() for r in cards}
        self.index=core.Index([(r['id'],r['q'],r['a']) for r in self.cards],
                              {r['id']:[r['en'],r['cn']] for r in self.cards})
        self.terms=[set(retrieval.tokens(r['en']+' '+r['cn']+' '+r['q'])) for r in self.cards]
        self.started=False
        if self.enabled or self.local:
            self.start()

    def start(self):
        if not self.started:
            self.started=True
            index=self.index
            pilot.async_run(lambda:self.build(index))

    def build(self,index=None):
        index=index or self.index
        try:
            index.build()
        except Exception:
            # Offline lexical search remains available.
            index.matrix=None

    def toggle(self,checked):
        self.enabled=checked
        if checked:
            self.start()

    def toggle_local(self,checked):
        self.local=checked
        self.settings.setValue('cfd_local',checked)
        self.settings.sync()
        if checked:
            self.start()

    def matches(self,query):
        terms=query.specific-set('data result training experience academic interest goal field use challenge limit limitation important different difference main'.split())
        # Preserve explicit technical terms when previous questions have high semantic overlap.
        direct=query.question.casefold()
        for r in self.cards:
            if direct in (r['q'].casefold(),r['en'].casefold(),r['cn']):
                return [(1.,r)]
        if query.intro:
            return []
        if not self.is_cfd:
            return [(h.score,self.cards[h.index]) for h in self.index.questions(query)
                    if h.score>=.56 or (h.score>=.36 and terms & self.terms[h.index])][:2]
        if not query.history and terms and terms <= {'validate','validated','validation','evaluate','evaluated','evaluation','test','tested','testing'}:
            return []
        aliases=[(r'\by(?:\+|⁺| plus\b)','Wall units and y+'),
                 (r'\b(?:percentage|percent|relative)\b.*\b(?:reduction|improvement|error)\b','Quantity of interest (QoI)'),
                 (r'werner[\s–-]*wengle','Werner–Wengle model'),
                 (r'\bunseen (?:bump|geometr\w*|shape\w*)','Geometry holdout'),
                 (r'\bwall\s*shear\s*stress\b','wallShearStress'),
                 (r'\bskin friction coefficient','Signed skin friction coefficient'),
                 (r'\bgrid convergence\b','Grid convergence'),
                 (r'\b(?:statistical|sampling) uncertainty','Sampling uncertainty'),
                 (r'\b(?:soft|hard) gating','Hard vs soft gating')]
        priority=[r for pattern,name in aliases if re.search(pattern,direct)
                  for r in self.cards if r['en']==name]
        if priority:
            return [(.95,r) for r in priority[:2]]
        hits=self.index.questions(query)
        out=[]
        for h in hits:
            r=self.cards[h.index]
            overlap=terms & self.terms[h.index]
            if not overlap or h.score<.38:
                continue
            if len(overlap)==1 and h.score<.51 and not overlap & set(retrieval.tokens(r['en']+' '+r['cn'])):
                continue
            if out and h.score<max(.48,out[0][0]-.09):
                continue
            out.append((h.score,r))
        return out[:2]

    def attach(self,data,details,matches):
        # Users may have imported the previously distributed JSON as personal QA.
        if 'references' in data:
            keep=[(x,y) for x,y in zip(data['references'],details['qa_why']) if x['a'] not in self.answers]
            data['references']=[x for x,y in keep]
            details['qa_why']=[y for x,y in keep]
        if self.enabled and matches:
            details['technical_subject']=self.subject
            details['technical_sources']=[r['source'] for _,r in matches]
            details['technical_notes']=[r['note'] for _,r in matches if r['note']]
            data['technical_context']=[dict(topic=r['en'],question=r['q'],example=r['a']) for _,r in matches]
            if not self.is_cfd:
                data['technical_domain']='general'
                return
            # Avoid sending unrelated personal material for purely technical questions.
            words=set(retrieval.tokens(' '.join([data['question'],*data.get('prior_questions',[])])))
            words-=retrieval.GENERIC | set('flow test testing evaluate training prediction result check data compare turbulence turbulent field error different improve include combine statistical accurate guarantee matching long'.split())
            def related(text):
                return bool(words.intersection(retrieval.tokens(text)))
            if words and 'references' in data:
                keep=[(x,y) for x,y in zip(data['references'],details['qa_why']) if related(x['q']+' '+x['a'])]
                data['references']=[x for x,y in keep]
                details['qa_why']=[y for x,y in keep]
            if words and 'profile' in data:
                keep=[(x,y) for x,y in zip(data['profile'],details['why']) if x['role']=='background' or related(x['fact'])]
                data['profile']=[x for x,y in keep]
                details['why']=[y for x,y in keep]
            caveats={
                'Werner–Wengle model':'Describe only the documented coupling and validation. Omit ALL assertions about replacement, retention, blending, implementation order and code unless explicitly documented. Silence is not evidence either way.',
                'Galilean invariance':'A change in predicted stress can reveal a failure of model invariance as well as input-processing or numerical errors.',
                'Matching height':'Resolve energetic eddies where model assumptions hold. A log layer may be absent in separated flow. Hold the grid fixed when varying height.',
                'Wall units and y+':'Define y+ = y u_tau / nu. Near separation, local shear approaches zero so y+ collapses even at fixed spacing. It remains defined but is a poor resolution indicator.',
                'Signed skin friction coefficient':'Fix the reference tangent before inspecting flow reversal. Verify traction sign and field units first. Use Cf = signed traction / q_ref where q_ref = 0.5 rho_ref U_ref^2 is already the full reference dynamic pressure. State this formula explicitly.',
                'POD vs DMD':'POD orders variance under the chosen norm. DMD eigenvalues encode frequency and growth, with no unique mode ranking.',
                'A priori vs a posteriori':'Use the phrases an a priori test and an a posteriori test. Generalisation also requires held-out cases.',
                'Grid convergence':'If grid differences are smaller than sampling uncertainty the test is inconclusive, never proof of convergence. Extend averaging and repeat refinement at controlled time-step error.',
                'Sampling uncertainty':'Discard transients, use sufficiently long weakly correlated blocks. Overlapping uncertainty intervals do not establish convergence.',
                'Quantity of interest (QoI)':'For missing percentages, describe what baseline, metric and case need checking. Do not infer how the applicant assessed the result.',
                'Energy spectrum':'Shell-averaged energy does not determine individual modal amplitudes or phases.',
                'Separation and reattachment':'Specify a statistically two-dimensional mean flow and a fixed downstream tangent. Use mean tangential stress sign changes and mean streamlines.',
                'Turbulent flow super-resolution':'Testing or comparing multiple scales does not establish success. Report the checks performed, not unsupported outcomes.',
                'Physics-informed residuals':'Residual penalties encourage consistency, without guaranteeing exact conservation or measured improvement.',
                'Sparsity-promoting DMD (SpDMD)':'Sparsity selects modes by penalising amplitudes. Refinement goals are not proof of structure preservation.',
            }
            for entry in data['technical_context']:
                if entry['topic'] in caveats:
                    entry['qualification']=caveats[entry['topic']]

    def complete_summary(self,text,data,notes=None):
        if not text.strip() or '中文要点' in text or '[服务异常' in text or '[已停止]' in text:
            return text
        topics={x['topic'] for x in data.get('technical_context',[])}
        if notes is None:
            notes=[r['note'] for r in self.cards if r['en'] in topics and r['note']]
        if not notes:
            return text
        return text.rstrip()+'\n中文要点：【本地技术卡提示】'+' '.join(notes)


class Browser(QDialog):
    def __init__(self,owner):
        super().__init__(owner)
        self.lib=owner.cfd
        self.setWindowTitle('专业技术库 · PhD Pilot')
        self.resize(940,640)
        layout=box(self,pad=18)
        self.count=label('','accent')
        layout.addLayout(row(label('专业技术库','title'),self.count,None,label('独立参考 · 不写入个人经历','muted')))
        self.subject=QComboBox()
        self.subject.addItems(list(self.lib.catalog.packs))
        self.subject.setCurrentText(self.lib.subject)
        self.subject.setMaximumWidth(380)
        layout.addLayout(row(label('当前专业','accent'),self.subject,None,
                             button('导出当前库',self.export_pack),button('导入专业库',self.import_pack,'cta')))
        if self.lib.catalog.errors:
            layout.addWidget(label('部分专业库无法加载，请核对当前选择和文件格式。','muted'))
        self.search=QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText('搜索中英文术语、问题、回答或提示')
        self.group=QComboBox()
        self.group.addItems(['全部方向',*dict.fromkeys(r['cat'] for r in self.lib.cards)])
        filters=box(horizontal=True)
        filters.addWidget(self.search,1)
        filters.addWidget(self.group)
        layout.addLayout(filters)
        panes=box(horizontal=True)
        layout.addLayout(panes,1)
        self.list=QListWidget()
        self.list.setWordWrap(True)
        self.list.setSpacing(3)
        panes.addWidget(self.list,2)
        sheet=QWidget()
        panes.addWidget(sheet,3)
        right=box(sheet)
        self.topic=label('','accent',True)
        self.question=label('','heading',True)
        self.answer=QPlainTextEdit()
        self.answer.setReadOnly(True)
        self.note=label('','muted',True)
        self.source=label('','muted',True)
        self.copy=button('复制文献链接',self.copy_url)
        right.addWidget(self.topic)
        right.addWidget(self.question)
        right.addWidget(self.answer,1)
        right.addWidget(self.note)
        right.addWidget(self.source)
        right.addLayout(row(self.copy,None,button('关闭',self.accept,'cta')))
        self.local=QCheckBox('在面试回答候选中显示当前专业的技术示例')
        self.local.setChecked(self.lib.local)
        self.local.toggled.connect(self.lib.toggle_local)
        layout.addWidget(self.local)
        self.share=QCheckBox('向 DeepSeek 发送最多 2 条当前专业的相关示例 · 仅云端生成回答时发送')
        self.share.setChecked(self.lib.enabled)
        layout.addWidget(self.share)
        layout.addWidget(label('技术共享仅本次生效。浏览不联网，示例不代表个人经历。云端附加内容可在「查看依据」中核对。','muted',True))
        self.share.toggled.connect(self.lib.toggle)
        self.search.textChanged.connect(self.refresh)
        self.group.currentIndexChanged.connect(self.refresh)
        self.list.currentRowChanged.connect(self.display)
        self.subject.currentTextChanged.connect(self.switch)
        self.refresh()

    def switch(self,name):
        self.lib.activate(name)
        self.lib.settings.setValue('technical_subject',name)
        self.lib.settings.sync()
        self.search.clear()
        self.group.blockSignals(True)
        self.group.clear()
        self.group.addItems(['全部方向',*dict.fromkeys(r['cat'] for r in self.lib.cards)])
        self.group.blockSignals(False)
        self.refresh()

    def import_pack(self):
        path,_=QFileDialog.getOpenFileName(self,'导入专业技术库','','JSON (*.json)')
        if not path:
            return
        try:
            name,cards=subjects.read(Path(path))
            info='云端回答可发送最多 2 条相关示例。' if self.lib.enabled else '当前已关闭技术示例共享。'
            if QMessageBox.question(self,'导入专业技术库',f'导入并切换到「{name}」共 {len(cards)} 张卡片？\n{info}')!=QMessageBox.Yes:
                return
            self.lib.catalog.install(name,cards)
            self.subject.addItem(name)
            self.subject.setCurrentText(name)
        except (OSError,ValueError,RecursionError) as exc:
            QMessageBox.warning(self,'未导入',str(exc))

    def export_pack(self):
        path,_=QFileDialog.getSaveFileName(self,'导出专业技术库','专业技术库.json','JSON (*.json)')
        if path:
            try:
                Path(path).write_text(subjects.encode(self.lib.subject,self.lib.cards),encoding='utf8')
            except OSError as exc:
                QMessageBox.warning(self,'未导出',str(exc))

    def refresh(self):
        words=self.search.text().casefold().split()
        self.list.clear()
        self.rows=[r for r in self.lib.cards if (not self.group.currentIndex() or r['cat']==self.group.currentText())
                   and all(w in ' '.join(r[k] for k in ('en','cn','q','a','note')).casefold() for w in words)]
        self.count.setText(f'{len(self.rows)} / {len(self.lib.cards)}')
        for r in self.rows:
            self.list.addItem(f"{r['id']:02}   {r['cn']}")
            self.list.item(self.list.count()-1).setToolTip(r['en'])
        self.list.setCurrentRow(0 if self.rows else -1)
        self.display(self.list.currentRow())

    def display(self,i):
        r=self.rows[i] if i>=0 else None
        self.copy.setEnabled(bool(r and r['source'][1]))
        self.topic.setText(r['en'] if r else '未找到匹配条目')
        self.question.setText(r['q'] if r else '请更换关键词或方向。')
        self.answer.setPlainText(r['a'] if r else '')
        self.note.setText(r['note'] if r else '')
        self.source.setText('延伸阅读 · '+r['source'][0] if r and r['source'][0] else '')
        self.copy.setText('复制文献链接')

    def copy_url(self):
        QApplication.clipboard().setText(self.rows[self.list.currentRow()]['source'][1])
        self.copy.setText('已复制')
