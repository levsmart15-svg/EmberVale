"""python check.py — тесты игровой логики на компьютере, без оборудования."""
import tempfile
from pathlib import Path
import ev2_save
from ev2_game import Vale, DOORS, FEATHER, TOWER


def press(g,n=1,d=0,j=False,f=False):
    for i in range(n):
        g.step(d<0,d>0,j and i==0,f)


def check():
    g = Vale()
    press(g,1,1)
    press(g)
    start = g.x
    press(g,5,1)
    assert g.x-start==55
    g.warp(TOWER,416)
    press(g,10,0,True)
    press(g,21,0,True)
    assert g.y==416
    g.warp(FEATHER,416)
    press(g)
    assert g.wing
    g.warp(TOWER,416)
    press(g,10,0,True)
    press(g,21,0,True)
    assert g.y==320
    for i,door in enumerate(DOORS):
        g.warp(*door)
        press(g,1,0,True)
        assert g.room==i
        press(g,6,-1)
        assert g.room==-1
    with tempfile.TemporaryDirectory() as d:
        ev2_save.SLOTS = (d+'/a',d+'/b')
        log = ev2_save.Journal()
        first = Vale().state()
        assert log.write(first) and log.write(first) and log.seq==1
        assert log.write(g.state())
        assert ev2_save.Journal().state==g.state()
        Path(ev2_save.SLOTS[0]).write_bytes(b'EV2,2')
        assert ev2_save.Journal().state==first
    print("OK: dash, tower, feather, three doors, saves and recovery")


if __name__ == '__main__':
    check()
