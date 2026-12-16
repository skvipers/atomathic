"""Shared checks on independently reconstructed horizontal slices."""
from experiments.matter import collective as co


def free_row(i, j, h=0, drift=0, epoch=0):
    """Horizontal slice at half-step h of a free pair at distance four."""
    row = {}
    for offset in range(9):
        v = drift + offset
        u = h - v
        word = co.pair((i+u-epoch) % 6, 4, (j+u-epoch) % 6).ljust(9, '0')
        signal = 0
        for c in word[:offset]:
            signal = co.rb.RULE[3*int(c)+signal][0]
        x = h - 2*v
        if signal:
            row[x+1] = signal
        if word[offset] != '0':
            row[x] = int(word[offset])
    return row


def slots(bits):
    return [i for i, c in enumerate(bits) if c == '1']
