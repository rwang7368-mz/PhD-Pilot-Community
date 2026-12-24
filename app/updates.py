"""Opt-in public release checks. Save verified downloads, never execute them."""
import hashlib
import json
import platform
import re
import sys
import time
import threading
import urllib.request
from urllib.parse import urlsplit
from PySide6.QtCore import Qt, Signal, QUrl, QTimer, QSaveFile, QIODevice
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog,QCheckBox,QFileDialog,QProgressBar
from pilot import button,label,row,box,async_run

VERSION='1.3.1'
REPO='rwang7368-mz/PhD-Pilot-Community'
SITE='https://github.com/'+REPO+'/releases'
LATEST='https://api.github.com/repos/'+REPO+'/releases/latest'
AUTO='updates/check_daily'

def version(tag):
    if not isinstance(tag,str) or not re.fullmatch(r'v?\d{1,5}\.\d{1,5}\.\d{1,5}',tag,re.ASCII):
        raise ValueError('无效版本号')
    return tuple(map(int,tag.lstrip('v').split('.')))

def parse(info):
    tag=info['tag_name']
    number=version(tag)
    if info.get('prerelease') or info.get('draft'):
        raise ValueError('非正式版')
    if number<=version(VERSION):
        return None
    v=tag.lstrip('v')
    suffix='macOS-'+platform.machine()+'.zip' if sys.platform=='darwin' else 'Portable.exe'
    name='PhD-Pilot-Community-'+v+'-'+suffix
    url=f'{SITE}/download/{tag}/{name}'
    for a in info['assets']:
        if a.get('name')==name and a.get('browser_download_url')==url:
            digest=a.get('digest') or ''
            size=a.get('size',0)
            if re.fullmatch('sha256:[a-f0-9]{64}',digest) and isinstance(size,int) and 0<size<2**31:
                return v,(name,url,size,digest[7:])
    return v,None

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        if u.scheme!='https' or u.hostname not in ('github.com','api.github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'):
            raise ValueError('非 GitHub 下载地址')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'PhDPilot-Community'})
    return urllib.request.build_opener(Redirect()).open(req,timeout=20)

