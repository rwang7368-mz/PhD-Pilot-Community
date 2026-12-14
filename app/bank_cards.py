"""Native bank cards. Layout and emphasis never mutate stored questions or answers."""
from functools import lru_cache
from math import ceil
import re

from PySide6.QtCore import Qt, QSize, QPointF, QRect, QSignalBlocker, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QPainter, QPen, QTextLayout,
                           QTextOption, QTextCharFormat)
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QStyledItemDelegate, QStyle

from answer_reading import passages
from pilot_fonts import FAMILIES


def emphasis(raw, question=''):
    """Reuse the interview cues, with at most two marked phrases per sentence."""
    parts = passages(raw)
    text, spans = [], []
    offset = 0
    topics = {s.casefold() for s in re.findall(r"[A-Za-z][\w-]{4,}",question)}
    topics.difference_update(('about','would','could','briefly','yourself','please','explain','describe','these','their','which'))
    for part in parts:
        if text:
            text.append(' ')
            offset += 1
        text.append(part.text)
        cues = list(part.spans)
        if not cues and part.role == 'speech':
            m = re.search(r'\b(?:[A-Za-z]+[-/])+[A-Za-z]+\b|(?:研究|提出|设计|开发|采用|使用|实现|验证)了?([\u4e00-\u9fff]{2,10})', part.text)
            if m:
                cues.append((*m.span(1 if m.lastindex else 0), 'key'))
            elif topics:
                match = next((w for w in re.finditer(r'\b[\w-]+\b',part.text)
                              if w[0].casefold() in topics),None)
                if match:
                    cues.append((*match.span(),'key'))
        for i,(a,b,kind) in enumerate(cues):
            if i and cues[0][2] == 'key':
                kind = 'value'
            spans.append((a+offset,b+offset,kind))
        offset += len(part.text)
    return ''.join(text), spans


def font(px, bold=False):
    f = QFont()
    f.setFamilies(list(FAMILIES))
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def layout(text, face, width, formats=(), limit=0):
    block = QTextLayout(text,face)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    block.setTextOption(opt)
    block.setFormats(list(formats))
    block.setCacheEnabled(True)
    y = 0
    truncated = False
    block.beginLayout()
    while True:
        line = block.createLine()
        if not line.isValid():
            break
        if limit and block.lineCount() > limit:
            truncated = True
            break
        line.setLineWidth(max(width,30))
        line.setPosition(QPointF(0,y))
        y += ceil(line.height()) + 6
    block.endLayout()
    if truncated:
        # Qt counts UTF-16 code units. End on a whole word when possible.
        last = block.lineAt(limit-1)
        end = last.textStart() + last.textLength()
        shown = text.encode('utf-16-le')[:2*end].decode('utf-16-le','ignore').rstrip()
        shown = re.sub(r'\s+\S{1,28}$','',shown) if ' ' in shown[-25:] else shown[:-2]
        while shown:
            short, height, _ = layout(shown.rstrip()+'…',face,width,formats)
            if short.lineCount() <= limit:
                return short,height,True
            shown = shown[:-3]
    return block, max(1,y-6), truncated


def colored(text, spans, mode, day):
    if mode == 'off':
        return []
    result = []
    for start,end,kind in spans:
        green = mode == 'green' or (mode == 'dual' and kind == 'value')
        ink = ('#006653' if day else '#94efbd') if green else ('#5639bc' if day else '#bca6ff')
        mark = QTextLayout.FormatRange()
        mark.start = len(text[:start].encode('utf-16-le'))//2
        mark.length = len(text[start:end].encode('utf-16-le'))//2
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(ink))
        fmt.setFontWeight(QFont.Bold)
        mark.format = fmt
        result.append(mark)
    return result


