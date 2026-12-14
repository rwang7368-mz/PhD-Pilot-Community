"""Offline interview practice, explicit review export and supervisor notes."""
import json
import random
import time
from PySide6.QtCore import QTimer, QSaveFile, QIODevice, QSettings
from PySide6.QtWidgets import QDialog,QFileDialog,QComboBox,QLineEdit,QCheckBox
from pilot import row,box,label,editor,button


def save_text(path,text):
    f=QSaveFile(str(path))
    data=text.encode('utf-8')
    if not f.open(QIODevice.WriteOnly) or f.write(data)!=len(data) or not f.commit():
        raise OSError('保存失败，请检查目录和写入权限。')


class Mentors(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.owner=w
        self.setWindowTitle('导师背景')
        self.resize(610,420)
        v=box(self,pad=18)
        v.addWidget(label('导师独立背景','title'))
        v.addWidget(label('公共资料仍来自个人资料库。每次只选一位导师，研究方向和契合点不会作为你的个人经历。','muted',True))
        self.list=QComboBox()
        self.list.addItem('公共资料 · 不附加导师背景')
        self.list.addItems(sorted(w.supervisors))
        self.list.addItem('新增导师…')
        v.addWidget(self.list)
        self.name=QLineEdit()
        self.name.setPlaceholderText('导师或课题组名称（仅本地）')
        v.addWidget(self.name)
        self.info=editor(130)
        self.info.setPlaceholderText('研究方向、拟合作课题、相关论文等，最多 1200 字。')
        v.addWidget(self.info)
        self.share=QCheckBox('本次允许云端回答附加此背景（同时需要开启个人资料共享）')
        v.addWidget(self.share)
        self.status=label('仅保存到本机。重新启动后回到公共资料。','muted',True)
        v.addWidget(self.status)
        v.addLayout(row(button('取消',self.reject),None,button('应用',self.apply,'cta')))
        self.list.currentIndexChanged.connect(self.select)
        self.list.setCurrentIndex(max(0,self.list.findText(w.mentor)))
        self.select()

    def select(self):
        i=self.list.currentIndex()
        new=i==self.list.count()-1
        name=self.list.currentText() if i and not new else ''
        self.name.setText(name)
        self.name.setEnabled(new)
        self.info.setPlainText(self.owner.supervisors.get(name,''))
        self.info.setEnabled(bool(i))
        self.share.setEnabled(bool(i))
        self.share.setChecked(bool(name and name==self.owner.mentor and self.owner.mentor_share))

    def apply(self):
        w=self.owner
        name=self.name.text().strip()
        note=self.info.toPlainText().strip()
        if self.list.currentIndex():
            if not name or not 1<=len(note)<=1200 or len(name)>45:
                return self.status.setText('名称须为 1–45 字，背景须为 1–1200 字。')
            if self.name.isEnabled() and self.list.findText(name)>=0:
                return self.status.setText('名称已存在，请在上方直接选择。')
            if self.share.isChecked() and note!=w.supervisors.get(name,'') and not self.name.isEnabled():
                if not w.confirm('背景已经修改，继续允许本次云端回答附加更新后的背景？'):
                    return
            data={**w.supervisors,name:note}
            w.ai_settings.setValue('mentor_notes',json.dumps(data,ensure_ascii=False))
            w.ai_settings.sync()
            if w.ai_settings.status()!=QSettings.Status.NoError:
                return self.status.setText('本机配置写入失败。')
            w.supervisors=data
        if w.mentor!=name or w.mentor_share!=self.share.isChecked() or name:
            w.revoke()
        w.mentor=name
        w.mentor_share=bool(name and self.share.isChecked())
        w.mentor_btn.setText(('导师 · '+name[:8]) if w.mentor_share else '导师背景')
        w.mentor_btn.setToolTip(name or '仅使用公共资料')
        self.accept()


class Rehearse(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.owner=w
        self.setWindowTitle('模拟面试与复盘')
        self.resize(760,630)
        v=box(self,pad=18)
        self.title=label('模拟面试','title')
        self.clock=label('','accent')
        v.addLayout(row(self.title,None,self.clock))
        self.question=label('','heading',True)
        v.addWidget(self.question)
        self.mine=editor(90)
        self.mine.setPlaceholderText('口头练习后，写下你实际说到的要点。这里不录音，不联网。')
        v.addWidget(self.mine)
        self.reference=editor(130,True)
        v.addWidget(self.reference,1)
        self.hint=label('不会自动保存。仅在确认导出后写入本地文件。','muted',True)
        v.addWidget(self.hint)
        self.reveal=button('查看参考',self.show_answer)
        self.again=button('需要加强',lambda:self.next(True))
        self.good=button('已掌握',lambda:self.next(False),'cta')
        self.export=button('保存复盘',self.save,'cta')
        self.finish=button('提前复盘',self.review)
        self.finish.setEnabled(False)
        v.addLayout(row(button('关闭',self.reject),self.finish,None,self.reveal,self.again,self.good,self.export))
        self.deck=random.sample(w.bank.rows,min(5,len(w.bank.rows)))
        self.log=[]
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.update_time)
        self.timer.setInterval(500)
        self.export.hide()
        if self.deck:
            self.ask()
        else:
            self.review()

    def ask(self):
        self.start=time.monotonic()
        self.title.setText(f'模拟面试  {len(self.log)+1} / {len(self.deck)}')
        self.question.setText(self.deck[len(self.log)][1])
        self.mine.clear()
        self.reference.setPlainText('先尝试作答，再对照题库原文。')
        self.reveal.setEnabled(True)
        self.again.setEnabled(False)
        self.good.setEnabled(False)
        self.update_time()
        self.timer.start()

    def update_time(self):
        self.seconds=int(time.monotonic()-self.start)
        self.clock.setText(f'已用 {self.seconds} 秒  /  目标 {self.owner.duration.currentData()} 秒')

    def show_answer(self):
        self.update_time()
        self.timer.stop()
        self.reference.setPlainText(self.deck[len(self.log)][2])
        self.reveal.setEnabled(False)
        self.again.setEnabled(True)
        self.good.setEnabled(True)

    def next(self,weak):
        self.finish.setEnabled(True)
        self.log.append((self.question.text(),self.mine.toPlainText(),self.reference.toPlainText(),self.seconds,weak))
        if len(self.log)<len(self.deck):
            self.ask()
        else:
            self.review()

    def review(self):
        self.timer.stop()
        for b in (self.reveal,self.good,self.again,self.mine,self.finish,self.clock):
            b.hide()
        self.title.setText('本地复盘')
        self.export.show()
        if self.log:
            target=self.owner.duration.currentData()
            self.question.setText(f'已练 {len(self.log)} 题 · 需加强 {sum(t[-1] for t in self.log)} 题 · 超过目标 {sum(t[-2]>target for t in self.log)} 题')
            report=[f'{"需加强" if weak else "已掌握"} · {s} 秒\n问题：{q}\n自述：{m}\n参考：{a}' for q,m,a,s,weak in sorted(self.log,key=lambda r:not r[-1])]
        else:
            self.question.setText('当前会话记录 · 仅包含屏幕上的问题、译文及参考回答，不含音频。')
            report=[]
            for t in self.owner.turns:
                answer=t.get('ai','') if t.get('show_ai') else ''
                if not t.get('show_ai') and t.get('hits'):
                    score,q,a=t['hits'][t['pick']]
                    if score>=.75 or t.get('confirmed_pick'):
                        answer=a
                report.append(f"问题：{t['q']}\n译文：{self.owner.translation(t)}\n参考：{answer}")
        self.export.setEnabled(bool(report))
        self.reference.setPlainText('\n\n'.join(report) or '请先导入题库开始练习，或在实时面试中提交问题。')

    def save(self):
        if not self.owner.confirm('将上方复盘内容保存为本机明文 TXT？内容可能包含个人信息。'):
            return
        path,_=QFileDialog.getSaveFileName(self,'保存复盘','面试复盘.txt','文本 (*.txt)')
        if path:
            try:
                save_text(path,self.reference.toPlainText())
                self.hint.setText('已保存到 '+path)
            except OSError as exc:
                self.hint.setText(str(exc))
