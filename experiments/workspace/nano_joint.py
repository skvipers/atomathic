"""R727. One bit from a Russian limit question, one private bit at Rust."""
import argparse
import gc
import json
from itertools import permutations
from pathlib import Path

import numpy as np

from . import nano_letter as letter

expr = letter.d.expr
RESULT = expr.base.TRIALS / "nano_joint.json"
# Each family has both possible orders, without changing the question.
FAMILIES = (
    ("Расход {x}. Лимит {y}.", "Лимит {y}. Расход {x}.", "Расход превысил лимит?"),
    ("В очереди {x} задач. Максимум {y}.", "Максимум {y}. В очереди {x} задач.", "Задач слишком много?"),
    ("Вес груза {x} кг. Разрешено {y} кг.", "Разрешено {y} кг. Вес груза {x} кг.", "Есть перевес?"),
    ("Нужно {x} мест. Свободно {y}.", "Свободно {y}. Нужно {x} мест.", "Мест не хватит?"),
    ("Файл занимает {x} МБ. Квота {y} МБ.", "Квота {y} МБ. Файл занимает {x} МБ.", "Квота превышена?"),
    ("В пути {x} минут. Отведено {y} минут.", "Отведено {y} минут. В пути {x} минут.", "Мы опоздали?"),
    ("Цена {x} монет. В кошельке {y}.", "В кошельке {y}. Цена {x} монет.", "Денег недостаточно?"),
    ("Пришло {x} человек. Вместимость зала {y}.", "Вместимость зала {y}. Пришло {x} человек.", "Людей больше, чем мест?"),
)
SPLITS = ("train", "numbers", "stories", "both")
SUFFIX = " Ответь 1, если да, и 0, если нет."


def cases(split):
    new_stories, new_numbers = divmod(SPLITS.index(split), 2)
    values = range(10+new_numbers, 26, 2)
    for k in range(4*new_stories, 4*new_stories+4):
        for x,y in permutations(values, 2):
            for order in range(2):
                prompt = FAMILIES[k][order].format(x=x,y=y)+" "+FAMILIES[k][2]+SUFFIX
                yield k,x,y,order,prompt


def source(cache, prompts):
    import torch
    from nano_coder.gpt import norm
    model,tok = expr.load(cache, "omi")
    digits = [tok.encode(str(i)) for i in range(2)]
    if not all(len(t)==1 for t in digits):
        raise ValueError("Single digit tokens required")
    ids = [t[0] for t in digits]
    pre = [tok.get_bos_token_id(), tok.encode_special("<|user_start|>")]
    post = [tok.encode_special("<|user_end|>"), tok.encode_special("<|assistant_start|>")]
    seqs = [pre+tok.encode(s)+post for s in prompts]
    hidden, scores = [], []
    with torch.inference_mode():
        for i in range(0,len(seqs),16):
            tokens,pos = expr.pad(seqs[i:i+16])
            h,_ = model(tokens,return_streams=True)
            last = h[torch.arange(len(tokens),device=tokens.device),pos]
            hidden.append(last.float().cpu().numpy())
            scores.append(model.lm_head(norm(last))[:,ids].float().cpu().numpy())
    return np.concatenate(hidden).astype(float), np.concatenate(scores)


def receiver(cache):
    model,tok = expr.load(cache, "large")
    v = np.array(json.loads(letter.RESULT.read_bytes())["vectors"],dtype=np.float32)
    signals = letter.signals(v,letter.CODES)
    def without(j):
        muted = v.copy()
        muted[j] = 0
        return letter.signals(muted,letter.CODES)
    return {name:letter.receive(model,tok,w) for name,w in
            (("full",signals),("silence",without(2)),("no_local",without(3)))}


def classify(features, train_y):
    x = expr.base.normalize(features)
    n = len(train_y)
    return (expr.base.mapping(x[:n],x) @ train_y >= .5).astype(int)


def run(cache):
    rows = [r for s in SPLITS for r in cases(s)]
    prompts = [r[-1] for r in rows]
    y = np.array([int(x>limit) for _,x,limit,_,_ in cases("train")])
    h,scores = source(cache,prompts)
    gc.collect()
    import torch
    torch.cuda.empty_cache()
    bits = dict(hidden=classify(h,y), text=classify(expr.base.text_vectors(prompts),y),
                digit=scores.argmax(axis=1))
    print("sender", {k: v.reshape(4,-1).sum(axis=1) for k,v in bits.items()}, flush=True)
    return dict(receiver=receiver(cache),
                sent={s:{k:v.reshape(4,-1)[i].tolist() for k,v in bits.items()}
                      for i,s in enumerate(SPLITS)})


def channels(data, split):
    sent = data["sent"][split]
    y = [int(x>limit) for _,x,limit,_,_ in cases(split)]
    yield "oracle","full",y
    for name,bits in sent.items():
        yield name,"full",bits
    # Keep story and order fixed. Permute questions before crossing local modes.
    shuffled = np.array(sent["hidden"]).reshape(4,56,2).copy()
    rng = np.random.default_rng(727)
    for group in shuffled:
        group[:] = group[rng.permutation(len(group))]
    yield "shuffle","full",shuffled.ravel().tolist()
    yield "flip","full",[1-b for b in sent["hidden"]]
    yield "silence","silence",sent["hidden"]
    yield "no_local","no_local",sent["hidden"]


def evaluate(data,split):
    labels = [int(x>limit) for _,x,limit,_,_ in cases(split)]
    out = {}
    for key,mode,bits in channels(data,split):
        bodies = [" ".join(letter.d.stop.words(s)) for s in data["receiver"][mode]]
        table = [letter.ALPHABET.index(s) if s in letter.ALPHABET else -1 for s in bodies]
        good = invalid = 0
        passed = []
        for b,y in zip(bits,labels,strict=True):
            count = 0
            for opening in range(4):
                for local in range(2):
                    answer = table[4*opening+2*b+local]
                    invalid += int(answer<0)
                    count += int(answer==2*opening+(y^local))
            good += count
            passed.append(count==8)
        out[key] = dict(correct=good,total=len(labels)*8,invalid=invalid,
                        complete=sum(passed),both_orders=sum(a and b for a,b in zip(passed[::2],passed[1::2])))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    if args.save and not args.cache:
        p.error("--save requires --cache")
    result = run(args.cache) if args.cache else json.loads(RESULT.read_bytes())
    if args.save:
        RESULT.write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf-8")
    for split in SPLITS:
        print(split)
        for key,row in evaluate(result,split).items():
            print(key,*row.values())
