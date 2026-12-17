"""R756–758. Random access to arrow changes and linear decoding of all state bits."""
from .nested_observer import zero_direction


def prefix_xor(delta):
    """Z[0] is the empty prefix. The first reading precedes the first step."""
    sums = bytearray([0])
    for bit in delta:
        if bit not in (0,1):
            raise ValueError("Binary readings required")
        sums.append(sums[-1] ^ bit)
    return sums


def changed(sums, number):
    """One relative address in R749 time order, assuming identical initial leaf bits."""
    if type(number) is not int or not 1 <= number < len(sums):
        raise ValueError("Reading outside the available history")
    return sums[number] ^ sums[number ^ (1 << (number.bit_length()-1))]


def arrows(delta):
    """All available changes, indexed from one. Index zero is unused."""
    out = prefix_xor(delta)
    # Descending order preserves both prefix sums until their final use.
    for t in range(len(out)-1,0,-1):
        out[t] = changed(out,t)
    return out


def mixed(delta):
    """Decode both arrow and leaf differences from 2**(D+1)-1 relative readings.

    Return directions (dummy zero at index 0), leaves in first-visit order.
    """
    effective = arrows(delta)
    size = len(effective)
    if size < 4 or size & (size-1):
        raise ValueError("Need exactly 2**(D+1)-1 readings for D >= 1")
    n = size//2
    leaves = effective[n:]
    parity = leaves
    while len(parity)>2:
        half = len(parity)//2
        parity = bytearray(parity[i]^parity[i+half] for i in range(half))
        for i,b in enumerate(parity):
            effective[half+i] ^= b
    # The root is observed directly, with no parent reading its leaf parity.
    return effective[:n],leaves


def state(history):
    """One absolute trace of known length; compare to the analytical empty start."""
    data = bytes(history)
    if len(data)<3 or (len(data)+1)&len(data):
        raise ValueError("Need exactly 2**(D+1)-1 readings for D >= 1")
    depth = (len(data)+1).bit_length()-2
    return mixed(bit ^ zero_direction(depth,t) for t,bit in enumerate(data))
