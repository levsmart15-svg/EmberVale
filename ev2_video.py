"""MicroPython ST7789 display, artwork and incremental rendering."""
from ev2_world import *
from ev2_game import bat_y, phase_of, clamp
from ev2_compat import micropython, ptr8
PC = True
if PC:
    import pc_framebuf as fb
    frame = bytearray(38400)
else:
    PC = False
    import framebuf as fb
import time
import gc

NIGHT = (0x090d20,0x112039,0x193853,0x21546a,0x347887,0x52bbac,0x93efcd,
         0xffefb6,0xfab951,0xf27038,0xbf323a,0x612761,0xa4498c,0xff7692,
         0x99eafa,0xfffbeb)
DUSK = (0x110f29,0x2a2045,0x443064,0x684684,0xa06294,0xe48c9e,0xffcb9e) + NIGHT[7:]
DAWN = (0x110f29,0x302042,0x532d54,0x844358,0xc86255,0xf59353,0xffd375) + NIGHT[7:]


def image(w,h):
    return fb.FrameBuffer(bytearray(w*h//2), w, h, fb.GS4_HMSB)


gc.collect()
screen = fb.FrameBuffer(frame,320,240,fb.GS4_HMSB)
if PC:
    sky = image(320,240)
else:
    sky = screen
    sky_cache = None
    sky_size = 0
palette = fb.FrameBuffer(bytearray(32),16,1,fb.RGB565)
box = screen.fill_rect
line = screen.line
glyph = image(8,8)
data = bytearray(320*BAND*2)
views = [memoryview(data)[:w*BAND*2] for w in range(32,321,32)]
slices = [fb.FrameBuffer(v,32*(i+1),BAND,fb.RGB565) for i,v in enumerate(views)]
ROWS = 240//BAND
def bounds():
    return [320]*ROWS + [0]*ROWS


fixed, last_fixed, live, last_live = bounds(), bounds(), bounds(), bounds()
palette_now = None
old_view = old_hud = None
old_dot = -1


def mark(r,x,y,w,h):
    if PC:
        return
    x1 = min(320,x+w)
    end = min(ROWS,(y+h+BAND-1)//BAND)
    if x1<=0 or x>=320 or y>=240 or end<=0:
        return
    x = max(0,x)
    for j in range(max(0,y//BAND),end):
        if x<r[j]:
            r[j] = x
        if x1>r[j+ROWS]:
            r[j+ROWS] = x1


def tint(colors):
    global palette_now
    if palette_now is colors:
        return False
    palette_now = colors
    for i,rgb in enumerate(colors):
        c = ((rgb>>8)&0xf800) | ((rgb>>5)&0x7e0) | ((rgb>>3)&31)
        palette.pixel(i,0,(c>>8) | ((c&255)<<8))
    return True


class Controls:
    """Запоминаем короткие нажатия во время передачи отдельных полос экрана."""
    def __init__(self,jump,fire):
        self.jump,self.fire = jump,fire
        self.last_jump = self.last_fire = self.jump_edge = self.fire_edge = False
        self.jump_ms = None

    def poll(self):
        j,f = not self.jump.value(),not self.fire.value()
        if j and not self.last_jump:
            now = time.ticks_ms()
            if self.jump_ms is None or time.ticks_diff(now,self.jump_ms)>=55:
                self.jump_edge = True
                self.jump_ms = now
        if f and not self.last_fire:
            self.fire_edge = True
        self.last_jump,self.last_fire = j,f


controls = None


def display(full=True, moved=False):
    global last_fixed, fixed, live, last_live
    if PC:
        return 0
    sent = 0
    for j in range(ROWS):
        k = j+ROWS
        if full or FULL:
            left,right = 0,320
        else:
            left = min(live[j],last_live[j])
            right = max(live[k],last_live[k])
            if moved:
                left = min(left,fixed[j],last_fixed[j])
                right = max(right,fixed[k],last_fixed[k])
        if left<right:
            part = (right-left-1)//32
            w = (part+1)*32
            x = min(left,320-w)
            y = j*BAND
            slices[part].blit(screen,-x,-y,-1,palette)
            lcd.blit_buffer(views[part],x,y,w,BAND)
            sent += w*BAND*2
            if controls is not None:
                controls.poll()
        last_fixed[j] = last_live[j] = 320
        last_fixed[k] = last_live[k] = 0
    last_fixed,fixed = fixed,last_fixed
    last_live,live = live,last_live
    return sent


def mix(a,b,q):
    return a+(b-a)*q//STEP_MS


def art(rows, scale=2, flip=False):
    w = max(len(s) for s in rows)*scale
    w += w%2
    im = image(w, len(rows)*scale)
    for y,s in enumerate(rows):
        for x,ch in enumerate(s):
            if ch != '.':
                im.fill_rect(w-(x+1)*scale if flip else x*scale,y*scale,
                             scale,scale,int(ch,16))
    return im


FOX = (
    ".....a......a...",
    ".....99....99...",
    ".....97999979...",
    ".....99999999...",
    ".....89999f09...",
    ".....997777770..",
    ".7....9777777...",
    ".77..eeeeeee....",
    ".799ee1e2229....",
    "..99e.1999777...",
    "..a99.199992....",
    "...aaa229922....",
)
FEET = (("......22..22....","......11..11....",".....177..177..."),
        (".....22....22...","....117....117..","................"),
        (".....22...22....","....177....177..","................"))
CRAB = (
    "...d......d...",
    "...dc....cd...",
    "..cbbccccbbc..",
    ".cbccddddccbc.",
    ".bb11111111bb.",
    "bb17f1111f71bb",
    "bc1111111111cb",
    ".bbbcbbbbcbbb.",
)
foxes = tuple(art(FOX+legs,2,flip) for flip in (False,True) for legs in FEET)
crabs = tuple(art(CRAB+(("..b..b..b..b..",".cc..c..c..cc.") if k == 0 else
                        (".b..b....b..b.","cc..c....c..cc")),s)
              for s in (2,4) for k in (0,1))
gem = art(("..e...",".efe..","eefe6.",".e66..","..6..."))
heart = art((".dd.dd..","dfddddd.","ddddddd.",".ddddd..","..ddd...","...d...."))
wing = art((".........7f.",".......7ff7.",".....7fff7..","....7fff7...",
            "...7ff78ff..","..7ff78ff...",".7ff78f.....",".7f78.......",
            ".778........","78.........."))
blade = art(("77..........","..ff7.......","....fff7....","......fff7..",
             "........eff.","........eff.",".......eff..",".....efff...",
             "...efff.....","efff........"))
backblade = art(("77..........","..ff7.......","....fff7....","......fff7..",
                 "........eff.","........eff.",".......eff..",".....efff...",
                 "...efff.....","efff........"),2,True)


def text(s,y,c,size=1):
    x = (320-len(s)*8*size)//2
    if size == 1:
        screen.text(s,x,y,c)
        return
    for ch in s:
        glyph.fill(0)
        glyph.text(ch,0,0,1)
        for j in range(8):
            for i in range(8):
                if glyph.pixel(i,j):
                    box(x+i*size,y+j*size,size,size,c)
        x += 8*size


def backdrop():
    sky.fill(1)
    b = sky.fill_rect
    for y,c in ((43,2),(88,3),(132,4),(168,5)):
        b(0,y,320,240-y,c)
    for radius,c in ((59,3),(47,4),(35,5),(26,6),(22,7)):
        for h in range(-radius,radius+1):
            r = int((radius*radius-h*h)**0.5)
            b(217-r,82+h,2*r+1,1,c)
    for i in range(68):
        x,y = (i*97)%320, 16+(i*31+i*i*13)%105
        b(x,y,1+(i%9==0),1,6 if i%3 else 7)
    for x,y,w in ((24,62,46),(49,59,33),(146,91,57),(228,82,58),(198,101,53)):
        b(x,y,w,2,4)
    for x in range(0,320,4):
        h = ((x*5)%124 + abs(x-180)//3)//4
        b(x,157-h,4,90,3)
    for x,h in ((13,79),(83,110),(140,129),(265,104),(290,86)):
        b(x,h,14,152,2)
        for i in range(10):
            b(x+i,h-i*2,15-i,3,2)
        b(x+9,h-34,1,20,2)
        b(x+5,h+9,3,9,5)
    for x in range(0,320,64):
        b(x,145,64,6,2)
        for n in range(32):
            d = 29-int((29*29-min(29,32-n)**2)**0.5)
            b(x+n,151,1,d+1,2)
            b(x+63-n,151,1,d+1,2)
        b(x,151,5,89,2)
        b(x+59,151,5,89,2)
        b(x+6,145,1,12,4)
    for i in range(48):
        x = i*47%320
        h = 154+(i*17)%48
        b(x,h,3,240-h,1)
        for j in range(4):
            b(x-j*2,h+j*6,3+j*4,5,1)
    for i in range(23):
        b(0,194+i*2,320,2,2 if i<8 else 1)
        b((i*23)%300,194+i*2,18,1,4)
        b(192+i*13%40,194+i*2,12+i%9,1,5)


    for x in range(0,320,42):
        h = 30+((x//42)*31)%55
        b(x,0,2,h,1)
        for y in range(17,h,10):
            b(x-3,y,4,3,2)
            b(x+2,y-5,3,4,2)
        b(x-1,h,4,4,6)
    for i in range(12):
        b(i*137%320,i*83%220+20,2,2,7)


def land(a,b,y,ground):
    if b < 0 or a >= 320 or y>243 or y < -45:
        return
    mark(fixed,a-1,y-9,b-a+4,53)
    w = b-a
    box(a,y,w,42 if ground else 14,0)
    box(a,y,w,4,5)
    box(a,y,w,1,6)
    for x in range(a+2,b-5,13):
        if x < -14 or x>320:
            continue
        h = (x-a)*17%9
        box(x,y+4,9,2+h,1)
        box(x+2,y+4,4,h//2+2,3)
        box(x+3,y-1,5,2,6)
        if h%2:
            line(x,y,x-2,y-h,5)
            line(x,y,x+3,y-h+2,6)
        if not ground:
            box(x,y+12,7,h,0)
            if h>4:
                box(x+2,y+14,1,h*3,4)
                box(x+1,y+10+h*3,3,3,5)
        else:
            box(x+3,y+18,5,h,1)


def shrine(x,y,lit):
    c = 7 if lit else 4
    box(x-15,y-5,30,5,1)
    box(x-10,y-11,20,6,2)
    box(x-5,y-38,10,27,1)
    box(x-1,y-31,2,19,c)
    for d in (-1,1):
        line(x,y-32,x+9*d,y-43,c)
        line(x+9*d,y-43,x,y-54,c)
    box(x-2,y-46,5,7,8 if lit else 5)


def tower(x,y):
    for off in (-38,38):
        box(x+off-6,y-168,12,168,1)
        box(x+off-2,y-161,2,161,3)
        for h in (0,64,142):
            box(x+off-10,y-h-11,20,11,2)
    for i in range(3):
        p = y-25-i*21
        line(x-9,p,x,p-8,7)
        line(x+9,p,x,p-8,7)
        line(x-9,p+1,x,p-7,8)
        line(x+9,p+1,x,p-7,8)


bats = tuple(art(rows) for rows in (
    ("d............d","dc..........cd","dbb..c..c..bbd",".bbbcbbbbcbbb.",
     ".bbbc7bb7cbbb.","..b..cbbc..b..",".....1bb1.....","......dd......",".............."),
    ("..............","..............",".....c..c.....","....cbbbbc....",
     "..bbc7bb7cbb..",".cbbbcbbcbbbc.","dcb..1bb1..bcd","db....dd....bd","d............d")))
ARCHER = ("......d.........",".....dcd........","....dcccd.....7.","...dccbccc....8.",
          "...cb1111c....8.", "...cb1f17c....8.","....bccbc....8..","....bbbc777778..",
          "....cbbbcc...8..","...ccbbbbc....8.","...cb111bc....8.","..bb11.11bb...7.",
          "....22.22.......","...177.177......")
archers = (art(ARCHER),art(ARCHER,2,True))
relic = art(("...77...","..7887..",".788887.","78f88f87","788ff887",".788887.","..7887..","...77..."))
scene_id = None


def portal(x,y,found):
    box(x-12,y-33,24,33,1)
    box(x-9,y-36,18,36,0)
    for d in (-1,1):
        box(x+d*11-1,y-31,3,31,3)
        line(x+d*12,y-32,x,y-43,5)
        line(x+d*12,y-31,x,y-42,4)
    box(x-2,y-38,4,4,7 if found else 13)
    for k in range(3):
        box(x-5+4*k,y-14,2,2,7 if found else 12)


def woodland():
    b = sky.fill_rect
    for layer in range(2):
        for i in range(-1,14):
            x = i*29+layer*13
            y = 77+layer*42+((i*73)%55)
            col = 2-layer
            b(x-2,y,5,240-y,col)
            for n in range(5):
                for j in range(8):
                    w = 2+j+n*2
                    b(x-w,y+13*n+j*2,w*2,3,col)
    for x in (31,285):
        for j in range(78):
            b(x+j//4,38+2*j,9+abs(30-j)//7,2,1)
        for i in range(7):
            sky.line(x+12,88+8*i,x+(-1 if i%2 else 1)*33,56+7*i,1)
    for i in range(40):
        b(i*37%319,85+(i*19)%102,2,2,7 if i%3 else 6)


def cave():
    b = sky.fill_rect
    sky.fill(1)
    for n in range(6):
        b(0,65+n*23,320,175-n*23,2+n//2)
    for i in range(18):
        x = i*19
        h = 36+i*41%71
        for j in range(12):
            b(x+j,0,2,h-j*3,1 if i%3 else 2)
    for i in range(13):
        x = i*29-9
        h = 51+(i*53)%102
        for j in range(22):
            y = 218-h+abs(j-8)*2
            b(x+j,y,1,240-y,4 if j<8 else 3)
            b(x+j,y,1,3,6 if j<8 else 5)
        b(x+6,218-h+7,2,h,5)
    for x in range(0,320,8):
        b(x,154+(x*9)%59,8,92,1)
    for i in range(57):
        b(i*53%320,23+(i*37)%146,2,2,14)


# Tag 0..127 repeats the previous row. High bit marks literal bytes.
@micropython.viper
def pack_sky(buf, cache) -> int:
    src = ptr8(buf)
    dest = ptr8(cache)
    limit = int(len(cache))
    end = int(len(buf))
    i = 0
    out = 0
    while i < end:
        if out >= limit:
            return 0
        ref = 0
        if i >= 160:
            ref = src[i-160]
        literal = int(src[i] != ref)
        tag = out
        out += 1
        count = 0
        while count < 128 and i < end:
            ref = 0
            if i >= 160:
                ref = src[i-160]
            if int(src[i] != ref) != literal:
                break
            if literal:
                if out >= limit:
                    return 0
                dest[out] = src[i]
                out += 1
            i += 1
            count += 1
        dest[tag] = (literal << 7) | (count - 1)
    return out


@micropython.viper
def unpack_sky(buf, cache, size:int) -> int:
    dest = ptr8(buf)
    src = ptr8(cache)
    limit = int(len(buf))
    if size > int(len(cache)):
        return 0
    i = 0
    j = 0
    while j < size:
        tag = src[j]
        j += 1
        stop = i + (tag & 127) + 1
        if stop > limit:
            return 0
        if tag & 128:
            if j + stop - i > size:
                return 0
            while i < stop:
                dest[i] = src[j]
                i += 1
                j += 1
        else:
            while i < stop and i < 160:
                dest[i] = 0
                i += 1
            while i < stop:
                dest[i] = dest[i-160]
                i += 1
    return i


if PC:
    def scene(zone,room):
        change = scene_id != (zone,room)
        if change:
            paint_sky(zone,room)
        screen.blit(sky,0,0)
        return change
else:
    def scene(zone,room):
        global scene_id, sky_size, sky_cache
        if sky_cache is None:
            gc.collect()
            try:
                sky_cache = bytearray(8192) if gc.mem_free() >= 22000 else b''
            except MemoryError:
                sky_cache = b''
            if not sky_cache:
                print("Lite | no sky cache, redrawing background")
        change = scene_id != (zone,room)
        if not change and sky_size:
            if unpack_sky(frame, sky_cache, sky_size) == len(frame):
                return False
        paint_sky(zone,room)
        if change and sky_cache:
            sky_size = pack_sky(frame, sky_cache)
        return change


def paint_sky(zone,room):
    global scene_id
    scene_id = (zone,room)
    tint((NIGHT,DAWN,DUSK)[zone])
    if zone==2:
        cave()
    else:
        backdrop()
        if zone==0:
            woodland()
    if room>=0:
        b = sky.fill_rect
        for x in (0,284):
            b(x,0,36,240,1)
            for j in range(0,240,18):
                b(x,j,36,3,2)
        for i in range(9):
            b(36+i*28,24,14,11+(i%3)*7,1)
        for x in (52,259):
            b(x,0,1,75,1)
            b(x-4,75,9,14,7)
            b(x-6,72,13,3,1)
    return True


def draw(self,q=STEP_MS):
    global old_view, old_hud, old_dot
    if self.first or abs(self.x-self.prev_x)>10 or abs(self.y-self.prev_y)>20:
        q = STEP_MS
    px = mix(self.prev_x,self.x,q)
    py = mix(self.prev_y,self.y,q)
    c = mix(self.prev_c,self.cx,q)
    v = mix(self.prev_v,self.cy,q)
    t = self.tick
    palette_changed = scene(self.zone,self.room)
    view = (c,v,self.spawn,self.enemies[-1][2]==0,self.rooms)
    moved = view != old_view
    old_view = view
    if self.room>=0:
        for a,b,y in ROOMS[self.room]:
            land(a,b,y,y==210)
        mark(fixed,0,154,32,57)
        portal(14,210,1)
        if not self.rooms & (1<<self.room):
            x,y = RELICS[self.room]
            mark(live,x-10,y-9,20,22)
            screen.blit(relic,x-8,y-8+abs(t%8-4),0)
    else:
        if 1540<c<1980:
            mark(fixed,1872-c,248-v,97,169)
            tower(1920-c,416-v)
        if v>176:
            for a,b,y in GROUND[:-1]:
                if -65 <= b-c <= 320:
                    mark(fixed,b-c,437-v,56,19)
                    for n in range(8):
                        x = b-c+n*7
                        line(x,455-v,x+3,437-v,12)
                        line(x+3,437-v,x+6,455-v,13)
        for a,b,y in PLATFORMS:
            land(a-c,b-c,y-v,y==416)
        for x,y in SHRINES:
            if -22<x-c<342 and 0<y-v<300:
                mark(fixed,x-c-16,y-v-55,32,56)
                shrine(x-c,y-v,self.spawn==(x,y))
        for i,(x,y) in enumerate(DOORS):
            if -18<x-c<338 and 0<y-v<296:
                mark(fixed,x-c-16,y-v-45,32,46)
                portal(x-c,y-v,self.rooms & (1<<i))
        if c<100 and v<154:
            x = 45-c
            mark(fixed,x-19,93-v,38,61)
            box(x-19,96-v,38,58,1)
            for i in range(3):
                box(x-17+i*3,93-v+i*3,34-i*6,3,4)
            box(x-12,102-v,24,52,0 if self.enemies[-1][2] else 7)
            for k in (-1,1):
                box(x+k*16,98-v,3,56,5)
        for i,(x,y) in enumerate(GEMS):
            if not (self.gems & (1<<i)) and -8<=x-c<=328:
                mark(live,x-6-c,y-5-v,12,13)
                screen.blit(gem,x-6-c,y-5-v+abs((t//3)%6-3),0)
        if not self.wing and c>FEATHER-345:
            mark(live,FEATHER-c-12,378-v,24,25)
            screen.blit(wing,FEATHER-c-12,378-v+abs((t//2)%10-5),0)
        for i,e in enumerate(self.enemies):
            y = (bat_y(i,t) if i in BATS else PATROLS[i][2])-v
            x = mix(self.prev_e[i],e[0],q)-c
            if not e[2] or x<-32 or x>352 or y<0 or y>284:
                continue
            boss = i==len(PATROLS)-1
            if boss:
                mark(live,x-29,y-63,58,64)
            elif i in ARCHERS:
                mark(live,x-18,y-40,36,41)
            else:
                mark(live,x-14,y-25,28,26)
            if e[3]<6 or e[3]==7:
                scale = 2 if boss else 1
                if i in BATS:
                    screen.blit(bats[(t//3)%2],x-14,y-18,0)
                elif i in ARCHERS:
                    screen.blit(archers[int(e[1]<0)],x-16,y-28,0)
                    if phase_of(i,t)<12:
                        screen.text("!",x-4,y-40,7)
                else:
                    screen.blit(crabs[int(boss)*2+(t//5)%2],x-14*scale,y-20*scale,0)
            if boss:
                box(x-29,y-51,58,6,0)
                box(x-28,y-50,8*e[2],4,13)
                if t%56<10:
                    screen.text("!",x-4,y-63,7)
            if e[3]>4:
                for d in (-1,1):
                    line(x,y-12,x+10*d,y-25,7)
                    line(x,y-12,x+10*d,y-4,8)
        for ax,ay,vx,ttl in self.arrows:
            x,y = ax-c,ay-v
            mark(live,x-7,y-3,15,7)
            box(x-6,y,13,2,8)
            tip = 6 if vx>0 else -6
            line(x+tip,y,x,y-3,7)
            line(x+tip,y,x,y+3,7)
    x,y = px-c,py-v
    mark(live,x-16,y-30,32,39)
    if self.dash:
        mark(live,x-49,y-23,98,23)
        for j in range(3):
            line(x-10*self.face,y-5-j*7,x-(42-j*7)*self.face,y-5-j*7,14 if j==1 else 6)
    elif self.moving and self.ground:
        mark(live,x-24,y-7,48,8)
        box(x-self.face*(17+t%5),y-3-t%4,2,2,7)
    if self.swing>=6:
        mark(live,x+10 if self.face>0 else x-34,y-25,24,20)
    if self.inv and t%4<2:
        line(x-16,y,x+15,y,7)
    if self.dash or not self.inv or t%4<3:
        pose = 2 if not self.ground else (t//3)%2 if self.moving else 0
        screen.blit(foxes[pose+(3 if self.face<0 else 0)],x-16,y-30,0)
    if self.swing>=6:
        screen.blit(blade if self.face>0 else backblade,
                    x+10 if self.face>0 else x-34,y-25,0)
    if self.wing and not self.ground and not self.extra and self.vy<0:
        for d in (-1,1):
            line(x,y,x+d*11,y+4,7)
            line(x,y+3,x+d*8,y+7,8)
    hud = (self.hp,self.hint(),self.timer>0,self.gems)
    dot = (DOORS[self.room][0] if self.room>=0 else px)*315//WIDTH
    if hud!=old_hud:
        mark(live,0,0,320,21)
        old_hud = hud
    if dot!=old_dot:
        mark(live,min(dot,old_dot),19,abs(dot-old_dot)+5,2)
        old_dot = dot
    box(0,0,320,21,0)
    for i in range(self.hp):
        screen.blit(heart,6+i*16,4,0)
    text(hud[1],6,7 if self.timer else 15)
    screen.blit(gem,269,5,0)
    screen.text("%d/9" % bin(self.gems).count("1"),287,6,14)
    box(0,20,320,1,3)
    box(dot,19,5,2,7)
    sent = display(self.first or palette_changed,moved)
    self.first = False
    return sent


def title(won=False, count=0, saved=False):
    scene(1 if won else 0,-1)
    land(0,320,202,True)
    shrine(45,202,True)
    screen.blit(foxes[0],109,172,0)
    screen.blit(crabs[2],218,162,0)
    text("EMBER VALE",39,0,3)
    text("EMBER VALE",36,7,3)
    box(48 if won else 86,70,224 if won else 148,18,0)
    text("DAWN RESTORED   %d/9 STARS" % count if won else "2.1 LITE",75,6)
    box(57,111,206,34,0)
    box(58,112,204,1,6)
    box(58,143,204,1,6)
    text("FIRE: RETRY" if won else "FIRE: LOAD" if saved else "FIRE: START",120,15,2)
    text("HOLD JUMP + FIRE: NEW GAME" if saved else "HOLD LEFT + RIGHT FOR MAP",220,6)
    display()



def show_map(game, sound=None):
    """Схема рисуется один раз при открытии. Координаты совпадают с уровнем."""
    screen.fill(0)
    text("EMBER VALE   /   MAP",9,7)
    for i in range(3):
        x = 7+i*102
        box(x,28,100,131,1)
        box(x,28,100,2,(6,8,12)[i])
        name = REGIONS[i] if game.seen & (1<<i) else "???"
        screen.text(name,x+(100-8*len(name))//2,36,15 if i==game.zone else 5)
        if game.rooms & (1<<i):
            box(x+46,50,8,4,7)
    for a,b,y in PLATFORMS:
        x = 7+a*306//WIDTH
        yy = 55+y*95//HEIGHT
        box(x,yy,max(1,(b-a)*306//WIDTH),3,5 if y==416 else 4)
    for x,y in SHRINES:
        box(6+x*306//WIDTH,51+y*95//HEIGHT,3,4,7 if game.spawn==(x,y) else 6)
    for i,(x,y) in enumerate(GEMS):
        if game.seen & (1<<(x//1280)) and not game.gems & (1<<i):
            box(6+x*306//WIDTH,54+y*95//HEIGHT,2,2,14)
    for i,(x,y) in enumerate(DOORS):
        if game.rooms & (1<<i):
            box(5+x*306//WIDTH,49+y*95//HEIGHT,5,5,8)
    x,y = DOORS[game.room] if game.room>=0 else (game.x,game.y)
    u,v = 7+x*306//WIDTH,55+y*95//HEIGHT
    if not game.wing:
        dest = FEATHER,416
    elif x>1995 or y>320:
        dest = TOWER,320
    else:
        dest = 45,154
    screen.text("*",3+dest[0]*306//WIDTH,45+dest[1]*95//HEIGHT,7)
    for i in range(5):
        box(u-4+i,v-7+i,9-2*i,1,13)
    text("PINK: YOU   * GOAL   RELICS %d/3"%bin(game.rooms).count("1"),166,15)
    text("STARS %d/9   FEATHER %s"%(bin(game.gems).count("1"),"YES" if game.wing else "NO"),182,14)
    if sound is None:
        text("DOUBLE TAP LEFT / RIGHT: DASH",204,6)
    else:
        text("SOUND " + sound + ("   F2: TOGGLE" if PC else "   JUMP: TOGGLE"),204,6)
    text("M / ENTER TO RESUME" if PC else "FIRE TO RESUME",222,7)
    display()
