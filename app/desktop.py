"""PhD Pilot Community desktop entry point."""
import sys

# The frozen macOS interpreter also launches multiprocessing tracker processes.
# Route their internal arguments before importing Qt or running desktop startup.
if __name__=='__main__' and sys.platform=='darwin' and getattr(sys,'frozen',False):
    import multiprocessing
    multiprocessing.freeze_support()

from pathlib import Path
import json
import time

from PySide6.QtCore import Qt, QTimer, QSize, QSignalBlocker, QEvent
from PySide6.QtGui import QIcon, QPixmap, QPainter, QFont, QFontInfo, QShortcut
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QFrame, QListWidget, QLabel, QComboBox, QLineEdit,
    QProgressBar, QPlainTextEdit, QSizePolicy, QWidget, QPushButton, QMessageBox)
from art import ICONS, SAMPLES
from guide import Guide, SHOW_KEY

APP_ID = 'PhDPilot.Community.Desktop'
HERE = Path(__file__).resolve().parent
ROCKET = HERE / '10-rocket.ico'
import core
BASE = core.ROOT
import pilot
import technical
from updates import Updates, VERSION
from pilot_fonts import FONT_CSS
from duo_overlay import InterviewOverlay, rehearsal_rects
from evidence import EvidenceDialog
from pilot import box, label, button, card, editor, row

def icon(key, color='#b4afff', size=18):
    shapes = ICONS[key]
    svg = f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" stroke="{color}" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" fill="none">{shapes}</svg>'
    pix = QPixmap(size*2,size*2)
    pix.fill(Qt.transparent)
    painter=QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)

def tool(key, text, action, kind='flat', tip=''):
    b=button(text,action,kind)
    b.setIcon(icon(key,'#ffffff' if kind=='cta' else '#9d98ec'))
    b.setIconSize(QSize(17,17))
    b.setToolTip(tip or text)
    b.setAccessibleName(tip or text)
    return b

def title(key,text):
    w=label(text,'heading')
    a=label()
    a.setPixmap(icon(key).pixmap(18,18))
    return (a,w)

def skin(light):
    bg,panel,rail,soft,fg,purple,muted,border,tint=(
        ('#f4f5fa','#ffffff','#fbfbff','#edf0f7','#151523','#5148b8','#5b5d72','#dcddea','#e8e7fa') if light else
        ('#0d0d10','#151519','#111114','#1d1d23','#f6f6fb','#b3afff','#afafbf','#303036','#27263d'))
    return pilot.theme(light)+f"""
    QWidget {{background:{bg};color:{fg};font-family:{FONT_CSS};font-size:14px;}}
    QLabel,QCheckBox,QWidget#rightPane,QWidget#shell,QWidget#canvas {{background:transparent;}}
    QWidget#rail {{background:{rail};border:0;border-right:1px solid {border};border-radius:0;}}
    QFrame#card,QDialog {{background:{panel};border:1px solid {border};border-radius:13px;}}
    QFrame#question {{background:qlineargradient(x1:0,y1:0,x2:0.65,y2:0.8,stop:0 {tint},stop:1 {panel});border:1px solid {'#d1cef1' if light else '#42405b'};border-radius:13px;}}
    QLabel#author {{color:{'#776e99' if light else '#928cb5'};font-size:15px;font-weight:600;letter-spacing:1px;}}
    QLabel#brand {{font-size:22px;color:{fg};font-weight:700;}}
    QLabel#title {{font-size:23px;font-weight:700;}}
    QLabel#heading {{font-size:16px;font-weight:700;}}
    QLabel#en {{font-size:26px;font-weight:700;}}
    QLabel#zh {{font-size:21px;font-weight:700;color:{purple};}}
    QLabel#muted,QLabel#hint {{font-size:13px;color:{muted};}}
    QLabel#accent {{color:{purple};font-size:13px;font-weight:400;}}
    QLabel#pinned {{background:{tint};color:{purple};padding:6px;border-radius:7px;font-size:16px;}}
    QPushButton,QLineEdit,QComboBox,QPlainTextEdit,QListWidget {{background:{soft};border:1px solid {border};border-radius:7px;padding:7px 10px;}}
    QPushButton#nav,QPushButton#flat,QComboBox#subtle {{background:transparent;color:{muted};border:1px solid transparent;padding:6px 7px;}}
    QPushButton#nav {{text-align:left;padding:7px 9px;}}
    QPushButton:hover,QPushButton#nav:checked,QPushButton#flat:checked,QPushButton#flat:hover,QPushButton#nav:hover {{background:{tint};color:{purple};}}
    QPushButton#cta {{color:white;font-weight:700;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #5764d7,stop:1 #7855dc);padding:9px 15px;border:0;}}
    QPushButton#cta:disabled {{background:{soft};color:{muted};}}
    QLineEdit {{background:{bg};padding:10px 12px;}}
    QComboBox {{padding-right:18px;font-size:13px;}}
    QCheckBox::indicator {{width:15px;height:15px;border:1px solid {muted};border-radius:4px;background:{panel};}}
    QCheckBox::indicator:checked {{image:url("{(HERE/'checked.svg').as_posix()}");background:#6558cf;border:1px solid #a59cf4;}}
    QCheckBox::indicator:disabled {{border-color:{border};}}
    QComboBox::drop-down {{border:0;width:20px;}}
    QComboBox::down-arrow {{image:url("{(HERE/'down.svg').as_posix()}");width:13px;height:13px;}}
    QComboBox QAbstractItemView {{background:{panel};selection-background-color:{tint};selection-color:{purple};}}
    QPlainTextEdit#answer,QTextEdit#answer,QListWidget#history {{color:{fg};border:0;background:{panel};padding:0;}}
    QPlainTextEdit#answer,QTextEdit#answer {{font-size:20px;}}
    QListWidget#history::item {{border:1px solid transparent;padding:13px 9px;}}
    QListWidget#history::item:selected {{color:{fg};background:{tint};border:1px solid {border};}}
    QProgressBar {{background:{soft};border:0;max-height:5px;border-radius:2px;}}
    QProgressBar::chunk {{background:{purple};border-radius:2px;}}
    QScrollBar:vertical {{background:transparent;width:9px;}}
    QScrollBar::handle:vertical {{background:{border};border-radius:4px;min-height:26px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QToolTip {{color:{fg};background:{panel};border:1px solid {border};padding:5px;}}
    """

