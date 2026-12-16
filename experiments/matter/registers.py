"""R297–301. Fixed open-tape programs on a pair of phase bits."""
from itertools import product

from experiments.matter.collective import pair
from experiments.matter.copy_bit import B, E, I, J, run_pair
from experiments.matter.phase_bit import PROBE

# Names refer to source-preserving pulse blocks, not to the stored bits.
BLOCKS = {
    'A': PROBE,
    'B': B,
    'C': '000001000010010010',
    'D': '00000111110110010010',
    'E': E,
    'F': '00000110111100010010010',
    'G': '00110000010000010000000',
    'H': '0011000110010010010010010',
    'I': I,
    'J': J,
    'L': '00000110111100101000010010',
    'M': '0001011100100010010010000000',
}

PROGRAMS = {
    'assign': 'LIGEGADMH',
    'silent': 'GEGBAFLHLABD',
    'read': 'DDABIIIEJEBBJAI',
    'xor': 'EBGCDGIAJJGBAI',
    'flip': 'GCFLILHLLGFJAI',
}

# Room for two commands, including two large displacements of the source.
GAP = 192


def compile_program(op):
    return ''.join(BLOCKS[name] for name in PROGRAMS[op])


def experiment(op='assign', then=None, cut=False):
    if (not isinstance(op, str) or op not in PROGRAMS or type(cut) is not bool
            or then is not None and (not isinstance(then, str) or then not in PROGRAMS)):
        raise ValueError('Проверьте команды и состояние связи.')
    first = compile_program(op)
    inputs = first + (compile_program(then) if then else '')
    runs = []
    for a, b in product((0, 1), repeat=2):
        r = run_pair(pair(0, 4, a), pair(0, 4, b), inputs, GAP, cut=cut)
        runs.append({k: r[k] for k in ('source', 'target', 'source_bits',
                                       'target_bits', 'sent', 'output')})
    # First instant at which the receiver states for the two old values
    # become identical, including their spatial offsets.
    merges = []
    for i in (0, 2):
        x, y = runs[i]['target'], runs[i+1]['target']
        merges.append(next((t for t, (u, v) in enumerate(zip(x, y)) if u == v), None))
    return dict(gap=GAP, inputs=inputs, boundary=len(first), runs=runs, merges=merges)


if __name__ == '__main__':
    for op in PROGRAMS:
        data = experiment(op)
        print(op, len(data['inputs']), data['inputs'].count('1'), data['merges'])
        for r in data['runs']:
            a, b = r['source'][-1], r['target'][-1]
            print(' ', a.index('2'), a.lstrip('0'), b.index('2'), b.lstrip('0'),
                  [t for t, x in enumerate(r['output']) if x == '1'])
