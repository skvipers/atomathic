"""R676–678. Local feature collection and causal interventions in SeedDual."""
import argparse
import gc
import json
import os
from pathlib import Path

import numpy as np

from . import nano_bridge as base

DEPTHS = (10, 16, 19)
DIRECT = [
    ("Calculate the sum of both inputs|Calculate the difference of the inputs in order|Calculate the product of both inputs|Calculate the quotient of the first input by the second",
     "Вычисли сумму обоих чисел|Вычисли разность чисел в заданном порядке|Вычисли произведение обоих чисел|Вычисли частное от деления первого числа на второе"),
    ("Please add the values a and b|Please subtract b from the value a|Please multiply the values a and b|Please divide the value a by b",
     "Пожалуйста, сложи значения a и b|Пожалуйста, вычти b из значения a|Пожалуйста, перемножь значения a и b|Пожалуйста, подели значение a на b"),
    ("Evaluate the expression a plus b|Evaluate the expression a minus b|Evaluate the expression a times b|Evaluate the expression a divided by b",
     "Чему равно выражение a плюс b?|Чему равно выражение a минус b?|Чему равно выражение a умножить на b?|Чему равно выражение a разделить на b?"),
    ("The required operation on a and b is addition|The required operation on a and b is subtraction|The required operation on a and b is multiplication|The required operation on a and b is division",
     "Для a и b требуется сложение|Для a и b требуется вычитание|Для a и b требуется умножение|Для a и b требуется деление"),
]
SCENES = [
    ("We picked a pears yesterday and b today. How many in all?|We picked a pears and ate b. How many left?|There are a baskets of b pears each. How many pears?|Pack a pears evenly in b baskets. How many per basket?",
     "Вчера собрали a груш, сегодня b. Сколько всего?|Собрали a груш и съели b. Сколько осталось?|В каждой из a корзин по b груш. Сколько груш всего?|Разложи a груш поровну в b корзин. Сколько груш в каждой?"),
    ("A train carries a passengers and b board. Passenger count?|Of a passengers, b get off. Passenger count?|A train has a cars carrying b people each. Passenger count?|A train carries a people evenly across b cars. Passengers per car?",
     "В поезде a пассажиров, вошли b. Сколько пассажиров?|Из a пассажиров вышли b. Сколько осталось?|В поезде a вагонов по b пассажиров. Сколько людей едет?|В b вагонах поровну едут a человек. Сколько в вагоне?"),
    ("Join ropes of lengths a and b. Final length?|Cut b metres off a metres of rope. Remaining length?|Join a ropes of length b. Final length?|Cut a metres of rope into b equal pieces. Length of one piece?",
     "Связали верёвки длиной a и b. Найди длину.|От верёвки длиной a метров отрезали b метров. Сколько осталось?|Соединили a верёвок длиной b каждая. Какова общая длина?|Верёвку длиной a метров разрезали на b равных кусков. Какова длина куска?"),
    ("A counter starts at a and advances b steps. Final value?|A counter starts at a and goes back b steps. Final value?|A counter advances b steps per tick for a ticks. Steps taken?|A counter advances a steps in b ticks. Steps per tick?",
     "Счётчик был на a и прошёл b шагов вперёд. Где он?|Счётчик был на a и прошёл b шагов назад. Где он?|За такт счётчик делает b шагов. Сколько шагов за a тактов?|За b тактов счётчик сделал a шагов. Сколько за такт?"),
    ("A server has a messages and receives b. Inbox size?|From a messages remove b. Inbox size?|There are a inboxes of b messages each. Message count?|Route a messages equally to b inboxes. Messages per inbox?",
     "На сервере a сообщений, пришли b. Сколько сообщений?|Из a сообщений удалили b. Сколько осталось?|В каждом из a почтовых ящиков b сообщений. Сколько сообщений всего?|Распредели a сообщений поровну по b ящикам. Сколько в каждом?"),
    ("Two plots have areas a and b. Total area?|An area of a includes a pond of area b. Dry area?|Find the area of a rectangle with sides a and b|A rectangle has area a and width b. Find its length",
     "Площади участков a и b. Найди общую площадь.|Из участка площадью a пруд занимает b. Сколько суши?|Найди площадь прямоугольника со сторонами a и b.|Площадь прямоугольника a, ширина b. Найди длину."),
    ("A player has a points and wins b more. Score?|A player has a points and loses b. Score?|Win b points in each of a rounds. Points earned?|Earn a points in b rounds. Average per round?",
     "У игрока a очков, он выиграл ещё b. Каков счёт?|У игрока a очков, он потерял b. Каков счёт?|За каждый из a раундов дали b очков. Сколько заработано?|За b раундов заработано a очков. Сколько в среднем за раунд?"),
    ("A colony has a cells and grows by b cells. New population?|From a cells, b die. Survivors?|A sample has a clusters with b cells each. Cell count?|A sample contains a cells in b identical clusters. Cells per cluster?",
     "В колонии a клеток, появилось ещё b. Сколько стало?|Из a клеток погибли b. Сколько выжило?|В образце a групп по b клеток. Сколько клеток?|В образце a клеток в b равных группах. Сколько клеток в группе?"),
]


def tasks():
    return list(base.tasks(base.FAMILIES[:6] + DIRECT + SCENES))


def load(cache, key):
    import torch
    from nano_coder.checkpoint_manager import build_model
    folder, tag, step = base.CHECKPOINTS[key]
    os.environ["NANO_CODER_BASE_DIR"] = str(cache / folder)
    return build_model(str(cache / folder / "chatsft_checkpoints" / tag), step,
                       torch.device("cuda"), "eval")[:2]


