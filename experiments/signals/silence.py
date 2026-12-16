"""R454–455. Compact exact families for the silence experiment in the lab."""
from functools import lru_cache

from experiments.signals.length_probe import PROBE, FAST
from experiments.signals.probe_catalog import INTERIOR, QUICK
from experiments.signals.read_family import SILENT, derive

COMMANDS = dict(silent=SILENT, single=PROBE, inside=INTERIOR, quick=QUICK,
                divide='00011', first=FAST)


@lru_cache(maxsize=12)
def build(word):
    return derive(word, budget=96)


def experiment(m=2, preset='silent', word=None):
    if type(m) is not int or not 1 <= m <= 10**6:
        raise ValueError('Нужно целое число от 1 до 1 000 000 M.')
    if type(preset) is not str or preset not in (*COMMANDS, 'custom'):
        raise ValueError('Выберите один из опытов или свой запрос.')
    if preset == 'custom':
        if type(word) is not str or len(word) > 160 or set(word)-set('01'):
            raise ValueError('Введите до 160 нулей и единиц.')
    else:
        if word is not None:
            raise ValueError('Для редактирования выберите свой запрос.')
        word = COMMANDS[preset]
    family = build(word)
    if family is None:
        raise ValueError('За 96 периодов формулу вывести не удалось. Свойства запроса пока неизвестны.')
    result = family.result(m)
    modes = ('first', 'last', 'full', 'online')
    return dict(word=word, m=m, preset=preset, pulses=word.count('1'),
                known=family.known_after(m), response=result.response, molecules=result.molecules,
                units=result.units, kind=family.form['kind'], common=family.form['early'],
                small=[item.response for item, _ in family.small.values()],
                rays=[dict(start=r.start, late=r.late) for r in family.rays],
                verdicts={mode:family.verdict(mode) for mode in modes})
