"""Reviewable local personal profile and consent-gated DeepSeek extraction."""
from pathlib import Path
from queue import SimpleQueue, Empty
import threading
import sqlite3
from dataclasses import replace

from PySide6.QtCore import Qt,QTimer,QSignalBlocker,Signal
from PySide6.QtGui import QKeySequence,QShortcut
from PySide6.QtWidgets import (QApplication,QDialog,QWidget,QStackedWidget,QComboBox,QListWidget,QPlainTextEdit,
    QListWidgetItem,QFileDialog,QLineEdit,QMessageBox,QCheckBox,QPushButton)
import personal as pm
from pilot import label,button,box,row,editor,card,async_run


def local_files(source):
    """Explorer supplies file URLs. Never interpret pasted prose as a filename."""
    if source is None or not source.hasUrls():
        return []
    return [Path(url.toLocalFile()) for url in source.urls() if url.isLocalFile() and url.toLocalFile()]


class MaterialEditor(QPlainTextEdit):
    files_pasted=Signal(list)

    def canInsertFromMimeData(self,source):
        return bool(local_files(source)) or super().canInsertFromMimeData(source)

    def insertFromMimeData(self,source):
        paths=local_files(source)
        if paths:
            self.files_pasted.emit(paths)
        else:
            super().insertFromMimeData(source)


