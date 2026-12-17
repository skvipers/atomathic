"""R686. A labelled nearest-centroid reading of four attention heads."""
import argparse
import json
from pathlib import Path

import numpy as np

from . import nano_heads as heads
from .nano_streams import SCENES, base, load, prompt
from .nano_expression import pad

RESULT = base.TRIALS / "nano_dictionary.json"
CHANNEL = (0, 1, 2, 9)


def centroids(x, labels):
    return np.stack([x[labels == k].mean(axis=0) for k in range(4)])


def read(x, centers):
    return np.linalg.norm(x[:, None] - centers, axis=-1)


def capture(model, tok, rows):
    import torch
    from nano_coder.gpt import norm
    ids = [tok.encode(" "+s)[0] for s in base.OPS]
    projection = model.transformer.h[13].attn.c_proj
    signals, answers = [], []
    for i in range(0, len(rows), 16):
        t, pos = pad([prompt(tok, r, "rust") for r in rows[i:i+16]])
        index = torch.arange(len(t), device=t.device)
        def hook(_, args):
            x = args[0]
            y = x[index, pos].reshape(len(t), 20, 64)
            if shift == 0:
                signals.append(y.float().cpu().numpy())
                return None
            donor = index//4*4+(index+shift)%4
            y[:, list(CHANNEL)] = y[donor][:, list(CHANNEL)]
            x = x.clone()
            x[index, pos] = y.flatten(1)
            return (x,)
        handle = projection.register_forward_pre_hook(hook)
        try:
            responses = []
            for shift in range(4):
                h, _ = model(t, return_streams=True)
                scores = model.lm_head(norm(h[index, pos])).float()[:, ids]
                responses.append(scores.argmax(1).tolist())
            answers.extend(np.array(responses).T.tolist())
        finally:
            handle.remove()
    return np.concatenate(signals).astype(float), answers


def series(model, tok):
    groups = heads.conditions()
    groups["stories"] = list(base.tasks(SCENES))
    data = {}
    for key, rows in groups.items():
        x, responses = capture(model, tok, rows)
        if key == "discovery":
            centers = centroids(x, np.arange(len(x))%4)
        scores = read(x[:, CHANNEL].reshape(len(x), -1), centers[:, CHANNEL].reshape(4, -1))
        other = np.delete(x, CHANNEL, axis=1).reshape(len(x), -1)
        control = np.delete(centers, CHANNEL, axis=1).reshape(4, -1)
        data[key] = dict(answers=responses, distance=scores.round(6).tolist(),
                         rest=read(other, control).argmin(axis=1).tolist(),
                         fragment=x[:4, CHANNEL[0], :8].tolist())
    return data


def summary(data):
    out = {}
    for group, d in data.items():
        answer = np.array(d["answers"])
        host = answer[:, 0]
        truth = np.arange(len(host))%4
        p = np.array(d["distance"]).argmin(1)
        donor = np.stack([np.roll(host.reshape(-1, 4), -k, axis=1).ravel()
                          for k in range(1, 4)], axis=1)
        distinct = donor != host[:, None]
        out[group] = [len(p), int((p == truth).sum()), int((p == host).sum()),
                      int((np.array(d["rest"]) == truth).sum()), int((host == truth).sum()),
                      int(distinct.sum()), int((distinct & (answer[:, 1:] == donor)).sum())]
    return out


def snapshot(data, groups):
    examples = [{k: data["new"][k][i] for k in ("fragment", "distance", "answers")}
                for i in range(4)]
    rest = heads.tag([i for i in heads.HEADS if i not in CHANNEL])
    return dict(examples=examples, stats=summary(data),
                other={k: v["results"][rest][1] for k, v in groups.items() if k != "top"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.cache:
        import torch
        with torch.inference_mode():
            result = series(*load(args.cache, "large"))
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    print("cases / read intent / read choice / rest intent / native correct / conflicts / switches")
    for group, values in summary(result).items():
        print(group, *values)
    for i in range(4):
        row = result["new"]
        print(base.OPS[i], row["fragment"][i], row["distance"][i], row["answers"][i])
