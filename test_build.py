"""Desktop checks for shared assets and the generated ESP32 entry point."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import shutil
import run
from ev2_video import pack_sky, unpack_sky
from ev2_sound import CUES
from simulator import pcm_for_pc


class Build(TestCase):
    def test_bundle(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in run.FILES:
                shutil.copy(run.ROOT/(name+'.py'),root)
            with patch.object(run,'ROOT',root):
                path = run.build()
                self.assertEqual(path.name, 'ember_lite.py')
                code = path.read_text(encoding='utf-8')
                self.assertNotIn('from ev2_',code)
                self.assertNotIn('pc_framebuf',code)
                self.assertNotIn('self.bank',code)
                self.assertIn('frame = bytearray(38400)',code)
                self.assertIn('sky = screen',code)
                self.assertIn('self.block = bytearray(8192)',code)
                self.assertIn('self.audio.irq(self.done)',code)
                self.assertEqual(path.read_bytes(),run.build().read_bytes())
                world = root/'ev2_world.py'
                world.write_text(world.read_text(encoding='utf8').replace(
                    'FRAME_MS = 26','FRAME_MS = 27'),encoding='utf8')
                self.assertIn('FRAME_MS = 27',run.build().read_text(encoding='utf8'))

    def test_sky(self):
        data = bytearray((i//1600 + i%5) & 255 for i in range(38400))
        cache = bytearray(8192)
        count = pack_sky(data,cache)
        self.assertGreater(count,0)
        dest = bytearray(len(data))
        self.assertEqual(unpack_sky(dest,cache,count),len(data))
        self.assertEqual(data,dest)
        self.assertEqual(pack_sky(data,bytearray(8)),0)

    def test_pc_cues(self):
        for i in range(1,len(CUES)):
            pcm = memoryview(pcm_for_pc(i)).cast("h")
            self.assertEqual(len(pcm),2048*len(CUES[i]))
            self.assertEqual(pcm[::2],pcm[1::2])
            self.assertTrue(any(pcm))


if __name__=='__main__':
    main()
