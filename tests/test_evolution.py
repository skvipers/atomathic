import json
import random
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from experiments.models import evolution as evo
import lab


class EvolutionTests(unittest.TestCase):
    def test_literal_pair_simulation(self):
        rng = random.Random(193)
        for _ in range(35):
            code = evo.breed(rng, evo.DEFAULT, evo.DEFAULT, 1)
            seed = "".join(rng.choices("012", k=7)) + "1"
            frames = list(evo.simulate(code, seed, 10))
            cells = [0]*22 + list(map(int, seed)) + [0]*22
            self.assertEqual(bytes(cells), frames[0])
            for frame in frames[1:]:
                for start, rules in enumerate(code.split("-")):
                    for i in range(start, len(cells)-1, 2):
                        idx = cells[i]*3 + cells[i+1]
                        cells[i:i+2] = divmod(int(("0"+rules)[idx]), 3)
                self.assertEqual(bytes(cells), frame)

    def test_search_reproducibility(self):
        settings = evo.config(population=12, generations=6, rng_seed=501)
        a = list(evo.evolve(**settings))
        b = list(evo.evolve(**settings))
        self.assertEqual(a, b)
        self.assertEqual(6, len(a))
        self.assertGreater(a[-1]["evaluated"], 12)
        top = [g["leaders"][0]["score"] for g in a]
        self.assertEqual(sorted(top), top)
        for report in a:
            self.assertEqual(len({w["code"] for w in report["leaders"]}), 6)

    def test_invalid_inputs(self):
        for args in ({"generations": 0}, {"rng_seed": -1}, {"mutation": 0},
                     {"seed": "000"}, {"code": "99999999-22222222"}, {"goal": "x"}):
            with self.assertRaises(ValueError):
                evo.config(**args)
        with self.assertRaises(ValueError):
            evo.diagram(evo.DEFAULT, "1", 257)

    def test_probes(self):
        self.assertEqual(evo.probe("00000000-00000000", "1", 81), [])
        self.assertEqual(evo.probe(evo.DEFAULT, "1", 81),
                         [dict(base=3, slope=4, intercept=0, ticks=[1, 3, 9, 27, 81])])
        self.assertEqual(evo.probe("48407003-56474031", "12"),
                         [dict(base=2, slope=2, intercept=6, ticks=[2**i for i in range(2, 13)])])
        self.assertEqual(evo.diagram("00000000-00000000", "12", 1), ["12", "00"])

    def test_read_during_replace(self):
        with patch.object(Path, "read_text", side_effect=[PermissionError(), '{"id":"a"}']):
            self.assertEqual(lab.read_run(Path("run.json")), {"id":"a"})
        with patch.object(Path, "read_text", side_effect=PermissionError), patch.object(lab.time, "sleep"):
            with self.assertRaises(PermissionError):
                lab.read_run(Path("unreadable.json"))

    def test_run_isolation_and_stop(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(evo, "RUNS", Path(tmp)), \
                patch.object(lab, "RUNS", Path(tmp)):
            a = lab.launch(evo.config(population=24, generations=100))
            b = lab.launch(evo.config(population=12, generations=3, seed="21"))
            with lab.lock:
                lab.jobs[a].set()
            end = time.monotonic() + 10
            while lab.jobs and time.monotonic() < end:
                lab.runs()
                time.sleep(.01)
            self.assertFalse(lab.jobs)
            results = {r["id"]: r for r in lab.runs()}
            self.assertEqual(results[a]["status"], "stopped")
            self.assertEqual(results[b]["status"], "done")
            self.assertEqual(results[b]["settings"]["seed"], "21")
            self.assertEqual(len(results[b]["history"]), 3)

    def test_http_boundary(self):
        class Quiet(lab.Handler):
            def log_message(self, *args):
                pass

        with lab.ThreadingHTTPServer(("127.0.0.1", 0), Quiet) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}"
            try:
                def post(values, origin=url):
                    data = json.dumps(values).encode()
                    req = Request(url+"/api/sim", data,
                                  {"Content-Type": "application/json", "Origin": origin})
                    with urlopen(req, timeout=3) as response:
                        return json.load(response)
                payload = dict(code=evo.DEFAULT, seed="1", ticks=4)
                self.assertEqual(post(payload), evo.diagram(**payload))
                for values, origin, status in ((payload, "https://example.org", 403),
                                               ({**payload, "ticks": 9999}, url, 400)):
                    with self.assertRaises(HTTPError) as err:
                        post(values, origin)
                    self.assertEqual(err.exception.code, status)
            finally:
                server.shutdown()
