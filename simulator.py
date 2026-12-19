"""Ember Vale desktop player. Windows: double-click Play.cmd."""
import os
import sys
from pathlib import Path
import importlib
import argparse

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT","1")
import pygame as pg
import pc_framebuf as fb
import ev2_world as world
import ev2_save as saving
import ev2_game as logic
import ev2_video as video
import ev2_sound as sound

ROOT = Path(__file__).resolve().parent
VW,VH = 320,268
LEFT = (pg.K_LEFT,pg.K_a)
RIGHT = (pg.K_RIGHT,pg.K_d)
JUMP = (pg.K_SPACE,pg.K_UP,pg.K_w,pg.K_z)
FIRE = (pg.K_x,pg.K_LCTRL,pg.K_RCTRL,pg.K_j)
START = (pg.K_RETURN,pg.K_KP_ENTER)+FIRE
PRACTICE = (pg.K_1,pg.K_2,pg.K_3,pg.K_4)


def lettering(target,msg,x,y,ink,scale=1,align='center',spacing=6):
    if align=='center':
        x -= (len(msg)*spacing-1)*scale//2
    for i,ch in enumerate(msg):
        for px,py in fb.PIXELS.get(ch,fb.PIXELS['?']):
            target.fill(ink,(x+scale*(i*spacing+px),y+scale*py,scale,scale))


def logo(s):
    # Letterforms in the title use the original game palette.
    for d,color in [(4,0),(2,9),(0,7)]:
        lettering(s,"EMBER VALE",160,34+d,color,4)
    s.fill(0,(94,77,132,15))
    lettering(s,"S T A R F A L L",160,81,6)
    for x in (82,237):
        pg.draw.polygon(s,7,[(x,81),(x+3,84),(x,87),(x-3,84)])


def pcm_for_pc(index):
    """Convert one Lite cue from two 32-bit I2S slots to stereo signed 16-bit."""
    block = bytearray(8192)
    pcm = bytearray()
    for note in sound.CUES[index]:
        sound.sound_block(block, note)
        # Stereo channels are identical and samples occupy their high 16 bits.
        for p in range(2,len(block),8):
            pcm.extend(block[p:p+2] * 2)
    return pcm


class DesktopAudio:
    def __init__(self, enabled=True):
        self.enabled = False
        self.bank = None
        try:
            pg.mixer.init(frequency=sound.SFX_RATE, size=-16, channels=2,
                          buffer=512, allowedchanges=0)
            self.bank = [None] + [pg.mixer.Sound(buffer=pcm_for_pc(i))
                                  for i in range(1,len(sound.CUES))]
            self.enabled = enabled
            self.play(world.THEME_FX)
        except pg.error as exc:
            print("Sound disabled:", exc)

    def label(self):
        return ('ON' if self.enabled else 'OFF') if self.bank else 'N/A'

    def toggle(self):
        if self.bank:
            self.enabled = not self.enabled
            if self.enabled:
                self.play(world.THEME_FX)
            else:
                pg.mixer.stop()

    def play(self,event):
        if self.enabled and event:
            self.bank[event].set_volume(0.4)
            self.bank[event].play()


