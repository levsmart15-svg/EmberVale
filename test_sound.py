"""Offline checks for audio events, stereo PCM, board driver and error recovery."""
import sys
import time
import gc
from unittest import TestCase, main
from unittest.mock import patch
from types import SimpleNamespace
from ev2_game import Vale
from ev2_world import *
from ev2_sound import sound_block, CUES
from ev2_i2s import BoardAudio


class Events(TestCase):
    def test_actions(self):
        g = Vale()
        g.step(0,0,1,0)
        self.assertEqual(g.fx,JUMP_FX)
        g.step(0,0,1,0)
        self.assertEqual(g.fx,0)
        g.extra = True
        g.step(0,0,1,0)
        self.assertEqual(g.fx,WING_FX)
        g = Vale()
        g.step(0,1,0,1)
        self.assertEqual(g.fx,BLADE_FX)
        g.step(0,0,0,1)
        self.assertEqual(g.fx,0)
        g.step(0,1,0,0)
        self.assertEqual(g.fx,DASH_FX)
        g = Vale()
        g.arrows.append([90,400,-5,10])
        g.step(0,0,0,1)
        self.assertEqual(g.fx,PARRY_FX)
        g = Vale()
        g.x = 260
        g.step(0,0,0,1)
        self.assertEqual(g.fx,HIT_FX)
        g.enemies[0][3] = 0
        g.step(0,0,0,0)
        self.assertEqual(g.fx,KILL_FX)
        g = Vale()
        g.x,g.y = GEMS[0]
        g.step(0,0,0,0)
        self.assertEqual(g.fx,STAR_FX)
        g.step(0,0,0,0)
        self.assertEqual(g.fx,0)
        g.hurt()
        self.assertEqual(g.fx,HURT_FX)
        g.step(0,0,0,0)
        g.hurt()
        self.assertEqual(g.fx,0)

    def test_pcm(self):
        for size in (4096,8192):
            for cue in CUES[1:]:
                for note in cue:
                    buf = bytearray(size)
                    sound_block(buf, note)
                    v = memoryview(buf).cast("i")
                    self.assertEqual(v[::2], v[1::2])
                    self.assertEqual((v[0],v[-1]), (0,0))
                    self.assertTrue(500 < max(map(abs,v)) >> 16 < 7000)


class Hardware(TestCase):
    def setUp(self):
        self.clock = 0
        self.regs = {253:0x83,254:0x11}
        self.inflight = None
        self.writes = []
        self.closed = False
        self.pins = {}
        def pin(n,*a,**kw):
            if 'value' in kw:
                self.pins[n] = kw['value']
            return SimpleNamespace(n=n,value=lambda v:self.pins.update({n:v}))
        pin.OUT = 1
        def output(index,*,sck,ws,sd,mode,bits,format,rate,ibuf):
            self.assertEqual((sck.n,ws.n,sd.n,bits,format,rate),(14,13,45,32,2,16000))
            return self
        output.TX,output.STEREO = 1,2
        machine = SimpleNamespace(Pin=pin,I2S=output,SoftI2C=lambda **kw:self)
        for ctx in (patch.dict(sys.modules,{'machine':machine}),
                    patch.object(gc,'mem_free',lambda:400000,create=True),
                    patch.object(time,'ticks_ms',lambda:self.clock,create=True),
                    patch.object(time,'ticks_diff',lambda a,b:a-b,create=True),
                    patch.object(time,'sleep_ms',lambda t:None,create=True)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def writeto_mem(self,addr,reg,data):
        self.assertEqual(addr,24)
        self.regs[reg] = data[0]

    def readfrom_mem(self,addr,reg,count):
        return bytes([self.regs[reg]])

    def write(self,data):
        if self.pins[48]:
            self.assertIsNone(self.inflight)
            self.inflight = data
            self.writes.append(data)
        return len(data)

    def irq(self,callback):
        self.callback = callback

    def complete(self):
        self.inflight = None
        self.callback(self)

    def deinit(self):
        self.assertFalse(self.pins[48])
        self.closed = True

    def test_priority_mute_timeout(self):
        a = BoardAudio()
        self.assertEqual(a.label(),'ON')
        self.assertEqual((self.regs[1],self.regs[2]),(191,16))
        a.pump(JUMP_FX)
        for i in [BLADE_FX, HURT_FX, DASH_FX]:
            a.pump(i)
        self.assertEqual(self.writes,[a.block])
        self.assertIs(a.notes, CUES[JUMP_FX])
        self.complete()
        a.pump()
        self.assertIs(self.inflight,a.block)
        self.assertIs(a.notes, CUES[HURT_FX])
        a.toggle()
        self.assertEqual(self.pins[48],0)
        self.complete()
        a.pump(JUMP_FX)
        self.assertEqual(len(self.writes),2)
        a.toggle()
        self.assertEqual(self.pins[48],1)
        self.assertIs(self.inflight,a.block)
        self.assertIs(a.notes, CUES[THEME_FX])
        self.clock = 1200
        a.pump()
        self.assertTrue(self.closed)
        self.assertEqual(a.label(),'N/A')

    def test_missing_codec(self):
        self.regs[253] = 0
        a = BoardAudio()
        a.pump(THEME_FX)
        self.assertEqual(a.label(),'N/A')
        self.assertFalse(self.pins[48])

    def test_reuse(self):
        a = BoardAudio()
        block = a.block
        for i, cue in enumerate(CUES[1:], 1):
            a.pump(i)
            for j, note in enumerate(cue):
                self.assertIs(self.inflight, block)
                self.assertTrue(a.busy)
                self.assertEqual(j+1, a.part)
                self.complete()
            self.assertFalse(a.busy)
        a.close()

    def test_close(self):
        a = BoardAudio()
        a.pump(THEME_FX)
        self.complete()
        a.close()
        self.assertTrue(self.closed)


if __name__ == '__main__':
    main()
