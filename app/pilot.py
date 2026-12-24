"""PhD Pilot 0.9 • Windows desktop."""
import json
import html
import re
import sqlite3
import sys
import threading
import time
import urllib.error
from functools import wraps
from pathlib import Path
from queue import SimpleQueue, Empty

from PySide6.QtCore import Qt, QTimer, QSaveFile, QIODevice, QSignalBlocker, QSettings
from PySide6.QtGui import QFont, QShortcut, QIcon
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QFrame, QLabel,
    QVBoxLayout, QHBoxLayout, QPushButton, QComboBox, QPlainTextEdit, QLineEdit,
    QCheckBox, QStackedWidget, QListWidget, QFileDialog, QDialog, QProgressBar,
    QScrollArea, QMessageBox, QSlider, QSizePolicy, QAbstractItemView)

import core
import get_model
import personal
import retrieval
from answer_reading import Passage, passages
from answer_view import AnswerView
from bank_cards import BankList
from pilot_fonts import FONT_CSS, load_aptos
import speech
import device_test
from paste_qa import parse_pairs, review_pairs


def box(parent=None, horizontal=False, pad=0):
    layout = QHBoxLayout(parent) if horizontal else QVBoxLayout(parent)
    layout.setContentsMargins(pad,pad,pad,pad)
    layout.setSpacing(10)
    return layout


def row(*items):
    r = box(horizontal=True)
    for w in items:
        if w is None:
            r.addStretch()
        else:
            r.addWidget(w)
    return r


def label(text='', kind='', wrap=False):
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(kind)
    w.setText(text)
    w.setWordWrap(wrap)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if wrap:
        w.setMinimumWidth(60)
    return w


def button(text, callback, kind=''):
    w = QPushButton(text)
    w.setObjectName(kind)
    w.clicked.connect(lambda: callback())
    w.setCursor(Qt.PointingHandCursor)
    return w


def card(parent, kind='card', stretch=0):
    w = QFrame()
    w.setObjectName(kind)
    parent.addWidget(w,stretch)
    return box(w,pad=16)


def editor(h=120, readonly=False):
    w = QPlainTextEdit()
    w.setReadOnly(readonly)
    w.setMinimumHeight(h)
    w.setTabChangesFocus(True)
    return w


def theme(day):
    load_aptos()
    palette = ('#f3f5fb','#ffffff','#eaeef8','#202338','#5443b2','#515a72','#d9deed','#eeeaff') if day else (
        '#101219','#1a1e29','#242939','#eff1fb','#b5a8ff','#abb4c8','#303649','#2b2744')
    bg,panel,soft,fg,purple,muted,border,tint = palette
    return f"""
    QWidget {{background:{bg};color:{fg};font-family:{FONT_CSS};font-size:10.5pt;}}
    QFrame#card,QWidget#rail,QDialog {{background:{panel};border:1px solid {border};border-radius:13px;}}
    QFrame#question {{background:{tint};border:1px solid {purple};border-radius:14px;}}
    QLabel,QCheckBox {{background:transparent;border:none;}}
    QLabel#title {{font-size:19pt;font-weight:700;}}
    QLabel#brand {{font-size:18pt;font-weight:700;color:{purple};}}
    QLabel#heading {{font-size:12pt;font-weight:600;}}
    QLabel#en {{font-size:16pt;font-weight:700;}}
    QLabel#muted {{font-size:10pt;color:{muted};}}
    QLabel#accent {{color:{purple};font-weight:600;}}
    QPushButton,QLineEdit,QComboBox,QPlainTextEdit,QListWidget {{background:{soft};border:1px solid {border};padding:7px 10px;border-radius:8px;}}
    QPushButton:hover,QPushButton:checked {{background:{tint};color:{purple};border-color:{purple};}}
    QPushButton#nav {{text-align:left;padding:11px 14px;border:none;}}
    QPushButton#cta {{background:#b7aaff;color:#211b3d;font-weight:600;}}
    QPushButton:disabled {{color:{muted};background:{soft};}}
    QPlainTextEdit#answer,QTextEdit#answer {{font-size:14pt;background:{panel};border:none;}}
    QPlainTextEdit:focus,QLineEdit:focus {{border:1px solid {purple};}}
    QComboBox QAbstractItemView {{selection-background-color:{tint};}}
    QListWidget::item {{padding:9px 5px;border-radius:6px;}}
    QListWidget::item:selected {{background:{tint};color:{purple};}}
    QProgressBar {{border:0;background:{soft};max-height:5px;}}
    QProgressBar::chunk {{background:#50c9a7;}}
    QScrollArea {{border:0;}}
    QSlider::groove:horizontal {{background:{soft};height:6px;}}
    QSlider::handle:horizontal {{background:{purple};width:12px;margin:-4px 0;}}
    """


class Float(QWidget):
    def __init__(self, name, width, height, reference=False):
        super().__init__(None,Qt.Window | Qt.WindowStaysOnTopHint)
        self.setWindowTitle('PhD Pilot  /  '+name)
        self.resize(width,height)
        layout = box(self,pad=10)
        self.text = AnswerView(60) if reference else editor(60,True)
        self.text.setObjectName('answer')
        self.fontsize = 16
        self.follow = False
        layout.addWidget(self.text)
        alpha = QSlider(Qt.Horizontal)
        alpha.setRange(35,100)
        alpha.setValue(98)
        alpha.valueChanged.connect(lambda n:self.setWindowOpacity(n/100))
        layout.addLayout(row(label(name,'accent'),None,label('不透明度','muted'),alpha,
                              button('A−',lambda:self.zoom(-1)),button('A+',lambda:self.zoom(1))))
        self.zoom(0)

    def zoom(self,d):
        self.fontsize = max(10,min(36,self.fontsize+d))
        self.text.setStyleSheet(f'#answer{{font-size:{self.fontsize}pt}}')

    def update_text(self, text):
        if text!=self.text.toPlainText():
            self.text.setPlainText(text)
            if self.follow:
                bar = self.text.verticalScrollBar()
                bar.setValue(bar.maximum())

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()


def async_run(fn):
    threading.Thread(target=fn,daemon=True).start()


class PasteDialog(QDialog):
    def __init__(self, owner, paste_now=False):
        super().__init__(owner)
        self.setWindowTitle('粘贴导入 · 面试题库')
        self.resize(740,545)
        self.owner=owner
        self.pending=None
        self.result_text=''
        layout=box(self,pad=20)
        self.heading=label('粘贴问答','title')
        self.step=label('1 / 2   ·   输入','accent')
        layout.addLayout(row(self.heading,None,self.step))
        self.help=label('支持中英文 Q / A、多行答案、Excel 两列和 JSON。每批最多 1000 条。','muted',True)
        layout.addWidget(self.help)
        self.stack=QStackedWidget()
        self.draft=editor(150)
        self.draft.setAccessibleName('粘贴问答文本')
        self.draft.setPlaceholderText(
            '在这里按 Ctrl + V 粘贴一组或多组问答，例如：\n\n'
            'Q: Could you introduce your research?\n'
            'A: My research focuses on ...\n\n'
            'Q: How did you validate your model?\n'
            'A: I compared ...')
        self.preview=editor(150,True)
        self.preview.setAccessibleName('导入预览')
        self.stack.addWidget(self.draft)
        self.stack.addWidget(self.preview)
        layout.addWidget(self.stack,1)
        self.message=label('仅在本机处理。确认导入后才会写入题库。','muted',True)
        layout.addWidget(self.message)
        self.paste_btn=button('从剪贴板粘贴',self.paste)
        self.clear_btn=button('清空',self.draft.clear)
        self.back=button('返回修改',self.edit_again)
        self.back.hide()
        self.cancel=button('取消',self.reject)
        self.next=button('预览导入',self.advance,'cta')
        layout.addLayout(row(self.paste_btn,self.clear_btn,self.back,None,self.cancel,self.next))
        for btn in self.findChildren(QPushButton):
            btn.setAutoDefault(False)
        self.draft.textChanged.connect(self.edited)
        self.edited()
        self.draft.setFocus()
        if paste_now:
            self.paste()

    def paste(self):
        self.draft.paste()
        self.draft.setFocus()
        if not self.draft.toPlainText().strip():
            self.message.setText('剪贴板中没有可用的文字，请复制问答正文后重试。')

    def edited(self):
        self.pending=None
        has_text=bool(self.draft.toPlainText().strip())
        self.next.setEnabled(has_text)
        self.clear_btn.setEnabled(has_text)
        self.message.setText('仅在本机处理。确认导入后才会写入题库。')

    def edit_again(self):
        self.stack.setCurrentWidget(self.draft)
        self.heading.setText('粘贴问答')
        self.step.setText('1 / 2   ·   输入')
        self.help.setText('支持中英文 Q / A、多行答案、Excel 两列和 JSON。每批最多 1000 条。')
        self.back.hide()
        self.paste_btn.show()
        self.clear_btn.show()
        self.next.setText('预览导入')
        self.edited()
        self.draft.setFocus()

    def advance(self):
        if self.stack.currentWidget() is self.draft:
            try:
                pairs=parse_pairs(self.draft.toPlainText())
                self.pending,summary=review_pairs(pairs,self.owner.bank.rows,self.owner.bank.variants)
            except ValueError as exc:
                self.message.setText(str(exc))
                self.draft.setFocus()
                return
            self.total=len(pairs)
            n=len(self.pending)
            self.preview.setPlainText(summary)
            self.stack.setCurrentWidget(self.preview)
            self.heading.setText('核对问答')
            self.step.setText('2 / 2   ·   确认')
            self.help.setText(f'共 {self.total} 条　·　新增 {n} 条　·　重复跳过 {self.total-n} 条')
            self.message.setText('同名问题保留原答案。本批重复时只导入第一条。' if n else '全部问题已存在。修改原答案请返回题库，选中问题后点「编辑」。')
            self.back.show()
            self.clear_btn.hide()
            self.paste_btn.hide()
            self.next.setText(f'确认导入 {n} 条')
            self.next.setEnabled(bool(n))
            self.preview.setFocus()
        elif self.pending:
            try:
                count=self.owner.bank.add(self.pending)
            except Exception:
                self.message.setText('写入题库失败。请检查磁盘空间和题库写入权限后重试。')
                return
            self.result_text=f'已保存 {count} 条，跳过 {self.total-count} 条。'
            self.accept()


