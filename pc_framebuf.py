"""Pygame implementation of the indexed drawing operations used by ev2_video.
Pixel coordinates are always in the 320x240 game space. No SPI emulation.
"""
import pygame as pg

GS4_HMSB, RGB565 = 1, 2
# Small, fixed-width pixel lettering. Each pair is one horizontal row.
FONT = {
    "A":"0e11111f111111","B":"1e11111e11111e","C":"0f10101010100f",
    "D":"1e11111111111e","E":"1f10101e10101f","F":"1f10101e101010",
    "G":"0f10101711110f","H":"1111111f111111","I":"0e04040404040e",
    "J":"0702020202120c","K":"11121418141211","L":"1010101010101f",
    "M":"111b1515111111","N":"11191515131111","O":"0e11111111110e",
    "P":"1e11111e101010","Q":"0e11111115120d","R":"1e11111e141211",
    "S":"0f10100e01011e","T":"1f040404040404","U":"1111111111110e",
    "V":"111111110a0a04","W":"1111111515150a","X":"11110a040a1111",
    "Y":"11110a04040404","Z":"1f01020408101f",
    "0":"0e11131519110e","1":"040c040404040e","2":"0e11010204081f",
    "3":"1e01010e01011e","4":"02060a121f0202","5":"1f10101e01011e",
    "6":"0610101e11110e","7":"1f010204080808","8":"0e11110e11110e",
    "9":"0e11110f01020c",":":"00040000000400","/":"01010204081010",
    ".":"00000000000606","-":"0000001f000000","+":"0004041f040400",
    "<":"01020408040201",">":"10080402040810","!":"04040404040004",
    "?":"0e110102040004","^":"040a1100000000","*":"00150e1f0e1500",
    "[":"0e08080808080e","]":"0e02020202020e","|":"04040404040404",
    " ":"00000000000000","=":"00001f001f0000",",":"00000000060408"
}
PIXELS = {k: [(x,y) for y,r in enumerate(bytes.fromhex(rows))
              for x in range(5) if r & (16>>x)] for k,rows in FONT.items()}
GREY = [(n,n,n) for n in range(256)]
FONT_CACHE = {}


def indexed(w,h):
    surface = pg.Surface((w,h), depth=8)
    surface.set_palette(GREY)
    return surface


def glyph(ch, ink):
    key = (ch,ink)
    if key not in FONT_CACHE:
        surface = indexed(6,8)
        surface.fill(255)
        for xy in PIXELS.get(ch,PIXELS["?"]):
            surface.set_at(xy,ink)
        surface.set_colorkey(255)
        FONT_CACHE[key] = surface
    return FONT_CACHE[key]


class FrameBuffer:
    def __init__(self, data, w, h, fmt):
        self.surface = indexed(w,h)
        self.words = {} if fmt==RGB565 else None

    def fill(self,color):
        self.surface.fill(color)

    def fill_rect(self,x,y,w,h,color):
        self.surface.fill(color,(x,y,w,h))

    def pixel(self,x,y,color=None):
        if self.words is not None:
            if color is None:
                return self.words.get((x,y),0)
            self.words[x,y] = color
        elif color is None:
            return self.surface.get_at_mapped((x,y))
        else:
            self.surface.set_at((x,y),color)

    def line(self,x,y,x2,y2,color):
        pg.draw.line(self.surface,color,(x,y),(x2,y2))

    def text(self,message,x,y,color):
        for i,ch in enumerate(message):
            if ch!=' ':
                self.surface.blit(glyph(ch,color),(x+1+i*8,y))

    def blit(self,other,x,y,key=-1):
        other.surface.set_colorkey(None if key<0 else key)
        self.surface.blit(other.surface,(x,y))


def rgb_palette(colors):
    # Quantize the same way as RGB565 on the actual LCD.
    return [((c>>16)&248,(c>>8)&252,c&248) for c in colors]
