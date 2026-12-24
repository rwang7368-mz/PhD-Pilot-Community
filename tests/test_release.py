"""Offline desktop smoke tests. No microphone, network or real credentials."""
import os
import sys
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
os.environ['QT_QPA_PLATFORM']='offscreen'
with tempfile.TemporaryDirectory() as isolated, patch.dict(os.environ,LOCALAPPDATA=isolated):
    import desktop
    from desktop import core, pilot, technical, DeepPilot, QApplication
    import subjects
    assert core.ROOT==Path(isolated)/'PhDPilotCommunity'


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(desktop.skin(False))

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        for stub in (patch.object(core,'keyring',return_value=''),
                     patch.object(core,'request',side_effect=AssertionError('unexpected API')),
                     patch.object(pilot.speech,'devices',return_value=([],[])),
                     patch.object(pilot,'async_run',lambda fn:fn())):
            stub.start()
            self.addCleanup(stub.stop)
        self.w=DeepPilot(self.folder)
        self.addCleanup(self.w.close)
        self.w.show()
        self.app.processEvents()

    def test_clean_start(self):
        w=self.w
        self.assertEqual(core.CREDENTIAL,'PhD Pilot Community / DeepSeek')
        self.assertFalse(w.bank.rows or w.profile.entries or w.supervisors or w.turns)
        self.assertFalse(w.cloud_allowed or w.technical.enabled or w.stop_event or w.mentor_share)
        for option in (w.share,w.profile_share,w.auto,w.simultaneous):
            self.assertFalse(option.isChecked())
        self.assertEqual(w.context_mode.currentIndex(),1)
        self.assertEqual(w.mode.currentIndex(),1)
        self.assertEqual(list(w.technical.catalog.packs),[subjects.GENERAL])
        self.assertEqual(w.technical.subject,subjects.GENERAL)
        self.assertEqual(len(w.technical.cards),4)
        self.assertTrue(desktop.ROCKET.is_file())
        for i in range(4):
            w.goto(i)
            self.app.processEvents()
            self.assertEqual(w.pages.currentIndex(),i)
        core.request.assert_not_called()

    def test_local(self):
        w=self.w
        w.bank.add([('What is the study outcome?','The outcome is accuracy.')])
        w.refresh_bank()
        w.pump()
        w.receive('What is the study outcome?')
        self.assertIn('accuracy',w.answer.toPlainText())
        w.clear()
        for i in range(6):
            w.example(1)
        self.assertEqual(len(w.turns),6)
        self.assertFalse(w.cloud_allowed)
        core.request.assert_not_called()

    def test_technical_library(self):
        w=self.w
        name,cards=subjects.read(ROOT/'examples'/'statistics.json')
        w.technical.catalog.install(name,cards)
        w.technical.activate(name)
        self.assertEqual(w.technical.matches(pilot.retrieval.Query(cards[0]['q']))[0][1]['a'],cards[0]['a'])
        w.technical.activate(subjects.GENERAL)
        self.assertEqual(len(w.technical.cards),4)
        w.technical.toggle(True)
        self.assertFalse(technical.Library(w.ai_settings).enabled)
        self.assertFalse(w.profile.entries or w.bank.rows)


    def test_install_and_warm_only(self):
        w=self.w
        w.confirm=lambda *_:True
        w.cpu.setChecked(True)
        with patch.object(pilot.get_model,'speech_present',side_effect=[False,True]), \
             patch.object(pilot.get_model,'install_speech') as install, \
             patch.object(pilot.speech,'load_decoder') as decoder, \
             patch.object(pilot.speech,'capture') as capture:
            decoder.return_value.device='CPU'
            w.start()
            w.tick()
            self.assertFalse(w.start_btn.isEnabled())
            self.assertNotIn('采集中',w.clock.text())
            w.pump()
            install.assert_called_once()
            decoder.assert_called_once_with(True)
            capture.assert_not_called()
            self.assertIn('待采集',w.clock.text())
            self.assertIn('就绪',w.check.text())
            self.assertTrue(w.start_btn.isEnabled())

    def test_install_cancel_or_error(self):
        w=self.w
        with patch.object(pilot.get_model,'speech_present',return_value=False), \
             patch.object(pilot.get_model,'install_speech',side_effect=OSError) as install:
            w.confirm=lambda *_:False
            w.start()
            install.assert_not_called()
            w.confirm=lambda *_:True
            w.start()
            w.pump()
            self.assertIn('下载失败',w.notice.text())
            self.assertTrue(w.install_btn.isEnabled() and w.start_btn.isEnabled())

    def test_capture_clock_and_failure(self):
        import threading
        w=self.w
        w.stop_event=threading.Event()
        w.audio_failed=False
        w.tick()
        self.assertIsNone(w.started)
        w.audio_event(w.session,'active','CPU')
        self.assertIn('采集中',w.clock.text())
        w.audio_event(w.session,'fault','设备断开')
        w.audio_event(w.session,'done',None)
        self.assertIn('设备断开',w.notice.text())
        self.assertIn('采集异常',w.clock.text())
        self.assertIsNone(w.started)

    def test_guide_skip_and_preference(self):
        w=self.w
        w.show_startup_guide()
        g=w.guide
        self.assertTrue(g.isVisible() and g.on_start.isChecked())
        self.assertFalse(g.isModal())
        g.skip.click()
        self.assertFalse(g.isVisible())
        w.show_startup_guide()
        self.assertTrue(g.isVisible())
        g.on_start.click()
        g.reject()
        w.close()
        w=DeepPilot(self.folder)
        self.addCleanup(w.close)
        w.show()
        w.show_startup_guide()
        self.assertIsNone(w.guide)
        w.guide_btn.click()
        self.assertTrue(w.guide.isVisible())
        self.assertFalse(w.guide.on_start.isChecked())
        w.guide.on_start.click()
        w.guide.close()
        w.show_startup_guide()
        self.assertTrue(w.guide.isVisible())

    def test_guide_during_capture(self):
        import threading
        w=self.w
        w.example(1)
        current=w.current
        session=w.session
        stop=w.stop_event=threading.Event()
        try:
            w.guide_btn.click()
            g=w.guide
            g.next_btn.click()
            self.assertEqual(g.index,1)
            w.guide_btn.click()
            self.assertIs(w.guide,g)
            self.assertEqual(g.index,1)
            g.back.click()
            self.assertEqual(g.index,0)
            for i,tab in enumerate(g.tabs):
                tab.click()
                self.assertEqual(g.index,i)
            g.next_btn.click()
            self.assertFalse(g.isVisible())
            self.assertIs(w.current,current)
            self.assertEqual(w.session,session)
            self.assertFalse(stop.is_set())
            self.assertFalse(w.cloud_allowed)
        finally:
            w.stop_event=None


    def test_author_header(self):
        w=self.w
        self.assertEqual(w.author.text(), 'RUI WANG, SWJTU')
        for width in (1480, 1024):
            w.resize(width,768)
            self.app.processEvents()
            self.assertTrue(w.author.isVisible())
            self.assertGreater(w.author.width(),60)
            self.assertLess(w.clock.geometry().right(),w.author.x())
            self.assertLess(w.author.geometry().right(),w.mentor_btn.x())
            scroll=w.pages.currentWidget().horizontalScrollBar()
            with_mark=scroll.maximum()
            w.author.hide()
            self.app.processEvents()
            self.assertLessEqual(with_mark,scroll.maximum())
            w.author.show()

    def test_cloud_opt_in(self):
        w=self.w
        w.bank.add([('How would you organise a study?','Synthetic private answer.')])
        w.refresh_bank()
        w.pump()
        w.confirm=lambda *_:True
        calls=[]
        def fake(key,model,kind,data,stop,effort):
            calls.append((kind,data))
            yield 'Synthetic response.'
        with patch.object(core,'generate',fake),patch.object(core,'keyring',return_value='test'):
            w.mode.setCurrentIndex(3)
            w.receive('How would you organise a study?')
            w.pump()
            self.assertEqual([k for k,_ in calls],['zh'])
            w.ask()
            w.pump()
            self.assertEqual([k for k,_ in calls],['zh','ai'])
            self.assertTrue(all(set(d)=={'question'} for _,d in calls))
        core.request.assert_not_called()


if __name__=='__main__':
    unittest.main()
