"""One local intervention in the two indistinguishable histories of R45."""
import json

from experiments.paths import TRIALS
from experiments.observers import causal
from experiments.observers import causes
from experiments.observers import chaos
from experiments.observers.common import address

ACTIONS = ("pass", "hold", "reflect")
WORLDS = ("law", "move")
# R30 covers all triples with scattering. Without scattering use 42 for this pair.
MAX_ROUNDS = 74152


def samples_after(ports, initial, scatter, prefix, action):
    """Overrides one departure, then resumes at the next queue slot."""
    state = initial.copy()
    for i, (u, v, w, hit) in enumerate(prefix):
        slot = i % len(state)
        if state[slot] != (u,v):
            raise AssertionError("Invalid history")
        if i == len(prefix)-1:
            if v != 0:
                raise AssertionError("Intervention outside node 1")
            if action == "hold":
                w = v  # playback marker only. Keep the actual incoming edge.
            elif action == "reflect":
                w = u
            prefix[i] = (u,v,w,hit)
        if w != v:
            state[slot] = (v,w)
    cursor = len(prefix) % len(state)
    state = state[cursor:] + state[:cursor]
    logs, period, _, cycle, _ = chaos.simulate(ports,state,MAX_ROUNDS,scatter)
    if not period or not cycle[0]:
        raise AssertionError("Expected a complete cycle with local departures")
    word = logs[0][:cycle[0]]
    length = chaos.local_period(word,len(word))
    return dict(state=initial, scatter=scatter, after=state, prefix=prefix,
                period=period, word=causes.text(word[:length]))


def periodic_difference(a, b):
    """Two primitive periods starting at the same local origin."""
    if a == b:
        return None
    # If two periodic streams agree for p+q positions, the first period
    # is also a period of the second stream, hence agreement is permanent.
    for i in range(len(a)+len(b)):
        if a[i % len(a)] != b[i % len(b)]:
            return i+1
    raise AssertionError("Periods not primitive")


def experiment(action="reflect", event=2):
    if action not in ACTIONS or type(event) is not int or not 1 <= event <= 4:
        raise ValueError("Выберите действие и один из четырёх выходов.")
    ports = causal.run(27,0,"queue")["portOrder"]
    branches = causes.interventions(ports,causes.EXAMPLES["move"],True)
    proof = causes.certificate(ports,branches,"move",0)
    if proof["firstTrafficDifference"] is not None:
        raise AssertionError("The pair is already distinguishable")
    times = [i+1 for i,item in enumerate(proof["local"][0]) if item and item[0]=="out"]
    trigger = times[event-1]
    samples = {}
    for key in WORLDS:
        initial,scatter = branches[key]
        prefix = proof["paths"][key][:trigger]
        samples[key] = samples_after(ports,initial,scatter,prefix,action)
    first = periodic_difference(*(samples[k]["word"] for k in WORLDS))
    # Collect a short replay, extending it until the differing local bit
    # has actually occurred in both worlds. Never infer equality from a cutoff.
    steps = 126
    while True:
        traffic = []
        for sample in samples.values():
            path = chaos.simulate(ports,sample["after"],(steps+2)//3,
                                  sample["scatter"],steps)[2]
            sample["times"] = [i+1 for i,(_,v,_,_) in enumerate(path) if v==0]
            sample["path"] = sample["prefix"] + path
            traffic.append(causes.traffic(path,3,False,0))
        timed = causes.difference(*traffic)
        complete = steps >= 3*sum(s["period"] for s in samples.values())
        if (timed or complete) and min(len(s["times"]) for s in samples.values()) >= max(first or 0,12):
            break
        steps *= 2
    for sample in samples.values():
        del sample["prefix"]
        size = max(first or 0,12)
        sample["bits"] = (sample["word"]*size)[:size]
        sample["answerAt"] = sample["times"][first-1] if first else None
    cells = [[2*k,t] for k,t in (address(v,3) for v in range(27))]
    return dict(size=27,node=1,ports=ports,cells=cells,action=action,event=event,
                trigger=trigger,times=times,first=first,timed=timed,samples=samples)


def trials():
    rows = []
    for action in ACTIONS:
        for event in range(1,5):
            data = experiment(action,event)
            rows.append({**{k:data[k] for k in ("action","event","trigger","first","timed")},
                         **{key:{f:data["samples"][key][f] for f in ("period","bits","answerAt")}
                            for key in WORLDS}})
    return rows


if __name__ == "__main__":
    (TRIALS / 'active_trials.json').write_text(
        json.dumps(trials(),indent=2)+"\n", encoding="utf-8")
