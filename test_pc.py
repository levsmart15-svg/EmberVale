"""Headless desktop and deployment tests. No board, user saves or network needed."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import redirect_stdout
import io
import sys

from simulator import Desktop,pg,world,fit
from deploy import deploy


class Keyboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.display.set_mode((640,536))

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def setUp(self):
        files = tempfile.TemporaryDirectory()
        self.addCleanup(files.cleanup)
        self.path = Path(files.name)
        self.pc = Desktop(self.path)
        self.pc.render()

    def press(self,k,down=True):
        return self.pc.event(pg.event.Event(pg.KEYDOWN if down else pg.KEYUP, key=k))

    def tap(self,k):
        self.press(k)
        self.press(k,False)

    def test_sound_reload(self):
        if self.pc.audio.bank is None:
            self.skipTest('No audio device')
        self.tap(pg.K_F2)
        self.assertEqual(self.pc.audio.label(),'OFF')
        self.tap(pg.K_F5)
        self.assertEqual(self.pc.audio.label(),'OFF')
        self.tap(pg.K_F2)
        self.assertEqual(self.pc.audio.label(),'ON')

    def test_inputs(self):
        pc = self.pc
        self.tap(pg.K_RETURN)
        pc.advance(0)
        self.assertEqual(pc.mode,'play')
        g=pc.game
        self.tap(pg.K_SPACE)
        pc.advance(52)
        self.assertLess(g.y,416)
        self.press(pg.K_x)
        pc.advance(52)
        self.assertTrue(g.swing)
        self.press(pg.K_x,False)
        self.tap(pg.K_m)
        pc.render()
        tick=g.tick
        pc.advance(1000)
        self.assertEqual(tick,g.tick)
        self.tap(pg.K_m)
        self.assertEqual(pc.mode,'play')
        self.press(pg.K_LEFT)
        self.press(pg.K_RIGHT)
        pc.advance(365)
        self.assertEqual(pc.mode,'map')
        self.tap(pg.K_RETURN)
        self.press(pg.K_d)
        pc.advance(52)
        self.press(pg.K_d,False)
        pc.advance(52)
        self.press(pg.K_d)
        pc.advance(52)
        self.assertGreater(g.dash,0)
        pc.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        self.assertEqual(pc.mode,'pause')
        self.assertFalse(pc.pressed)
        self.tap(pg.K_ESCAPE)
        self.assertEqual(pc.mode,'play')
        for w,h in [(640,536),(1000,600),(160,120)]:
            fit(pc.render(),pg.Surface((w,h)))

    def test_practice_and_reload(self):
        pc=self.pc
        for i,key in enumerate((pg.K_1,pg.K_2,pg.K_3,pg.K_4)):
            self.tap(key)
            self.assertEqual(pc.game.zone,(0,1,2,0)[i])
            self.assertEqual(pc.game.wing,i==3)
            pc.game.dirty=True
            pc.advance(32)
            pc.render()
            self.tap(pg.K_ESCAPE)
            pc.render()
        self.assertFalse(list(self.path.glob('*.sav')))
        self.tap(pg.K_F5)
        self.assertEqual(pc.mode,'title')
        pc.begin()
        pc.game.warp(world.FEATHER,416)
        pc.advance(0)
        pc.render()
        self.tap(pg.K_F5)
        self.tap(pg.K_RETURN)
        self.assertTrue(pc.game.wing)
        self.assertEqual(pc.game.x,world.FEATHER)
        self.tap(pg.K_ESCAPE)
        self.tap(pg.K_t)
        self.tap(pg.K_n)
        self.assertEqual(pc.mode,'confirm')
        self.tap(pg.K_ESCAPE)
        self.assertTrue(pc.journal.state[1])
        self.tap(pg.K_n)
        self.tap(pg.K_y)
        self.assertFalse(pc.journal.state[1])


class Deploy(unittest.TestCase):
    def setUp(self):
        files=tempfile.TemporaryDirectory()
        self.addCleanup(files.cleanup)
        self.root=Path(files.name)
        self.path=self.root/'new.py'
        self.path.write_bytes(b'print(42)')
        self.files={'/main.py':b'previous', '/ev2a.sav':b'checkpoint'}
        self.corrupt=self.fail_rename=self.reset=False

    def call(self,port,op,*args):
        if op=='reset':
            self.reset=True
            return ''
        if op=='fs':
            _,src,dest=args
            if str(src).startswith(':'):
                Path(dest).write_bytes(self.files[src[1:]])
            else:
                self.files[dest[1:]]=b'bad' if self.corrupt else Path(src).read_bytes()
            return ''
        def rename(src,dst):
            if self.fail_rename and src.endswith('.tmp'):
                raise OSError('rename')
            self.files[dst]=self.files.pop(src)
        fs=SimpleNamespace(listdir=lambda path:[k[1:] for k in self.files],
                           rename=rename,remove=self.files.pop)
        output=io.StringIO()
        with patch.dict(sys.modules,{'os':fs,'st7789py':SimpleNamespace()}),redirect_stdout(output):
            exec(args[0],{})
        return output.getvalue().strip()

    def install(self):
        with redirect_stdout(io.StringIO()):
            deploy("COM6",self.path,self.root/'backups',self.call)

    def test_real_bundle(self):
        import run
        import shutil
        root = self.root / 'project'
        root.mkdir()
        for name in run.FILES:
            shutil.copy(run.ROOT/(name+'.py'),root)
        with patch.object(run,'ROOT',root):
            self.path = run.build()
            self.install()
            self.assertEqual(self.files['/main.py'],self.path.read_bytes())
            self.assertEqual(self.files['/ev2a.sav'],b'checkpoint')
            self.assertEqual(next(self.root.glob('backups/*/main.py')).read_bytes(),b'previous')

    def test_backup_and_repeat(self):
        self.install()
        self.assertTrue(self.reset)
        self.assertEqual(self.files['/main.py'],self.path.read_bytes())
        self.assertEqual(next(self.root.glob('backups/*/main.py')).read_bytes(),b'previous')
        self.install()
        self.assertEqual(self.files['/ev2a.sav'],b'checkpoint')

    def test_empty(self):
        self.files.clear()
        self.install()
        self.assertEqual(self.files,{'/main.py':self.path.read_bytes()})

    def test_corruption(self):
        self.corrupt=True
        with self.assertRaises(RuntimeError):
            self.install()
        self.assertEqual(self.files['/main.py'],b'previous')
        self.assertFalse(self.reset)

    def test_rollback(self):
        self.fail_rename=True
        with self.assertRaises(OSError):
            self.install()
        self.assertEqual(self.files['/main.py'],b'previous')


if __name__=='__main__':
    unittest.main()
