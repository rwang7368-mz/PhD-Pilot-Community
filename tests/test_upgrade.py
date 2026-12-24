import hashlib
import io
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from test_release import desktop,core,pilot,subjects,technical,DeepPilot,QApplication
import updates,mac_audio
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLineEdit,QComboBox,QPushButton,QPlainTextEdit,QInputDialog,QMessageBox

class Features(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        for stub in [patch.object(core,'keyring',return_value=''),patch.object(pilot.speech,'devices',return_value=([],[])),
                     patch.object(pilot,'async_run',lambda f:f()),patch.object(updates,'async_run',lambda f:f())]:
            stub.start()
            self.addCleanup(stub.stop)
        self.w=DeepPilot(self.path)
        self.addCleanup(self.w.close)

    def test_create_edit_restart_delete(self):
        b=technical.Browser(self.w)
        with patch.object(QInputDialog,'getText',return_value=('医学',True)):
            b.create_subject()
        self.assertEqual(b.lib.cards,[])
        self.assertEqual(b.lib.matches(pilot.retrieval.Query('What is a control group?')),[])
        def fill():
            d=self.app.activeModalWidget()
            d.findChild(QComboBox).setCurrentText('研究方法')
            d.layout().itemAt(3,d.layout().ItemRole.FieldRole).widget().setText('What is a control group?')
            d.findChild(QPlainTextEdit).setPlainText('Compare results against a reference group.')
            next(x for x in d.findChildren(QPushButton) if x.text()=='保存').click()
        QTimer.singleShot(0,fill)
        with patch.object(QMessageBox,'warning',side_effect=AssertionError): b.card_dialog(False)
        self.assertEqual(b.lib.cards[0]['cat'],'研究方法')
        b.commit_cards([dict(b.lib.cards[0],a='Edited')],0)
        lib=technical.Library(self.w.ai_settings)
        self.assertEqual(lib.subject,'医学')
        self.assertEqual(lib.matches(pilot.retrieval.Query('What is a control group?'))[0][1]['a'],'Edited')
        with self.assertRaises(ValueError):
            lib.catalog.save('医学',lib.cards*2)
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            b.remove_card()
        self.assertEqual(technical.Library(self.w.ai_settings).cards,[])
        self.assertFalse(self.w.bank.rows)
        self.assertIn('专业技术库',[x[0] for x in desktop.Guide(self.w,desktop.icon,'audio').steps])

    def test_removed_subject_fallback(self):
        settings=self.w.ai_settings
        self.w.technical.catalog.install('Example',[dict(q='Topic',a='Answer')])
        settings.setValue('technical_subject','Retired subject')
        lib=technical.Library(settings)
        self.assertEqual(lib.subject,subjects.GENERAL)
        self.assertEqual(list(lib.catalog.originals),[subjects.GENERAL])
        lib.activate('Example')
        self.assertEqual(lib.cards[0]['a'],'Answer')

    def test_custom_builtin_and_export(self):
        c=self.w.technical.catalog
        c.save(subjects.GENERAL,c.packs[subjects.GENERAL]+[dict(q='New topic',a='New answer')])
        self.assertEqual(len(subjects.Catalog(self.w.ai_settings).packs[subjects.GENERAL]),5)
        self.assertEqual(len(c.originals[subjects.GENERAL]),4)
        with self.assertRaises(ValueError):
            c.install(' ',[])
        with self.assertRaises(ValueError):
            c.install(subjects.GENERAL,[])
        c.install('Example',[])
        self.assertEqual(subjects.read(c.paths['Example']),('Example',[]))

    def test_version_checks(self):
        u=self.w.updates
        self.assertFalse(u.auto.isChecked())
        u.auto.click()
        with patch.object(updates,'fetch',return_value=io.BytesIO(b'{"tag_name":"v1.10.0","assets":[]}')) as fetch:
            u.daily()
            u.daily()
            fetch.assert_called_once()
            self.assertIn('1.10.0',self.w.update_btn.text())
        self.assertIsNone(updates.parse({'tag_name':'v1.2.2'}))
        with self.assertRaises(ValueError):
            updates.parse({'tag_name':'v1.4.0-rc'})
        u.auto.click()
        with patch.object(updates,'fetch',side_effect=OSError): u.start()
        self.assertTrue(u.check.isEnabled())

    def test_download_integrity(self):
        blob=b'test-only'
        digest=hashlib.sha256(blob).hexdigest()
        name='PhD-Pilot-Community-2.0.0-Portable.exe'
        url=updates.SITE+'/download/v2.0.0/'+name
        obj=dict(name=name,size=len(blob),digest='sha256:'+digest,browser_download_url=url)
        with patch.object(sys,'platform','win32'):
            _,asset=updates.parse(dict(tag_name='v2.0.0',assets=[obj]))
            obj['browser_download_url']='https://invalid.example/'
            self.assertIsNone(updates.parse(dict(tag_name='v2.0.0',assets=[obj]))[1])
        dest=self.path/'mock.bin'
        cancel=threading.Event()
        with patch.object(updates,'fetch',return_value=io.BytesIO(blob)):
            self.assertTrue(updates.download(asset,str(dest),lambda p:None,cancel))
        with patch.object(updates,'fetch',return_value=io.BytesIO(b'bad')):
            with self.assertRaises(ValueError):
                updates.download(asset,str(dest),lambda p:None,cancel)
        self.assertEqual(dest.read_bytes(),blob)
        cancel.set()
        with patch.object(updates,'fetch',return_value=io.BytesIO(blob)):
            self.assertFalse(updates.download(asset,str(dest),lambda p:None,cancel))

    def test_mac_routing(self):
        pa=Mock()
        audio=pa.PyAudio.return_value
        audio.get_device_count.return_value=3
        entries=[dict(name=n,maxInputChannels=i) for n,i in [('Speaker',0),('BlackHole 2ch',2),('Built-in Mic',1)]]
        audio.get_device_info_by_index.side_effect=entries.__getitem__
        self.assertEqual(mac_audio.devices(pa),([('BlackHole 2ch',1,False)],[('Built-in Mic',2,False)]))
        with patch.object(sys,'platform','darwin'):
            self.assertFalse(pilot.speech.valid_device(entries[2],'Built-in Mic',True))
            self.assertTrue(pilot.speech.valid_device(entries[1],'BlackHole 2ch',True))
            with patch.object(updates.platform,'machine',return_value='arm64'):
                name='PhD-Pilot-Community-1.4.0-macOS-arm64.zip'
                a=dict(name=name,digest='sha256:'+'a'*64,size=12,browser_download_url=updates.SITE+'/download/v1.4.0/'+name)
                self.assertEqual(updates.parse(dict(tag_name='v1.4.0',assets=[a]))[1][0],name)