def small(text,cb):
    return button(text,cb,'flat')

class AuthorMark(QLabel):
    """Use two lines on narrower screens without pushing the controls aside."""
    def __init__(self):
        super().__init__('RUI WANG, SWJTU')
        self.setObjectName('author')
        self.setAlignment(Qt.AlignCenter)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)

    def paintEvent(self, event):
        if self.fontMetrics().horizontalAdvance(self.text()) <= self.width():
            return super().paintEvent(event)
        painter=QPainter(self)
        painter.setPen(self.palette().windowText().color())
        font=self.font()
        font.setLetterSpacing(QFont.AbsoluteSpacing,0)
        for size in range(14,8,-1):
            font.setPixelSize(size)
            painter.setFont(font)
            metrics=painter.fontMetrics()
            if metrics.horizontalAdvance('RUI WANG,')<=self.width() and metrics.lineSpacing()*2<=self.height():
                painter.drawText(self.rect(),Qt.AlignCenter,'RUI WANG,\nSWJTU')
                break
        painter.end()


class DeepPilot(pilot.Pilot):
    def __init__(self,root=BASE):
        self.pinned=''
        self.reverse=False
        self.stars=set()
        self.sample=-1
        self.zoom_step=0
        self.started=None
        self.focused=False
        self.duo=None
        super().__init__(root)
        self.prompt_timer=QTimer(self)
        self.prompt_timer.setSingleShot(True)
        self.prompt_timer.timeout.connect(self.read_next)
        try:
            notes=json.loads(self.ai_settings.value('mentor_notes','{}'))
            self.supervisors={k:s for k,s in notes.items() if isinstance(s,str)}
        except (TypeError,ValueError,AttributeError):
            self.supervisors={}
        self.mentor=''
        self.mentor_share=False
        self.technical=technical.Library(self.ai_settings)
        self.setWindowTitle('PhD Pilot   /   Community '+VERSION + ('   ·   免安装完整版' if core.BUNDLED else ''))
        self.duo=InterviewOverlay(self,icon,'duo')
        for view in (self.answer,self.ref.text,self.duo.answer):
            view.outline_jump.connect(self.jump_to_paragraph)
        for view in (self,self.sub,self.ref,self.duo):
            view.setWindowIcon(QApplication.windowIcon())
        self.centralWidget().setObjectName('shell')
        outer=self.centralWidget().layout()
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        self.rail=outer.itemAt(0).widget()
        self.rail.setFixedWidth(188)
        side=self.rail.layout()
        keep=[*self.nav,self.indicator,self.side_stop]
        while side.count():
            w=side.takeAt(0).widget()
            if w and w not in keep:
                w.hide()
                w.deleteLater()
        side.setContentsMargins(12,18,12,12)
        side.setSpacing(4)
        brand=label(' PhD Pilot','brand')
        ICONS['Plane']='<path fill="#b3afff" d="M2 10L22 2 14 22 11 14 19 5 9 12Z" stroke="none"/>'
        plane=label()
        plane.setPixmap(icon('Plane',size=31).pixmap(31,31))
        side.addLayout(row(plane,brand,None))
        side.addSpacing(9)
        side.addWidget(label('  工作空间','muted'))
        for nav,k in zip(self.nav,('AudioLines','LibraryBig','Headphones','SlidersHorizontal')):
            nav.setIcon(icon(k))
            nav.setIconSize(QSize(17,17))
            nav.setText('  '+nav.text())
            side.addWidget(nav)
            if nav is self.nav[1]:
                self.technical_btn=tool('BookOpen','  专业技术库',self.open_technical,'nav')
                side.addWidget(self.technical_btn)
        side.addSpacing(5)
        side.addWidget(label('  独立浮窗','muted'))
        for k,name,action in [('Duplex','字幕 + 回答',self.duo.toggle),('Captions','双语字幕',self.sub.toggle),
                              ('PanelTopOpen','参考回答',self.ref.toggle),('MonitorPlay','双屏演练',self.displays)]:
            side.addWidget(tool(k,'  '+name,action,'nav'))
        side.addStretch()
        self.guide=None
        self.guide_btn=tool('BookOpen','  使用引导',self.open_guide,'nav','使用引导 (F1)')
        self.update_btn=tool('SquareArrowOutUpRight','  检查更新',self.open_updates,'nav')
        self.updates=Updates(self,self.update_btn)
        side.addWidget(self.update_btn)
        side.addWidget(self.guide_btn)
        QShortcut('F1',self,activated=self.open_guide)
        side.addWidget(self.indicator)
        side.addWidget(self.side_stop)
        side.addLayout(row(small('字体',self.about_font),None,tool('Keyboard','',self.keys,tip='快捷键'),tool('Sun','',self.flip,tip='切换深浅主题')))
        self.resize(1480,880)
        for name,fn in [('Alt+R',self.focus_read),('Alt+F',self.displays),('Alt+B',self.duo.toggle),('Alt+P',self.prompter.click)]:
            QShortcut(name,self,activated=fn)
        self.clock_timer=QTimer(self)
        self.clock_timer.timeout.connect(self.tick)
        self.clock_timer.start(1000)
        if not core.BUNDLED and not pilot.get_model.speech_present():
            self.indicator.setText('缺少语音模型')
            self.notice.setText('文字模式可用。点击「开始采集」可先下载英文语音模型，完成后需再次点击并授权。')
            self.check.setText('缺少英文语音模型，请先点击「下载英文语音模型」。')
        self.tick()

    def open_updates(self):
        self.updates.showNormal()
        self.updates.raise_()
        self.updates.activateWindow()

    def show_startup_guide(self):
        if self.ai_settings.value(SHOW_KEY,True,type=bool):
            self.open_guide(startup=True)

    def open_guide(self,startup=False):
        if self.guide is None:
            self.guide=Guide(self,icon,'英文语音模型和语义检索模型已内置。点击「预热并检测语音模型」，显卡异常时可勾选强制 CPU 模式。' if core.BUNDLED else '首次点击「下载英文语音模型」并确认，约 148 MB。完成后自动预热。显卡异常时可勾选强制 CPU 模式。')
        if not self.guide.isVisible():
            self.guide.select(0)
            self.guide.skip.setText('跳过本次' if startup else '关闭')
        self.guide.showNormal()
        self.guide.raise_()
        self.guide.activateWindow()

    def create_floats(self):
        self.sub=InterviewOverlay(self,icon,'captions')
        self.ref=InterviewOverlay(self,icon,'reference')

    def audio_event(self,sid,name,v):
        if sid!=self.session:
            return
        super().audio_event(sid,name,v)
        if name=='active' and self.stop_event and not self.stop_event.is_set():
            self.started=time.monotonic()
        elif name in ('done','fault'):
            self.started=None
        if name in ('active','done','fault'):
            self.tick()

    def tick(self):
        secs=int(time.monotonic()-self.started) if self.started is not None else 0
        self.clock.setText(self.indicator.text()+f'   {secs//60:02d}:{secs%60:02d}')

    @pilot.unobstructed_dialog
    def about_font(self):
        from PySide6.QtWidgets import QSpinBox
        d=pilot.QDialog(self)
        d.setWindowTitle('字体与阅读')
        form=box(d,pad=20)
        form.addWidget(label(f'英文和数字  {QFontInfo(self.answer.font()).family()}    中文  Noto Sans SC','heading'))
        form.addWidget(label('主窗口字号独立调整。回答行距同步到浮窗。','muted'))
        controls={}
        for key,name,default,minimum,maximum in self.type_options:
            spin=QSpinBox()
            spin.setRange(minimum,maximum)
            spin.setAccessibleName(name)
            spin.setSuffix(' %' if key=='leading' else ' px')
            spin.setValue(self.ai_settings.value('type/'+key,default,type=int))
            form.addLayout(row(label(name),None,spin))
            controls[key]=spin
        def reset():
            for key,_,default,_,_ in self.type_options:
                controls[key].setValue(default)
        form.addLayout(row(button('恢复默认',reset),None,button('取消',d.reject),button('应用',d.accept,'cta')))
        if d.exec()==pilot.QDialog.Accepted:
            for key,spin in controls.items():
                self.ai_settings.setValue('type/'+key,spin.value())
            self.ai_settings.sync()
            self.zoom_step=0
            self.resize_type(0)
            self.paint_turn()
        d.deleteLater()

    @pilot.unobstructed_dialog
    def open_technical(self):
        dlg=technical.Browser(self)
        try:
            dlg.exec()
        finally:
            dlg.deleteLater()

    @pilot.unobstructed_dialog
    def study_dialog(self,kind):
        from study import Mentors, Rehearse
        if kind=='mock' and (self.stop_event or self.testing):
            return self.warn('请先停止采集或设备测试。')
        dialog=Mentors(self) if kind=='mentor' else Rehearse(self)
        if kind=='review':
            dialog.review()
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def keys(self):
        self.warn('F1   使用引导\nAlt + R   专注阅读\nAlt + L   锁定或解锁回答\nAlt + B   字幕 + 回答浮窗\nAlt + T   字幕浮窗\nAlt + F   双屏演练\nAlt + Enter   请求 AI 回答')

    def closeEvent(self,event):
        self.updates.close()
        if self.guide:
            self.guide.close()
        if self.duo:
            self.duo.close()
        super().closeEvent(event)

    def busy(self,flag):
        super().busy(flag)
        self.sync_answer_window()

    def sync_answer_window(self):
        self.ref.sync_answer()
        if self.duo and self.duo.isVisible():
            self.duo.sync_answer()

    def flip(self):
        self.day=not self.day
        QApplication.instance().setStyleSheet(skin(self.day))
        self.paint_turn()

    def displays(self):
        current=self.screen()
        second=next((s.availableGeometry() for s in QApplication.screens() if s!=current),None)
        rects=rehearsal_rects(current.availableGeometry(),second)
        for w,rect in zip((self.sub,self.ref),rects):
            w.setGeometry(rect)
            w.show()
            w.raise_()

    def focus_read(self):
        if self.pages.currentIndex()!=0:
            return
        self.focused=not self.focused
        self.rail.setVisible(not self.focused)
        self.right.setVisible(not self.focused)
        self.focus_btn.setText('退出专注' if self.focused else '专注')

    def live(self,v):
        v.setContentsMargins(26,18,26,18)
        v.setSpacing(10)
        self.clock=label('','muted')
        self.mode=QComboBox()
        self.mode.addItems(['仅本地字幕','本地字幕 + 题库','云端翻译','云端翻译 + 题库 + AI'])
        self.mode.setCurrentIndex(1)
        self.mode.currentIndexChanged.connect(self.mode_change)
        self.start_btn=tool('Play','开始采集',self.start,'cta')
        self.focus_btn=tool('Maximize','专注',self.focus_read,'')
        self.mentor_btn=small('导师背景',lambda:self.study_dialog('mentor'))
        self.author=AuthorMark()
        header=row(label('实时面试','title'),self.clock,self.author,self.mentor_btn,self.focus_btn,self.mode,self.start_btn)
        header.setSpacing(8)
        self.author.setMinimumWidth(72)
        self.mode.setMinimumWidth(138)
        self.mode.setSizePolicy(QSizePolicy.Preferred,QSizePolicy.Fixed)
        header.setStretch(2,1)
        v.addLayout(header)
        self.notice=label('选择与会议相同的耳机，或输入英文问题开始练习。','muted',True)
        v.addWidget(self.notice)
        layout=box(horizontal=True)
        layout.setSpacing(16)
        v.addLayout(layout,1)
        left=box()
        left.setSpacing(16)
        self.right=QWidget()
        self.right.setObjectName('rightPane')
        right=box(self.right)
        right.setSpacing(16)
        layout.addLayout(left,3)
        layout.addWidget(self.right,1)
        c=card(left,'question')
        self.speaker=label('双语字幕','heading')
        self.qn=label('','muted')
        self.keep=QComboBox()
        self.keep.setObjectName('subtle')
        self.keep.addItems(['只看当前译文','保留前 1 句','保留前 2 句','保留前 3 句','保留前 5 句'])
        self.keep.setCurrentIndex(max(0,self.keep.findText(self.ai_settings.value('caption_history','保留前 2 句'))))
        self.keep.currentTextChanged.connect(self.set_history)
        audio=label()
        audio.setPixmap(icon('AudioLines').pixmap(18,18))
        self.pin=tool('Pin','',self.pin_text,tip='固定 / 释放当前译文')
        self.pin.setCheckable(True)
        c.addLayout(row(audio,self.speaker,self.qn,None,self.keep,tool('ArrowDownUp','',self.swap,tip='切换中英文顺序'),self.pin,
                        tool('SquareArrowOutUpRight','',self.sub.toggle,tip='双语字幕浮窗')))
        self.en=label('等待英文问题…','en',True)
        self.zh=label('本地模式不会发送任何对话。','zh',True)
        self.previous_zh=label('','muted',True)
        self.previous_zh.hide()
        self.pinview=label('','pinned',True)
        self.pinview.hide()
        self.lines=box()
        self.lines.setSpacing(6)
        self.english_area=pilot.QScrollArea()
        self.english_area.setWidgetResizable(True)
        self.english_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.english_area.setStyleSheet('QScrollArea {background:transparent;border:none;}')
        self.english_area.setWidget(self.en)
        self.english_area.setFixedHeight(73)
        self.en.setAlignment(Qt.AlignLeft|Qt.AlignTop)
        self.caption_area=pilot.QScrollArea()
        self.caption_area.setWidgetResizable(True)
        self.caption_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.caption_area.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget {background:transparent;border:none;}')
        content=QWidget()
        text_box=box(content)
        text_box.setSpacing(5)
        text_box.addWidget(self.zh)
        text_box.addWidget(self.pinview)
        text_box.addWidget(self.previous_zh)
        text_box.addStretch()
        self.caption_area.setWidget(content)
        self.caption_area.setFixedHeight(63)
        self.lines.addWidget(self.english_area)
        self.lines.addWidget(self.caption_area)
        c.addLayout(self.lines)
        self.manual=QLineEdit()
        self.manual.setPlaceholderText('手动输入英文问题，按 Enter 提交')
        self.manual.returnPressed.connect(self.submit)
        self.manual.addAction(icon('CornerDownLeft'),QLineEdit.TrailingPosition).triggered.connect(self.submit)
        c.addWidget(self.manual)
        c=card(left,stretch=1)
        self.an=label('','muted')
        self.lock_btn=tool('LockKeyholeOpen','锁定',self.lock)
        self.effort=self.effort_box()
        self.effort.setObjectName('subtle')
        c.addLayout(row(*title('Sparkles','参考回答'),self.an,None,self.effort,self.lock_btn,tool('SquareArrowOutUpRight','',self.ref.toggle,tip='参考回答浮窗')))
        self.source=label('个人题库 · 等待检索','muted',True)
        self.quick=QPushButton('速答')
        self.quick.setToolTip('只看首句，后续段落仍会生成。点击全文查看。')
        self.full=QPushButton('全文')
        self.outline=QPushButton('提纲')
        for w in (self.quick,self.full,self.outline):
            w.setCheckable(True)
            w.setObjectName('flat')
        self.full.setChecked(True)
        self.quick.clicked.connect(lambda:self.set_outline(False,True))
        self.outline.clicked.connect(self.set_outline)
        self.full.clicked.connect(lambda:self.set_outline(False))
        self.evidence_btn=tool('BookOpen','查看依据',self.inspect_evidence,tip='查看这次 AI 请求附带的背景、资料、问答和前问')
        self.evidence_btn.hide()
        source_row=row(self.source,self.evidence_btn,self.quick,self.full,self.outline)
        self.back_bank=small('返回原题',self.return_to_bank)
        self.back_bank.hide()
        source_row.addWidget(self.back_bank)
        source_row.setStretch(0,1)
        c.addLayout(source_row)
        self.answer=pilot.AnswerView(132)
        c.addWidget(self.answer,1)
        self.matches=QComboBox()
        self.matches.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.matches.setMinimumWidth(125)
        self.matches.setPlaceholderText('相关题目')
        self.matches.setMaximumWidth(315)
        self.matches.activated.connect(self.pick)
        self.generate_btn=tool('Sparkles','生成回答',self.ask,'cta')
        self.generate_btn.setEnabled(False)
        self.prompter=small('跟读',self.toggle_prompt)
        self.prompter.setCheckable(True)
        self.prompter.setToolTip('Alt+P 按语速估算自动换段，非语音识别。可用 ↑ ↓ 手动换段。')
        self.read_hint=label('↑↓','muted')
        self.read_hint.setToolTip('点击正在读的段落，按 ↑ ↓ 切换。再点一次或按 Esc 取消定位。')
        self.read_hint.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        footer=row(self.matches,tool('Copy','复制',lambda:QApplication.clipboard().setText(self.answer.toPlainText())),
                   small('A−',lambda:self.resize_type(-1)),small('A+',lambda:self.resize_type(1)),self.read_hint,self.prompter,self.generate_btn)
        footer.setStretch(0,2)
        footer.setStretch(4,2)
        c.addLayout(footer)
        c=card(right,stretch=1)
        self.total=label('00','muted')
        self.star_filter=tool('Star','',self.filter_stars,tip='只看已收藏的问题')
        self.star_filter.setCheckable(True)
        c.addLayout(row(*title('History','会话记录'),self.total,None,self.star_filter,tool('Trash2','',self.clear,tip='清空会话')))
        self.history=QListWidget()
        self.history.setObjectName('history')
        self.history.setWordWrap(True)
        self.history.setTextElideMode(Qt.ElideNone)
        self.history.setMinimumWidth(200)
        self.history.setMinimumHeight(110)
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.history.currentRowChanged.connect(self.jump)
        self.history.itemDoubleClicked.connect(lambda it:self.mark())
        c.addWidget(self.history,1)
        self.star_btn=tool('Star','收藏当前题',self.mark)
        c.addLayout(row(self.star_btn,small('复盘',lambda:self.study_dialog('review'))))
        self.mine=label('本人麦克风默认关闭','muted',True)
        c.addWidget(self.mine)
        c=card(right)
        c.addLayout(row(*title('SlidersHorizontal','音频设备'),None,tool('Settings2','',lambda:self.goto(2),tip='选择与测试设备')))
        self.device_status=label('','muted',True)
        self.device_status.hide()
        self.bars={}
        self.channels=[]
        for name,k in [('对方','Headphones'),('本人','Mic')]:
            b=tool(k,name,lambda:self.goto(2))
            b.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
            self.channels.append(b)
            bar=QProgressBar()
            bar.setFixedWidth(72)
            bar.setTextVisible(False)
            bar.setValue(0)
            self.bars[name]=bar
            c.addLayout(row(b,bar))
        self.engine=label('识别模型未加载','muted',True)
        self.count=label('','accent',True)
        c.addWidget(self.engine)
        c.addWidget(self.count)
        self.demo=small('示例练习',lambda:self.example(1))
        right.addLayout(row(None,tool('SkipBack','',lambda:self.example(-1),tip='上一道示例'),self.demo,
                            tool('SkipForward','',lambda:self.example(1),tip='下一道示例'),None))
        self.resize_type(0)

    def example(self,step):
        if self.stop_event or self.testing:
            return self.notice.setText('请先停止采集或测试。')
        self.sample=((self.sample+step)%len(SAMPLES)) if self.sample>=0 else (0 if step>0 else len(SAMPLES)-1)
        q,zh,topic,a,b,key=SAMPLES[self.sample]
        t=dict(q=q,zh=zh,hits=[(1.,q,a+'\n\n'+b)],pick=0,ai='',practice=True,show_ai=False,
               row=len(self.turns),epoch=self.cloud_epoch,example=topic,keyword=key)
        self.turns.append(t)
        self.history.addItem('')
        self.update_history(t)
        if self.locked and self.current:
            self.pending=t
            self.lock_btn.setText('解锁 · 有新题')
        else:
            self.history.setCurrentRow(t['row'])
        self.demo.setText(f'示例 {self.sample+1} / 6')
        self.notice.setText('本地示例练习 · 内置材料，仅供试读。')
        self.paint_turn()

    def device_label(self):
        super().device_label()
        for b,choice,default in zip(self.channels,[self.out,self.mic],['无输出设备','麦克风关闭']):
            data=choice.currentData()
            name=data[1] if data else default
            b.setText((name[:13]+'…') if len(name)>14 else name)
            b.setToolTip(choice.currentText() or default)
        if not self.turns:
            self.mine.setText('本人麦克风已选择' if self.mic.currentData() else '本人麦克风关闭')

    type_options=(('en','英文字幕',29,18,42),('zh','中文字幕',22,16,38),
                  ('answer','参考回答',22,16,38),('leading','回答行距',117,105,180))

    def resize_type(self,step):
        self.zoom_step=min(10,max(-4,self.zoom_step+step))
        for name,_,base,minimum,maximum in self.type_options:
            size=max(minimum,min(maximum,self.ai_settings.value('type/'+name,base,type=int)))
            if name=='leading':
                self.answer.leading=size
            else:
                getattr(self,name).setStyleSheet(f'#{name}{{font-size:{size+self.zoom_step}px;}}')

    def swap(self):
        self.reverse=not self.reverse
        self.lines.insertWidget(0,self.caption_area if self.reverse else self.english_area)
        self.paint_captions()

    def pin_text(self):
        if self.pinned:
            self.pinned=''
        else:
            text=self.zh.text()
            if text and text not in ('本地文字','正在识别…','翻译中…','本地模式不会发送任何对话。'):
                self.pinned=text
        self.pin.setChecked(bool(self.pinned))
        self.paint_captions()

    def sync_caption_window(self,en,older,current):
        self.sub.sync_captions()
        if self.duo and self.duo.isVisible():
            self.duo.sync_captions()

    def paint_captions(self):
        super().paint_captions()
        t=self.draft or (self.turns[-1] if self.locked and self.pending else self.current)
        if not t:
            return
        zh=self.zh.text()
        older=self.previous_zh.text()
        if t.get('example'):
            keep=(0,1,2,3,5)[self.keep.currentIndex()]
            lines=[]
            for prev in reversed(self.turns[:t['row']]):
                if not prev.get('example') or len(lines)>=keep:
                    break
                lines.append(prev['zh'])
            older='\n'.join(reversed(lines))
            self.previous_zh.setText(older)
            self.previous_zh.setVisible(bool(older))
        if self.pinned and self.pinned!=zh:
            older='\n'.join(s for s in older.splitlines() if s!=self.pinned)
            self.previous_zh.setText(older)
            self.previous_zh.setVisible(bool(older))
        self.pinview.setVisible(bool(self.pinned and self.pinned!=zh))
        self.pinview.setText('固定  ·  '+self.pinned)
        self.qn.setText('会话 %02d'%(t.get('row',len(self.turns))+1))
        local=not self.translation(t) and self.zh.text()=='本地文字'
        self.zh.setVisible(not local)
        self.caption_area.setVisible(not local or bool(self.pinned))
        self.english_area.setFixedHeight(136 if local and not self.pinned else 73)
        self.en.setToolTip('<p>'+pilot.html.escape(t['q'])+'</p>')
        if local:
            self.qn.setText(self.qn.text()+' · 本地')
        if self.previous_zh.isVisibleTo(self.caption_area) and self.previous_zh.text():
            self.previous_zh.setText('历史译文  ·  '+self.previous_zh.text())
        if getattr(self,'caption_turn',None)!=id(t):
            self.caption_turn=id(t)
            self.caption_area.verticalScrollBar().setValue(0)
            self.english_area.verticalScrollBar().setValue(0)

    def toggle_prompt(self):
        self.prompt_timer.stop()
        if not self.prompter.isChecked() or not self.current:
            self.prompter.setChecked(False)
            self.prompter.setText('跟读')
            return
        self.set_outline(False)
        if not self.answer.readable:
            self.prompter.setChecked(False)
            return
        self.prompt_turn=self.current
        self.prompter.setText('暂停')
        self.answer.setFocus()
        self.read_next(True)

    def read_next(self,start=False):
        v=self.answer
        n=max(0,v.position) if start else v.position+1
        if self.current is self.prompt_turn and n>=len(v.readable) and self.current.get('ai_busy'):
            self.prompt_timer.start(600)
            return
        if self.current is not self.prompt_turn or n>=len(v.readable) or self.outline.isChecked() or self.quick.isChecked():
            self.prompter.setChecked(False)
            self.toggle_prompt()
            return
        v._choose(n)
        words=len(v.parts[v.readable[n]].text.split())
        self.prompt_timer.start(max(1800,words*465))

    def jump_to_paragraph(self,n):
        self.set_outline(False)
        self.answer._choose(n)

    def set_outline(self,on,quick=False):
        self.quick.setChecked(quick)
        self.full.setChecked(not on and not quick)
        self.outline.setChecked(on)
        self.paint_turn()

    def mark(self):
        i=self.history.currentRow()
        if i<0:
            return
        self.stars.symmetric_difference_update({i})
        self.update_history(self.turns[i])
        self.filter_stars()

    def filter_stars(self):
        for i in range(self.history.count()):
            self.history.item(i).setHidden(self.star_filter.isChecked() and i not in self.stars)
        self.star_btn.setText('取消收藏' if self.history.currentRow() in self.stars else '收藏当前题')

    def update_history(self,t):
        super().update_history(t)
        item=self.history.item(t['row'])
        if item:
            if t.get('example'):
                item.setText(f"{t['row']+1:02d}    {t['example']}\n\n{t['q']}")
            item.setIcon(icon('Star') if t['row'] in self.stars else QIcon())
            self.history.doItemsLayout()

    def lock(self):
        super().lock()
        self.lock_btn.setIcon(icon('LockKeyhole' if self.locked else 'LockKeyholeOpen'))
        self.paint_turn()

    @pilot.unobstructed_dialog
    def inspect_evidence(self):
        if not self.current or not self.current.get('materials'):
            return
        dlg=EvidenceDialog(self,self.current)
        try:
            dlg.exec()
        finally:
            dlg.deleteLater()

    def return_to_bank(self):
        if not self.current:
            return
        n=next((i for i,r in enumerate(self.bank.rows,1) if r[1]==self.current['q']),None)
        if n:
            self.goto(1)
            self.search.setText(f'Q{n:02d}')
            self.items.setCurrentRow(next(i for i,r in enumerate(self.filtered) if r[1]==self.current['q']))

    def paint_turn(self):
        super().paint_turn()
        self.back_bank.hide()
        visible=bool(self.current and self.current.get('materials') and self.current['show_ai'])
        self.evidence_btn.setVisible(visible)
        t=self.current
        if not t:
            return
        self.total.setText(f'{len(self.turns):02d}')
        self.an.setText('会话 %02d'%(t['row']+1))
        if t['practice'] and not t.get('example'):
            n=next((i for i,r in enumerate(self.bank.rows,1) if r[1]==t['q']),None)
            if n:
                self.back_bank.setText(f'返回题库 Q{n:02d}')
                self.back_bank.show()
                if not self.stop_event:
                    self.notice.setText(f'题库练习 · Q{n:02d} · 可点击返回原题。')
        self.filter_stars()

    def clear(self):
        self.prompter.setChecked(False)
        self.toggle_prompt()
        self.prompt_turn=None
        self.stars.clear()
        self.star_filter.setChecked(False)
        self.pinned=''
        self.pin.setChecked(False)
        super().clear()
        self.evidence_btn.hide()
        self.sub.sync_captions()
        self.ref.sync_answer()
        self.pinview.clear()
        self.pinview.hide()
        self.total.setText('00')
        self.an.clear()
        self.back_bank.hide()
        self.zh.show()
        self.caption_area.show()
        self.qn.clear()
        self.lock_btn.setIcon(icon('LockKeyholeOpen'))
        self.demo.setText('示例练习')
        self.sample=-1
        self.filter_stars()
        self.duo.sync_captions()
        self.duo.sync_answer()

