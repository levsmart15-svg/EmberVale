"""Старт MicroPython. Физика работает с фиксированным шагом."""
from ev2_world import *
from ev2_game import Vale
from ev2_i2s import BoardAudio
from ev2_save import Journal
from ev2_video import *
from ev2_boot import st, gc
from machine import SPI,Pin
import time


def wait_menu(jump,fire,state,audio):
    saved = bool(state and not state[-1])
    title(bool(state and state[-1]),bin(state[2]).count("1") if state else 0,saved)
    while not fire.value() or not jump.value():
        audio.pump()
        time.sleep_ms(15)
    while True:
        audio.pump()
        if not fire.value():
            if saved and not jump.value():
                start = time.ticks_ms()
                while not fire.value() and not jump.value():
                    if time.ticks_diff(time.ticks_ms(),start)>=1500:
                        while not fire.value() or not jump.value():
                            time.sleep_ms(10)
                        return None
                    time.sleep_ms(15)
                while not fire.value():
                    time.sleep_ms(10)
            else:
                return state if saved else None
        time.sleep_ms(12)


def pause_map(game,fire,jump,audio):
    global controls
    controls = None
    show_map(game,audio.label())
    while not fire.value():
        time.sleep_ms(10)
    held = not jump.value()
    while fire.value():
        audio.pump()
        down = not jump.value()
        if down and not held:
            audio.toggle()
            show_map(game,audio.label())
        held = down
        time.sleep_ms(10)
    while not fire.value():
        time.sleep_ms(10)
    game.first = True
    game.remember()
    game.tap = game.last_dx = 0


def main():
    global lcd, controls
    spi = SPI(2,baudrate=SPI_HZ,polarity=0,phase=0,sck=Pin(41),mosi=Pin(40),miso=None)
    lcd = st.ST7789(spi,240,320,dc=Pin(39,Pin.OUT),cs=Pin(47,Pin.OUT),
                           backlight=Pin(42,Pin.OUT),rotation=ROTATION,color_order=st.RGB)
    left,right,jump,fire = [Pin(n,Pin.IN,Pin.PULL_UP) for n in GPIO]
    print("EMBER VALE 2.1 LITE | FIRE to start | Ctrl+C to stop")
    audio = BoardAudio()
    try:
        gc.collect()
        print("Lite | free before menu:",gc.mem_free())
        audio.pump(THEME_FX)
        session(left,right,jump,fire,audio)
    finally:
        audio.close()


def session(left,right,jump,fire,audio):
    global controls
    journal = Journal()
    while True:
        state = wait_menu(jump,fire,journal.state,audio)
        gc.collect()
        game = Vale(state)
        if not state and journal.state:
            game.dirty = True
        last = report = time.ticks_ms()
        frames = steps = sent = longest = 0
        pad = Controls(jump,fire)
        controls = pad
        lag = STEP_MS
        chord = None
        while not game.win:
            start = time.ticks_ms()
            lag = min(3*STEP_MS,lag+time.ticks_diff(start,last))
            last = start
            l,r = not left.value(),not right.value()
            if l and r:
                if chord is None:
                    chord = start
                elif time.ticks_diff(start,chord)>=360:
                    pause_map(game,fire,jump,audio)
                    while not left.value() and not right.value():
                        time.sleep_ms(10)
                    last = report = time.ticks_ms()
                    lag = frames = steps = sent = longest = 0
                    pad = Controls(jump,fire)
                    controls = pad
                    chord = None
                    continue
            else:
                chord = None
            pad.poll()
            event = 0
            while lag>=STEP_MS and not game.win:
                game.step(l,r,pad.jump_edge,pad.last_fire or pad.fire_edge)
                event = max(event,game.fx)
                pad.jump_edge = pad.fire_edge = False
                steps += 1
                lag -= STEP_MS
            audio.pump(event)
            if game.dirty:
                if not journal.write(game.state()):
                    game.say("SAVE ERROR",50)
                game.dirty = False
                last = time.ticks_ms()
            sent += draw(game,min(STEP_MS,lag+FRAME_MS))
            frames += 1
            finish = time.ticks_ms()
            elapsed = time.ticks_diff(finish,report)
            longest = max(longest,time.ticks_diff(finish,start))
            if STATS and elapsed>=2000:
                print("FPS %d | logic %d/s | LCD %d%% | max %d ms" %
                      (frames*1000//elapsed,steps*1000//elapsed,
                       sent*100//(frames*153600),longest))
                report = finish
                frames = steps = sent = longest = 0
            wait = FRAME_MS-time.ticks_diff(time.ticks_ms(),start)
            while wait>0:
                time.sleep_ms(min(5,wait))
                pad.poll()
                wait = FRAME_MS-time.ticks_diff(time.ticks_ms(),start)
        controls = None


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped")