class CardDelegate(QStyledItemDelegate):
    gap = 11

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.cached = lru_cache(maxsize=256)(self._measure)

    def measure(self,index):
        view = self.view
        return self.cached(index.row(),view.viewport().width(),view.owner.bank_color.currentData(),
                           view.owner.day,index.row() in view.expanded)

    def _measure(self,row,width,mode,day,expanded):
        view = self.view
        n,q,a,detail = view.records[row]
        x = view.rail + 19
        space = width - x - 24
        question,qh,_ = layout(' '.join(q.split()),font(19,True),space)
        variant = None
        top = 15 + qh
        if detail:
            variant,vh,_ = layout(detail,font(14),space)
            top += 5 + vh
        top += 12
        raw = a if expanded else a[:1200]
        answer, spans = emphasis(raw,q)
        term = view.term
        if term and not expanded and term in a.casefold():
            # Start a preview around the match even for answers longer than 1200 chars.
            hit = re.search(re.escape(term),a,re.I)
            if hit and hit.start()>65:
                start = hit.start()-48
                boundary = a.find(' ',start,hit.start())
                if boundary>=0:
                    start=boundary+1
                answer,spans = emphasis('… '+a[start:start+1200],q)
                toggle_match = True
            else:
                toggle_match = False
        else:
            toggle_match = False
        marks = colored(answer,spans,mode,day)
        if term:
            for match in re.finditer(re.escape(term),answer,re.I):
                underline = QTextLayout.FormatRange()
                underline.start = len(answer[:match.start()].encode('utf-16-le'))//2
                underline.length = len(match[0].encode('utf-16-le'))//2
                fmt = QTextCharFormat()
                fmt.setFontUnderline(True)
                underline.format = fmt
                marks.append(underline)
        # Keep short cues together when wrapping. Only the displayed copy changes.
        if mode != 'off':
            chars = list(answer)
            for start,end,_ in spans:
                if end-start <= 32:
                    chars[start:end] = answer[start:end].replace(' ','\u00a0')
            answer = ''.join(chars)
        block,ah,more = layout(answer,font(16),space-62,marks,
                               0 if expanded else 3)
        toggle = more or len(a)>len(raw) or expanded or toggle_match
        h = top + ah + 16 + (26 if toggle else 0)
        return question,variant,block,top,ah,toggle,h

    def sizeHint(self,option,index):
        if not index.isValid() or index.row() >= len(self.view.records):
            return QSize(1,1)
        return QSize(1,self.measure(index)[-1]+self.gap)

    def link(self,rect):
        return QRect(rect.right()-106,rect.bottom()-self.gap-36,92,30)

    def paint(self,p,opt,index):
        if index.row() >= len(self.view.records):
            return
        view = self.view
        n = view.records[index.row()][0]
        q,v,a,top,ah,toggle,h = self.measure(index)
        selected = bool(opt.state & QStyle.State_Selected)
        hover = bool(opt.state & QStyle.State_MouseOver)
        day = view.owner.day
        face,body,accent,green,edge,base,active,outline = (
            ('#16182a','#34374e','#5845ba','#006b56','#d8dce9','#ffffff','#f1efff','#6b58d5')
            if day else
            ('#fafaff','#d4d5e2','#afa7ff','#82e8c9','#363641','#191a20','#232334','#9592ff'))
        p.save()
        try:
            p.setClipRect(opt.rect,Qt.IntersectClip)
            p.translate(opt.rect.topLeft())
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor(active if selected else base))
            p.setPen(QPen(QColor(outline if selected or hover else edge),2 if selected else 1))
            p.drawRoundedRect(QRect(1,1,opt.rect.width()-4,h-3),11,11)
            x = view.rail
            p.setPen(QColor(edge if not selected else outline))
            p.drawLine(x,16,x,h-17)
            p.setPen(QColor(accent))
            p.setFont(font(25,True))
            p.drawText(QRect(0,0,x,min(h,126)),Qt.AlignCenter,f'Q{n:02d}')
            x += 19
            p.setPen(QColor(face))
            q.draw(p,QPointF(x,15))
            if v is not None:
                p.setPen(QColor(accent))
                v.draw(p,QPointF(x,20+ceil(q.boundingRect().height())))
            p.setPen(QColor(green))
            p.setFont(font(14,True))
            p.drawText(QRect(x,top-3,40,23),Qt.AlignLeft|Qt.AlignVCenter,'回答')
            p.setPen(QPen(QColor(green),2))
            p.drawLine(x+46,top+1,x+46,top+ah-1)
            p.setPen(QColor(body))
            a.draw(p,QPointF(x+62,top))
            if toggle:
                p.setPen(QColor(accent))
                p.setFont(font(14))
                p.drawText(self.link(QRect(0,0,opt.rect.width(),h+self.gap)),
                           Qt.AlignCenter,'收起回答' if index.row() in view.expanded else '展开全文')
        finally:
            p.restore()


class BankList(QListWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner = owner
        self.records = []
        self.expanded = set()
        self.rail = 86
        self.setObjectName('bankList')
        self.setAccessibleName('面试问答。双击练习，按空格展开或收起长回答。')
        self.setStyleSheet('QListWidget#bankList{border:0;padding:0;background:transparent;}')
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.reflow = QTimer(self)
        self.reflow.setSingleShot(True)
        self.reflow.timeout.connect(self.doItemsLayout)
        self.setMouseTracking(True)
        self.setMinimumHeight(166)
        self.cards = CardDelegate(self)
        self.setItemDelegate(self.cards)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        # When a scrollbar appears, remeasure against the final viewport width.
        if event.oldSize().width()!=event.size().width():
            self.reflow.start(0)

    def populate(self,matches,variants,term):
        with QSignalBlocker(self):
            self.term = term
            self.clear()
            self.cards.cached.cache_clear()
            self.records.clear()
            self.expanded.clear()
            self.rail = max(86,QFontMetrics(font(25,True)).horizontalAdvance(f'Q{len(self.owner.bank.rows):02d}')+32)
            for n,(uid,q,a) in matches:
                forms = variants.get(uid,())
                detail = ''
                if forms:
                    sample = next((s for s in forms if term in s.casefold()),forms[0])
                    detail = f'另有 {len(forms)} 种问法  ·  {sample[:96]}' + ('…' if len(sample)>96 else '')
                self.records.append((n,q,a,detail))
                item = QListWidgetItem(f'Q{n:02d}  {q}\n{detail + "  " if detail else ""}回答  {a[:300]}')
                self.addItem(item)
        self.viewport().update()

    def toggle(self,index):
        if not index.isValid() or not self.cards.measure(index)[-2]:
            return False
        row = index.row()
        self.expanded.symmetric_difference_update([row])
        self.cards.sizeHintChanged.emit(index)
        self.doItemsLayout()
        if row not in self.expanded:
            self.scrollTo(index)
        self.viewport().update()
        return True

    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.records:
            p = QPainter(self.viewport())
            p.setPen(QColor('#595d72' if self.owner.day else '#b6b6ca'))
            p.drawText(self.viewport().rect(),Qt.AlignCenter,
                       '没有匹配的问答，请换个关键词' if self.owner.search.text().strip()
                       else '还没有面试问答，可导入文件、粘贴或新增问答')
            p.end()

    def mouseReleaseEvent(self,event):
        pos = event.position().toPoint()
        index = self.indexAt(pos)
        super().mouseReleaseEvent(event)
        if (event.button()==Qt.LeftButton and not event.modifiers() and index.isValid()
                and self.cards.link(self.visualRect(index)).contains(pos)):
            self.toggle(index)

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Space and not event.modifiers() and self.toggle(self.currentIndex()):
            event.accept()
            return
        super().keyPressEvent(event)