class ProfileDialog(QDialog):
    def __init__(self,owner):
        super().__init__(owner)
        self.owner = owner
        self.db = owner.profile
        self.setWindowTitle('个人资料库 · PhD Pilot')
        self.resize(920,650)
        self.docs = []
        self.paths = []  # Only used locally to avoid adding the same file twice.
        self.pending = []
        self.queue = SimpleQueue()
        self.stop = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        layout = box(self,pad=20)
        self.title = label('个人资料库','title')
        self.counter = label('','accent')
        layout.addLayout(row(self.title,None,self.counter))
        self.pages = QStackedWidget()
        layout.addWidget(self.pages,1)
        for method in (self.library,self.prepare,self.review):
            page = QWidget()
            method(box(page))
            self.pages.addWidget(page)
        self.status = label('','muted',True)
        layout.addWidget(self.status)
        self.home()
        for btn in self.findChildren(QPushButton):
            btn.setAutoDefault(False)

    def library(self,v):
        c = card(v)
        c.addWidget(label('从申请材料整理个人经历','heading'))
        c.addWidget(label('支持 Word、文本型 PDF、Excel、PowerPoint、TXT、Markdown、CSV、TSV 和 JSON。点「粘贴材料」后可直接粘贴文件或正文。','muted',True))
        c.addLayout(row(button('选择文件',self.files,'cta'),button('粘贴材料',self.paste),
                        button('从题库整理',self.from_bank),None,button('手动新增',lambda:self.edit(None))))
        self.search = QLineEdit()
        self.search.setPlaceholderText('搜索已确认的信息、分类或来源')
        self.search.textChanged.connect(self.list_saved)
        v.addWidget(self.search)
        self.saved = QListWidget()
        self.saved.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.saved.setWordWrap(True)
        self.saved.itemDoubleClicked.connect(lambda *_:self.edit(self.current_id()))
        v.addWidget(self.saved,1)
        self.sharing = QCheckBox(self.owner.profile_share.text())
        self.sharing.setChecked(self.owner.profile_share.isChecked())
        self.sharing.toggled.connect(self.owner.profile_share.setChecked)
        v.addWidget(self.sharing)
        v.addLayout(row(button('查看 / 编辑',lambda:self.edit(self.current_id())),
                        button('删除',self.delete),None,button('完成',self.accept,'cta')))

    def home(self):
        self.pages.setCurrentIndex(0)
        self.title.setText('个人资料库')
        self.docs.clear()
        self.paths.clear()
        self.pending.clear()
        self.draft.clear()
        self.review_list.clear()
        self.claim.clear()
        self.quote.clear()
        self.search.clear()
        self.list_saved()
        self.status.setText('资料保存在本机。资料共享默认关闭。开启后仅附加已确认的条目，不附加文件名和原文证据。')

    def list_saved(self):
        self.saved.clear()
        text = self.search.text().casefold().strip()
        for uid,f in self.db.entries.items():
            if text in (f.kind+' '+f.text+' '+f.source).casefold():
                item = QListWidgetItem(f'{f.kind}   ·   {f.text}   /   {f.source}')
                item.setData(Qt.UserRole,uid)
                self.saved.addItem(item)
        self.counter.setText(f'已确认 {len(self.db.entries)} 条')
        if self.saved.count():
            self.saved.setCurrentRow(0)

    def current_id(self):
        item = self.saved.currentItem()
        return item.data(Qt.UserRole) if item else -1

    def edit(self,uid):
        if uid == -1:
            self.status.setText('请先选择一条资料。')
            return
        f = self.db.entries[uid] if uid else pm.Fact(pm.TYPES[0],'','手动填写')
        dlg = QDialog(self)
        dlg.setWindowTitle('编辑个人资料' if uid else '手动新增资料')
        dlg.resize(630,420)
        v = box(dlg,pad=18)
        kind = QComboBox()
        kind.addItems(pm.TYPES)
        kind.setCurrentText(f.kind)
        v.addLayout(row(label('分类','heading'),kind,None))
        text = editor(100)
        text.setPlainText(f.text)
        text.setPlaceholderText('填写一条可用于回答的个人事实，最多 500 字。')
        v.addWidget(text)
        if f.quote:
            v.addWidget(label('原文证据  ·  '+f.source,'muted',True))
            original = editor(80,True)
            original.setPlainText(f.quote)
            v.addWidget(original)
        msg = label('保存后将作为已确认资料。','muted')
        v.addWidget(msg)
        def save():
            try:
                count = self.db.save([replace(f,kind=kind.currentText(),text=text.toPlainText())],uid)
                if not count:
                    msg.setText('相同内容已存在。')
                    return
            except (sqlite3.Error,ValueError):
                msg.setText('保存失败。请检查字数、重复资料和写入权限。')
                return
            self.changed()
            dlg.accept()
        v.addLayout(row(None,button('取消',dlg.reject),button('确认保存',save,'cta')))
        dlg.exec()

    def changed(self):
        self.owner.revoke()
        self.owner.profile_status()
        self.list_saved()

    def delete(self):
        uid = self.current_id()
        if uid in self.db.entries and self.confirm('删除这条个人资料和对应的证据摘录？原文件不受影响。'):
            try:
                self.db.remove(uid)
            except sqlite3.Error:
                self.status.setText('删除失败，请检查写入权限。')
                return
            self.changed()

    def confirm(self,text):
        return QMessageBox.question(self,'个人资料库',text,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes

    def prepare(self,v):
        v.addWidget(label('按 Ctrl+V 粘贴文件或文字。每个文件单独预览，可直接修改正文。仅提取可读文字，不识别图片。','muted',True))
        self.sources = QComboBox()
        self.sources.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.sources.currentIndexChanged.connect(self.switch)
        self.paste_files_btn = button('粘贴文件',self.paste_files)
        self.paste_files_btn.setToolTip('在资源管理器中复制一份或多份文件，然后点击这里。已有内容会保留。')
        self.remove_doc = button('移除此份',self.remove_source)
        controls=row(self.sources,self.paste_files_btn,self.remove_doc)
        controls.setStretch(0,1)
        v.addLayout(controls)
        self.draft = MaterialEditor()
        self.draft.setTabChangesFocus(True)
        self.draft.setMinimumHeight(120)
        self.draft.setAccessibleName('材料正文，支持粘贴文件或文字')
        self.draft.setPlaceholderText('在资源管理器中选中文件，按 Ctrl+C，再到这里按 Ctrl+V。\n也可以直接粘贴研究经历、论文摘要、个人陈述等正文。')
        self.draft.files_pasted.connect(self.read_files)
        self.draft.textChanged.connect(self.update_doc)
        # The editor handles ordinary paste itself. Other controls, including the
        # source picker, should forward the same shortcut only on this page.
        self.material_paste = QShortcut(QKeySequence.Paste,v.parentWidget(),activated=self.paste_here)
        self.material_paste.setContext(Qt.WidgetWithChildrenShortcut)
        v.addWidget(self.draft,1)
        self.notice = label('','accent',True)
        v.addWidget(self.notice)
        self.back = button('返回资料库',self.discard)
        self.analyze = button('发送给 DeepSeek 提取',self.start,'cta')
        v.addLayout(row(self.back,None,self.analyze))

    def paste_here(self):
        if not self.stop:
            self.draft.setFocus()
            self.draft.paste()

    def paste_files(self):
        paths=local_files(QApplication.clipboard().mimeData())
        if paths:
            self.read_files(paths)
        else:
            self.status.setText('剪贴板中没有文件。请先在资源管理器中选中文件并按 Ctrl+C。粘贴文字请在正文区按 Ctrl+V。')
            self.draft.setFocus()

    def switch(self,i):
        with QSignalBlocker(self.draft):
            self.draft.setPlainText(self.docs[i][1] if 0<=i<len(self.docs) else '')
        self.update_doc()

    def update_doc(self):
        i = self.sources.currentIndex()
        if not 0<=i<len(self.docs):
            return
        self.docs[i][1] = self.draft.toPlainText()
        n = sum(len(value) for _,value in self.docs)
        self.counter.setText(f'{len(self.docs)} 份材料   ·   {n:,} 字符')
        valid = 0<n<=pm.LIMIT and all(t.strip() for _,t in self.docs)
        self.analyze.setEnabled(valid and not self.stop)
        self.notice.setText('发送前请逐份核对。姓名、电话、地址等信息可自行删减。' if valid else
                            '每份材料均需有正文，每批合计不超过 18 万字符。')

    def remove_source(self):
        i = self.sources.currentIndex()
        if i>=0:
            self.docs.pop(i)
            self.paths.pop(i)
            if self.docs:
                self.preview(self.docs,min(i,len(self.docs)-1),self.paths)
            else:
                self.home()

    def preview(self,docs,index=0,paths=None):
        self.docs = [list(d) for d in docs]
        self.paths = list(paths) if paths is not None else [None]*len(docs)
        self.pages.setCurrentIndex(1)
        self.title.setText('核对材料')
        with QSignalBlocker(self.sources):
            self.sources.clear()
            self.sources.addItems([f'{i+1:02}   /   {s}' for i,(s,_) in enumerate(docs)])
            self.sources.setCurrentIndex(index)
        self.switch(index)
        self.status.setText('仅本地预览。点击提取并确认后，将发送列表中全部正文，可能产生 API 费用。')
        self.draft.setFocus()

    def paste(self):
        self.preview([('粘贴材料','')])

    def from_bank(self):
        if not self.owner.bank.rows:
            self.status.setText('当前题库为空，可先选择文件或粘贴材料。')
            return
        text = '\n\n'.join(f'Q: {q}\nA: {a}' for _,q,a in self.owner.bank.rows)
        self.preview([('已有问答',text)])

    def files(self):
        names,_ = QFileDialog.getOpenFileNames(self,'选择一份或多份材料','',f'申请材料 ({pm.FORMATS})')
        if names:
            self.read_files([Path(name) for name in names])

    def read_files(self,paths):
        if self.stop or not paths or self.pages.currentIndex()==2:
            return
        known=set(self.paths)
        incoming=list(dict.fromkeys(p for p in paths if p not in known))
        skipped=len(paths)-len(incoming)
        if not incoming:
            self.status.setText('这些文件已在列表中。需要重新读取时，请先移除对应材料。')
            return
        # Replace a blank paste placeholder only after at least one file has loaded.
        keep=[(d,p) for d,p in zip(self.docs,self.paths)
              if p is not None or d[0]!='粘贴材料' or d[1].strip()]
        if len(keep)+len(incoming)>20:
            self.status.setText(f'每批最多 20 份材料。已有 {len(keep)} 份，本次最多可再添加 {20-len(keep)} 份。')
            return
        if not self.docs:
            self.paste()
        self.busy(True)
        self.status.setText(f'正在本机读取 {len(incoming)} 份文件…')
        queue,stop = self.queue,self.stop
        def worker():
            loaded,errors = [],[]
            for path in incoming:
                if stop.is_set():
                    return
                try:
                    if path.is_dir():
                        raise ValueError('请选择文件夹中的具体文件。')
                    if not path.is_file():
                        raise ValueError('文件已移动或暂时无法访问。')
                    loaded.append(([path.name,pm.read_source(path)],path))
                except Exception as exc:
                    reason = str(exc) if type(exc) is ValueError else '无法读取，请检查文件格式、密码或权限。'
                    errors.append(path.name+'  ·  '+reason)
            queue.put(('files',(keep,loaded,skipped),errors))
        async_run(worker)

    def busy(self,on):
        self.stop = threading.Event() if on else None
        for obj in (self.draft,self.sources,self.analyze,self.remove_doc,self.paste_files_btn):
            obj.setEnabled(not on)
        self.back.setText('取消处理' if on else '返回资料库')
        if on:
            self.queue = SimpleQueue()
            self.timer.start(90)
        else:
            self.timer.stop()
            self.update_doc()

    def start(self):
        if self.stop or not self.analyze.isEnabled():
            return
        try:
            key = self.owner.active_key()
        except Exception:
            key = ''
        model = self.owner.model.currentText().strip()
        if not key or not model:
            self.status.setText('请先在「DeepSeek 设置」应用密钥并选择模型。材料仍在当前窗口。')
            return
        jobs = [(s,part) for s,t in self.docs for part in pm.chunks(t)]
        if not self.confirm(f'将列表中全部 {len(self.docs)} 份材料的预览正文分 {len(jobs)} 次发送至 DeepSeek（{model}），可能产生费用。请确认已取得授权并移除敏感信息。继续？'):
            return
        self.busy(True)
        self.notice.setText('正在整理资料…')
        self.status.setText('取消会停止后续请求并丢弃结果，已发出的内容无法撤回。')
        queue,stop = self.queue,self.stop
        def worker():
            facts,errors,invalid = [],[],0
            for i,(source,text) in enumerate(jobs,1):
                if stop.is_set():
                    return
                queue.put(('progress',i,len(jobs)))
                try:
                    found,bad = pm.extract(key,model,source,text)
                    facts.extend(found)
                    invalid += bad
                except Exception as exc:
                    code = getattr(exc,'code',None)
                    errors.append(f'第 {i} 段 · {source} · '+(f'HTTP {code}' if code else '请求失败或返回格式异常'))
                    if code in (401,402,403,404,429):
                        errors.append('已停止后续请求，请检查密钥、余额、模型或服务限额。')
                        break
            queue.put(('facts',(facts,invalid),errors))
        async_run(worker)

    def poll(self):
        while self.stop:
            try:
                kind,data,info = self.queue.get_nowait()
            except Empty:
                return
            if kind=='progress':
                self.notice.setText(f'DeepSeek 正在提取   ·   {data} / {info}')
                continue
            self.busy(False)
            if kind=='files':
                keep,loaded,skipped=data
                if loaded:
                    docs,paths=zip(*(keep+loaded))
                    self.preview(docs,len(keep),paths)
                    note=f'，跳过 {skipped} 份重复文件' if skipped else ''
                    self.status.setText(f'已添加 {len(loaded)} 份文件{note}。仅在本机预览，确认提取后才会发送全部正文。')
                else:
                    self.status.setText('没有读入新文件，原有内容已保留。')
                    self.draft.setFocus()
            else:
                self.show_candidates(*data)
            if info:
                QMessageBox.warning(self,'部分材料未处理','\n'.join(info))
            return

    def review(self,v):
        v.addWidget(label('按原文核对身份、日期、贡献与成果状态。只勾选属于自己的事实，修正后再保存。','muted',True))
        pane = box(horizontal=True)
        v.addLayout(pane,1)
        self.review_list = QListWidget()
        self.review_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.review_list.setWordWrap(True)
        self.review_list.currentRowChanged.connect(self.view)
        self.review_list.itemChanged.connect(self.tally)
        pane.addWidget(self.review_list,4)
        right = box()
        pane.addLayout(right,5)
        self.kind = QComboBox()
        self.kind.addItems(pm.TYPES)
        self.kind.currentIndexChanged.connect(self.correct)
        right.addLayout(row(label('个人信息','heading'),None,self.kind))
        self.claim = editor(95)
        self.claim.textChanged.connect(self.correct)
        right.addWidget(self.claim,1)
        self.origin = label('','accent',True)
        right.addWidget(self.origin)
        self.quote = editor(95,True)
        right.addWidget(self.quote,1)
        self.commit = button('确认保存',self.save,'cta')
        v.addLayout(row(button('返回修改材料',self.revise),button('全选',lambda:self.check_all(True)),
                        button('取消全选',lambda:self.check_all(False)),None,self.commit))

    def show_candidates(self,facts,invalid):
        seen = {pm.identity(f.text) for f in self.db.entries.values()}
        self.review_list.clear()
        self.pending = []
        for fact in facts:
            key = pm.identity(fact.text)
            if key and key not in seen:
                self.pending.append(fact)
                seen.add(key)
        info = f'已跳过 {len(facts)-len(self.pending)} 条重复信息、{invalid} 条格式或原文核对未通过的信息。'
        if not self.pending:
            self.status.setText('没有可新增的信息，请核对或缩短材料后重试。'+info)
            return
        self.pages.setCurrentIndex(2)
        self.title.setText('核对 AI 提取结果')
        self.status.setText(info+'只保存勾选的条目、文件名与对应原文摘录。')
        with QSignalBlocker(self.review_list):
            for f in self.pending:
                item = QListWidgetItem(self.summary(f))
                item.setCheckState(Qt.Unchecked)
                self.review_list.addItem(item)
        self.review_list.setCurrentRow(0)
        self.tally()

    @staticmethod
    def summary(f):
        return f'{f.kind}   ·   {f.text[:65]}'+('…' if len(f.text)>65 else '')

    def view(self,i):
        if not 0<=i<len(self.pending):
            return
        f = self.pending[i]
        with QSignalBlocker(self.kind),QSignalBlocker(self.claim):
            self.kind.setCurrentText(f.kind)
            self.claim.setPlainText(f.text)
        self.origin.setText('原文证据  ·  '+f.source)
        self.quote.setPlainText(f.quote)

    def correct(self):
        i = self.review_list.currentRow()
        if 0<=i<len(self.pending):
            f = replace(self.pending[i],kind=self.kind.currentText(),text=self.claim.toPlainText().strip())
            self.pending[i] = f
            self.review_list.item(i).setText(self.summary(f))
            self.tally()

    def check_all(self,on):
        with QSignalBlocker(self.review_list):
            for i in range(len(self.pending)):
                self.review_list.item(i).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.tally()

    def selected(self):
        return [f for i,f in enumerate(self.pending) if self.review_list.item(i).checkState()==Qt.Checked]

    def tally(self):
        chosen = self.selected()
        valid = all(0<len(f.text)<=500 for f in chosen)
        self.counter.setText(f'已勾选 {len(chosen)} / {len(self.pending)} 条' if valid else '每条须为 1 至 500 字')
        self.commit.setEnabled(valid and bool(chosen))

    def save(self):
        chosen = self.selected()
        if not chosen:
            return
        try:
            added = self.db.save(chosen)
        except (ValueError,sqlite3.Error):
            self.status.setText('无法保存，请检查内容和写入权限。')
            return
        self.changed()
        self.home()
        self.status.setText(f'新增 {added} 条，跳过 {len(chosen)-added} 条。'+
            ('本次回答已启用资料共享。' if self.sharing.isChecked() else '如需用于面试回答，请勾选上方的本次授权。'))

    def revise(self):
        if self.confirm('返回材料会丢弃本轮未保存的提取结果。继续？'):
            self.preview(self.docs,paths=self.paths)

    def discard(self):
        if self.stop:
            self.stop.set()
            self.busy(False)
            if not any(t.strip() for _,t in self.docs):
                self.home()
            self.status.setText('已取消，未保存任何新资料。')
        elif not any(t.strip() for _,t in self.docs) or self.confirm('放弃当前未保存的材料并返回？'):
            self.home()

    def reject(self):
        if self.pages.currentIndex()!=0 and not self.confirm('关闭将取消后续处理并放弃未保存的内容。继续？'):
            return
        if self.stop:
            self.stop.set()
        self.timer.stop()
        super().reject()