def prompt(tok, row, lang, neutral=False):
    text = row[lang]
    if neutral:
        text = "Write a Rust function. Compute the result.\nSignature: " + row["prefix"].split(" {")[0]
    elif lang != "rust":
        text += ("\nЗапиши выражение, начиная с a." if lang == "ru"
                 else "\nWrite the expression starting with a.")
    return ([tok.get_bos_token_id(), tok.encode_special("<|user_start|>")] + tok.encode(text)
            + [tok.encode_special("<|user_end|>"), tok.encode_special("<|assistant_start|>")]
            + tok.encode(row["prefix"] if lang == "rust" else "a"))


def forward(m, idx, positions, depths=(), patch=None, cache=None):
    """SeedDual eval without cache. Cut after block and mantle update, before backout."""
    import torch
    from nano_coder.gpt import norm, COMPUTE_DTYPE
    assert m.config.seed_dual and not m.training and getattr(m, "seed_shell", None) is None
    length = idx.shape[1]
    batch = torch.arange(len(idx), device=idx.device)
    if getattr(positions, "ndim", 0) == 2:
        batch = batch[:, None]
    angles = m.cos[:, :length], m.sin[:, :length]
    x = norm(m.transformer.wte(idx).to(COMPUTE_DTYPE))
    if cache is not None:
        assert cache.get_pos() == 0 and not m.config.engram
        cache.prev_embedding = x[:, -1:, :].clone()
    gate = m.smear_lambda.to(x.dtype) * torch.sigmoid(m.smear_gate(x[:, 1:, :24]))
    x0 = x = mantle = torch.cat([x[:, :1], x[:, 1:] + gate*x[:, :-1]], dim=1)
    memory = m.engram.lookup(idx, x.dtype, kv_cache=None) if m.engram is not None else None
    middle = m.config.n_layer // 2
    saved = {}
    for i, block in enumerate(m.transformer.h):
        x = m.resid_lambdas[i] * x + m.x0_lambdas[i] * x0
        x = x + m.mantle_in_gate[i].to(x.dtype)*mantle
        ve = m.value_embeds[str(i)](idx).to(x.dtype) if str(i) in m.value_embeds else None
        if i == 13 and ("before" in depths or (patch is not None and isinstance(patch[0], str))):
            if patch is not None and patch[0] == "before":
                x[batch, positions] = patch[1].to(x.dtype)
            saved["before"] = x[batch, positions]
            delta = block.attn(norm(x), ve, angles, m.window_sizes[i], cache)
            if patch is not None and patch[0] == "delta":
                delta = delta.clone()
                delta[batch, positions] = patch[1].to(delta.dtype)
            saved["delta"] = delta[batch, positions]
            x = x + delta
            if patch is not None and patch[0] == "attention":
                x[batch, positions] = patch[1].to(x.dtype)
            saved["attention"] = x[batch, positions]
            x = x + block.mlp(norm(x))
        else:
            x = block(x, ve, angles, m.window_sizes[i], cache)
        if memory is not None and (i == 0 or (i == middle and m.engram.n_inject >= 2)):
            x = m.engram.inject(int(i != 0), memory, x)
        a = torch.sigmoid(m.mantle_mix_logit[i]).to(x.dtype)
        mantle = (1.0-a)*mantle + a*norm(x)
        if patch is not None and i+1 == patch[0]:
            for stream, v in zip((x, mantle), patch[1:]):
                if v is not None:
                    stream[batch, positions] = v.to(stream.dtype)
        if i+1 in depths:
            saved["core"+str(i+1)] = x[batch, positions]
            saved["mantle"+str(i+1)] = mantle[batch, positions]
        if i == middle:
            backout = x
    x = x - m.backout_lambda.to(x.dtype)*backout
    x = x + m.mantle_out_gate.to(x.dtype)*mantle
    return saved, x


def extract(cache, key, folder, previous=False):
    import torch
    from nano_coder.gpt import norm
    model, tok = load(cache, key)
    rows = list(base.tasks()) if previous else tasks()
    depth = model.config.n_layer // 2
    ids = [tok.encode(" "+op)[0] for op in base.OPS]
    for lang in (("en", "ru") if key == "omi" else ("rust",)):
        seqs = [prompt(tok, r, lang) for r in rows]
        buf = []
        for start in range(0, len(rows), 16):
            seq = seqs[start:start+16]
            width = max(map(len, seq))
            t = torch.tensor([s+[0]*(width-len(s)) for s in seq], device="cuda")
            pos = torch.tensor([len(s)-1 for s in seq], device=t.device)
            states, x = forward(model, t, pos, DEPTHS if key == "large" else (depth,))
            actual, _ = model(t, return_streams=True)
            torch.testing.assert_close(x, actual, rtol=0, atol=0)
            last = x[torch.arange(len(seq)), pos]
            logits = model.lm_head(norm(last)).float()[:, :model.config.vocab_size]
            states.update(last=last, scores=logits[:, ids], top=logits.argmax(dim=1))
            buf.append({k: v.float().cpu().numpy() for k, v in states.items()})
        name = key if lang == "rust" else lang
        np.savez(folder/(name+".npz"), **{k: np.concatenate([r[k] for r in buf]) for k in buf[0]})
        print(name, "reference verified", len(rows), flush=True)


if __name__ == "__main__":
    import torch
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--previous", action="store_true")
    args = parser.parse_args()
    folder = base.ROOT / ".lab" / ("streams-previous" if args.previous else "streams")
    folder.mkdir(exist_ok=True, parents=True)
    with torch.inference_mode():
        for key in ("small", "omi", "large"):
            extract(args.cache, key, folder, args.previous)
            gc.collect()
            torch.cuda.empty_cache()
