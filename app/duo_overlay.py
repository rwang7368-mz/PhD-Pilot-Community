"""Shared glass panels for captions, reference answers and the combined window."""
from PySide6.QtCore import Qt, QRect, QRectF, QSize, QTimer
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPen, QShortcut, QTextBlockFormat,
                           QTextCharFormat, QTextCursor, QTextFormat)
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
    QLabel, QPushButton, QSizeGrip, QSizePolicy, QSlider, QSplitter, QSplitterHandle,
    QTextEdit, QVBoxLayout, QWidget)

from answer_view import AnswerView
from answer_reading import Passage
from pilot_fonts import FONT_CSS

MINT = '#80f4d2'
LILAC = '#ccc3ff'
STYLE = """
QWidget#duo, QWidget#duo QWidget {
    background: transparent; color: #f7f9ff; border: none;
    font-family: %s; font-size: 14px;
}
QWidget#duo QLabel#section { font-weight: 700; font-size: 15px; }
QWidget#duo QLabel#tag { color:#92f7d9; background:rgba(89,233,192,29); border-radius:6px; padding:3px 7px; font-size:12px; }
QWidget#duo QLabel#tagAnswer { color:#d2caff; background:rgba(183,167,255,32); border-radius:6px; padding:3px 7px; font-size:12px; }
QWidget#duo QLabel#muted { color:#d0daec; font-size:13px; }
QWidget#duo QTextEdit { padding:0; border:none; selection-background-color:#574aa2; selection-color:white; }
QWidget#duo QPushButton { border-radius:6px; padding:4px 7px; color:#eef2ff; font-size:13px; }
QWidget#duo QPushButton:hover { background:rgba(209,227,255,36); }
QWidget#duo QPushButton:checked { color:#ece9ff; background:rgba(158,141,255,75); }
QWidget#duo QPushButton:disabled {color:rgba(216,219,232,120);}
QWidget#duo QPushButton#close:hover { background:rgba(235,97,108,170); }
QWidget#duo QSlider::groove:horizontal { height:4px; border-radius:2px; background:rgba(240,245,255,60); }
QWidget#duo QSlider::sub-page:horizontal { background:#80efd1; border-radius:2px; }
QWidget#duo QSlider::handle:horizontal { width:12px; height:12px; margin:-4px 0; background:#f2fffc; border-radius:6px; }
QWidget#duo QScrollBar:vertical { background:transparent; width:6px; margin:0; }
QWidget#duo QScrollBar::handle:vertical { background:rgba(216,230,255,90); border-radius:3px; min-height:18px; }
QWidget#duo QScrollBar::add-line:vertical,QWidget#duo QScrollBar::sub-line:vertical { height:0; }
QWidget#duo QScrollBar::add-page:vertical,QWidget#duo QScrollBar::sub-page:vertical { background:transparent; }
""" % FONT_CSS


def label(text,style=''):
    item=QLabel(text)
    item.setObjectName(style)
    item.setTextFormat(Qt.PlainText)
    item.setAttribute(Qt.WA_TransparentForMouseEvents)
    return item


def action(text,fn,tip,picture=None):
    b=QPushButton(text)
    if picture:
        b.setIcon(picture)
        b.setIconSize(QSize(16,16))
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.setFixedHeight(28)
    b.clicked.connect(lambda:fn())
    return b


def row(parent):
    layout=QHBoxLayout(parent)
    layout.setContentsMargins(0,0,0,0)
    layout.setSpacing(6)
    return layout


class TitleBar(QWidget):
    """Use a native move when possible, including on multi-DPI displays."""
    offset=None

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            win=self.window()
            if not win.windowHandle().startSystemMove():
                self.offset=event.globalPosition().toPoint()-win.pos()
            event.accept()

    def mouseMoveEvent(self,event):
        if self.offset is not None and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPosition().toPoint()-self.offset)

    def mouseReleaseEvent(self,event):
        self.offset=None


class Divider(QSplitterHandle):
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y=self.height()//2
        p.setPen(QColor(207,223,255,49))
        p.drawLine(0,y,self.width(),y)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#90eed4') if self.underMouse() else QColor(212,223,246,140))
        p.drawRoundedRect(QRectF(self.width()/2-19,y-1,38,3),1.5,1.5)
        p.end()