class Desktop:
    def __init__(self, save_dir):
        self.directory = Path(save_dir)
        self.directory.mkdir(parents=True,exist_ok=True)
        self.pressed = set()
        self.stats = False
        self.audio = DesktopAudio()
        self.canvas = fb.indexed(VW,VH)
        self.colored = fb.indexed(VW,VH)
        self.load()

    def load(self):
        saving.SLOTS = tuple(str(self.directory/n) for n in ('ev2a.sav','ev2b.sav'))
        self.journal = saving.Journal()
        self.practice = 0
        self.game = None
        self.mode = 'title'
        self.reset_input()

    def reset_input(self):
        self.pressed.clear()
        self.jump_edge = self.fire_edge = False
        self.chord_ms = 0
        self.lag = 0

    def held(self,keys):
        return any(k in self.pressed for k in keys)

    def begin(self,practice=0,new=False):
        state = self.journal.state
        if practice:
            shrine = (0,2,3,7)[practice-1]
            state = (shrine,int(practice==4),0,0,0,(1<<min(3,practice))-1,0)
        elif new or (state and state[-1]):
            state = None
        self.practice = practice
        self.game = logic.Vale(state)
        if practice:
            self.game.say("PRACTICE / NO SAVE",22)
        elif state is None and self.journal.state:
            self.persist()
        self.mode = 'play'
        self.reset_input()
        self.lag = world.STEP_MS

    def persist(self):
        if not self.practice and not self.journal.write(self.game.state()):
            self.game.say("SAVE ERROR",50)
        self.game.dirty = False

    def change(self,mode):
        self.mode = mode
        self.reset_input()
        if self.game:
            self.game.tap = self.game.last_dx = 0
            self.game.remember()
            self.game.first = True

    def event(self,event):
        if event.type==pg.QUIT:
            return 'quit'
        if event.type==pg.WINDOWFOCUSLOST:
            self.reset_input()
            if self.mode=='play':
                self.change('pause')
        if event.type==pg.KEYUP:
            self.pressed.discard(event.key)
        if event.type!=pg.KEYDOWN or getattr(event,'repeat',False):
            return
        k = event.key
        if k in self.pressed:
            return
        self.pressed.add(k)
        if k==pg.K_F11:
            return 'fullscreen'
        if k==pg.K_F2:
            self.audio.toggle()
            return
        if k==pg.K_F3:
            self.stats = not self.stats
            return
        if k==pg.K_F5:
            # Re-import the editable game code, including level layouts.
            for module in (world,saving,logic,video,sound):
                importlib.reload(module)
            if self.audio.bank:
                was_on = self.audio.enabled
                pg.mixer.stop()
                self.audio = DesktopAudio(was_on)
            self.load()
            return
        if k in PRACTICE and self.mode in ('title','pause','won'):
            self.begin(PRACTICE.index(k)+1)
            return
        if self.mode=='confirm':
            if k==pg.K_y:
                self.begin(new=True)
            elif k in (pg.K_ESCAPE,pg.K_n):
                self.change('title')
        elif self.mode=='title':
            if k==pg.K_ESCAPE:
                return 'quit'
            if k==pg.K_n and self.journal.state:
                self.change('confirm')
            elif k in START:
                self.begin()
        elif self.mode=='won':
            if k in START or k==pg.K_ESCAPE:
                self.load()
        elif self.mode=='map':
            if k in (pg.K_m,pg.K_TAB,pg.K_ESCAPE)+START:
                self.change('play')
        elif self.mode=='pause':
            if k in (pg.K_ESCAPE,pg.K_p,pg.K_RETURN):
                self.change('play')
            elif k==pg.K_t:
                self.load()
        elif self.mode=='play':
            if k in (pg.K_ESCAPE,pg.K_p):
                self.change('pause')
            elif k in (pg.K_m,pg.K_TAB):
                self.change('map')
            elif k in JUMP:
                self.jump_edge = True
            elif k in FIRE:
                self.fire_edge = True

    def advance(self,dt):
        if self.mode!='play':
            return
        left,right = self.held(LEFT), self.held(RIGHT)
        self.chord_ms = self.chord_ms+dt if left and right else 0
        if self.chord_ms>=360:
            self.change('map')
            return
        self.lag = min(3*world.STEP_MS,self.lag+dt)
        while self.lag>=world.STEP_MS:
            self.game.step(left,right,self.jump_edge,self.fire_edge or self.held(FIRE))
            self.jump_edge = self.fire_edge = False
            self.audio.play(self.game.fx)
            self.lag -= world.STEP_MS
            if self.game.dirty:
                self.persist()
            if self.game.win:
                self.change('won')
                break

    def title(self):
        video.scene(0,-1)
        v = video.screen
        s = v.surface
        logo(s)
        saved = self.journal.state and not self.journal.state[-1]
        s.fill(0,(71,111,178,31))
        s.fill(6,(72,111,176,1))
        s.fill(5,(72,141,176,1))
        lettering(s,"ENTER  /  LOAD" if saved else "ENTER  /  PLAY",160,120,15,2)
        if saved:
            s.fill(0,(116,147,88,13))
            lettering(s,"N  NEW GAME",160,150,7)
        video.land(0,320,206,True)
        video.shrine(46,206,True)
        v.blit(video.foxes[0],106,176,0)
        v.blit(video.crabs[2],228,166,0)
        lettering(s,"PRACTICE   1 FOREST  2 RUINS  3 CAVE  4 BOSS",160,223,6)
        if self.mode=='confirm':
            self.panel("NEW GAME?", "REPLACE LOCAL SAVE?", "Y  YES     ESC  CANCEL")

    @staticmethod
    def panel(msg,line1,line2):
        s = video.screen.surface
        s.fill(0,(31,68,258,100))
        s.fill(5,(32,69,256,98))
        s.fill(1,(33,70,254,96))
        for x in (38,280):
            s.fill(7,(x,75,2,2))
            s.fill(7,(x,159,2,2))
        lettering(s,msg,160,86,7,2)
        lettering(s,line1,160,121,15)
        lettering(s,line2,160,141,6)

    def render(self,fps=0):
        mode = self.mode
        if mode in ('title','confirm'):
            self.title()
        elif mode=='map':
            video.show_map(self.game,self.audio.label())
        elif mode=='won':
            video.scene(1,-1)
            video.land(0,320,202,True)
            video.screen.blit(video.foxes[0],145,172,0)
            g = self.game
            self.panel("DAWN RESTORED", "STARS %d/9    RELICS %d/3" %
                       (bin(g.gems).count("1"),bin(g.rooms).count("1")), "ENTER   TITLE")
        else:
            video.draw(self.game,min(world.STEP_MS,self.lag+12))
            if mode=='pause':
                self.panel("PAUSED","ESC  RESUME     T  TITLE","1 - 4   PRACTICE   /   F5   RELOAD")
        s = self.canvas
        s.blit(video.screen.surface,(0,0))
        s.fill(0,(0,240,320,28))
        s.fill(3,(0,240,320,1))
        if self.stats and self.game:
            g = self.game
            lettering(s,"FPS %02d   X %04d   Y %03d   %s"%(
                min(int(fps),99),g.x,g.y,world.REGIONS[g.zone]),160,251,14)
        else:
            groups = (('A D','MOVE',self.held(LEFT+RIGHT)),('SPACE','JUMP',self.held(JUMP)),
                      ('X','BLADE',self.held(FIRE)),('M','MAP',mode=='map'),('ESC','PAUSE',mode=='pause'))
            for x,(key,desc,on) in zip((9,70,151,210,258),groups):
                w = len(key)*6+6
                s.fill(6 if on else 3,(x,248,w,14))
                lettering(s,key,x+3,251,0 if on else 15,align='left')
                lettering(s,desc,x+w+4,251,6,align='left')
        if self.practice and mode not in ('won','map','title'):
            s.fill(0,(0,227,91,13))
            lettering(s,"TEST / NO SAVE",3,230,7,align="left")
        self.colored.set_palette(GREY_PALETTE)
        self.colored.blit(s,(0,0))
        self.colored.set_palette(fb.rgb_palette(video.palette_now or video.NIGHT))
        return self.colored