def download(asset,dest,progress,cancel):
    _,url,size,digest=asset
    f=QSaveFile(dest)
    if not f.open(QIODevice.WriteOnly):
        raise OSError('无法写入')
    try:
        sha=hashlib.sha256()
        total=0
        with fetch(url) as stream:
            while not cancel.is_set():
                block=stream.read(256*1024)
                if not block:
                    break
                total+=len(block)
                if total>size or f.write(block)!=len(block):
                    raise OSError('大小或写入错误')
                sha.update(block)
                progress(total*100//size)
        if cancel.is_set():
            return False
        if total!=size or sha.hexdigest()!=digest:
            raise ValueError('校验未通过')
        if not f.commit():
            raise OSError('无法保存')
        return True
    finally:
        if f.isOpen():
            f.cancelWriting()

class Updates(QDialog):
    checked=Signal(object)
    finished_download=Signal(str)
    percent=Signal(int)
    def __init__(self,owner,nav):
        super().__init__(owner)
        self.nav=nav
        self.settings=owner.ai_settings
        self.setWindowTitle('版本更新 · PhD Pilot')
        self.resize(540,310)
        layout=box(self,pad=20)
        layout.addWidget(label('社区版  '+VERSION,'title'))
        self.status=label('点击检查，查询 GitHub 最新正式版。','accent',True)
        layout.addWidget(self.status)
        self.auto=QCheckBox('启动时自动检查更新（每天最多一次）')
        self.auto.setChecked(self.settings.value(AUTO,False,type=bool))
        self.auto.toggled.connect(self.preference)
        layout.addWidget(self.auto)
        layout.addWidget(label('检查会连接 GitHub，不发送对话、题库或密钥。下载后请退出旧版，再手动打开新版。同一系统账户下的社区版会继续读取原有资料和设置。','muted',True))
        self.check=button('检查更新',self.start)
        self.get=button('下载新版',self.save,'cta')
        self.cancel=threading.Event()
        self.stop=button('取消下载',self.cancel.set)
        self.bar=QProgressBar()
        layout.addWidget(self.bar)
        for w in (self.bar,self.get,self.stop):
            w.hide()
        layout.addLayout(row(self.check,button('GitHub 发布页',lambda:QDesktopServices.openUrl(QUrl(SITE))),None,self.stop,self.get))
        self.checked.connect(self.result)
        self.percent.connect(self.bar.setValue)
        self.finished_download.connect(self.complete)
        self.asset=None
        latest=self.settings.value('updates/available','',type=str)
        if latest:
            try:
                if version(latest)>version(VERSION):
                    self.nav.setText('  新版本 '+latest)
                    self.status.setText('上次检查发现 '+latest+'，点击检查更新获取下载信息。')
            except ValueError:
                pass
        if self.auto.isChecked():
            QTimer.singleShot(3500,self,self.daily)

    def preference(self,flag):
        self.settings.setValue(AUTO,flag)
        self.settings.sync()

    def daily(self):
        last=self.settings.value('updates/last',0,type=float)
        if self.auto.isChecked() and not 0<=time.time()-last<86400:
            self.start()

    def start(self):
        if not self.check.isEnabled():
            return
        self.settings.setValue('updates/last',time.time())
        self.settings.sync()
        self.check.setEnabled(False)
        self.get.hide()
        self.status.setText('正在连接 GitHub…')
        def work():
            try:
                with fetch(LATEST) as response:
                    result=parse(json.loads(response.read(2**20)))
            except Exception:
                result=False
            self.checked.emit(result)
        async_run(work)

    def result(self,result):
        self.check.setEnabled(True)
        if result is False:
            self.status.setText('检查失败，请稍后重试或打开发布页。')
            self.get.setVisible(bool(self.asset))
            return
        self.asset=None
        if not result:
            self.settings.remove('updates/available')
            self.nav.setToolTip('查询 GitHub 最新正式版')
            self.nav.setText('  检查更新')
            self.status.setText('未发现更新的正式版。')
            return
        v,self.asset=result
        self.settings.setValue('updates/available',v)
        self.settings.sync()
        self.nav.setText('  新版本 '+v)
        self.nav.setToolTip('发现 GitHub 新版本，点击查看')
        self.status.setText('发现新版本 '+v+('  ·  %.1f MB，下载后校验 SHA256'%(self.asset[2]/1e6) if self.asset else '，暂无可校验的对应安装包，请查看发布页。'))
        self.get.setVisible(bool(self.asset))

    def save(self):
        asset=self.asset
        dest,_=QFileDialog.getSaveFileName(self,'另存新版，请保留旧版',asset[0])
        if not dest:
            return
        from pathlib import Path
        if Path(dest).exists() or not dest.lower().endswith(Path(asset[0]).suffix):
            self.status.setText('请使用新的文件名并保留原扩展名。')
            return
        self.get.hide()
        self.check.setEnabled(False)
        self.stop.show()
        self.bar.setValue(0)
        self.bar.show()
        self.cancel.clear()
        self.status.setText('正在下载，关闭窗口将取消下载…')
        def work():
            try:
                ok=download(asset,dest,self.percent.emit,self.cancel)
                msg='校验通过，已保存到 '+dest if ok else '已取消下载。'
            except Exception:
                msg='下载或校验失败，请检查网络和磁盘后重试。'
            self.finished_download.emit(msg)
        async_run(work)

    def complete(self,msg):
        self.status.setText(msg)
        self.bar.hide()
        self.stop.hide()
        self.get.show()
        self.check.setEnabled(True)

    def hideEvent(self,event):
        self.cancel.set()
        super().hideEvent(event)
