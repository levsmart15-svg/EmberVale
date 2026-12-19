"""LAFVIN ESP32-S3 + ES8311. Standalone MicroPython playback test.
Use BCLK as the codec clock. No extra modules or files on flash.
"""
import sys
from machine import Pin, SoftI2C, I2S
from math import pi, sin
from struct import pack_into
from time import sleep_ms

CODEC = 0x18
RATE = 16000
VOLUME = 0xA7  # -12 dB
FRAMES = 640  # 40 ms, 32 bits per channel, two channels
ZERO = bytes(FRAMES * 8)


def make_chime():
    # Small blocks avoid needing one large contiguous allocation.
    blocks = []
    for hz, length in ((440, 4), (523, 4), (659, 4), (880, 9)):
        total = length * FRAMES
        step = 2 * pi * hz / RATE
        for j in range(length):
            buf = bytearray(len(ZERO))
            for i in range(FRAMES):
                t = j * FRAMES + i
                env = min(t / 96, 1.0) * (total - 1 - t) / total
                v = int(6000 * env * sin(step * t)) << 16
                pack_into("<ii", buf, i * 8, v, v)
            blocks.append(buf)
        blocks.append(ZERO)
    return blocks


def read(bus, reg):
    return bus.readfrom_mem(CODEC, reg, 1)[0]


def configure(bus):
    # ES8311 in slave mode, Philips I2S. BCLK = 16000 * 2 * 32 Hz.
    # MCLK_SEL=1 takes BCLK as reference, MULT_PRE=2 multiplies by 4.
    # Espressif esp-bsp, components/es8311/es8311.c (1024000, 16000).
    def write(reg, val):
        bus.writeto_mem(CODEC, reg, bytes([val]))

    write(0x00, 0x1F)
    sleep_ms(20)
    write(0x00, 0)
    write(0x00, 0x80)
    for reg, val in (
        (0x01, 0xBF), (0x02, 0x10), (0x03, 0x10), (0x04, 0x10),
        (0x05, 0), (0x06, 3), (0x07, 0), (0x08, 0xFF),
        (0x09, 0x10), (0x0A, 0x10),
        (0x0D, 1), (0x0E, 2), (0x12, 0), (0x13, 0x10),
        (0x1C, 0x6A), (0x37, 8), (0x32, VOLUME), (0x31, 0),
    ):
        write(reg, val)
    for reg, expected in ((1, 0xBF), (2, 0x10), (9, 0x10), (0x32, VOLUME)):
        val = read(bus, reg)
        if val != expected:
            print("Register", hex(reg), "expected", hex(expected), "got", hex(val))
            raise RuntimeError("ES8311 register check failed")


def play(audio, block):
    if audio.write(block) != len(block):
        raise OSError("Incomplete I2S write")


def main():
    print("MicroPython", sys.version)
    amp = Pin(48, Pin.OUT, value=0)
    bus = SoftI2C(sda=Pin(1), scl=Pin(2), freq=100000)
    if CODEC not in bus.scan():
        raise RuntimeError("No device at 0x18. Check power, SDA and SCL.")
    chip = (read(bus, 0xFD) << 8) | read(bus, 0xFE)
    print("Codec ID:", hex(chip))
    if chip != 0x8311:
        raise RuntimeError("Unexpected codec. Amplifier left off.")

    print("Starting I2S: BCLK=14 WS=13 DATA=45 PA_EN=48")
    audio = I2S(0, sck=Pin(14), ws=Pin(13), sd=Pin(45),
                mode=I2S.TX, bits=32, format=I2S.STEREO,
                rate=RATE, ibuf=8192)
    try:
        print("I2S OK. Preparing audio...")
        blocks = make_chime()
        for _ in range(3):
            play(audio, ZERO)
        configure(bus)
        print("ES8311 configured for BCLK")
        for _ in range(4):
            play(audio, ZERO)
        amp.value(1)
        for _ in range(3):
            play(audio, ZERO)
        for n in (1, 2):
            print("Chime", n, "of 2")
            for block in blocks:
                play(audio, block)
            for _ in range(8):
                play(audio, ZERO)
    finally:
        amp.value(0)
        audio.deinit()
    print("Done. Amplifier off.")


main()
