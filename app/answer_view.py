"""Read-only interview answer renderer for the main view and its pop-out."""
from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import (QColor, QFont, QPainter, QTextBlockFormat, QTextCharFormat,
                           QTextCursor, QTextFormat)
from PySide6.QtWidgets import QTextEdit


class AnswerView(QTextEdit):
    located=Signal(int)
    outline_jump=Signal(int)

    def __init__(self,minimum=120):
        super().__init__()
        self.setObjectName('answer')
        self.setAcceptRichText(False)
        self.setReadOnly(True)
        self.setUndoRedoEnabled(False)
        self.setTabChangesFocus(True)
        self.setMinimumHeight(minimum)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setAccessibleName('参考回答。点选段落，按上下方向键切换，Esc 取消定位。')
        self.document().setDocumentMargin(3)
        self.parts=()
        self.identity=None
        self.light=False
        self.position=-1
        self.readable=[]
        self.numbered=False
        self.highlight='dual'
        self.leading=117

    def clear(self):
        self.identity=None
        self.parts=()
        self.readable=[]
        self.position=-1
        self.numbered=False
        super().clear()

    def _format(self,role):
        fmt=QTextCharFormat()
        if role in ('key','value'):
            if self.highlight=='off':
                return fmt
            fmt.setFontWeight(QFont.Bold)
            if self.highlight=='green' or (self.highlight=='dual' and role=='value'):
                fmt.setForeground(QColor('#006d5d' if self.light else '#74dfc5'))
            else:
                fmt.setForeground(QColor('#5342bf' if self.light else '#bbb4ff'))
        elif role in ('note','source','status'):
            fmt.setForeground(QColor('#5a5871' if self.light else '#b8b8cb'))
            fmt.setProperty(QTextFormat.FontSizeAdjustment,-2 if role=='source' else -1)
        return fmt

    def display(self,parts,identity,light):
        same=self.identity==identity
        if same and self.parts==parts and self.light==light:
            return
        old=self.parts
        self.parts=parts
        self.identity=identity
        scroll=self.verticalScrollBar().value() if same else 0
        self.readable=[i for i,p in enumerate(parts) if p.role in ('speech','bullet')]
        # Reserve the number rail from the first token to avoid rewrapping
        # the opening sentence as soon as a second one arrives.
        numbered=any(p.role=='speech' for p in parts)
        first=0
        if same and self.light==light and self.numbered==numbered:
            for a,b in zip(old,parts):
                if a!=b:
                    break
                first+=1
        self.numbered=numbered
        self.light=light
        if not same or self.position>=len(self.readable):
            self.position=-1
        # Repaint only the changing tail. Completed paragraphs keep their position
        # while the cloud client streams tokens into the last one.
        doc=self.document()
        c=QTextCursor(doc)
        c.beginEditBlock()
        if first:
            previous=doc.findBlockByNumber(first-1)
            c.setPosition(previous.position()+previous.length()-1)
        c.movePosition(QTextCursor.End,QTextCursor.KeepAnchor)
        c.removeSelectedText()
        base=self._format('speech')
        for i in range(first,len(parts)):
            p=parts[i]
            fmt=QTextBlockFormat()
            fmt.setLineHeight(self.leading,QTextBlockFormat.ProportionalHeight.value)
            fmt.setTopMargin(11 if i else 0)
            if numbered and p.role=='speech':
                fmt.setLeftMargin(36)
            if i:
                c.insertBlock(fmt,base)
            else:
                c.setBlockFormat(fmt)
            start=0
            normal=self._format(p.role)
            for j,(a,b,role) in enumerate(p.spans):
                c.insertText(p.text[start:a],normal)
                cue=p.text[a:b]
                if len(cue)<=32:
                    cue=cue.replace(' ','\u00a0')
                c.insertText(cue,self._format('value' if j and p.spans[0][2]=='key' else role))
                start=b
            c.insertText(p.text[start:],normal)
        c.endEditBlock()
        if not same:
            self.setTextCursor(QTextCursor(doc))
        self.indicate(self.position,False)
        self.verticalScrollBar().setValue(scroll)

    def indicate(self,n,scroll=True):
        self.position=n if 0<=n<len(self.readable) else -1
        if self.position>=0 and scroll:
            block=self.document().findBlockByNumber(self.readable[n])
            cursor=QTextCursor(block)
            top=self.cursorRect(cursor).top()
            cursor.movePosition(QTextCursor.EndOfBlock,QTextCursor.KeepAnchor)
            bottom=self.cursorRect(cursor).bottom()
            bar=self.verticalScrollBar()
            height=self.viewport().height()
            if top<0 or bottom>height-4:
                bar.setValue(bar.value()+top-5)
        self.viewport().update()

    def _choose(self,n):
        self.indicate(n)
        self.located.emit(self.position)

    def mouseReleaseEvent(self,event):
        super().mouseReleaseEvent(event)
        if event.button()!=Qt.LeftButton or self.textCursor().hasSelection():
            return
        block=self.cursorForPosition(event.position().toPoint()).blockNumber()
        if 0<=block<len(self.parts) and self.parts[block].role=='bullet':
            self.outline_jump.emit(sum(p.role=='bullet' for p in self.parts[:block]))
            return
        if block in self.readable:
            n=self.readable.index(block)
            self._choose(-1 if self.position==n else n)

    def keyPressEvent(self,event):
        if self.readable and not event.modifiers():
            if event.key()==Qt.Key_Escape and self.position>=0:
                self._choose(-1)
                return
            if event.key() in (Qt.Key_Down,Qt.Key_Up):
                step=1 if event.key()==Qt.Key_Down else -1
                self._choose(max(0,min(len(self.readable)-1,self.position+step)))
                return
        super().keyPressEvent(event)

    def paintEvent(self,event):
        super().paintEvent(event)
        if not self.numbered and self.position<0:
            return
        # The number rail is outside the text, so plain copy never includes it.
        p=QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        font=QFont(self.font())
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        viewport=self.viewport().rect()
        p.setPen(Qt.NoPen)
        if self.position>=0:
            current=QTextCursor(self.document().findBlockByNumber(self.readable[self.position]))
            top=self.cursorRect(current).top()
            current.movePosition(QTextCursor.EndOfBlock)
            bottom=self.cursorRect(current).bottom()
            if top>3:
                p.fillRect(0,0,viewport.width(),top-3,QColor(255,255,255,76) if self.light else QColor(12,14,22,78))
            if bottom+4<viewport.height():
                p.fillRect(0,bottom+4,viewport.width(),viewport.height()-bottom-4,QColor(255,255,255,76) if self.light else QColor(12,14,22,78))
            p.setBrush(QColor(114,98,235,30 if self.light else 38))
            p.drawRoundedRect(QRectF(0,top-3,viewport.width(),bottom-top+7),6,6)
        if not self.numbered:
            p.end()
            return
        for n,index in enumerate(self.readable):
            block=self.document().findBlockByNumber(index)
            rect=self.cursorRect(QTextCursor(block))
            if rect.top()>viewport.bottom():
                break
            if rect.bottom()<0:
                continue
            badge=QRectF(3,rect.center().y()-10,25,21)
            selected=n==self.position
            p.setPen(Qt.NoPen)
            p.setBrush(QColor('#6658cd' if selected else '#f0eefe' if self.light else '#26253a'))
            p.drawRoundedRect(badge,5,5)
            p.setPen(QColor('#ffffff' if selected else '#5d50b4' if self.light else '#b4aef7'))
            p.drawText(badge,Qt.AlignCenter,f'{n+1:02}')
        p.end()