class Split(QSplitter):
    def createHandle(self):
        handle=Divider(self.orientation(),self)
        handle.setToolTip('拖动调整字幕和回答的高度')
        return handle


class Grip(QSizeGrip):
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(216,225,255,145),1.5))
        for i in (5,10):
            p.drawLine(14-i,14,14,14-i)
        p.end()


def caption_lines(owner):
    """Keep each translation with its own English, including during partial ASR."""
    t=owner.draft or (owner.turns[-1] if owner.locked and owner.pending else owner.current)
    if not t:
        return '',(('en','等待英文问题…'),('tip','开始采集、手动输入问题或试读示例。'))
    current=owner.translation(t)
    pos=t.get('row',len(owner.turns))
    count=(0,1,2,3,5)[owner.keep.currentIndex()]
    previous=[]
    # Keep prior translations in their own pairs and respect current-only mode.
    if t.get('example') or (owner.mode.currentIndex()>=2 and not t.get('practice')):
        for i in range(pos-1,-1,-1):
            if len(previous)>=count:
                break
            prev=owner.turns[i]
            if t.get('example'):
                if not prev.get('example'):
                    break
            elif prev.get('practice') or prev.get('epoch')!=owner.cloud_epoch:
                break
            zh=owner.translation(prev)
            if zh and zh!=owner.pinned:
                previous.append((prev['q'],zh))
    lines=[]
    for en,zh in reversed(previous):
        pair=[('past_en',en),('past_zh',zh)]
        lines.extend(reversed(pair) if owner.reverse else pair)
    if owner.pinned and owner.pinned!=current:
        lines.append(('pin','固定  ·  '+owner.pinned))
    if t is owner.draft:
        status='正在识别…'
    else:
        status='翻译中…' if t.get('zh_busy') else '本地文字'
    pair=[('en',t['q']+(' …' if t is owner.draft else '')),('zh',current) if current else ('tip',status)]
    lines.extend(reversed(pair) if owner.reverse else pair)
    return f'Q{pos+1:02}',tuple(lines)


class CaptionView(QTextEdit):
    def __init__(self):
        super().__init__()
        self.setFrameShape(QFrame.NoFrame)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setAcceptRichText(False)
        self.setMinimumHeight(69)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAccessibleName('实时双语字幕')
        self.document().setDocumentMargin(3)
        self.last=None

    def show_lines(self,lines,size):
        if self.last==(lines,size):
            return
        self.last=(lines,size)
        c=QTextCursor(self.document())
        c.beginEditBlock()
        c.select(QTextCursor.Document)
        c.removeSelectedText()
        colors={'en':'#ffffff','zh':MINT,'past_en':'#ccd5e8','past_zh':'#98d6c6','pin':MINT,'tip':'#c3cde0'}
        for i,(kind,text) in enumerate(lines):
            fmt=QTextCharFormat()
            fmt.setForeground(QColor(colors[kind]))
            fmt.setProperty(QTextFormat.FontPixelSize,max(13,size+{'en':1,'zh':0}.get(kind,-3)))
            if kind=='en':
                fmt.setFontWeight(QFont.Bold)
            block=QTextBlockFormat()
            block.setLineHeight(110,QTextBlockFormat.ProportionalHeight.value)
            if i:
                gap=8 if lines[i-1][0].startswith(('past','pin')) and not kind.startswith('past') else 2
                block.setTopMargin(gap)
                c.insertBlock(block,fmt)
            else:
                c.setBlockFormat(block)
            c.insertText(text,fmt)
        c.endEditBlock()
        self.follow()

    def follow(self):
        bar=self.verticalScrollBar()
        bar.setValue(bar.maximum())

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.follow()

