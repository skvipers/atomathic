"""R663. Independent outcome-trained teams, slow mentor only."""
import json
from concurrent.futures import ProcessPoolExecutor

from experiments.paths import TRIALS
from . import feedback

HOLDOUT = TRIALS / "transfer.json"


def train(seed):
    # Reuse the full protocol, including the mirror and equal-step controls.
    row = feedback.lineage(seed, sampled=True)
    return dict(seed=seed, founder=row["founder"], final={"slow": row["final"]["slow"]})


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(train, range(400, 416)))
    HOLDOUT.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf-8")
