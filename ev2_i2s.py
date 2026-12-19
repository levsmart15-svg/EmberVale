from ev2_world import THEME_FX
from ev2_sound import SFX_VOLUME, SFX_RATE, CUES, sound_block
"""LAFVIN ES8311. One asynchronous I2S write at a time."""
import gc
import time

def codec_read(bus, reg):
    return bus.readfrom_mem(CODEC, reg, 1)[0]


def codec_configure(bus):
    def write(reg, val):
        bus.writeto_mem(CODEC, reg, bytes([val]))

    write(0x00, 0x1F)
    time.sleep_ms(20)
    write(0x00, 0)
    write(0x00, 0x80)
    for reg, val in (
        (0x01, 0xBF), (0x02, 0x10), (0x03, 0x10), (0x04, 0x10),
        (0x05, 0), (0x06, 3), (0x07, 0), (0x08, 0xFF),
        (0x09, 0x10), (0x0A, 0x10),
        (0x0D, 1), (0x0E, 2), (0x12, 0), (0x13, 0x10),
        (0x1C, 0x6A), (0x37, 8), (0x32, SFX_VOLUME), (0x31, 0),
    ):
        write(reg, val)
    for reg, expected in ((1, 0xBF), (2, 0x10), (9, 0x10), (0x32, SFX_VOLUME)):
        val = codec_read(bus, reg)
        if val != expected:
            print("Register", hex(reg), "expected", hex(expected), "got", hex(val))
            raise RuntimeError("ES8311 register check failed")


CODEC = 0x18


class BoardAudio:
    def __init__(self):
        self.amp = self.audio = self.block = None
        self.notes = ()
        self.part = 0
        self.busy = self.enabled = False
        self.next = 0
        try:
            self.open()
        except Exception as exc:
            print("Sound disabled:", exc)
            self.close()
        except KeyboardInterrupt:
            self.close()
            raise

    def open(self):
        from machine import Pin, SoftI2C, I2S
        self.amp = Pin(48, Pin.OUT, value=0)
        bus = SoftI2C(sda=Pin(1), scl=Pin(2), freq=100000)
        if (codec_read(bus, 0xFD), codec_read(bus, 0xFE)) != (0x83, 0x11):
            raise RuntimeError("ES8311 not detected")
        self.audio = I2S(0, sck=Pin(14), ws=Pin(13), sd=Pin(45),
                         mode=I2S.TX, bits=32, format=I2S.STEREO,
                         rate=SFX_RATE, ibuf=4096)
        gc.collect()
        try:
            self.block = bytearray(8192)
        except MemoryError:
            self.block = bytearray(4096)
        print("Lite | free after sound buffer:",gc.mem_free())
        self.audio.write(self.block)
        codec_configure(bus)
        for _ in range(4):
            self.audio.write(self.block)
        self.audio.irq(self.done)
        self.amp.value(1)
        self.enabled = True
        print("Sound ready: ES8311 / BCLK / IRQ")

    def done(self, device):
        if self.enabled and self.part < len(self.notes):
            try:
                self.send_note()
            except Exception:
                self.busy = False
                self.enabled = False
                self.amp.value(0)
                print("Lite | I2S write failed")
        else:
            self.busy = False

    def send_note(self):
        note = self.notes[self.part]
        self.part += 1
        sound_block(self.block, note)
        self.audio.write(self.block)

    def label(self):
        if self.audio is None:
            return 'N/A'
        return 'ON' if self.enabled else 'OFF'

    def toggle(self):
        if self.audio is not None:
            self.notes = ()
            self.enabled = not self.enabled
            self.next = 0
            self.amp.value(int(self.enabled))
            if self.enabled:
                self.pump(THEME_FX)

    def pump(self, event=0):
        if not self.enabled:
            return
        if self.busy:
            if time.ticks_diff(time.ticks_ms(), self.started) > 1000:
                print("Sound disabled: I2S callback timeout")
                self.close()
            elif event > self.next:
                self.next = event
            return
        event = max(event, self.next)
        self.next = 0
        if event:
            self.started = time.ticks_ms()
            self.busy = True
            try:
                self.notes = CUES[event]
                self.part = 0
                self.send_note()
            except Exception as exc:
                print("Sound disabled:", exc)
                self.close()

    def close(self):
        self.enabled = False
        if self.amp is not None:
            self.amp.value(0)
        if self.audio is not None:
            self.audio.deinit()
        self.audio = self.block = None
        self.next = 0
        self.busy = False
        gc.collect()