if __name__=='__main__':
    if sys.platform=='win32':
        from ctypes import windll, c_wchar_p
        windll.shell32.SetCurrentProcessExplicitAppUserModelID(c_wchar_p(APP_ID))
    if sys.platform=='darwin' and '--check' in sys.argv:
        import faulthandler, tempfile
        faulthandler.dump_traceback_later(75,exit=True)
        print('macOS check: loading models',flush=True)
        from unittest.mock import patch
        import speech, get_model, pyaudio, keyring.backends.macOS
        import numpy as np
        with tempfile.TemporaryDirectory() as tmp:
            assert core.BUNDLED and get_model.speech_present()
            assert speech.load_decoder(True).device=='CPU'
            speech.Splitter().feed(np.zeros(512,dtype=np.float32))
            idx=core.Index([(1,'What is a baseline?','Example')])
            idx.build()
            assert idx.matrix.shape==(1,384)
            print('macOS check: decoder, VAD and semantic index OK',flush=True)
            app=QApplication([])
            app.setStyle('Fusion')
            app.setStyleSheet(skin(False))
            with patch.object(core,'keyring',return_value=''),patch.object(speech,'devices',return_value=([],[])),patch.object(pilot,'async_run',lambda f:f()):
                win=DeepPilot(Path(tmp))
                assert list(win.technical.catalog.packs)==[technical.subjects.GENERAL]
                print('General library only',flush=True)
                print('macOS check: main window OK',flush=True)
                win.show_startup_guide()
                win.guide.select(4)
                app.processEvents()
                print('macOS check: guide OK',flush=True)
                win.close()
                win.deleteLater()
                app.sendPostedEvents(None,QEvent.DeferredDelete)
                app.quit()
            del win, idx
        faulthandler.cancel_dump_traceback_later()
        print('macOS self-test passed',flush=True)
        sys.exit(0)
    app=QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(ROCKET)))
    app.setStyle('Fusion')
    app.setStyleSheet(skin(False))
    win=DeepPilot()
    win.show()
    win.show_startup_guide()
    sys.exit(app.exec())