class InterviewOverlay(QWidget):
    """All three windows paint only the background with variable opacity."""
    PRESETS={
        'duo':('字幕 + 回答',(800,510),(490,360)),
        'captions':('双语字幕',(840,310),(480,152)),
        'reference':('参考回答',(560,630),(420,232)),
    }

    def __init__(self,owner,icon,kind):
        super().__init__(None,Qt.Window|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.owner=owner
        self.icon=icon
        self.settings=owner.ai_settings
        self.kind=kind
        title,self.initial_size,minimum=self.PRESETS[kind]
        self.setWindowTitle('PhD Pilot  /  '+title)
        self.setObjectName('duo')
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating,kind=='duo')
        self.setStyleSheet(STYLE)
        self.setMinimumSize(*minimum)
        self.resize(*self.initial_size)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(16,4,16,14)
        layout.setSpacing(6)
        self.captions=CaptionView() if kind!='reference' else None
        self.answer=AnswerView(82) if kind!='captions' else None
        self.split=None
        self.header=TitleBar()
        self.header.setCursor(Qt.SizeAllCursor)
        self.header.setFixedHeight(38)
        bar=row(self.header)
        if self.captions:
            self.qtag=self.section(bar,'AudioLines','双语字幕',MINT,'tag')
            self.swap=action('',owner.swap,'切换中英文顺序',icon('ArrowDownUp','#e0edf9'))
            self.pin=action('',owner.pin_text,'固定 / 释放当前译文',icon('Pin','#e0edf9'))
            self.pin.setCheckable(True)
            bar.addWidget(self.swap)
            bar.addWidget(self.pin)
        else:
            self.atag=self.section(bar,'Sparkles','参考回答',LILAC,'tagAnswer')
        bar.addStretch()
        self.alpha_caption=label('透明度','muted')
        bar.addWidget(self.alpha_caption)
        self.alpha=QSlider(Qt.Horizontal)
        self.alpha.setRange(0,85)
        self.alpha.setValue(self.setting('transparency',28))
        self.alpha.setFixedWidth(90)
        self.alpha.setCursor(Qt.PointingHandCursor)
        self.alpha.setAccessibleName('背景透明度')
        self.alpha.setToolTip('只改变背景透明度。向右更透明，文字保持清晰。')
        self.percent=label('','muted')
        self.percent.setFixedWidth(35)
        self.percent.setAlignment(Qt.AlignCenter)
        self.alpha.valueChanged.connect(self.opacity_changed)
        bar.addWidget(self.alpha)
        bar.addWidget(self.percent)
        bar.addWidget(action('A−',lambda:self.zoom(-1),'缩小字号'))
        bar.addWidget(action('A+',lambda:self.zoom(1),'放大字号'))
        close=action('',self.close,'关闭'+title+'浮窗',icon('Close','#f5f7ff',17))
        close.setObjectName('close')
        bar.addWidget(close)
        layout.addWidget(self.header)
        if kind=='duo':
            self.split=Split(Qt.Vertical)
            self.split.setChildrenCollapsible(False)
            self.split.setHandleWidth(14)
            self.split.addWidget(self.captions)
            lower=QWidget()
            low=QVBoxLayout(lower)
            low.setContentsMargins(0,0,0,0)
            low.setSpacing(6)
            low.addWidget(self.answer_actions())
            low.addWidget(self.answer,1)
            self.split.addWidget(lower)
            self.split.setSizes([201,233])
            layout.addWidget(self.split,1)
            for other in (owner.answer,owner.ref.text):
                self.answer.located.connect(other.indicate)
                other.located.connect(self.answer.indicate)
            QShortcut('Alt+B',self,activated=self.close)
        elif kind=='captions':
            self.text=self.captions
            self.text.setPlaceholderText('等待英文问题…')
            layout.addWidget(self.text,1)
            QShortcut('Alt+T',self,activated=self.close)
        else:
            self.text=self.answer
            self.text.setPlaceholderText('识别到问题后将在这里显示参考回答。')
            layout.addWidget(self.text,1)
            layout.addWidget(self.answer_actions())
        if self.answer:
            QShortcut('Alt+L',self,activated=owner.lock)
        self.grip=Grip(self)
        self.grip.setFixedSize(19,19)
        self.grip.setToolTip('拖动调整浮窗大小')
        for view in (self.captions,self.answer):
            if view is None:
                continue
            view.setAutoFillBackground(False)
            view.viewport().setAutoFillBackground(False)
            shadow=QGraphicsDropShadowEffect(view)
            shadow.setOffset(0,1)
            shadow.setBlurRadius(3)
            shadow.setColor(QColor(0,3,12,205))
            view.setGraphicsEffect(shadow)
        self.size_px=self.setting('font',20)
        self.zoom(0)
        self.opacity_changed()
        self.first_show=True

    def answer_actions(self):
        owner=self.owner
        strip=QWidget()
        controls=row(strip)
        if self.kind=='duo':
            self.atag=self.section(controls,'Sparkles','参考回答',LILAC,'tagAnswer')
        self.origin=label('','muted')
        self.origin.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        controls.addWidget(self.origin,1)
        self.brief=action('提纲',lambda:owner.outline.click(),'全文 / 提纲')
        self.evidence=action('依据',owner.inspect_evidence,'查看本题依据')
        self.brief.setCheckable(True)
        self.lock=action('锁定',owner.lock,'只锁定回答，字幕继续滚动',self.icon('LockKeyholeOpen','#e4e2ff'))
        self.lock.setCheckable(True)
        self.generate=action('生成回答',owner.ask,'按当前 DeepSeek 设置请求参考回答')
        self.demo=action('示例练习',lambda:owner.example(1),'试读下一道本地示例')
        for b in (self.evidence,self.brief,self.lock,self.generate,self.demo):
            controls.addWidget(b)
        return strip

    def section(self,layout,key,title,color,tag):
        glyph=label('')
        glyph.setPixmap(self.icon(key,color,18).pixmap(18,18))
        layout.addWidget(glyph)
        layout.addWidget(label(title,'section'))
        number=label('',tag)
        number.setFixedHeight(22)
        layout.addWidget(number)
        return number

    def setting(self,name,default):
        try:
            return int(self.settings.value(self.kind+'/'+name,default))
        except (TypeError,ValueError,OverflowError):
            return default

    def opacity_changed(self):
        self.percent.setText(f'{self.alpha.value()}%')
        self.update()

    def zoom(self,delta):
        self.size_px=max(14,min(30,self.size_px+delta))
        for view in (self.answer,self.captions):
            if view is not None:
                view.setStyleSheet(f'QTextEdit {{font-size:{self.size_px}px;color:white;placeholder-text-color:#c3cde0;background:transparent;border:0;padding:0;}}')
        if self.captions and self.isVisible():
            self.sync_captions()

    def sync_captions(self):
        number,lines=caption_lines(self.owner)
        self.qtag.setText(number)
        self.qtag.setVisible(bool(number))
        self.pin.setChecked(bool(self.owner.pinned))
        self.pin.setEnabled(bool(number or self.owner.pinned))
        self.captions.show_lines(lines if number or self.split else (),self.size_px)

    def sync_answer(self):
        w=self.owner
        turn=w.current
        self.atag.setText(f"Q{turn['row']+1:02}" if turn else '')
        self.atag.setVisible(bool(turn))
        self.lock.setEnabled(bool(turn))
        self.lock.setChecked(w.locked)
        self.lock.setText('解锁 · 新题' if w.pending and w.locked else '解锁' if w.locked else '锁定')
        if self.lock.property('isLocked')!=w.locked:
            self.lock.setIcon(self.icon('LockKeyhole' if w.locked else 'LockKeyholeOpen','#e4e2ff'))
            self.lock.setProperty('isLocked',w.locked)
        self.brief.setChecked(w.outline.isChecked())
        self.brief.setText('全文' if w.outline.isChecked() else '提纲')
        self.brief.setEnabled(bool(turn))
        self.evidence.setVisible(bool(turn and turn.get('materials') and turn['show_ai']))
        self.generate.setVisible(w.generate_btn.isEnabled() and bool(turn))
        self.generate.setEnabled(bool(turn) and not turn.get('ai_busy'))
        self.demo.setVisible(w.preheat.isEnabled() and
                             (not turn or (bool(turn.get('example')) and not w.generate_btn.isEnabled())))
        origin=w.source.text().split(' · ')[0].split('    /    ')[0] if turn else ''
        if turn and turn.get('ai_busy'):
            origin='生成中…'
        parts=w.answer.parts
        if self.kind=='reference':
            origin='↑ ↓  换段' if w.answer.readable else ''
            if turn and parts:
                parts=(Passage(w.source.text(),role='source'),)+parts
        self.origin.setText(origin)
        if not turn and self.kind=='reference':
            self.answer.clear()
            return
        if not parts:
            message='识别到问题后将在这里显示参考回答。' if not turn else '当前为字幕模式。请在主窗口切换到含题库的模式。'
            parts=(Passage(message,role='status'),)
        self.answer.highlight=w.answer.highlight
        self.answer.leading=w.answer.leading
        self.answer.display(parts,w.answer.identity,False)
        if self.answer.position!=w.answer.position:
            self.answer.indicate(w.answer.position)

    def toggle(self):
        if self.isVisible():
            self.close()
            return
        if self.first_show:
            area=self.owner.screen().availableGeometry()
            geometry=self.settings.value(self.kind+'/geometry')
            if not geometry or not self.restoreGeometry(geometry):
                width,height=self.initial_size
                self.resize(min(width,area.width()-32),min(height,area.height()-32))
                self.move(area.center()-self.rect().center())
                if self.kind=='captions':
                    self.move(self.x(),area.bottom()-self.height()-24)
                elif self.kind=='reference':
                    self.move(area.right()-self.width()-24,self.y())
            if self.split:
                state=self.settings.value('duo/splitter')
                if state:
                    self.split.restoreState(state)
        if not any(s.availableGeometry().intersects(self.frameGeometry().adjusted(40,0,-40,38-self.height()))
                   for s in QApplication.screens()):
            self.move(self.owner.screen().availableGeometry().topLeft())
        self.show()
        self.raise_()

    def showEvent(self,event):
        super().showEvent(event)
        self.first_show=False
        if self.captions:
            self.sync_captions()
            QTimer.singleShot(0,self.captions.follow)
        if self.answer:
            self.sync_answer()

    def hideEvent(self,event):
        for name,value in [('geometry',self.saveGeometry()),('transparency',self.alpha.value()),('font',self.size_px)]:
            self.settings.setValue(self.kind+'/'+name,value)
        if self.split:
            self.settings.setValue('duo/splitter',self.split.saveState())
        self.settings.sync()
        super().hideEvent(event)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        # Keep both question numbers visible even when a locked answer trails the subtitles.
        narrow=self.width()<(540 if self.captions else 460)
        self.alpha_caption.setVisible(not narrow)
        self.alpha.setFixedWidth(54 if narrow else 64 if self.width()<570 else 90)
        self.grip.move(self.width()-21,self.height()-21)
        self.grip.raise_()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bounds=QRectF(self.rect()).adjusted(.6,.6,-.6,-.6)
        p.setPen(QPen(QColor(202,219,253,82),1))
        # Keep the toolbar legible on a bright desktop even at high transparency.
        alpha=round(255*(100-self.alpha.value())/100)
        glass=QLinearGradient(0,0,0,48)
        glass.setColorAt(0,QColor(9,17,32,max(alpha,172)))
        glass.setColorAt(.88,QColor(9,17,32,max(alpha,160)))
        glass.setColorAt(1,QColor(10,19,36,alpha))
        p.setBrush(glass)
        p.drawRoundedRect(bounds,14,14)
        p.setPen(QColor(213,229,255,39))
        p.drawLine(16,44,self.width()-16,44)
        if self.kind=='reference':
            p.drawLine(16,self.height()-46,self.width()-16,self.height()-46)
        p.end()


