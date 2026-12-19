"""Две чередующиеся записи: при обрыве питания сохраняется предыдущая."""
import os
from ev2_world import SHRINES, PATROLS, GEMS

SLOTS = ('ev2a.sav','ev2b.sav')


def read_slot(name):
    try:
        with open(name,'r') as f:
            row = f.read(128).strip().split(',')
        if len(row)!=10 or row[0]!='EV2' or row[-1]!='END':
            return None
        seq,spawn,wing,gems,rooms,dead,seen,win = [int(v) for v in row[1:-1]]
        if (seq<1 or not 0<=spawn<len(SHRINES) or wing not in (0,1)
            or not 0<=gems<1<<len(GEMS) or not 0<=rooms<8
            or not 0<=dead<1<<len(PATROLS) or not 0<=seen<8 or win not in (0,1)):
            return None
        return seq,(spawn,wing,gems,rooms,dead,seen,win)
    except (OSError,ValueError,TypeError):
        return None


class Journal:
    def __init__(self):
        self.seq,self.state = 0,None
        for name in SLOTS:
            item = read_slot(name)
            if item and item[0]>self.seq:
                self.seq,self.state = item

    def write(self,state):
        if state==self.state:
            return True
        n = self.seq+1
        name = SLOTS[n%2]
        line = 'EV2,'+','.join(str(x) for x in (n,)+state)+',END\n'
        try:
            with open(name,'w') as f:
                f.write(line)
            if hasattr(os,'sync'):
                os.sync()
            if read_slot(name)!=(n,state):
                raise OSError('verify')
        except OSError as exc:
            print('Save failed:',exc)
            return False
        self.seq,self.state = n,state
        return True
