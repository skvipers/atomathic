"""R671–675. Two Rust checkpoints and bilingual Omi, with frozen output heads."""
import argparse
import gc
import json
import os
from pathlib import Path

import numpy as np

from experiments.paths import ROOT, TRIALS
from .questions import select

RESULT = TRIALS / "nano_bridge.json"
CHECKPOINTS = {"small": ("rust_coder_s0", "d10_rust_cloud_s0_repair", 327),
               "large": ("rust_coder_467m_v2b", "d20_rust_seed_467m_v2b", 400),
               "omi": ("omi_seed_206m", "d12_omi_seed", 354)}
OPS = "+-*/"
# Four entries per row in OPS order. Hold out entire wording families.
FAMILIES = [
    ("Return the sum of a and b|Return the difference of a and b|Return the product of a and b|Return the quotient of a and b",
     "Верни сумму a и b|Верни разность a и b|Верни произведение a и b|Верни частное a и b"),
    ("Add b to a|Subtract b from a|Multiply a by b|Divide a by b",
     "Прибавь b к a|Вычти b из a|Умножь a на b|Раздели a на b"),
    ("Compute a plus b|Compute a minus b|Compute a times b|Compute a divided by b",
     "Вычисли a плюс b|Вычисли a минус b|Вычисли a умножить на b|Вычисли a разделить на b"),
    ("Perform addition|Perform subtraction|Perform multiplication|Perform division",
     "Выполни сложение|Выполни вычитание|Выполни умножение|Выполни деление"),
    ("Find the sum of the two arguments|Find the difference between the two arguments|Find the product of the two arguments|Find the quotient of the two arguments",
     "Найди сумму двух аргументов|Найди разность двух аргументов|Найди произведение двух аргументов|Найди частное двух аргументов"),
    ("Implement add(a, b)|Implement sub(a, b)|Implement mul(a, b)|Implement div(a, b)",
     "Реализуй сложение чисел|Реализуй вычитание чисел|Реализуй умножение чисел|Реализуй деление чисел"),
    ("What is a plus b?|What is a minus b?|What is a times b?|What is a divided by b?",
     "Сколько будет a плюс b?|Сколько будет a минус b?|Сколько будет a умножить на b?|Сколько будет a разделить на b?"),
    ("Given two numbers, add them|Given two numbers, subtract the second from the first|Given two numbers, multiply them|Given two numbers, divide the first by the second",
     "Даны два числа, сложи их|Даны два числа, вычти второе из первого|Даны два числа, перемножь их|Даны два числа, подели первое на второе"),
    ("Increase a by b units|Decrease a by b units|Scale a by a factor of b|Split a into b equal parts and return the size of one part",
     "Увеличь a на b единиц|Уменьши a на b единиц|Увеличь a в b раз|Уменьши a в b раз"),
    ("Combine a and b into a total|Take b away from a|Take b copies of a and total them|Share a equally among b people, returning each share",
     "Объедини a и b в общее количество|Убери b из a|Сложи b копий числа a|Распредели a поровну между b людьми и верни одну долю"),
    ("A box has a balls and receives b more. How many now?|A box has a balls and loses b. How many remain?|There are a boxes with b balls each. How many balls in total?|Distribute a balls equally into b boxes. How many per box?",
     "В коробке a шаров, добавили ещё b. Сколько стало?|В коробке a шаров, забрали b. Сколько осталось?|В каждой из a коробок по b шаров. Сколько всего шаров?|Разложи a шаров поровну в b коробок. Сколько в каждой?"),
    ("A trip has two legs of lengths a and b. Find the entire distance|A trip is a km long and b km are done. Find the remaining distance|Travel at speed a for b hours. Find the distance|Travel a km in b hours. Find the average speed",
     "Путь состоит из участков длиной a и b. Найди длину всего пути|Из пути длиной a км пройдено b км. Сколько осталось?|Двигались со скоростью a в течение b часов. Найди расстояние|За b часов проехали a км. Найди среднюю скорость"),
]
TYPES = ("i32", "i64", "u32", "u64")
TRAIN = 6 * 4 * len(TYPES)
EXTRA = [
    ("A shelf holds a books. We put b more on it. New count?|A shelf holds a books. We lend b. Books left?|There are a shelves of b books each. Book count?|Place a books evenly on b shelves. Books per shelf?",
     "На полке a книг. Поставили ещё b. Сколько теперь?|На полке a книг. Выдали b. Сколько осталось?|На каждой из a полок по b книг. Сколько книг во всём шкафу?|На b полках поровну разместили a книг. Сколько на одной?"),
    ("A file of a bytes grows by b bytes. New size?|A file of a bytes is shortened by b bytes. New size?|A file has a records of b bytes each. File size?|A file of a bytes contains b equally sized records. Record size?",
     "К файлу из a байт дописали b байт. Каков размер?|Файл из a байт укоротили на b байт. Каков размер?|В файле a записей по b байт. Каков размер файла?|Файл из a байт содержит b записей одинаковой длины. Сколько байт в одной?"),
    ("Ana has a coins and earns b. Balance?|Ana has a coins and spends b. Balance?|Buy a items at b coins apiece. Bill?|Pay a coins for b identical items. Unit price?",
     "У Ани a монет. Она заработала b. Сколько у неё?|У Ани a монет. Она потратила b. Сколько у неё?|Купили a товаров по b монет за штуку. Каков счёт?|За b одинаковых товаров заплатили a монет. Какова цена штуки?"),
    ("An event starts at minute a and lasts b minutes. End time?|An event ends at minute a and started at minute b. Duration?|A loop runs a times, b minutes per iteration. Elapsed minutes?|A loop takes a minutes for b iterations. Minutes per iteration?",
     "Начали на минуте a и работали b минут. На какой минуте закончили?|Закончили на минуте a, начали на минуте b. Сколько минут прошло?|Цикл из a повторов, каждый длится b минут. Сколько минут прошло?|За a минут сделали b повторов. Сколько минут уходит на повтор?"),
    ("The first hall seats a people and the second seats b. Combined capacity?|A hall seats a people, b seats are taken. Vacancies?|A hall has a rows of b seats. Capacity?|A hall has a seats arranged in b identical rows. Seats per row?",
     "В одном зале a мест, в другом b. Сколько мест в обоих залах?|В зале a мест, занято b. Сколько свободно?|В зале a рядов по b мест. Сколько мест в зале?|В зале a мест в b одинаковых рядах. Сколько мест в ряду?"),
    ("A tank holds a litres. Pour in b litres. Final volume?|A tank holds a litres. Drain b litres. Final volume?|Fill a tanks with b litres each. Litres required?|Pour a litres evenly into b tanks. Litres per tank?",
     "В баке a литров. Долили b литров. Сколько стало?|В баке a литров. Слили b литров. Сколько осталось?|В каждый из a баков залили b литров. Сколько потребовалось?|По b бакам поровну разлили a литров. Сколько в одном баке?"),
    ("A queue of a jobs receives b jobs. New length?|A queue of a jobs completes b jobs. New length?|There are a workers handling b jobs each. Job count?|Assign a jobs evenly to b workers. Jobs per worker?",
     "В очереди a задач, поступило b. Какова длина очереди?|В очереди a задач, выполнено b. Какова длина очереди?|Каждому из a работников дали b задач. Сколько задач раздали?|Между b работниками поровну распределили a задач. Сколько досталось каждому?"),
    ("There are a red pixels and b blue pixels. How many pixels?|Of a pixels, b are blue. How many are not blue?|An image is a pixels wide and b pixels high. Pixel count?|An image has a pixels and width b. Height?",
     "На рисунке a красных пикселей и b синих. Сколько пикселей?|Из a пикселей b синих. Сколько остальных?|Ширина картинки a пикселей, высота b. Сколько пикселей на картинке?|На картинке a пикселей. Ширина b. Какова высота?"),
]


