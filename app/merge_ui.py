"""Local review of similar questions, with one explicit commit per group."""
from queue import Empty, SimpleQueue
import sqlite3
import threading

from PySide6.QtCore import Qt, QTimer, QSignalBlocker
from PySide6.QtWidgets import QDialog, QListWidget, QComboBox, QPushButton, QSizePolicy

import core
from pilot import box, button, editor, label, row, async_run
from question_bank import combine_answers, variants_for
from similar_questions import suggest


class MergeDialog(QDialog):
    def __init__(self,owner,selected=None):
        super().__init__(owner)
        self.bank=owner.bank
        self.manual=bool(selected)
        self.groups=[]
        self.group=[]
        self.drafts={}
        self.active=-1
        self.saved_id=None
        self.setWindowTitle('合并相似题 · PhD Pilot')
        area=owner.screen().availableGeometry()
        self.resize(min(990,area.width()-32),min(674,area.height()-42))
        light=owner.day
        muted='#65637a' if light else '#afafbf'
        ink='#272244' if light else '#e7e5ff'
        selected_bg='#ebe8ff' if light else '#2e2b49'
        self.setStyleSheet(f"""
            QListWidget#proposals {{padding:5px;}}
            QListWidget#proposals::item {{padding:12px 10px;border-radius:8px;}}
            QListWidget#proposals::item:selected {{color:{ink};background:{selected_bg};}}
            QPlainTextEdit#forms {{color:{muted};font-size:13px;}}
            QPlainTextEdit#prompt {{font-weight:700;font-size:16px;}}
            QPlainTextEdit#response {{font-size:16px;}}
        """)
        outer=box(self,pad=21)
        outer.setSpacing(13)
        self.note=label('手动选择' if self.manual else '本地查找中…','accent')
        outer.addLayout(row(label('合并相似题','title'),self.note,None,label('仅在本机处理','muted')))
        outer.addWidget(label('合并后保留不同问法，共用一份回答。请核对事实，删去重复或冲突的内容。','muted',True))
        pane=box(horizontal=True)
        pane.setSpacing(20)
        outer.addLayout(pane,1)
        left,right=box(),box()
        pane.addLayout(left,4)
        pane.addLayout(right,6)
        self.compare_btn=button('查看原题',self.originals,'flat')
        left.addLayout(row(label('已选原题' if self.manual else '相似建议','heading'),None,self.compare_btn))
        self.list=QListWidget()
        self.list.setObjectName('proposals')
        self.list.setAccessibleName('已选原题' if self.manual else '相似题组')
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setSpacing(2)
        left.addWidget(self.list,1)
        self.tip=label('点击左侧题目可将其设为主问题。' if self.manual else
                       '要自行分组，可返回题库，按住 Ctrl 或 Shift 多选题目。','muted',True)
        left.addWidget(self.tip)
        self.primary=QComboBox()
        self.primary.setPlaceholderText('自定义主问题')
        self.primary.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.primary.setMinimumContentsLength(11)
        self.primary.setMaximumWidth(192)
        self.primary.setAccessibleName('从原题选择主问题')
        right.addLayout(row(label('主问题','heading'),None,self.primary))
        self.prompt=editor(62)
        self.prompt.setObjectName('prompt')
        self.prompt.setAccessibleName('编辑主问题')
        self.prompt.setPlaceholderText('选择题组后，可在此修改主问题')
        self.prompt.setMaximumHeight(82)
        right.addWidget(self.prompt)
        self.forms_title=label('保留的其他问法','muted')
        right.addWidget(self.forms_title)
        self.forms=editor(53,True)
        self.forms.setMaximumHeight(84)
        self.forms.setObjectName('forms')
        self.forms.setAccessibleName('保留的其他问法')
        right.addWidget(self.forms)
        self.length=label('','muted')
        right.addLayout(row(label('合并后的回答','heading'),None,self.length))
        self.response=editor(88)
        self.response.setObjectName('response')
        self.response.setAccessibleName('编辑合并回答')
        self.response.setPlaceholderText('不同的答案将分段排列，可直接编辑')
        right.addWidget(self.response,1)
        self.message=label('可在题库选中合并后的题目，点击「撤销合并」恢复原题。','muted',True)
        self.message.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.cancel=button('取消',self.reject)
        self.save_btn=button('确认合并',self.save,'cta')
        footer=row(self.message,self.cancel,self.save_btn)
        footer.setStretch(0,1)
        outer.addLayout(footer)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.list.currentRowChanged.connect(self.choose)
        self.primary.activated.connect(self.set_primary)
        self.prompt.textChanged.connect(self.update_preview)
        self.response.textChanged.connect(self.update_preview)
        self.update_preview()
        self.stop=threading.Event()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.finished.connect(self.end)
        if self.manual:
            self.fill([('手动选择',selected)],'')
        else:
            self.scan(owner.index)

    def scan(self,index):
        rows,features=index.rows,index.matrix
        self.queue=SimpleQueue()
        queue,stop=self.queue,self.stop
        self.timer.start(50)
        def work():
            matrix=features
            if matrix is None and not stop.is_set():
                try:
                    temp=core.Index(rows)
                    temp.build()
                    matrix=temp.matrix
                except Exception:
                    matrix=None
            if not stop.is_set():
                try:
                    groups=suggest(rows,matrix,stop.is_set)
                    queue.put((groups,'语义 + 关键词' if matrix is not None else '关键词比对'))
                except Exception:
                    queue.put(([],'查找未完成'))
        async_run(work)

    def end(self,*_):
        self.timer.stop()
        self.stop.set()

    def poll(self):
        try:
            groups,mode=self.queue.get_nowait()
        except Empty:
            return
        self.timer.stop()
        self.fill(groups,mode)

    def fill(self,groups,mode):
        self.groups=groups
        if self.manual:
            self.note.setText(f'已选 {len(groups[0][1])} 题')
            for i,(_,q,a) in enumerate(groups[0][1],1):
                self.list.addItem(f'{i:02}    {q}\n{a[:105]}'+('…' if len(a)>105 else ''))
        else:
            self.note.setText(f'全库{mode}   ·   {len(groups)} 组')
            for i,(reason,group) in enumerate(groups,1):
                sample='\n'.join(q[:100]+('…' if len(q)>100 else '') for _,q,_ in group[:2])
                self.list.addItem(f'{i:02}    {reason}   ·   {len(group)} 题\n\n{sample}')
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.message.setText('请返回题库按 Ctrl 或 Shift 多选要合并的题目。')
            self.list.addItem('本次没有找到可推荐的题组。' if mode!='查找未完成' else '暂时无法查找，请手动选择。')
            self.list.item(0).setFlags(Qt.NoItemFlags)
            self.cancel.setText('返回题库')

    def choose(self,i):
        if i<0 or not self.groups:
            return
        if self.manual and self.group:
            self.set_primary(i)
            return
        if self.active>=0:
            self.drafts[self.active]=(self.primary.currentIndex(),self.prompt.toPlainText(),self.response.toPlainText())
        self.active=i
        self.group=self.groups[i][1]
        n,q,a=self.drafts.get(i,(0,self.group[0][1],combine_answers(self.group)))
        with QSignalBlocker(self.primary):
            self.primary.clear()
            for j,(_,text,_) in enumerate(self.group):
                self.primary.addItem(f'采用第 {j+1} 题')
                self.primary.setItemData(j,text,Qt.ToolTipRole)
            self.primary.setCurrentIndex(n)
        self.prompt.setPlainText(q)
        self.response.setPlainText(a)
        self.save_btn.setText(f'确认合并 {len(self.group)} 题')
        self.update_preview()

    def set_primary(self,i):
        if 0<=i<len(self.group):
            self.primary.setCurrentIndex(i)
            if self.manual:
                with QSignalBlocker(self.list):
                    self.list.setCurrentRow(i)
            self.prompt.setPlainText(self.group[i][1])

    def update_preview(self):
        q=self.prompt.toPlainText().strip()
        a=self.response.toPlainText().strip()
        enabled=bool(self.group)
        if enabled:
            index=next((i for i,r in enumerate(self.group) if r[1]==q),-1)
            self.primary.setCurrentIndex(index)
        for item in (self.prompt,self.response,self.compare_btn,self.primary):
            item.setEnabled(enabled)
        self.save_btn.setEnabled(enabled and bool(q and a))
        forms=variants_for(q,(s for uid,title,_ in self.group for s in self.bank.questions(uid,title)))
        self.forms_title.setText(f'保留的其他问法   ·   {len(forms)}')
        text='\n'.join('•  '+s for s in forms)
        if self.forms.toPlainText()!=text:
            self.forms.setPlainText(text)
        self.length.setText(f'{len(a)} 字符'+('  ·  AI 参考只取前 1600 字符' if len(a)>1600 else ''))

    def originals(self):
        d=QDialog(self)
        d.setWindowTitle('原题对照')
        d.resize(min(self.width()-36,760),min(self.height()-36,560))
        layout=box(d,pad=18)
        layout.addWidget(label('原题与答案','heading'))
        view=editor(100,True)
        view.setPlainText('\n\n'.join(f'{i:02}   {q}\n'+
            ''.join(f'·  {alt}\n' for alt in self.bank.variants.get(uid,()))+'\n'+a
            for i,(uid,q,a) in enumerate(self.group,1)))
        layout.addWidget(view,1)
        layout.addWidget(button('返回核对',d.accept))
        d.exec()
        d.deleteLater()

    def save(self):
        if not self.save_btn.isEnabled():
            return
        try:
            self.saved_id=self.bank.merge(self.group,self.prompt.toPlainText(),self.response.toPlainText())
        except ValueError as exc:
            self.message.setText(str(exc))
            self.message.setObjectName('accent')
            self.message.style().polish(self.message)
            return
        except (sqlite3.Error,RecursionError):
            self.message.setText('合并未完成，原题仍保留。请检查磁盘空间或题库是否被占用。')
            return
        self.accept()