def unobstructed_dialog(action):
    """Modal dialogs block input to the independent topmost windows on Windows."""
    @wraps(action)
    def run(self,*args,**kwargs):
        # A nested prompt sees no visible overlays, so only the outer call restores them.
        visible=[w for w in (self.sub,self.ref,getattr(self,'duo',None))
                 if w is not None and w.isVisible() and not w.isMinimized()]
        try:
            for window in visible:
                window.hide()
            return action(self,*args,**kwargs)
        finally:
            if not self.closing and not QApplication.closingDown():
                for window in visible:
                    passive=window.testAttribute(Qt.WA_ShowWithoutActivating)
                    window.setAttribute(Qt.WA_ShowWithoutActivating,True)
                    window.show()
                    window.setAttribute(Qt.WA_ShowWithoutActivating,passive)
    return run


class Pilot(QMainWindow):
    def __init__(self, root=core.ROOT):
        super().__init__()
        self.setWindowTitle('PhD Pilot   /   Community')
        self.downloading = False
        self.testing = None
        self.session_key = ''
        self.resize(1360,910)
        self.root = root
        self.ai_settings = QSettings(str(root/'config'/'reasoning.ini'),QSettings.IniFormat)
        self.effort_boxes = []
        self.bank = core.Bank(root/'knowledge_base'/'personal.sqlite3')
        self.profile = personal.Profile(self.bank.db)
        self.profile_index = None
        self.profile_rev = 0
        self.events = SimpleQueue()
        self.decoder = self.stop_event = None
        self.turns = []
        self.current = self.pending = None
        self.session = self.cloud_epoch = self.index_rev = 0
        self.day = self.closing = False
        self.locked = False
        self.index = None
        self.draft = None
        self.preview_job = None
        self.preview_after = 0
        self.cloud_allowed = False
        self.create_floats()
        shell = QWidget()
        self.setCentralWidget(shell)
        outer = box(shell,True,12)
        nav = QWidget()
        nav.setObjectName('rail')
        nav.setFixedWidth(172)
        side = box(nav,pad=12)
        outer.addWidget(nav)
        side.addWidget(label('◢  PhD Pilot','brand'))
        side.addWidget(label('PhD Pilot Community','muted'))
        side.addSpacing(15)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages,1)
        self.nav = []
        for i,(text,create) in enumerate([('实时面试',self.live),('面试题库',self.library),
                                          ('音频与检测',self.audio),('DeepSeek 设置',self.settings)]):
            b = button(text,lambda j=i:self.goto(j),'nav')
            b.setCheckable(True)
            self.nav.append(b)
            side.addWidget(b)
            page = QWidget()
            layout = box(page,pad=6)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(page)
            self.pages.addWidget(area)
            create(layout)
        side.addStretch()
        side.addWidget(label('独立置顶窗口','muted'))
        side.addWidget(button('双语字幕  ↗',self.sub.toggle))
        side.addWidget(button('参考回答  ↗',self.ref.toggle))
        side.addSpacing(10)
        side.addWidget(button('深浅主题',self.flip))
        self.indicator = label('未采集','accent',True)
        side.addWidget(self.indicator)
        self.side_stop = button('停止采集',self.stop)
        side.addWidget(self.side_stop)
        self.side_stop.hide()
        self.answer.located.connect(self.ref.text.indicate)
        self.ref.text.located.connect(self.answer.indicate)
        self.goto(0)
        self.load_audio()
        self.refresh_bank()
        self.key_state()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.pump)
        self.timer.start(40)
        for shortcut,action in [('Alt+L',self.lock),('Alt+Return',self.ask),('Alt+T',self.sub.toggle)]:
            QShortcut(shortcut,self,activated=action)

    def create_floats(self):
        self.sub = Float('双语字幕',840,315)
        self.sub.follow = True
        self.ref = Float('参考回答',560,670,reference=True)

    def flip(self):
        self.day = not self.day
        QApplication.instance().setStyleSheet(theme(self.day))
        self.paint_turn()

    def goto(self,j):
        if j!=2 and self.testing and not self.downloading:
            self.testing.set()
        self.pages.setCurrentIndex(j)
        if j==1:
            self.items.setFocus()
        for i,b in enumerate(self.nav):
            b.setChecked(i==j)

    def effort_box(self):
        combo = QComboBox()
        for value,name in core.EFFORTS.items():
            combo.addItem('推理 · '+name, value)
        combo.setCurrentIndex(max(0,combo.findData(self.ai_settings.value('effort','disabled'))))
        combo.setToolTip('仅影响下一次 AI 回答。推理可能增加等待时间和费用，翻译始终关闭推理。')
        combo.currentIndexChanged.connect(self.set_effort)
        self.effort_boxes.append(combo)
        return combo

    def set_effort(self,index):
        for combo in self.effort_boxes:
            with QSignalBlocker(combo):
                combo.setCurrentIndex(index)
        self.ai_settings.setValue('effort',self.effort.currentData())
        self.ai_settings.sync()
        if self.ai_settings.status()!=QSettings.NoError:
            self.notice.setText('推理设置仅本次有效，请检查 config 目录写入权限。')

    def live(self,v):
        self.mode = QComboBox()
        self.mode.addItems(['仅本地字幕','本地字幕 + 题库','云端翻译','云端翻译 + 题库 + AI'])
        self.mode.setCurrentIndex(1)
        self.mode.currentIndexChanged.connect(self.mode_change)
        self.start_btn = button('开始采集',self.start,'cta')
        v.addLayout(row(label('实时面试','title'),None,self.mode,button('设备',lambda:self.goto(2)),self.start_btn))
        self.notice = label('先选耳机，再点击开始。也可直接输入英文问题。','muted',True)
        v.addWidget(self.notice)
        r = box(horizontal=True)
        v.addLayout(r,1)
        left,right = box(),box()
        r.addLayout(left,7)
        r.addLayout(right,3)
        c = card(left,'question')
        self.speaker = label('对方 · 双语字幕','accent')
        self.keep = QComboBox()
        self.keep.addItems(['只看当前译文','保留前 1 句','保留前 2 句','保留前 3 句','保留前 5 句'])
        self.keep.setCurrentIndex(max(0,self.keep.findText(self.ai_settings.value('caption_history','保留前 2 句'))))
        self.keep.currentTextChanged.connect(self.set_history)
        c.addLayout(row(self.speaker,None,self.keep,button('字幕窗口  ↗',self.sub.toggle)))
        self.en = label('等待英文问题…','en',True)
        self.previous_zh = label('','muted',True)
        self.previous_zh.setStyleSheet('QLabel#muted {font-size:11.5pt;}')
        self.previous_zh.hide()
        self.zh = label('本地模式不会发送任何对话。','heading',True)
        c.addWidget(self.en)
        c.addWidget(self.previous_zh)
        c.addWidget(self.zh)
        self.manual = QLineEdit()
        self.manual.setPlaceholderText('粘贴或输入问题，按 Enter 提交')
        self.manual.returnPressed.connect(self.submit)
        c.addLayout(row(self.manual,button('提交',self.submit)))
        c = card(left,stretch=1)
        self.lock_btn = button('锁定',self.lock)
        self.generate_btn = button('生成回答',self.ask)
        self.effort = self.effort_box()
        c.addLayout(row(label('参考回答','heading'),None,self.effort,self.lock_btn,self.generate_btn,button('置顶  ↗',self.ref.toggle)))
        self.source = label('个人题库 · 等待检索','accent',True)
        c.addWidget(self.source)
        self.answer = AnswerView(155)
        c.addWidget(self.answer,1)
        self.matches = QComboBox()
        self.matches.setMinimumWidth(140)
        self.matches.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.matches.activated.connect(self.pick)
        c.addLayout(row(self.matches,button('复制',lambda:QApplication.clipboard().setText(self.answer.toPlainText()))))
        c = card(right,stretch=1)
        c.addLayout(row(label('会话记录','heading'),None,button('清空',self.clear)))
        self.history = QListWidget()
        self.history.setWordWrap(True)
        self.history.setMinimumWidth(205)
        self.history.currentRowChanged.connect(self.jump)
        c.addWidget(self.history,1)
        self.mine = label('本人麦克风默认关闭','muted',True)
        c.addWidget(self.mine)
        c = card(right)
        self.engine = label('识别模型未加载','muted',True)
        self.count = label('','accent',True)
        self.device_status = label('','muted',True)
        for w in (self.count,self.engine,self.device_status):
            c.addWidget(w)
        self.bars = {}
        for name in ('对方','本人'):
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setValue(0)
            self.bars[name] = bar
            c.addLayout(row(label(name,'muted'),bar))
        c.addWidget(button('管理题库',lambda:self.goto(1)))
        self.generate_btn.setEnabled(False)

    @unobstructed_dialog
    def manage_profile(self):
        from profile_ui import ProfileDialog
        dlg=ProfileDialog(self)
        try:
            dlg.exec()
        finally:
            dlg.deleteLater()

    def profile_status(self):
        self.profile_count.setText(f'个人资料库   ·   已确认 {len(self.profile.entries)} 条')
        self.profile_rev+=1
        self.profile_index=None
        if self.profile_share.isChecked() and self.profile.entries:
            rev=self.profile_rev
            idx=core.Index([(uid,f.text,'') for uid,f in self.profile.entries.items()])
            self.profile_index=idx
            def build():
                try:
                    idx.build()
                except Exception:
                    return
                self.events.put(('profile_index',(rev,idx)))
            async_run(build)

    def library(self,v):
        self.paste_import=button('粘贴导入',self.import_paste)
        self.paste_import.setToolTip('直接粘贴问答，也可在题库列表中按 Ctrl+V')
        v.addLayout(row(label('面试题库','title'),None,button('导出 JSON',self.export),
                        button('导入文件',self.import_file,'cta'),self.paste_import,button('新增问答',lambda:self.edit(None))))
        panel=card(v)
        self.profile_count=label('','heading')
        self.profile_share=QCheckBox('允许回答时向 DeepSeek 发送精简背景和相关资料，合计最多 12 条')
        self.profile_share.setChecked(False)
        self.profile_share.toggled.connect(self.revoke)
        self.profile_share.toggled.connect(self.profile_status)
        self.profile_status()
        panel.addLayout(row(self.profile_count,None,button('管理资料 / AI 提取',self.manage_profile,'cta')))
        panel.addWidget(label('个人材料可直接导入，无需预先整理成问答。核对后保存，面试时按问题选用。','muted',True))
        panel.addWidget(self.profile_share)
        v.addLayout(row(label('面试问答','heading'),label('Ctrl+V 粘贴问答，双击练习，按 Ctrl 或 Shift 多选合并。','muted'),None))
        self.search = QLineEdit()
        self.search.setPlaceholderText('搜索题号（如 Q02）、主问题、其他问法或答案')
        self.search.textChanged.connect(self.filter_bank)
        self.bank_color = QComboBox()
        self.bank_color.setAccessibleName('答案高亮')
        self.bank_color.setToolTip('优先显示 **加粗短语**，其余重点在本机识别。仅改变显示，不改原文。')
        for caption,mode in [('紫绿双色','dual'),('紫色','purple'),('绿色','green'),('关闭','off')]:
            self.bank_color.addItem(caption,mode)
        self.bank_color.setCurrentIndex(max(0,self.bank_color.findData(self.ai_settings.value('bank_highlight','dual'))))
        v.addLayout(row(self.search,label('答案高亮','muted'),self.bank_color))
        self.items = BankList(self)
        self.bank_color.currentIndexChanged.connect(self.change_bank_color)
        self.paste_shortcut=QShortcut('Ctrl+V',v.parentWidget(),activated=self.paste_from_list)
        self.paste_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self.items.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.items.itemDoubleClicked.connect(lambda *_:self.practice())
        v.addWidget(self.items,1)
        self.edit_btn=button('编辑',lambda:self.edit(self.items.selectedIndexes()[0].row()))
        self.remove_btn=button('删除',self.remove)
        self.merge_btn=button('合并相似题',self.merge_questions)
        self.undo_merge=button('撤销合并',self.restore_questions)
        self.practice_btn=button('本地练习',self.practice,'cta')
        self.merge_status=label('','muted')
        self.merge_status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        actions=row(self.edit_btn,self.remove_btn,self.merge_btn,self.undo_merge,self.merge_status,self.practice_btn)
        actions.setStretch(4,1)
        if hasattr(self,'study_dialog'):
            actions.insertWidget(5,button('模拟面试',lambda:self.study_dialog('mock')))
        v.addLayout(actions)
        self.items.itemSelectionChanged.connect(self.bank_actions)

    def audio(self,v):
        v.addWidget(label('音频与环境检测','title'))
        c = card(v)
        c.addWidget(label('系统音频 · BlackHole 2ch（Core Audio）' if sys.platform=='darwin' else '耳机 / 扬声器    ·    WASAPI 输出回环','heading'))
        self.out = QComboBox()
        self.mic = QComboBox()
        self.probe_buttons = {}
        for kind,text in [('tone','播放测试音'),('loop','检测回环'),('mic','测试麦克风')]:
            self.probe_buttons[kind] = button(text,lambda k=kind:self.probe(k))
        self.probe_buttons['tone'].setToolTip('在选定的输出设备播放两声轻音，同时检测回环。')
        self.probe_buttons['loop'].setToolTip('检测正在播放的声音，持续 6 秒，不额外发声。')
        for selector in (self.out,self.mic):
            selector.currentIndexChanged.connect(self.remember_audio)
            selector.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
            selector.setMinimumWidth(220)
        c.addLayout(row(self.out,self.probe_buttons['tone'],self.probe_buttons['loop']))
        c.addWidget(label('本人麦克风','heading'))
        self.mic_mode = QComboBox()
        for name,value in [('录后回放 · 4 秒','replay'),('实时耳返 · 6 秒','live'),('仅测音量 · 6 秒','meter')]:
            self.mic_mode.addItem(name,value)
        self.mic_mode.currentIndexChanged.connect(self.device_label)
        c.addLayout(row(self.mic,self.mic_mode,self.probe_buttons['mic']))
        self.probe_msg = label('','muted',True)
        self.meter = QProgressBar()
        self.meter.setTextVisible(False)
        self.meter.setValue(0)
        self.meter.setStyleSheet('QProgressBar {min-height:9px;max-height:9px;border-radius:4px;}')
        self.level_text = label('— dBFS','muted')
        self.cancel_probe = button('停止测试',self.cancel_test)
        self.cancel_probe.hide()
        c.addLayout(row(self.meter,self.level_text,self.cancel_probe))
        c.addWidget(self.probe_msg)
        self.audio_hint = label('','accent',True)
        c.addWidget(self.audio_hint)
        c.addWidget(label('请在「音频 MIDI 设置」创建耳机 + BlackHole 2ch 多输出设备，并设为系统及会议输出。测试音与耳返使用系统默认输出，请先确认戴好耳机。' if sys.platform=='darwin' else '测试不录音存盘、不转写、不联网。回环包含该输出的所有声音，请选择与会议软件相同的耳机。','muted',True))
        self.refresh_btn = button('刷新设备',self.refresh)
        self.reset_btn = button('恢复默认',self.reset_audio)
        c.addLayout(row(self.refresh_btn,self.reset_btn,None,button('返回面试',lambda:self.goto(0))))
        c = card(v)
        self.cpu = QCheckBox('强制 CPU 模式（显卡异常时使用）')
        if sys.platform=='darwin':
            c.addWidget(label('macOS · 使用 CPU 识别英语','muted'))
        self.cpu.toggled.connect(self.remember_audio)
        c.addWidget(self.cpu)
        if sys.platform=='darwin':
            self.cpu.hide()
        self.preheat = button('预热并检测语音模型',self.warmup,'cta')
        self.preflight_btn=button('面试前一键检测',self.preflight)
        self.preflight_btn.setToolTip('核对设备、模型、题库及 API，不采集音频。云端模式下仅查询模型列表。')
        self.install_btn=button('校验 / 下载语音模型' if get_model.speech_present() else '下载英文语音模型',self.install_model)
        self.offline_btn=button('导入离线模型',self.offline_model)
        self.cancel_install=button('取消下载',self.cancel_download)
        self.cancel_install.hide()
        if core.BUNDLED:
            self.install_btn.hide()
            self.offline_btn.hide()
            c.addWidget(label('已内置英文语音识别和语义检索模型 · 无需下载','accent',True))
        c.addLayout(row(self.install_btn,self.offline_btn,self.cancel_install,self.preheat,self.preflight_btn))
        self.model_bar=QProgressBar()
        self.model_bar.setRange(0,1000)
        self.model_bar.hide()
        c.addWidget(self.model_bar)
        self.model_timer=QTimer(self)
        self.model_timer.setInterval(1000)
        self.model_timer.timeout.connect(self.model_message)
        self.glossary=QLineEdit()
        self.glossary.setMaxLength(300)
        self.glossary.setPlaceholderText('英文术语用逗号分隔，如 baseline, validation。下次采集生效。')
        self.glossary.setText(self.ai_settings.value('speech_terms',''))
        self.glossary.textChanged.connect(lambda s:self.ai_settings.setValue('speech_terms',s))
        c.addLayout(row(label('专业术语','heading'),self.glossary))
        self.check = label('预热不打开麦克风，也不请求云端服务。','muted',True)
        c.addWidget(self.check)
        c.addWidget(label('已授权后再开始采集。不会保存音频。停止采集后文字留在本次窗口，点击清空或退出即可移除。','muted',True))
        v.addStretch()

    def settings(self,v):
        v.addWidget(label('DeepSeek 设置','title'))
        c = card(v)
        self.keyinput = QLineEdit()
        self.keyinput.setEchoMode(QLineEdit.Password)
        self.keyinput.setPlaceholderText('在这里粘贴 API Key，保存至 macOS 钥匙串' if sys.platform=='darwin' else '在这里粘贴 API Key，保存至 Windows 凭据管理器')
        c.addWidget(self.keyinput)
        self.keylabel = label('','accent',True)
        c.addLayout(row(button('保存密钥',self.save_key,'cta'),button('仅本次使用',lambda:self.save_key(temporary=True)),button('删除密钥',lambda:self.save_key(True)),button('检测连接',self.test_api),None))
        c.addWidget(self.keylabel)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(['deepseek-flash','deepseek-v4-pro'])
        c.addWidget(self.model)
        self.duration=QComboBox()
        self.duration.setAccessibleName('英文回答目标时长')
        for seconds in (15,30,60,90):
            self.duration.addItem(f'{seconds} 秒',seconds)
        self.duration.setCurrentIndex(max(0,self.duration.findData(self.ai_settings.value('duration',30,type=int))))
        self.duration.currentIndexChanged.connect(lambda *_:self.ai_settings.setValue('duration',self.duration.currentData()))
        c.addLayout(row(label('AI 回答推理强度','heading'),self.effort_box(),label('回答时长','heading'),self.duration,None))
        c.addWidget(label('下一次手动或自动生成回答时生效。推理可能增加等待时间和费用，实时翻译始终关闭推理。','muted',True))
        c.addWidget(label('仅本次使用不会更改已保存的密钥，退出即失效。检测连接仅查询 DeepSeek 模型列表，云端模式可能产生 API 费用。','muted',True))
        self.share = QCheckBox('允许将最多 3 条相关个人问答随当前问题发送至 DeepSeek')
        self.auto = QCheckBox('检测到英文提问时自动生成参考回答')
        self.share.setChecked(False)
        self.auto.setChecked(False)
        profile_permission=QCheckBox(self.profile_share.text())
        profile_permission.setChecked(self.profile_share.isChecked())
        profile_permission.toggled.connect(self.profile_share.setChecked)
        self.profile_share.toggled.connect(profile_permission.setChecked)
        c.addWidget(profile_permission)
        c.addWidget(self.share)
        c.addWidget(self.auto)
        self.share.toggled.connect(self.revoke)
        self.simultaneous = QCheckBox('边听边译 · 英文片段预译，句末校正')
        self.simultaneous.setChecked(False)
        self.simultaneous.toggled.connect(self.toggle_preview)
        c.addWidget(self.simultaneous)
        self.context_mode=QComboBox()
        self.context_mode.addItems(['智能关联 · 最多 3 个前问','仅使用当前问题'])
        self.context_mode.setCurrentIndex(1)
        self.context_mode.currentIndexChanged.connect(lambda *_:self.revoke())
        c.addLayout(row(label('追问上下文','heading'),self.context_mode,None))
        c.addWidget(label('仅追问时附带本轮会话中相关的前问，不发送麦克风转写或之前的 AI 回答。个人资料按问题选取，简单、普通、复杂问题上限分别为 5、8、12 条。','muted',True))
        c.addWidget(label('以上四项每次启动默认关闭，勾选仅本次生效。启动仍为本地模式。云端模式会发送对方英文和手动问题，边听边译还会发送未定稿片段。本人麦克风只在本机转写。','muted',True))
        c.addWidget(button('返回面试',lambda:self.goto(0)))
        v.addStretch()

    def refresh_bank(self):
        self.filter_bank()
        self.index_rev += 1
        rev = self.index_rev
        self.index = core.Index(self.bank.rows,self.bank.variants)
        self.count.setText(f'{len(self.bank.rows)} 题 · '+('构建索引中' if self.bank.rows else '待导入'))
        if self.bank.rows:
            idx = core.Index(self.bank.rows,self.bank.variants)
            def build():
                try:
                    idx.build()
                except Exception:
                    pass
                self.events.put(('index',(rev,idx)))
            async_run(build)

    def change_bank_color(self):
        self.ai_settings.setValue('bank_highlight',self.bank_color.currentData())
        self.ai_settings.sync()
        self.items.doItemsLayout()
        self.items.viewport().update()
        self.paint_turn()

    def filter_bank(self):
        text = self.search.text().strip().casefold()
        matches = [(n,r) for n,r in enumerate(self.bank.rows,1) if not text or text in (f'q{n}',f'q{n:02d}') or any(
            text in s.casefold() for s in [*self.bank.questions(r[0],r[1]),r[2]])]
        self.filtered = [r for _,r in matches]
        self.items.populate(matches,self.bank.variants,text)
        self.bank_actions()

    def selected_questions(self):
        return [self.filtered[i.row()] for i in sorted(self.items.selectedIndexes(),key=lambda i:i.row())]

    def bank_actions(self):
        chosen=self.selected_questions()
        n=len(chosen)
        for b in (self.edit_btn,self.remove_btn,self.practice_btn):
            b.setEnabled(n==1)
        self.merge_btn.setEnabled(len(self.bank.rows)>=2)
        self.merge_btn.setText(f'合并选中 {n} 题' if n>=2 else '合并相似题')
        self.undo_merge.setEnabled(n==1 and chosen[0][0] in self.bank.reversible)
        self.undo_merge.setToolTip('选中一条在本机合并的题目，恢复合并前的问答。')
        self.merge_status.setText(f'已选 {n} 题' if n>1 else f'共 {len(self.filtered)} 题')

    def after_merge(self,uid,message):
        self.search.clear()
        self.refresh_bank()
        i=next((i for i,r in enumerate(self.filtered) if r[0]==uid),-1)
        self.items.setCurrentRow(i)
        self.merge_status.setText(message)

    @unobstructed_dialog
    def merge_questions(self):
        from merge_ui import MergeDialog
        chosen=self.selected_questions()
        dlg=MergeDialog(self,chosen if len(chosen)>=2 else None)
        try:
            if dlg.exec()==QDialog.Accepted:
                self.after_merge(dlg.saved_id,f'已合并 {len(dlg.group)} 题')
        finally:
            dlg.deleteLater()

    @unobstructed_dialog
    def restore_questions(self):
        chosen=self.selected_questions()
        if len(chosen)!=1 or chosen[0][0] not in self.bank.reversible:
            return
        uid,q,_=chosen[0]
        if not self.confirm(f'恢复「{q[:80]}」合并前的原题和回答？当前合并稿及之后的编辑将被替换。'):
            return
        try:
            count=self.bank.undo(uid)
        except (ValueError,sqlite3.Error) as exc:
            return self.warn(str(exc) if isinstance(exc,ValueError) else '撤销失败，题库未变更。')
        self.after_merge(uid,f'已恢复 {count} 题')

    @unobstructed_dialog
    def edit(self,i):
        if i is not None and i<0:
            return
        uid,q,a = (None,'','') if i is None else self.filtered[i]
        d = QDialog(self)
        d.resize(600,430)
        d.setWindowTitle('编辑个人题库')
        c = box(d,pad=20)
        question,answer = editor(65),editor(140)
        question.setPlainText(q)
        answer.setPlainText(a)
        c.addWidget(label('问题'))
        c.addWidget(question)
        c.addWidget(label('回答'))
        c.addWidget(answer,1)
        c.addWidget(button('保存',d.accept,'cta'))
        if not d.exec():
            return
        q,a = question.toPlainText().strip(),answer.toPlainText().strip()
        if not q or not a:
            return self.warn('请填写完整问答。')
        try:
            if uid:
                self.bank.update(uid,q,a)
            elif not self.bank.add([(q,a)]):
                return self.warn('题目已存在，请编辑旧题。')
        except Exception:
            return self.warn('保存失败，请检查是否重名或磁盘不可写。')
        self.refresh_bank()

    @unobstructed_dialog
    def warn(self,text):
        QMessageBox.information(self,'PhD Pilot',text)

    @unobstructed_dialog
    def confirm(self,text):
        prompt=QMessageBox(self)
        prompt.setWindowTitle('PhD Pilot')
        prompt.setIcon(QMessageBox.Question)
        prompt.setTextFormat(Qt.PlainText)
        prompt.setText(text)
        prompt.setStandardButtons(QMessageBox.Yes|QMessageBox.No)
        prompt.button(QMessageBox.Yes).setText('确认')
        prompt.button(QMessageBox.No).setText('取消')
        prompt.setDefaultButton(QMessageBox.No)
        prompt.setEscapeButton(QMessageBox.No)
        try:
            return prompt.exec()==QMessageBox.Yes
        finally:
            prompt.deleteLater()

    def remove(self):
        chosen=self.selected_questions()
        if len(chosen)!=1:
            return
        uid=chosen[0][0]
        note='将一并删除其他问法及本机合并记录。' if uid in self.bank.variants else ''
        if self.confirm('删除选中的问题和答案？'+note):
            try:
                self.bank.remove(uid)
            except (ValueError,sqlite3.Error):
                return self.warn('删除失败，请重新打开题库后再试。')
            self.refresh_bank()

    def practice(self):
        chosen=self.selected_questions()
        if len(chosen)==1:
            self.goto(0)
            self.receive(chosen[0][1],practice=True)

    def paste_from_list(self):
        if self.search.hasFocus():
            self.search.paste()
        elif self.pages.currentIndex()==1:
            self.import_paste(True)

    @unobstructed_dialog
    def import_paste(self,paste_now=False):
        dlg=PasteDialog(self,paste_now)
        try:
            if dlg.exec()==QDialog.DialogCode.Accepted:
                self.search.clear()
                self.refresh_bank()
                self.warn(dlg.result_text)
        finally:
            dlg.deleteLater()

    @unobstructed_dialog
    def import_file(self):
        paths,_ = QFileDialog.getOpenFileNames(self,'选择题库','','问答文档 (*.docx *.xlsx *.pdf *.json *.tsv *.txt *.md)')
        if not paths:
            return
        rows = []
        try:
            for path in paths:
                rows.extend(core.read_file(Path(path)))
        except Exception:
            return self.warn('未导入。请检查 '+Path(path).name+' 是否包含两列问答或独立的 Q:、A: 行。扫描版 PDF 请先 OCR。')
        d = QDialog(self)
        d.setWindowTitle('审核导入内容')
        d.resize(680,530)
        layout = box(d,pad=16)
        p = editor(160,True)
        p.setPlainText('\n\n'.join(f'{i+1}. {r[0]}\n{r[1]}'+('\n其他问法：'+' / '.join(r[2]) if len(r)>2 else '')
                                   for i,r in enumerate(rows)))
        layout.addWidget(p)
        layout.addWidget(button(f'确认 {len(rows)} 条 · 重复题跳过',d.accept,'cta'))
        if d.exec():
            try:
                count = self.bank.add(rows)
            except (ValueError,sqlite3.Error) as exc:
                return self.warn(str(exc) if isinstance(exc,ValueError) else '导入失败，题库未变更。')
            self.search.clear()
            self.refresh_bank()
            self.warn(f'已保存 {count} 条，跳过 {len(rows)-count} 条。')

    @unobstructed_dialog
    def export(self):
        path,_ = QFileDialog.getSaveFileName(self,'导出明文题库','PhD-Pilot.json','JSON (*.json)')
        if path:
            try:
                Path(path).write_text(json.dumps(self.bank.export_records(),ensure_ascii=False,indent=2),encoding='utf8')
            except OSError:
                self.warn('无法写入该位置。')

    def active_key(self):
        return self.session_key or core.keyring()

    def key_state(self):
        if self.session_key:
            self.keylabel.setText('仅本次使用 · 可检测连接，退出后失效')
            return
        try:
            self.keylabel.setText('凭据已保存 · 可检测连接' if core.keyring() else '尚未保存密钥')
        except Exception:
            self.keylabel.setText('凭据管理器不可用')

    def save_key(self,delete=False,temporary=False):
        key = self.keyinput.text().strip()
        if delete and not self.confirm('清除当前会话密钥，并删除本应用已保存的 DeepSeek 凭据？'):
            return
        if not delete and (not key or not key.isascii() or not key.isprintable() or ' ' in key):
            return self.warn('请输入有效密钥。')
        if delete:
            self.session_key = ''
            self.keyinput.clear()
            self.revoke()
            self.mode.setCurrentIndex(1)
        try:
            if not temporary:
                core.keyring('' if delete else key)
                if not delete and core.keyring()!=key:
                    raise RuntimeError('readback')
        except Exception as exc:
            code = getattr(exc,'winerror',None) or type(exc).__name__
            if not (delete and code==1168):
                self.key_state()
                detail = '无法删除系统凭据。' if delete else '未确认保存成功，请点击「仅本次使用」再检测连接。'
                return self.warn(f'系统凭据错误（{code}）。{detail}')
        self.session_key = key if temporary else ''
        self.keyinput.clear()
        self.revoke()
        self.key_state()

    def test_api(self):
        if self.keyinput.text().strip():
            return self.keylabel.setText('输入框中有未应用的密钥，请先选「保存密钥」或「仅本次使用」。')
        self.keylabel.setText('查询模型列表…')
        def probe():
            try:
                key = self.active_key()
                msg = '连接成功 · 可用模型  '+', '.join(core.models(key)) if key else '请先保存密钥或选择仅本次使用'
            except Exception as e:
                msg = '连接失败 · '+str(getattr(e,'code',type(e).__name__))
            self.events.put(('test',msg))
        async_run(probe)

    def revoke(self):
        self.cloud_epoch += 1
        self.drop_draft()
        for t in self.turns:
            for kind in ('zh','ai'):
                if t.get(kind+'_busy'):
                    t[kind+'_busy'] = False
                    t[kind] += '  [已停止]'
        self.paint_turn()

    def mode_change(self,i):
        self.cloud_allowed = False
        self.revoke()
        if i>=2:
            try:
                has_key = bool(self.active_key())
            except Exception:
                has_key = False
            if not has_key:
                self.warn('请先在 DeepSeek 设置页保存密钥。')
                self.mode.setCurrentIndex(1)
                self.goto(3)
                return
            extra = '边听边译还会发送未定稿的英文片段，增加请求和费用。' if self.simultaneous.isChecked() else ''
            if i==3:
                if self.auto.isChecked():
                    extra+='检测到英文提问时会自动生成回答。'
                sources=[]
                if self.profile_share.isChecked():
                    sources.append('精简背景及相关资料（简单问题最多 5 条，普通问题最多 8 条，复杂问题最多 12 条）')
                if self.share.isChecked():
                    sources.append('最多 3 条相关问答')
                if getattr(self,'technical',None) and self.technical.enabled:
                    sources.append('最多 2 条专业技术示例')
                if getattr(self,'mentor_share',False) and self.profile_share.isChecked():
                    sources.append('当前导师备注')
                if sources:
                    extra+='生成回答时还会发送'+'和'.join(sources)+'。'
                if self.context_mode.currentIndex()==0:
                    extra+='识别为追问时，还会附带本次会话最多 3 个相关前问。'
            if not self.confirm('将对方英文及手动问题发送至 DeepSeek，可能计费。'+extra+'已取得所需许可并继续？'):
                self.mode.setCurrentIndex(1)
                return
            self.cloud_allowed = True
        self.generate_btn.setEnabled(i==3)
        self.notice.setText('云端翻译已启用 · 可切回本地停止后续发送' if i>=2 else '本地模式 · 不发送对话')
        self.paint_turn()

    def load_audio(self):
        self.audio_path = self.root/'config'/'audio.json'
        self.prefs = {}
        error = False
        try:
            data = json.loads(self.audio_path.read_text(encoding='utf8'))
            if not isinstance(data,dict):
                raise ValueError
            for key in ('output','mic'):
                entry = data.get(key)
                if (isinstance(entry,dict) and isinstance(entry.get('name'),str)
                        and isinstance(entry.get('index'),int)):
                    self.prefs[key] = entry
            self.prefs['cpu'] = data.get('cpu') is True
        except FileNotFoundError:
            pass
        except (ValueError,OSError):
            error = True
        with QSignalBlocker(self.cpu):
            self.cpu.setChecked(self.prefs.get('cpu',False))
        self.refresh()
        if error:
            self.audio_hint.setText('上次设置无法读取，已使用默认值。请重新选择设备。')

    def remember_audio(self):
        for key,combo in (('output',self.out),('mic',self.mic)):
            choice = combo.currentData()
            if choice:
                index,name = choice
                same = [d[1] for d in self.available[key] if d[0]==name]
                self.prefs[key] = dict(name=name,index=index,duplicates=same if len(same)>1 else [])
            elif key=='mic' and combo.currentIndex()==0:
                self.prefs.pop('mic',None)
            # A disconnected device has index -1. Keep its preference for reconnection.
        self.prefs['cpu'] = self.cpu.isChecked()
        self.device_label()
        self.write_audio('音频设置已自动保存')

    def write_audio(self,message):
        try:
            self.audio_path.parent.mkdir(parents=True,exist_ok=True)
            target = QSaveFile(str(self.audio_path))
            encoded = json.dumps(self.prefs,ensure_ascii=False,indent=2).encode('utf8')
            if (not target.open(QIODevice.WriteOnly) or target.write(encoded)!=len(encoded)
                    or not target.commit()):
                raise OSError
        except OSError:
            self.audio_hint.setText('设置仅本次有效，请检查 config 文件夹写入权限。')
            return
        self.audio_hint.setText(message)

    def reset_audio(self):
        self.prefs = {}
        with QSignalBlocker(self.cpu):
            self.cpu.setChecked(False)
        self.refresh()
        self.write_audio('已恢复默认设置：系统输出、麦克风关闭、优先使用显卡。')

    def refresh(self):
        try:
            outputs,inputs = speech.devices()
        except Exception:
            self.audio_hint.setText('未能刷新设备，请检查系统音频服务。上次选择已保留。')
            return False
        self.available = {'output':outputs,'mic':inputs}
        missing = []
        for key,combo in (('output',self.out),('mic',self.mic)):
            with QSignalBlocker(combo):
                combo.clear()
                if key=='mic':
                    combo.addItem('本人麦克风 · 关闭',None)
                previous = self.prefs.get(key)
                selected = 0
                matches = []
                for name,index,default in self.available[key]:
                    combo.addItem(f'#{index}  {name}'+('  · 系统默认' if default else ''),(index,name))
                    if default and key=='output':
                        selected = combo.count()-1
                    if previous and name==previous['name']:
                        matches.append((index,combo.count()-1))
                if previous:
                    duplicates = previous.get('duplicates',[])
                    if len(matches)==1 and not duplicates:
                        selected = matches[0][1]
                    elif duplicates and duplicates==[idx for idx,_ in matches]:
                        selected = dict(matches).get(previous['index'],-1)
                    else:
                        selected = -1
                    if selected<0:
                        missing.append('输出设备' if key=='output' else '麦克风')
                        combo.setPlaceholderText('请重新选择 · '+previous['name'])
                combo.setCurrentIndex(selected)
        if missing:
            self.audio_hint.setText('、'.join(missing)+'未连接或同名设备有变化，请重新选择或接入后刷新。')
        else:
            self.audio_hint.setText('已恢复上次音频设置' if self.prefs else '更改音频设置后将自动保存。')
        self.device_label()

    def device_label(self):
        self.meter.setValue(0)
        self.level_text.setText('— dBFS')
        self.probe_msg.setText({
            'replay':'说话 4 秒，录完后从系统默认输出回放，请先确认耳机已连接。' if sys.platform=='darwin' else '说话 4 秒，麦克风停止后会从上方所选设备自动回放一次。',
            'live':'请戴好耳机并降低音量。耳返时能听到自己的声音，使用扬声器可能产生啸叫。',
            'meter':'仅显示麦克风音量，不播放你的声音。'
        }[self.mic_mode.currentData()])
        self.enable_probes()
        self.device_status.setText((self.out.currentText() or '未找到输出设备')+'\n'+(self.mic.currentText() or '上次麦克风不可用 · 已关闭'))

    def enable_probes(self,busy=False):
        for kind,b in self.probe_buttons.items():
            combo = self.mic if kind=='mic' else self.out
            needs_output = kind=='mic' and self.mic_mode.currentData()!='meter'
            b.setEnabled(not busy and not self.testing and self.stop_event is None and bool(combo.currentData())
                         and (not needs_output or bool(self.out.currentData())))

    def cancel_test(self):
        if self.testing:
            self.testing.set()
            self.cancel_probe.setEnabled(False)

    def probe(self,kind):
        choice = (self.mic if kind=='mic' else self.out).currentData()
        if self.testing or self.stop_event is not None or not choice:
            return
        monitor = None
        mode = self.mic_mode.currentData()
        if kind=='mic' and mode!='meter':
            if not self.out.currentData():
                return self.warn('请先选择用于试听的输出设备。')
            if mode=='live' and sys.platform=='darwin' and not self.confirm('实时耳返将使用系统默认输出。请确认已戴耳机并降低音量。继续？'):
                return
            if mode=='live' and sys.platform!='darwin' and not self.confirm('耳返将播放到 '+self.out.currentText()+'。\n请确认使用耳机并调低音量，避免扬声器啸叫。开始实时耳返？'):
                return
            monitor = (mode,self.out.currentData())
        stop = self.testing = threading.Event()
        self.busy(True)
        self.cancel_probe.show()
        self.cancel_probe.setEnabled(True)
        self.meter.setValue(0)
        self.level_text.setText('准备中')
        hint = {'tone':'请听两声测试音','loop':'请在会议软件或播放器内播放声音','mic':'请对着麦克风说话'}[kind]
        if monitor:
            hint = '请说话，4 秒后自动回放' if mode=='replay' else '实时耳返中，请说话'
        self.probe_msg.setText(f'#{choice[0]}  {choice[1]}   ·   {hint}')
        def update(db,remaining):
            self.events.put(('meter',(db,remaining)))
        def task():
            try:
                result = device_test.run(kind,choice,stop,update,monitor=monitor)
            except ValueError as exc:
                result = str(exc)
            except Exception as exc:
                code = getattr(exc,'errno',None) or type(exc).__name__
                result = f'无法测试设备（{code}）。请检查连接、权限和独占占用，然后刷新设备。'
            self.events.put(('probe_end',f'#{choice[0]}  '+result))
        async_run(task)

    def busy(self,flag):
        for w in (self.install_btn,self.offline_btn,self.preheat,self.refresh_btn,self.reset_btn,self.out,self.mic,self.mic_mode,self.cpu):
            w.setEnabled(not flag)
        self.side_stop.setVisible(flag and not self.testing)
        self.start_btn.setEnabled(not self.testing)
        self.preflight_btn.setEnabled(not flag)
        self.enable_probes(flag)

    def install_model(self):
        if core.BUNDLED:
            return self.warn('内置模型缺失，请退出后重新打开 EXE 以从内置文件恢复。')
        if self.testing or self.stop_event:
            return
        if not self.confirm('从 Hugging Face 下载并校验英文语音模型（约 148 MB）？已有完整文件会复用。完成后自动预热，不会开启采集。'):
            return
        self.prepare_model()

    @unobstructed_dialog
    def offline_model(self):
        if self.testing or self.stop_event:
            return
        path,_=QFileDialog.getOpenFileName(self,'选择包含 base.en 文件夹的模型包','','英文语音模型 (*.zip)')
        if path:
            self.prepare_model(path)

    def cancel_download(self):
        if self.downloading:
            self.testing.set()
            self.cancel_install.setEnabled(False)
            self.model_message()

    def model_message(self):
        if not self.downloading:
            return
        wait=int(time.monotonic()-self.model_activity)
        text=self.model_phase+' · '+self.model_amount
        if self.testing.is_set():
            text='正在取消，等待当前网络请求结束…'
        elif wait>=3:
            text+=f' · 已等待 {wait} 秒'
        self.notice.setText(text)
        self.check.setText(text)

    def prepare_model(self,path=None):
        self.downloading=True
        self.testing=cancel=threading.Event()
        self.busy(True)
        self.cancel_install.setText('取消导入' if path else '取消下载')
        self.cancel_install.setEnabled(True)
        self.cancel_install.show()
        self.offline_btn.hide()
        self.model_bar.setValue(0)
        self.model_bar.show()
        self.indicator.setText('导入模型中' if path else '下载模型中')
        self.model_phase='正在打开离线包' if path else '正在连接 Hugging Face'
        self.model_activity=time.monotonic()
        self.model_amount='准备中'
        self.model_message()
        self.model_timer.start()
        def run():
            try:
                def progress(n,total):
                    amount=f'{n/1024:.1f} KB' if n<1000000 else f'{n/1e6:.2f} MB'
                    self.events.put(('model_progress',(int(n*1000/total),f'{amount} / {total/1e6:.2f} MB')))
                def status(text):
                    self.events.put(('model_phase',text))
                if path:
                    get_model.import_speech(path,progress,cancel,status)
                else:
                    get_model.install_speech(progress,cancel,status)
                self.events.put(('model_ready',None))
            except Exception as exc:
                hint='离线导入失败，请选择完整的 base.en 模型 ZIP。' if path else '语音模型下载失败。请检查网络和磁盘空间，重试续传或选择「导入离线模型」。'
                self.events.put(('model_ready',f'{hint}（{type(exc).__name__}）'))
        async_run(run)

    def preflight(self):
        if self.stop_event is not None or self.testing:
            return
        if not get_model.speech_present():
            return self.install_model()
        refreshed=self.refresh()
        self.preflight_btn.setEnabled(False)
        cpu=self.cpu.isChecked()
        cloud=self.mode.currentIndex()>=2 and self.cloud_allowed
        model=self.model.currentText()
        epoch=self.cloud_epoch
        lines=['输出：'+(self.out.currentText() if self.out.currentData() else '未找到，请检查耳机'),
               '麦克风：'+(self.mic.currentText() if self.mic.currentData() else '关闭'),
               f'题库：{len(self.bank.rows)} 题，{len(self.profile.entries)} 条资料',
               '仅检查设备枚举，不验证实际声音。']
        if refreshed is False:
            lines[:2]=['设备枚举失败，请重新连接设备后刷新。']
        self.busy(True)
        self.testing=threading.Event()
        self.start_btn.setEnabled(False)
        self.side_stop.hide()
        self.check.setText('检测中 · 正在检查本地模型和设备…')
        def run():
            try:
                if not self.decoder or cpu!=getattr(self,'forced',None):
                    self.decoder=speech.load_decoder(cpu)
                    self.forced=cpu
                lines.append('语音模型：'+self.decoder.device+' 就绪')
            except Exception as exc:
                lines.append('语音模型不可用：'+type(exc).__name__)
            try:
                if cloud and epoch==self.cloud_epoch and not self.closing:
                    key=self.active_key()
                    ids=core.models(key) if key else []
                    lines.append('API：'+('模型可用' if model in ids else '未找到所选模型，请检查密钥与模型名称'))
                else:
                    lines.append('API：本地模式，未联网检测')
            except Exception as exc:
                lines.append('API 连接失败：'+type(exc).__name__)
            self.events.put(('preflight','\n'.join(lines)))
        async_run(run)

    def warmup(self,selected=None):
        if self.stop_event is not None or self.testing:
            return
        if not get_model.speech_present():
            return self.install_model()
        self.audio_failed=False
        self.notice.setText('正在加载语音模型…')
        self.busy(True)
        self.session+=1
        sid = self.session
        stop = self.stop_event = threading.Event()
        cpu = self.cpu.isChecked()
        terms=self.glossary.text().strip().replace('，',',')
        self.indicator.setText('正在加载模型')
        self.start_btn.setText('停止')
        self.check.setText('正在预热…')
        def send(name,value):
            self.events.put(('audio',(sid,name,value)))
        def task():
            try:
                capturing=False
                t = time.monotonic()
                if not self.decoder or cpu != getattr(self,'forced',None):
                    self.decoder = speech.load_decoder(cpu)
                    self.forced = cpu
                send('warm',f'{self.decoder.device} · 就绪 {time.monotonic()-t:.2f} s')
                if selected and not stop.is_set():
                    self.decoder.hotwords=terms or None
                    capturing=True
                    speech.capture(selected,self.decoder,stop,send)
            except Exception as e:
                hint='请刷新输出设备，检查耳机和麦克风权限。' if capturing else '请在「音频与检测」校验语音模型，或选择强制 CPU 模式。'
                send('fault',('采集失败' if capturing else '模型加载失败')+f' · {type(e).__name__}。'+hint)
            finally:
                send('done',None)
        async_run(task)

    def start(self):
        if self.stop_event is not None:
            self.stop()
            return
        if self.testing:
            return
        if not get_model.speech_present():
            return self.install_model()
        if not self.out.currentData():
            self.goto(2)
            return self.warn('请先在音频与检测配置回环设备并刷新。')
        selected = [('对方',*self.out.currentData())]
        if self.mic.currentData():
            selected.append(('本人',*self.mic.currentData()))
        if self.confirm('即将转写该输出设备的所有声音'+('及本人麦克风' if len(selected)>1 else '')+
                        '。\n'+self.device_status.text()+'\n'+self.mode.currentText()+'\n确认已获得许可并开始？'):
            self.remember_audio()
            self.warmup(selected)

    def stop(self):
        if self.stop_event:
            self.stop_event.set()
            self.indicator.setText('正在停止')
            self.revoke()

    def audio_event(self,sid,name,v):
        if sid!=self.session:
            return
        if name=='done':
            self.drop_draft()
            self.stop_event = None
            if not self.audio_failed:
                self.indicator.setText('待采集' if self.decoder else '未采集')
                if self.notice.text().startswith('正在加载语音模型'):
                    self.notice.setText('语音模型已就绪，点击「开始采集」并确认授权。' if self.decoder else '已取消加载。')
            self.start_btn.setText('开始采集')
            self.busy(False)
            for bar in self.bars.values():
                bar.setValue(0)
            if self.notice.text().startswith('采集中'):
                self.notice.setText('已停止采集。可手动查询题库或继续练习。')
            self.paint_turn()
        elif name=='fault':
            self.audio_failed=True
            self.indicator.setText('采集异常')
            self.notice.setText(v)
            self.check.setText(v)
        elif self.stop_event and self.stop_event.is_set():
            return
        elif name=='warm':
            self.engine.setText(v)
            self.check.setText(v)
        elif name=='active':
            self.indicator.setText('●  采集中')
            self.notice.setText('采集中 · '+v+' · 输出设备全部声音 · 不保存录音')
        elif name=='level':
            self.bars[v[0]].setValue(v[1])
        elif name in ('final','partial'):
            who,text = v
            if who=='本人':
                self.mine.setText('本人　'+text)
            elif name=='final':
                preview = self.draft
                self.drop_draft()
                self.receive(text,preview=preview)
            else:
                if self.draft and not self.preview_matches(self.draft,text):
                    # Discard stale callbacks but preserve the request rate limit.
                    self.preview_job = None
                    self.draft = None
                if self.draft is None:
                    self.draft = dict(q=text,zh='',sent='',preview=True)
                self.draft['q'] = text
                self.paint_captions()
                self.try_preview()

    def set_history(self,text):
        self.ai_settings.setValue('caption_history',text)
        self.ai_settings.sync()
        self.paint_captions()

    def toggle_preview(self,on):
        if on and self.cloud_allowed and not self.confirm('将英文临时片段发送至 DeepSeek 预译，会增加请求和费用。继续？'):
            with QSignalBlocker(self.simultaneous):
                self.simultaneous.setChecked(False)
            return
        if not on:
            self.drop_draft()
            self.paint_captions()

    def drop_draft(self):
        self.draft = None
        self.preview_job = None
        self.preview_after = 0

    @staticmethod
    def preview_matches(draft,text):
        def words(value):
            return re.findall(r"\w+",value.casefold())
        sent = words(draft.get('sent') or draft.get('translated') or draft['q'])
        return words(text)[:len(sent)] == sent

    def try_preview(self):
        # One outstanding partial per utterance. Coalesce newer ASR revisions.
        d = self.draft
        if (not d or not self.cloud_allowed or not self.simultaneous.isChecked()
                or self.preview_job is not None or time.monotonic()<self.preview_after):
            return
        q = d['q'].strip()
        words = q.lower().rstrip('.,?!').split()
        old = d['sent'].lower().rstrip('.,?!').split()
        if len(words)<3 or words==old or (old and len(words)<len(old)+2):
            return
        d['sent'] = q
        job = self.preview_job = dict(q=q,zh='',preview=True)
        self.preview_after = time.monotonic()+1.1
        self.cloud(job,'zh')

    def paint_captions(self):
        t = self.draft or (self.turns[-1] if self.locked and self.pending else self.current)
        if not t:
            self.sync_caption_window('','','')
            return
        en = t['q']+(' …' if t is self.draft else '')
        self.en.setText(en)
        count = (0,1,2,3,5)[self.keep.currentIndex()]
        prior = []
        if self.mode.currentIndex()>=2 and not t.get('practice'):
            i = t.get('row',len(self.turns))-1
            while i>=0 and len(prior)<count:
                prev = self.turns[i]
                if prev.get('practice') or prev.get('epoch')!=self.cloud_epoch:
                    break
                line = self.translation(prev)
                if line:
                    prior.append(line)
                i -= 1
        current = self.translation(t)
        older = '\n'.join(reversed(prior[:count]))
        self.previous_zh.setText(older)
        self.previous_zh.setVisible(bool(older))
        status = '翻译中…' if t.get('zh_busy') or self.preview_job else '本地文字'
        if t is self.draft:
            status = '正在识别…'
        self.zh.setText(current or status)
        self.sync_caption_window(en,older,current)

    def sync_caption_window(self,en,older,current):
        self.sub.update_text('\n'.join(filter(None,(en,older,current))))

    @staticmethod
    def translation(t):
        text = t['zh'].strip()
        fallback = t.get('fallback','')
        if t.get('zh_busy') and len(text)<max(5,len(fallback)*.7):
            return fallback
        if fallback and text.startswith('[服务异常'):
            return fallback+'  [预译]'
        return text or fallback

    def submit(self):
        q = self.manual.text().strip()
        if q:
            self.manual.clear()
            self.receive(q)

    def retrieval_query(self,t):
        previous=()
        if self.context_mode.currentIndex()==0:
            previous=retrieval.previous_questions(self.turns,t,self.cloud_epoch)
        return retrieval.Query(t['q'],previous)

    def receive(self,q,practice=False,preview=None):
        if preview and not self.preview_matches(preview,q):
            preview = None
        mode = 1 if practice else self.mode.currentIndex()
        if mode>=2 and not self.cloud_allowed:
            mode = 0
        t = dict(q=q,pick=0,ai='',zh='',practice=practice,show_ai=False,interview=mode==3)
        t.update(row=len(self.turns),epoch=self.cloud_epoch,fallback=preview['zh'] if preview and mode>=2 else '')
        t['hits']=[]
        if mode in (1,3):
            query=self.retrieval_query(t)
            t['hits']=self.index.search(query)
            if getattr(self,'technical',None) and self.technical.local and not practice:
                extra=self.technical.matches(query)
                t['technical_matches']=(self.technical.subject,query.history,extra)
                t['technical_hits']={r['a'] for _,r in extra}
                existing={a for _,_,a in t['hits']}
                t['hits'].extend((score,r['q'],r['a']) for score,r in extra if r['a'] not in existing)
                t['hits'].sort(key=lambda hit:-hit[0])
        self.turns.append(t)
        self.history.addItem(f'{len(self.turns):02d}   {q[:130]}')
        if self.locked and self.current:
            self.pending = t
            self.lock_btn.setText('解锁 · 有新题')
        else:
            self.history.setCurrentRow(len(self.turns)-1)
        self.paint_turn()
        if mode>=2 and preview and preview.get('translated')==q and t['fallback']:
            t['zh']=t['fallback']
            self.update_history(t)
        elif mode>=2:
            self.cloud(t,'zh')
        if mode==3 and self.auto.isChecked() and retrieval.QUESTION.search(q):
            self.cloud(t,'ai')

    def jump(self,j):
        if j<0:
            return
        if self.locked:
            self.pending = self.turns[j]
            self.lock_btn.setText('解锁 · 有新题')
            return
        self.current = self.turns[j]
        self.paint_turn()

    def lock(self):
        if not self.current:
            return
        self.locked = not self.locked
        self.lock_btn.setText('解除锁定' if self.locked else '锁定')
        if not self.locked and self.pending:
            self.current,self.pending = self.pending,None
            self.history.setCurrentRow(next(i for i,x in enumerate(self.turns) if x is self.current))
            self.paint_turn()

    def pick(self,i):
        if self.current and 0<=i<len(self.current['hits']):
            self.current['pick'] = i
            self.current['confirmed_pick'] = True
            self.current['show_ai'] = False
            self.paint_turn()

    def ask(self):
        if self.mode.currentIndex()!=3 or not self.current:
            return self.notice.setText('请选择云端翻译 + 题库 + AI，并先提交一道题。')
        if self.current['practice'] and not self.confirm('将当前练习题发送给 DeepSeek 生成回答？'):
            return
        self.cloud(self.current,'ai')

    def cloud(self,t,kind):
        if not self.cloud_allowed:
            return
        if t.get(kind+'_busy'):
            t['show_ai'] = True if kind=='ai' else t['show_ai']
            return
        epoch = self.cloud_epoch
        model = self.model.currentText().strip()
        effort = self.effort.currentData() if kind=='ai' else 'disabled'
        t[kind+'_busy'] = True
        t[kind]=''
        if kind=='ai':
            t['show_ai']=True
            t['effort']=effort
        data = {'question':t['q']}
        if kind=='ai':
            query=self.retrieval_query(t)
            data,details=personal.answer_context(
                query,
                self.profile.entries.values() if self.profile_share.isChecked() else None,
                self.profile_index,self.index if self.share.isChecked() else None)
            if getattr(self,'technical',None):
                subject,history,extra=t.get('technical_matches',(None,None,[]))
                if self.technical.enabled and (subject!=self.technical.subject or history!=query.history):
                    extra=self.technical.matches(query)
                self.technical.attach(data,details,extra)
            if self.duration.currentData()!=30:
                data['target_seconds']=self.duration.currentData()
            if getattr(self,'mentor_share',False) and self.profile_share.isChecked():
                data['lab_context']=self.supervisors[self.mentor]
            t['materials']=(data,details)
            profile_note=('资料 '+str(len(data['profile']))+' 条' if 'profile' in data else '资料未授权')
            qa_note=('问答 '+str(len(data['references']))+' 条' if 'references' in data else '问答未授权')
            t['context_note']=profile_note+' · '+qa_note
            if 'technical_context' in data:
                t['context_note']+=f" · 专业技术库 {len(data['technical_context'])} 条"
            if 'lab_context' in data:
                t['context_note']+=' · 导师背景'
            if data.get('prior_questions'):
                t['context_note']+=' · 前问 '+str(len(data['prior_questions']))+' 个'
        def cancelled():
            return self.closing or epoch!=self.cloud_epoch or (t.get('preview') and t is not self.preview_job)
        def stream():
            msg = ''
            try:
                key = self.active_key()
                if cancelled():
                    return
                if not key:
                    raise ValueError
                for piece in core.generate(key,model,kind,data,cancelled,effort=effort):
                    if cancelled():
                        return
                    msg+=piece
                    visible=core.check_answer(msg,data) if kind=='ai' else msg
                    self.events.put(('cloud',(epoch,t,kind,visible,False)))
                if not msg:
                    raise ValueError
            except Exception as e:
                msg += '  [服务异常 · '+str(getattr(e,'code',type(e).__name__))+']'
            if kind=='ai':
                msg=core.check_answer(msg,data,final=True)
                if getattr(self,'technical',None):
                    msg=self.technical.complete_summary(msg,data,details.get('technical_notes',[]))
            self.events.put(('cloud',(epoch,t,kind,msg,True)))
        async_run(stream)
        if not t.get('preview'):
            self.paint_turn()

    def update_history(self,t):
        item = self.history.item(t['row'])
        if item:
            item.setText(f"{t['row']+1:02d}   {t['q'][:130]}\n{self.translation(t)}")
            item.setToolTip('<p>'+html.escape(t['q'])+'<br>'+html.escape(self.translation(t))+'</p>')

    def paint_turn(self):
        self.paint_captions()
        t = self.current
        if not t:
            return
        if self.matches.property('turn')!=str(id(t)):
            self.matches.clear()
            self.matches.setToolTip('')
            self.matches.setProperty('turn',str(id(t)))
            self.matches.addItems([q for _,q,a in t['hits']])
            self.matches.setPlaceholderText('相关题目')
        if self.mode.currentIndex() in (0,2) and not t['practice']:
            source,body = '字幕模式',''
            self.matches.hide()
        else:
            self.matches.show()
            if t['show_ai'] and t['ai']:
                source,body = 'DeepSeek · '+t.get('context_note','')+' · 推理 '+core.EFFORTS[t['effort']]+' · 请核对事实',t['ai']
            elif t['hits']:
                score,q,body=t['hits'][t['pick']]
                source = ('个人题库 · 原文' if score>=.75 else '相关题目 · 请核对是否适用')
                if body in t.get('technical_hits',()) or (getattr(self,'technical',None) and body in self.technical.answers):
                    source='专业技术库 · 通用示例'
                if q!=t['q']:
                    source+='   /   '+q[:46]+('…' if len(q)>46 else '')
                if t['show_ai'] and t.get('ai_busy'):
                    source = '生成中 · '+source
                if score<.75 and not t.get('confirmed_pick') and not t.get('example'):
                    self.matches.setPlaceholderText('选择候选题确认')
                    self.matches.setCurrentIndex(-1)
                    source='匹配较弱 · 请先确认候选题'
                    body='生成中…' if t.get('ai_busy') else '可能相关：'+q+'\n请在下方选择适用的题目后查看答案。'
                else:
                    self.matches.setCurrentIndex(t['pick'])
                    self.matches.setToolTip(q)
            else:
                source,body = '未匹配个人题库','生成中…' if t.get('ai_busy') else '可以导入个人问答，或在允许使用 AI 时选择云端回答。'
        if t.get('ai_busy') and t['show_ai'] and not t['ai'] and self.mode.currentIndex()==3:
            source = '推理 '+core.EFFORTS[t['effort']]+' · '+source
        ai=bool(t['show_ai'] and t['ai'])
        if t.get('example') and not t['show_ai']:
            source='内置示例    /    '+t['example']
        self.source.setText(source)
        brief=hasattr(self,'outline') and self.outline.isChecked()
        quick=hasattr(self,'quick') and self.quick.isChecked()
        identity=(id(t),ai,t['pick'],brief,quick,self.bank_color.currentData(),self.answer.leading)
        if ai or (t['hits'] and body and (t['hits'][t['pick']][0]>=.75 or t.get('confirmed_pick') or t.get('example'))):
            parts=passages(body,'' if ai else t.get('keyword',''),brief,ai and t.get('ai_busy',False))
            if quick and parts and parts[0].role=='speech':
                parts=parts[:1]
        else:
            parts=(Passage(body,role='status'),) if body else ()
        self.answer.highlight=self.bank_color.currentData()
        self.answer.display(parts,identity,self.day)
        self.sync_answer_window()

    def sync_answer_window(self):
        source=Passage(self.source.text(),role='source')
        self.ref.text.display((source,)+self.answer.parts,self.answer.identity,self.day)

    def clear(self):
        self.revoke()
        self.turns.clear()
        self.pending = self.current = None
        self.locked = False
        self.lock_btn.setText('锁定')
        self.history.clear()
        self.answer.clear()
        self.matches.clear()
        self.matches.setProperty('turn','')
        self.en.setText('等待英文问题…')
        self.previous_zh.clear()
        self.previous_zh.hide()
        self.zh.clear()
        self.source.setText('等待检索')
        self.mine.clear()
        self.manual.clear()
        self.ref.text.clear()
        self.sub.text.clear()

    def pump(self):
        dirty = False
        for _ in range(300):
            try:
                kind,value = self.events.get_nowait()
            except Empty:
                break
            if kind=='audio':
                self.audio_event(*value)
            elif kind in ('model_progress','model_phase'):
                self.model_activity=time.monotonic()
                if kind=='model_progress':
                    pos,self.model_amount=value
                    self.model_bar.setValue(pos)
                else:
                    self.model_phase=value
                self.model_message()
            elif kind=='model_ready':
                cancelled=self.testing.is_set()
                self.model_timer.stop()
                self.model_bar.hide()
                self.cancel_install.hide()
                self.offline_btn.show()
                self.testing=None
                self.downloading=False
                self.busy(False)
                if self.closing:
                    continue
                if cancelled:
                    self.indicator.setText('已取消')
                    self.notice.setText('已取消。重新下载时将尝试从断点继续。')
                    self.check.setText(self.notice.text())
                elif value:
                    self.indicator.setText('模型准备失败')
                    self.check.setText(value)
                    self.notice.setText(value)
                else:
                    self.install_btn.setText('校验 / 下载语音模型')
                    self.decoder=None
                    self.warmup()
            elif kind=='meter':
                db,remaining = value
                if remaining<0:
                    self.probe_msg.setText('正在回放你的声音 · '+self.out.currentText())
                    remaining = -remaining
                self.meter.setValue(max(0,min(100,round((db+60)*100/60))))
                self.level_text.setText(f'{db:.0f} dBFS  ·  {remaining} 秒')
            elif kind=='probe_end':
                self.testing = None
                self.busy(False)
                self.cancel_probe.hide()
                self.probe_msg.setText(value)
                self.meter.setValue(0)
                self.level_text.setText('测试结束')
            elif kind=='preflight':
                self.testing=None
                self.preflight_btn.setEnabled(True)
                self.busy(False)
                self.check.setText('面试前检测完成 · 可再次检查')
                if not self.closing:
                    self.warn(value)
            elif kind=='test':
                self.keylabel.setText(value)
            elif kind=='profile_index':
                rev,index = value
                if rev==self.profile_rev:
                    self.profile_index=index
            elif kind=='index':
                rev,index = value
                if rev==self.index_rev:
                    self.index = index
                    self.count.setText(f'{len(index.rows)} 题 · '+('语义检索' if index.matrix is not None else '关键词检索'))
            elif kind=='cloud':
                epoch,t,field,msg,end = value
                if epoch==self.cloud_epoch:
                    if t.get('preview'):
                        if t is self.preview_job and self.draft:
                            if '[服务异常' not in msg and (end or len(msg)>=max(5,len(self.draft['zh'])*.7)):
                                self.draft['zh'] = msg
                                self.draft['translated'] = t['q'] if end else None
                                dirty = True
                            if end:
                                self.preview_job = None
                        continue
                    t[field] = msg
                    t[field+'_busy'] = not end
                    if field=='zh':
                        if end:
                            self.update_history(t)
                        dirty = True
                    if t is self.current or t is self.pending:
                        dirty = True
        self.try_preview()
        if dirty:
            self.paint_turn()

    def closeEvent(self,event):
        self.closing=True
        self.cloud_epoch+=1
        if self.stop_event or self.testing:
            (self.stop_event or self.testing).set()
            event.ignore()
            QTimer.singleShot(200,self.close)
            return
        self.timer.stop()
        self.sub.close()
        self.ref.close()
        self.bank.db.close()
        event.accept()