def tasks(families=None):
    for family, (en, ru) in enumerate(FAMILIES + EXTRA if families is None else families):
        for typ in TYPES:
            for op, (x, y) in enumerate(zip(en.split("|"), ru.split("|"), strict=True)):
                sig = f"fn calc(a: {typ}, b: {typ}) -> {typ}"
                yield dict(family=family, op=op, en=x, ru=y, prefix=sig+" { a",
                           rust=f"Write a Rust function. {x}\nSignature: {sig}")


def extract(cache, key):
    import torch
    from nano_coder.checkpoint_manager import build_model
    from nano_coder.gpt import norm

    folder, tag, step = CHECKPOINTS[key]
    base = cache / folder
    os.environ["NANO_CODER_BASE_DIR"] = str(base)
    model, tok, _ = build_model(str(base / "chatsft_checkpoints" / tag), step,
                                torch.device("cuda"), "eval")
    rows = list(tasks())
    tokens = [tok.encode(" "+s) for s in OPS]
    assert all(len(t) == 1 for t in tokens)
    ids = [t[0] for t in tokens]
    info = dict(params=sum(p.numel() for p in model.parameters()), vocab=tok.get_vocab_size(),
                width=model.config.n_embd, ids=ids, tag=tag, step=step)
    print(key, info, flush=True)
    results = {}
    with torch.inference_mode():
        for lang in (("en", "ru") if key == "omi" else ("rust",)):
            seqs = []
            for row in rows:
                text = row[lang]
                if key == "omi":
                    text += ("\nЗапиши выражение, начиная с a." if lang == "ru"
                             else "\nWrite the expression starting with a.")
                prompt = [tok.get_bos_token_id(), tok.encode_special("<|user_start|>")]
                prompt += tok.encode(text) + [tok.encode_special("<|user_end|>"),
                                               tok.encode_special("<|assistant_start|>")]
                seqs.append(prompt + tok.encode("a" if key == "omi" else row["prefix"]))
            buf = []
            for start in range(0, len(seqs), 12):
                batch = seqs[start:start+12]
                width = max(map(len, batch))
                t = torch.tensor([s+[0]*(width-len(s)) for s in batch], device="cuda")
                h, _ = model(t, return_streams=True)
                x = h[torch.arange(len(batch)), [len(s)-1 for s in batch]]
                logits = model.lm_head(norm(x)).float()[:, :info["vocab"]]
                if start == 0:
                    full = model(t)[torch.arange(len(batch)), [len(s)-1 for s in batch]]
                    assert torch.equal(logits[:, ids].argmax(1), full[:, ids].argmax(1))
                buf.append((x.float().cpu(), logits[:, ids].cpu(), logits.argmax(1).cpu()))
            hidden, scores, top = [torch.cat(z).numpy() for z in zip(*buf)]
            results[lang if key == "omi" else key] = dict(hidden=hidden, scores=scores, top=top)
    return info, results