GREY_PALETTE = fb.GREY[:16]


def fit(src,dst):
    w,h = dst.get_size()
    scale = min(w//VW,h//VH)
    if scale:
        size = (VW*scale,VH*scale)
    else:
        ratio = min(w/VW,h/VH)
        size = (max(1,int(VW*ratio)),max(1,int(VH*ratio)))
    dst.fill((6,9,19))
    dst.blit(pg.transform.scale(src,size),((w-size[0])//2,(h-size[1])//2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scale",type=int,choices=range(1,7))
    parser.add_argument("--saves",type=Path,default=ROOT/"saves")
    parser.add_argument("--smoke-test",action='store_true')
    args = parser.parse_args()
    pg.display.init()
    try:
        sw,sh = pg.display.get_desktop_sizes()[0]
        factor = args.scale or max(1,min(4,(sw-40)//VW,(sh-92)//VH))
        size = (VW*factor,VH*factor)
        win = pg.display.set_mode(size,pg.RESIZABLE)
        pg.display.set_caption("Ember Vale   /   Starfall     -     F2 Sound    F3 Stats    F5 Reload    F11 Fullscreen")
        sim = Desktop(args.saves)
        clock = pg.time.Clock()
        full = False
        icon = video.foxes[0].surface.copy()
        icon.set_palette(fb.rgb_palette(video.NIGHT))
        icon.set_colorkey(0)
        pg.display.set_icon(pg.transform.scale(icon,(64,60)))
        while True:
            dt = min(clock.tick(60),150)
            for e in pg.event.get():
                action = sim.event(e)
                if action=='quit':
                    return
                if action=='fullscreen':
                    if full:
                        win = pg.display.set_mode(size,pg.RESIZABLE)
                    else:
                        size = win.get_size()
                        win = pg.display.set_mode((sw,sh),pg.FULLSCREEN)
                    full = not full
            sim.advance(dt)
            fit(sim.render(clock.get_fps()),win)
            pg.display.flip()
            if args.smoke_test:
                return
    finally:
        pg.quit()


if __name__=="__main__":
    main()
