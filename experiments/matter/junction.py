"""A three-port turn, a free channel and a delayed three-state readout."""
from itertools import product

from experiments.matter import catalyst
from experiments.matter import inverter
from experiments.observers import packet_clock
from experiments.observers import relay

# Slot numbers refer to u - 42, where 2u+1 = x + h for a left mover.
BASE = 42
INPUT = (13, 5, 0)
MARK = 4
SUPPORT = (11, 17, 21, 25, 29)
WIRE = (26, 22, 30)
SYNC = '001100100011001011'
READ = '001111000100000100010000010001000001000100'
PROBES = (59, 69, 79, 89)
REPLY = (80, 70, 90)
MODES = ('chain', 'hold', 'no_node', 'no_memory', 'node', 'empty')


def graph_turn(port,hit):
    """Reference only. The network never enters the tape simulation."""
    graph = relay.network(9)
    neighbors = graph[1]
    arrival = neighbors[port]
    return neighbors.index(packet_clock.turn(graph,arrival,1,hit))


def packet(port,hit):
    positions = set(SUPPORT)
    if port is not None:
        positions.add(INPUT[port])
    if hit:
        positions.add(MARK)
    return positions


def search_ports():
    """Identify all clean individual port timings for this support and marker."""
    table = {}
    for j in sorted(set(range(22))-set(SUPPORT)-{MARK}):
        outcomes = []
        for hit in (False,True):
            state,out = inverter.feed('202',packet(None,hit)|{j},31)
            if (len(out)!=1 or out[0]<22 or state.lstrip('0') not in inverter.CYCLE):
                break
            outcomes.append(out[0])
        else:
            if outcomes[0]!=outcomes[1]:
                table[j]=tuple(outcomes)
    return table


def memory_response(port,probes=PROBES):
    """Replay the channel alone, with an independently assembled left M."""
    return inverter.feed('21',{WIRE[port],*probes},106)


def inputs(port,hit,wait,mode):
    positions = packet(None if mode=='empty' else port,hit)
    if mode not in ('node','empty'):
        positions.update(31+i for i,b in enumerate(SYNC) if b=='1')
        if mode!='hold':
            positions.update(49+6*wait+i for i,b in enumerate(READ) if b=='1')
    return positions


def tape(port,hit,wait,mode,distance=56):
    occupied = {distance+29+2*i for i in inputs(port,hit,wait,mode)}
    if mode!='no_node':
        occupied.update((distance,distance+9))
    if mode not in ('no_memory','node','empty'):
        occupied.update((0,9))
    return ''.join('1' if x in occupied else '0' for x in range(max(occupied)+1))


def measure(rows,v,first,last,base=BASE):
    """Read left inputs to an active pair on a cut of constant v."""
    return [j for j in range(first,last+1)
            if rows[base+j+v].get(base+j-v+1)==1]


def decode(events,slots):
    return slots.index(events[0]) if len(events)==1 and events[0] in slots else None


def experiment(port=0,hit=False,wait=0,mode='chain',distance=56):
    if (type(port)!=int or not 0<=port<3 or type(hit)!=bool
            or type(wait)!=int or not 0<=wait<=16 or mode not in MODES
            or type(distance)!=int or distance not in range(56,81,2)):
        raise ValueError('Проверьте порт, режим и длительность паузы.')
    short = mode in ('node','empty')
    delay = 0 if short else 6*wait
    base = 14+distance//2
    end = base+(44 if short else 106+delay)
    seed = tape(port,hit,wait,mode,distance)
    rows = list(inverter.frames(seed,end))
    wire = measure(rows,-2,0,30,base)
    sent = decode(wire,WIRE)
    probes = [] if short else measure(rows,-2,31,90+delay,base)
    reply = [] if short else measure(rows,14,0,90+delay,base)
    marks = [s+delay for s in REPLY]
    received = decode(reply,marks)
    # Interface labels for empty output slots and measured signals.
    targets = WIRE if short else marks
    slots = [2*(base+s)+1-end for s in targets]
    lo = min(0,min(min(r) for r in rows))
    hi = max(max(r) for r in rows)
    cuts = wire if short else reply
    storage = base+49+delay
    stored = '' if short else ''.join(str(rows[storage].get(x,0))
                                      for x in range(storage-10,storage+1))
    return dict(code=catalyst.CODE,seed=seed,origin=lo,width=hi-lo+1,
                rows=[[[x-lo,v] for x,v in row.items()] for row in rows],
                graph=None if mode=='empty' else graph_turn(port,hit),
                sent=sent,received=received,wire=wire,probes=probes,reply=reply,
                storage=storage,stored=stored,base=base,slots=[x-lo for x in slots],
                starts=[base+s+(-2 if short else 14) for s in targets],
                outputs=[x-lo for s,x in zip(targets,slots) if s in cuts and rows[-1].get(x)==1])


if __name__=='__main__':
    print(search_ports())
    for i,b in product(range(3),(False,True)):
        r=experiment(i,b)
        print(i,b,r['graph'],r['wire'],r['stored'],r['probes'],r['reply'])