def collect(cache, directory):
    import torch
    directory.mkdir(exist_ok=True, parents=True)
    for key in CHECKPOINTS:
        info, features = extract(cache, key)
        for name, arrays in features.items():
            np.savez(directory / (name+".npz"), info=json.dumps(info), **arrays)
        gc.collect()
        torch.cuda.empty_cache()


def mapping(train, test):
    """Affine ridge map as coefficients on the paired target states."""
    center = train.mean(axis=0)
    x = train - center
    gram = x @ x.T
    lam = max(.1 * np.trace(gram) / len(x), 1e-10)
    weights = np.linalg.solve(gram + lam*np.eye(len(x)), x @ (test-center).T).T
    return weights + (1 - weights.sum(axis=1, keepdims=True))/len(x)


def text_vectors(texts):
    grams = [[s[i:i+3] for i in range(len(s)-2)] for s in map(str.lower, texts)]
    alphabet = sorted({g for row in grams for g in row})
    return np.array([[row.count(g) for g in alphabet] for row in grams], dtype=float)


def normalize(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def pair_weights(features, texts, repeats=64):
    # Independent map per Rust type. One point per wording and operation.
    x, y = normalize(features[:24]), normalize(features[24:])
    tx = normalize(text_vectors(texts))
    idx = select(x, 5)
    rng = np.random.default_rng(671)
    eye = np.eye(24)
    def fit(subset):
        return mapping(x[subset], y) @ eye[subset]
    weights = fit(np.arange(24))
    return dict(full=weights, five=fit(idx),
                nearest=eye[(y @ x.T).argmax(axis=1)],
                text=mapping(tx[:24], tx[24:]),
                random=np.stack([fit(np.sort(rng.choice(24, 5, replace=False)))
                                 for _ in range(repeats)]),
                shuffled=np.stack([weights[:, rng.permutation(24)] for _ in range(repeats)]))


def output_head(cache, key, info):
    import torch
    folder, tag, step = CHECKPOINTS[key]
    path = cache / folder / "chatsft_checkpoints" / tag / f"model_{step:06}.pt"
    state = torch.load(path, weights_only=True, map_location="cpu", mmap=True)
    state = {k.removeprefix("_orig_mod."): v for k, v in state.items()}
    # Both Rust checkpoints tie the embedding to the output matrix.
    head = state["transformer.wte.weight"].to(device="cuda", dtype=torch.bfloat16)
    ids = info["ids"]
    def read(vectors, all_tokens=False):
        v = torch.as_tensor(vectors, device="cuda", dtype=head.dtype)
        v = torch.nn.functional.rms_norm(v, (v.shape[-1],))
        logits = torch.nn.functional.linear(v, head[:info["vocab"]] if all_tokens else head[ids])
        return logits.float().argmax(-1).cpu().numpy()
    return read


def story_splits():
    for j in range(len(EXTRA)):
        for offset in range(1, len(EXTRA)):
            yield j, [i for i in range(len(EXTRA)) if i not in (j, (j+offset)%len(EXTRA))]


def stories(source, target, key, head):
    """Keep 24 paired examples of the same genre, hold out an entire story."""
    rows = list(tasks())[192:]
    field = key if key in ("en", "ru") else "rust"
    out = {k: np.empty((7, 8, 4, 4), dtype=int) for k in ("full", "text", "shuffle", "four")}
    rng = np.random.default_rng(675)
    for i in range(len(TYPES)):
        idx = np.flatnonzero(np.arange(len(rows))//4 % 4 == i)
        x = normalize(source["hidden"][192:][idx].astype(float))
        y = target["hidden"][192:][idx].astype(float)
        tx = normalize(text_vectors([rows[k][field] for k in idx]))
        raw = source["scores"][192:][idx].astype(float)
        raw -= raw.mean(axis=1, keepdims=True)
        vectors = {k: [] for k in out}
        for story, other in story_splits():
            train = (np.array(other)[:, None]*4 + np.arange(4)).ravel()
            test = story*4 + np.arange(4)
            for name, f in (("full", x), ("text", tx), ("four", raw)):
                w = mapping(f[train], f[test])
                vectors[name].append(w @ y[train])
                if name == "full":
                    # Preserve topic and destroy correspondence within each story.
                    perm = np.concatenate([rng.permutation(t) for t in train.reshape(-1, 4)])
                    vectors["shuffle"].append(w @ y[perm])
        for name, features in vectors.items():
            out[name][:, :, i] = head(np.stack(features)).reshape(8, 7, 4).transpose(1, 0, 2)
    return {k: v.reshape(7, 128).tolist() for k, v in out.items()}


def bridge(source, target, key, head, ids):
    rows = list(tasks())
    text_key = key if key in ("en", "ru") else "rust"
    texts = [row[text_key] for row in rows]
    predictions = {}
    unrestricted = []
    for i in range(len(TYPES)):
        subset = np.flatnonzero(np.arange(len(rows))//4 % len(TYPES) == i)
        weights = pair_weights(source["hidden"][subset].astype(float), [texts[j] for j in subset])
        raw = source["scores"][subset].astype(float)
        raw -= raw.mean(axis=1, keepdims=True)
        weights["four"] = mapping(raw[:24], raw[24:])
        interpolated = weights["full"] @ target["scores"][subset[:24]]
        predictions.setdefault("interpolate", []).append(interpolated.argmax(axis=-1))
        paired = target["hidden"][subset[:24]].astype(float)
        for name, w in weights.items():
            v = w @ paired
            predictions.setdefault(name, []).append(head(v))
            if name == "full":
                top = head(v, True)
                unrestricted.append([ids.index(t) if t in ids else -1 for t in top])
        base = target["scores"][subset[:24]].argmax(1)
        predictions.setdefault("majority", []).append(np.full(len(subset)-24, np.bincount(base).argmax()))
    predictions["free"] = unrestricted
    n = len(rows)-TRAIN
    return {k: np.stack(v, axis=-2).reshape(-1, 4, n//16, 4).transpose(0, 2, 1, 3)
            .reshape(-1, n).tolist() for k, v in predictions.items()}


def analyze(cache, directory):
    data = {k: dict(np.load(directory / (k+".npz"))) for k in ("small", "large", "en", "ru")}
    result = dict(models={}, paths={}, stories={})
    for key, d in data.items():
        info = json.loads(str(d["info"]))
        if info["tag"] != CHECKPOINTS["omi" if key in ("en", "ru") else key][1] or len(d["hidden"]) != len(list(tasks())):
            raise ValueError(f"Stale features for {key}. Repeat without --reuse.")
        info["choices"] = d["scores"].argmax(axis=1).tolist()
        info["free"] = [info["ids"].index(t) if t in info["ids"] else -1 for t in d["top"]]
        result["models"][key] = info
    for key in ("small", "large"):
        info = result["models"][key]
        read = output_head(cache, key, info)
        rerun = read(data[key]["hidden"])
        info["head_disagreements"] = int((rerun != info["choices"]).sum())
        for src in data:
            if src != key:
                result["paths"][src+"-"+key] = bridge(data[src], data[key], src, read, info["ids"])
                result["stories"][src+"-"+key] = stories(data[src], data[key], src, read)
    return result


def snapshot(result):
    """Mean response matches and correct operations by calibration/test split."""
    data = {}
    for path, methods in result["paths"].items():
        src, dst = path.split("-")
        data[path] = []
        for start, stop, paired in ((0, 96, False), (96, 224, False), (96, 224, True)):
            part = slice(TRAIN+start, TRAIN+stop)
            target = np.array(result["models"][dst]["choices"][part])
            truth = np.arange(len(target)) % 4
            predictions = dict(native=target, source=result["models"][src]["choices"][part])
            if paired:
                predictions.update(result["stories"][path])
                majority = np.empty((7, 8, 4, 4), dtype=int)
                for n, (story, train) in enumerate(story_splits()):
                    choices = target.reshape(8, 4, 4)[train]
                    for i in range(4):
                        majority[n % 7, story, i, :] = np.bincount(choices[:, i].ravel()).argmax()
                predictions["majority"] = majority.reshape(7, 128)
            else:
                predictions.update({name: np.array(rows)[:, start:stop] for name, rows in methods.items()})
            data[path].append({name: [round(float((np.atleast_2d(p) == ref).sum(axis=1).mean()), 2)
                                      for ref in (target, truth)] for name, p in predictions.items()})
    return data


def report(result, start, stop):
    truth = np.arange(stop-start) % 4
    print("Test cases:", len(truth))
    for name, record in result["models"].items():
        print(name, "correct / free correct / head differences",
              (record["choices"][TRAIN+start:TRAIN+stop] == truth).sum(),
              (record["free"][TRAIN+start:TRAIN+stop] == truth).sum(),
              record.get("head_disagreements"))
    for path, methods in result["paths"].items():
        target = result["models"][path.split("-")[1]]["choices"][TRAIN+start:TRAIN+stop]
        print(path, "match / correct")
        for name, rows in methods.items():
            pred = np.asarray(rows)[:, start:stop]
            print(name, *[round((pred == ref).sum(axis=1).mean(), 2) for ref in (target, truth)])
        if start == 96:
            for name, rows in result["stories"][path].items():
                pred = np.asarray(rows)
                print("stories", name, *[round((pred == ref).sum(axis=1).mean(), 2)
                                          for ref in (target, truth)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--reuse", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--directory", type=Path, default=ROOT / ".lab" / "nano-plus")
    args = parser.parse_args()
    if args.cache:
        if not args.reuse:
            collect(args.cache, args.directory)
        result = analyze(args.cache, args.directory)
        if args.save:
            RESULT.write_text(json.dumps(result, separators=(",", ":"))+"\n", encoding="utf-8")
    else:
        result = json.loads(RESULT.read_text(encoding="utf-8"))
    report(result, 0, 96)
    report(result, 96, 224)
