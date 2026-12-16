"""Interactive readout of the periodically repeated R398 probe.

The receiver gets only sampled bits. A second calculation exposes all 505
candidate histories for inspecting the decisions in the lab.
"""
from experiments.signals import adaptive_sample
from experiments.signals import noisy_sample
from experiments.signals import phase_sync
from experiments.signals import two_errors
from experiments.signals.pulse_budget import require

PERIOD = phase_sync.PERIOD
LIMITS = {
    'continuous': ((100, 100), (201, 201), (302, 302)),
    'fixed': ((81, 100), (181, 201), (282, 302)),
    'fast': ((63, 100),),
    'adaptive': ((43, 175), (78, 207), (107, 302)),
}


def fixed_times(errors):
    """Rotate the omitted set so the very last position can be skipped.

    Any common rotation preserves the guarantee over all unknown phases.
    The preceding full periods are kept as they are.
    """
    plan = phase_sync.fixed_plan(2*errors+1, phase=False)
    initial = PERIOD*errors
    shift = PERIOD-1-max(phase_sync.HOLES)
    return sorted(t if t < initial else initial+(t+shift) % PERIOD for t in plan)


def take(read, plan, errors):
    if plan == 'continuous':
        times = list(range(LIMITS[plan][errors][0]))
    elif plan == 'fixed':
        times = fixed_times(errors)
    elif not errors:
        return adaptive_sample.read(read, fast=plan == 'fast')
    elif errors == 1:
        return noisy_sample.read(read)
    else:
        return two_errors.read(read)
    for t in times:
        read(t)
    return None, times


def explain(times, record, errors):
    """For each hypothesis store the first 1..3 mismatches, by sample number.

    Missing entries are later than the final sample. This encodes the whole
    survivor matrix without sending over 150,000 cell states per request.
    """
    limits = []
    remaining = [0]*5
    for m, _, mask in phase_sync.rotations():
        misses = []
        for i, t in enumerate(times, 1):
            if (mask >> (t % PERIOD) & 1) != record[i-1]:
                misses.append(i)
                if len(misses) > errors:
                    break
        if len(misses) <= errors:
            remaining[m-1] += 1
        limits.append(misses)
    require(sum(v > 0 for v in remaining) == 1)
    return limits, remaining


def experiment(m=3, phase=92, errors=1, plan='adaptive', flips=None):
    if flips is None:
        flips = []
    if (type(m) is not int or not 1 <= m <= 5 or type(phase) is not int or
            not 0 <= phase < PERIOD or type(errors) is not int or not 0 <= errors <= 2 or
            type(plan) is not str or plan not in LIMITS or errors >= len(LIMITS[plan])):
        raise ValueError('Проверьте длину от 1 до 5 M, фазу от 0 до 100 и режим чтения.')
    count, end = LIMITS[plan][errors]
    if (type(flips) is not list or len(flips) > errors or
            any(type(t) is not int or not 0 <= t < end for t in flips) or
            len(set(flips)) != len(flips)):
        raise ValueError('Выберите разные моменты записи в пределах допуска.')
    signal = phase_sync.capture('basic', m, phase, end)
    observed = []
    record = []

    def read(t):
        require(not observed or t > observed[-1])
        observed.append(t)
        record.append(int(signal[t]) ^ (t in flips))
        return record[-1]

    answer, times = take(read, plan, errors)
    require(times == observed and len(times) <= count and times[-1] < end)
    limits, remaining = explain(times, record, errors)
    decoded = next(i for i, value in enumerate(remaining, 1) if value)
    require(decoded == m and (answer is None or answer == decoded))
    # A previous substitution can change the path and skip a later fault.
    active = [t for t in times if t in flips]
    methods = {k: v[errors] for k, v in LIMITS.items() if errors < len(v)}
    return dict(m=m, phase=phase, errors=errors, plan=plan, methods=methods, flips=active,
                times=times, period=PERIOD, signal=signal, record=record, limits=limits,
                remaining=remaining, decoded=decoded)