def rehearsal_rects(primary,secondary=None):
    """Arrange in logical desktop coordinates, including monitors left of the main one."""
    cw,ch=InterviewOverlay.PRESETS['captions'][2]
    rw,rh=InterviewOverlay.PRESETS['reference'][2]
    gap=16
    def panel(area,width,height,lower):
        width=max(cw if lower else rw,min(int(area.width()*width),area.width()-2*gap))
        height=max(ch if lower else rh,min(int(area.height()*height),area.height()-2*gap))
        x=area.x()+(area.width()-width)//2
        y=area.y()+int((area.height()-height)*(.89 if lower else .5))
        return QRect(x,y,width,height)
    if secondary is not None:
        return panel(primary,.74,.36,True),panel(secondary,.54,.72,False)
    area=primary.adjusted(gap,gap,-gap,-gap)
    width,height=area.width(),area.height()
    if width<cw+rw+gap:
        top=max(ch,min(int(height*.37),height-gap-rh))
        return (QRect(area.x(),area.y(),width,top),
                QRect(area.x(),area.y()+top+gap,width,height-top-gap))
    right=max(rw,int(width*.43))
    left=width-right-gap
    bottom=area.y()+int(height*.95)
    sub_height=max(ch,int(height*.42))
    ref_height=max(rh,int(height*.76))
    return (QRect(area.x(),bottom-sub_height,left,sub_height),
            QRect(area.x()+left+gap,bottom-ref_height,right,ref_height))
