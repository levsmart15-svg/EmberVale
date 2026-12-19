"""Логика игры. Не зависит от дисплея и работает в обычном Python."""
from ev2_world import *


def clamp(n,a,b):
    return min(max(n,a),b)


def bat_y(i,t):
    return PATROLS[i][2]-10-abs((t+11*i)%52-26)*2


def phase_of(i,t):
    return (t+13*i)%70


class Vale:
    def __init__(self,state=None):
        spawn,wing,self.gems,self.rooms,dead,self.seen,won = state or (0,0,0,0,0,1,0)
        self.spawn = SHRINES[spawn]
        self.x,self.y = self.spawn
        self.face = -1 if wing else 1
        self.vy = self.tick = self.inv = self.swing = 0
        self.ground,self.wing,self.extra = True,bool(wing),bool(wing)
        self.grace,self.moving = 2,False
        self.cx = clamp(self.x-160,0,WIDTH-320)
        self.cy = clamp(self.y-166,0,HEIGHT-240)
        self.fx = 0
        self.hp = 4
        self.enemies = [[(a+b)//2,-1,0 if dead&(1<<i) else hp,0]
                        for i,(a,b,y,hp) in enumerate(PATROLS)]
        self.arrows = []
        self.notice,self.timer = "",0
        self.win = False
        self.room = -1
        self.dash = self.cool = self.last_dx = self.tap = self.tap_t = 0
        self.zone = self.x//1280
        self.dirty = False
        self.first = True
        self.prev_e = [e[0] for e in self.enemies]
        self.remember()

    def state(self):
        dead = 0
        for i,e in enumerate(self.enemies):
            if not e[2]:
                dead |= 1<<i
        return (SHRINES.index(self.spawn),int(self.wing),self.gems,self.rooms,
                dead,self.seen,int(self.win))

    def remember(self):
        self.prev_x,self.prev_y = self.x,self.y
        self.prev_c,self.prev_v = self.cx,self.cy
        for i,e in enumerate(self.enemies):
            self.prev_e[i] = e[0]

    def sound(self, event):
        if event > self.fx:
            self.fx = event

    def say(self,msg,t=36):
        self.notice,self.timer = msg,t

    def warp(self,x,y):
        self.x,self.y = x,y
        self.ground,self.extra = True,self.wing
        self.inv,self.grace = 36,2
        self.vy = self.tap = self.dash = self.swing = 0
        self.arrows.clear()
        self.cx = 0 if self.room>=0 else clamp(x-160,0,WIDTH-320)
        self.cy = 0 if self.room>=0 else clamp(y-166,0,HEIGHT-240)
        self.first = True
        self.remember()

    def hurt(self,fall=False):
        if self.inv and not fall:
            return
        self.hp -= 1
        self.sound(HURT_FX)
        self.inv = 34
        if fall or not self.hp:
            self.warp(*self.spawn)
            if not self.hp:
                self.hp = 4
                self.say("BACK AT SHRINE")
            else:
                self.say("WATCH THE GAP",20)
        else:
            self.vy,self.ground = -5,False

    def checkpoint(self,x,y):
        if self.spawn != (x,y):
            self.spawn,self.hp = (x,y),4
            self.dirty = True
            self.say("SHRINE / HP FULL",22)
            self.sound(SHRINE_FX)

    def door(self):
        if self.room<0 and self.ground:
            for i,(x,y) in enumerate(DOORS):
                if self.y==y and abs(self.x-x)<=17:
                    return i
        return -1

    def move(self,dx,jump,fire):
        self.moving = dx!=0
        self.cool = max(0,self.cool-1)
        self.tap_t = max(0,self.tap_t-1)
        if dx and dx!=self.last_dx and not self.dash:
            self.face = dx
            if self.tap==dx and self.tap_t and not self.cool:
                self.dash,self.cool,self.tap = 5,19,0
                self.sound(DASH_FX)
                self.inv = max(self.inv,6)
            else:
                self.tap,self.tap_t = dx,6
        self.last_dx = dx
        if self.dash:
            self.x += self.face*11
            self.dash -= 1
        elif dx:
            self.face = dx
            self.x += dx*4
        self.x = clamp(self.x,12,308 if self.room>=0 else WIDTH-12)
        if fire and not self.swing:
            self.swing = 9
            self.sound(BLADE_FX)
        if jump:
            if self.ground or self.grace:
                self.vy,self.grace = -10,0
                self.sound(JUMP_FX)
            elif self.extra:
                self.vy,self.extra = -10,False
                self.sound(WING_FX)
        target = self.y+self.vy
        self.ground = False
        if self.vy>=0:
            for a,b,y in (ROOMS[self.room] if self.room>=0 else PLATFORMS):
                if a-3<=self.x<=b+3 and self.y<=y<=target:
                    self.ground,target = True,y
        self.y = max(51,target)
        if self.ground:
            self.vy,self.grace,self.extra = 0,2,self.wing
        else:
            self.grace = max(0,self.grace-1)
            self.vy = min(13,self.vy+1)

    def fight(self):
        for i,e in enumerate(self.enemies):
            a,b,y,life = PATROLS[i]
            if not e[2] or abs(e[0]-self.x)>265 or abs(y-self.y)>218:
                continue
            boss = life==BOSS_HP
            e[3] = max(0,e[3]-1)
            phase = self.tick%56
            speed = 1
            if boss:
                if phase==10:
                    e[1] = 1 if self.x>e[0] else -1
                speed = 0 if phase<10 else 5 if phase<30 else 1
            elif i in BATS:
                speed,y = 2,bat_y(i,self.tick)
            elif i in ARCHERS:
                speed = 0
                e[1] = 1 if self.x>e[0] else -1
                if phase_of(i,self.tick)==12 and abs(self.y-y)<50 and not e[3]:
                    self.arrows.append([e[0],y-14,5*e[1],48])
            if e[3]<4:
                e[0] += speed*e[1]
            if e[0]<=a or e[0]>=b:
                e[0] = clamp(e[0],a,b)
                e[1] = 1 if e[0]==a else -1
            dist = e[0]-self.x
            r = 23 if boss else 11
            if (self.swing>=6 and not e[3] and -r<=dist*self.face<=r+34
                    and y-(40 if boss else 20)-8<=self.y<=y+25):
                e[2] -= 1
                self.sound(HIT_FX if e[2] else THEME_FX if boss else KILL_FX)
                e[3] = 8
                e[0] = clamp(e[0]+self.face*8,a,b)
                if boss and not e[2]:
                    self.dirty = True
                    self.say("GATE OPEN  <  LEFT",45)
            elif (abs(dist)<r+6 and y-(37 if boss else 18)<self.y<y+26
                  and not e[3] and not self.inv):
                self.hurt()
        for i in range(len(self.arrows)-1,-1,-1):
            arrow = self.arrows[i]
            arrow[0] += arrow[2]
            arrow[3] -= 1
            dx = arrow[0]-self.x
            close = self.y-26<=arrow[1]<self.y
            if close and self.swing>=6 and 0<=dx*self.face<=36:
                self.sound(PARRY_FX)
                self.arrows.pop(i)
            elif not arrow[3]:
                self.arrows.pop(i)
            elif close and abs(dx)<12:
                self.arrows.pop(i)
                self.hurt()
                break

    def step(self,left,right,jump,fire):
        self.fx = 0
        self.remember()
        self.tick = (self.tick+1)%12000
        self.timer = max(0,self.timer-1)
        self.inv = max(0,self.inv-1)
        self.swing = max(0,self.swing-1)
        dx = int(right)-int(left)
        if jump and not dx and self.door()>=0:
            self.room = self.door()
            self.warp(38,210)
            self.say("SECRET / < EXIT",22)
            self.sound(SHRINE_FX)
            return
        self.move(dx,jump,fire)
        if self.room>=0:
            x,y = RELICS[self.room]
            bit = 1<<self.room
            if not self.rooms & bit and abs(x-self.x)<16 and abs(y-self.y+16)<19:
                self.rooms |= bit
                self.hp,self.dirty = 4,True
                self.say("RELIC!  < EXIT",30)
                self.sound(THEME_FX)
            if self.x<=18:
                d = self.room
                self.room = -1
                self.warp(*DOORS[d])
                self.timer = 0
            return
        if self.y>HEIGHT+12:
            self.hurt(True)
        zone = self.x//1280
        if self.zone!=zone:
            self.zone = zone
            self.say(REGIONS[zone],23)
            if not self.seen & (1<<zone):
                self.seen |= 1<<zone
                self.dirty = True
        if self.ground:
            for x,y in SHRINES:
                close = 322<=self.x<=389 if x==361 else abs(self.x-x)<20
                if close and self.y==y and (x!=FEATHER or self.wing):
                    self.checkpoint(x,y)
        if not self.wing and abs(self.x-FEATHER)<22 and self.y>=366:
            self.wing,self.extra = True,True
            self.checkpoint(FEATHER,416)
            self.say("FEATHER! JUMP TWICE",42)
            self.sound(THEME_FX)
        for i,(x,y) in enumerate(GEMS):
            if not self.gems & (1<<i) and abs(self.x-x)<15 and abs(self.y-16-y)<21:
                self.gems |= 1<<i
                self.hp = min(4,self.hp+1)
                self.dirty = True
                self.say("STAR FOUND",16)
                self.sound(STAR_FX)
        self.fight()
        if self.x<67 and self.y<=154 and self.wing and not self.enemies[-1][2]:
            self.win = self.dirty = True
            self.sound(THEME_FX)
        self.cx = clamp(self.cx,self.x-181,self.x-139)
        self.cx = clamp(self.cx,0,WIDTH-320)
        dest = clamp(self.y-166,0,HEIGHT-240)
        if self.ground or self.y-self.cy<93 or self.y-self.cy>194:
            self.cy += clamp(dest-self.cy,-7,7)
        self.cy = clamp(self.cy,0,HEIGHT-240)

    def hint(self):
        if self.room>=0:
            if self.timer:
                return self.notice
            return "< EXIT   /   FOUND" if self.rooms & (1<<self.room) else "< EXIT   /   RELIC"
        if self.door()>=0:
            return "STAND + JUMP: DOOR"
        if self.timer:
            return self.notice
        if not self.wing:
            return "FIND FEATHER  >"
        if self.y>320 or self.x>1995 or (self.x<1845 and self.y>280):
            if self.x>1995:
                return "<  TO TOWER"
            if self.x<1845:
                return "TO TOWER  >"
            return "JUMP TWICE  ^"
        if self.x>392:
            return "<  SKY ROAD"
        return "BREAK THE GUARD" if self.enemies[-1][2] else "<  ENTER GATE"
