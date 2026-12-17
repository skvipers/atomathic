"""Local-only HTTP API and static UI for Atomathic."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from experiments.paths import DATA_DIR, ROOT, TRIALS
from experiments.models.evolution import RUNS, config, diagram, execute, new_run, probe
from experiments.models.proofs import discover, verify
from experiments.models.unification import experiment
from experiments.models.geometry import measurement, volumes
from experiments.models.block_search import search
from experiments.models.emergence import experiment as assemble_space
from experiments.observers import (
    active, boundary, causal, causes, chaos, clock_race, common, horizon, inheritance,
    law_change, learning, lineage, listening, local_clock, memory, motion, observer_cover,
    packet_clock, relay, researcher, self_time, two_clocks, witness_lab,
)
from experiments.logic import (
    assembly, branch, cascade, fib_errors, fib_reader, fibonacci, formulas, fused,
    nested_lab, readout, replay, rewrite, ripple, tape, tape_rules, wake,
)
from experiments.matter import (
    adder, catalyst, chemistry, copy_bit, emission, formation, interface, inverter,
    junction, m_cascade, m_counter, m_link, m_network, phase_bit, registers, rhythm,
    run_bound,
)
from experiments.signals import interval_code, receiver, self_experiments, silence
from experiments.machines import clean_lab, phase_machine, pulse_adder, ring_lab

FILES = {"/": ("web/index.html", "text/html"), "/style.css": ("web/style.css", "text/css"),
         "/experiments.js": ("web/experiments.js", "text/javascript"),
         "/space.js": ("web/space.js", "text/javascript"),
         "/copy_bit.js": ("web/copy_bit.js", "text/javascript"),
         "/registers.js": ("web/registers.js", "text/javascript"),
         "/adder.js": ("web/adder.js", "text/javascript"),
         "/causal.js": ("web/causal.js", "text/javascript"),
         "/clock.js": ("web/clock.js", "text/javascript"),
         "/pair.js": ("web/pair.js", "text/javascript"),
         "/research.js": ("web/research.js", "text/javascript"),
         "/listen.js": ("web/listen.js", "text/javascript"),
         "/chaos.js": ("web/chaos.js", "text/javascript"),
         "/memory.js": ("web/memory.js", "text/javascript"),
         "/change.js": ("web/change.js", "text/javascript"),
         "/causes.js": ("web/causes.js", "text/javascript"),
         "/active.js": ("web/active.js", "text/javascript"),
         "/packet.js": ("web/packet.js", "text/javascript"),
         "/relay.js": ("web/relay.js", "text/javascript"),
         "/logic.js": ("web/logic.js", "text/javascript"),
         "/assembly.js": ("web/assembly.js", "text/javascript"),
         "/readout.js": ("web/readout.js", "text/javascript"),
         "/wake.js": ("web/wake.js", "text/javascript"),
         "/replay.js": ("web/replay.js", "text/javascript"),
         "/rewrite.js": ("web/rewrite.js", "text/javascript"),
         "/branch.js": ("web/branch.js", "text/javascript"),
         "/fused.js": ("web/fused.js", "text/javascript"),
         "/tape.js": ("web/tape.js", "text/javascript"),
         "/diagnosis.js": ("web/diagnosis.js", "text/javascript"),
         "/tape-depth.js": ("web/tape-depth.js", "text/javascript"),
         "/api/nested-noisy6": (DATA_DIR / "certificates" / "nested_noisy6.json", "application/json"),
         "/ripple.js": ("web/ripple.js", "text/javascript"),
         "/fibonacci.js": ("web/fibonacci.js", "text/javascript"),
         "/fib_reader.js": ("web/fib_reader.js", "text/javascript"),
         "/witness.js": ("web/witness.js", "text/javascript"),
         "/researcher.js": ("web/researcher.js", "text/javascript"),
         "/inheritance.js": ("web/inheritance.js", "text/javascript"),
         "/lineage.js": ("web/lineage.js", "text/javascript"),
         "/chemistry.js": ("web/chemistry.js", "text/javascript"),
         "/formation.js": ("web/formation.js", "text/javascript"),
         "/selflab.js": ("web/selflab.js", "text/javascript"),
         "/receiver.js": ("web/receiver.js", "text/javascript"),
         "/silence.js": ("web/silence.js", "text/javascript"),
         "/interval.js": ("web/interval.js", "text/javascript"),
         "/pulse.js": ("web/pulse.js", "text/javascript"),
         "/program.js": ("web/program.js", "text/javascript"),
         "/open-tape.js": ("web/open-tape.js", "text/javascript"),
         "/clean.js": ("web/clean.js", "text/javascript"),
         "/rings.js": ("web/rings.js", "text/javascript"),
         "/ring-scan.js": ("web/ring-scan.js", "text/javascript"),
         "/selflab.css": ("web/selflab.css", "text/css"),
         "/network.js": ("web/network.js", "text/javascript"),
         "/cascade.js": ("web/cascade.js", "text/javascript"),
         "/learning.js": ("web/learning.js", "text/javascript"),
         "/app.js": ("web/app.js", "text/javascript"), "/worlds.csv": (DATA_DIR / "worlds.csv", "text/csv")}
jobs = {}
lock = threading.Lock()


def worker(run, cancel):
    try:
        execute(run, cancel.is_set)
    finally:
        with lock:
            jobs.pop(run["id"], None)


def launch(settings):
    with lock:
        if len(jobs) >= 3:
            raise ValueError("Уже идут три поиска. Дождитесь завершения одного из них.")
        run = new_run(settings, "Web")
        event = threading.Event()
        jobs[run["id"]] = event
        threading.Thread(target=worker, args=(run, event), daemon=True).start()
        return run["id"]


def read_run(path):
    # Windows can refuse an open while evolution.write_run replaces the file.
    for attempt in range(10):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.02)


def runs():
    data = []
    for path in RUNS.glob("*.json"):
        if len(path.stem) != 32 or set(path.stem) - set("0123456789abcdef"):
            continue
        run = read_run(path)
        with lock:
            run["canStop"] = run["id"] in jobs
        if run["status"] == "running" and not run["canStop"]:
            if run["source"] == "Web" or time.time() - path.stat().st_mtime > 60:
                run["status"] = "interrupted"
        data.append(run)
    return sorted(data, key=lambda x: x["created"], reverse=True)


class Handler(BaseHTTPRequestHandler):
    def respond(self, obj, status=200, mime="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def allowed(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        return (host in (f"127.0.0.1:{port}", f"localhost:{port}") and
                self.headers.get("Origin") in (None, "http://" + host))

    def do_GET(self):
        if not self.allowed():
            return self.respond({}, 403)
        path = urlsplit(self.path).path
        if path in FILES:
            file, mime = FILES[path]
            return self.respond((ROOT / file).read_bytes(), mime=mime)
        if path == "/api/runs":
            return self.respond(runs())
        if path == "/api/clock-study":
            race = json.loads((TRIALS / "race_trials.json").read_text(encoding="utf-8"))
            # The exact integer certificate exceeds JavaScript's safe integer range.
            for key in ("denominator","unresolved"):
                race[key] = str(race[key])
            for row in race["risks"]:
                row["counts"] = list(map(str,row["counts"]))
            return self.respond(dict(race=race,motion=json.loads((TRIALS / "motion_trials.json").read_text(encoding="utf-8"))))
        return self.respond({}, 404)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type() != "application/json":
            return self.respond({}, 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("Некорректный размер запроса.")
            args = json.loads(self.rfile.read(size))
            if not isinstance(args, dict):
                raise ValueError("Ожидается объект JSON.")
            if self.path == "/api/sim":
                return self.respond(diagram(**args))
            if self.path == "/api/chemistry":
                return self.respond(chemistry.experiment(**args))
            if self.path == "/api/formation":
                return self.respond(formation.experiment(**args))
            if self.path == "/api/emission":
                return self.respond(emission.experiment(**args))
            if self.path == "/api/counter":
                return self.respond(m_counter.experiment(**args))
            if self.path == "/api/phases":
                return self.respond(self_experiments.phases(**args))
            if self.path == "/api/division":
                return self.respond(self_experiments.division(**args))
            if self.path == "/api/pulse":
                return self.respond(pulse_adder.experiment(**args))
            if self.path == "/api/clean":
                return self.respond(clean_lab.experiment(**args))
            if self.path == "/api/rings":
                return self.respond(ring_lab.experiment(**args))
            if self.path == "/api/program":
                return self.respond(phase_machine.experiment(**args))
            if self.path == "/api/interval":
                return self.respond(interval_code.experiment(**args))
            if self.path == "/api/silence":
                return self.respond(silence.experiment(**args))
            if self.path == "/api/receiver":
                return self.respond(receiver.experiment(**args))
            if self.path == "/api/price":
                return self.respond(self_experiments.price(**args))
            if self.path == "/api/frequency":
                return self.respond(self_experiments.frequency(**args))
            if self.path == "/api/rhythm":
                return self.respond(rhythm.experiment(**args))
            if self.path == "/api/subtraction":
                return self.respond(interface.experiment(**args))
            if self.path == "/api/catalyst":
                return self.respond(catalyst.experiment(**args))
            if self.path == "/api/m_link":
                return self.respond(m_link.experiment(**args))
            if self.path == "/api/inverter":
                return self.respond(inverter.experiment(**args))
            if self.path == "/api/junction":
                return self.respond(junction.experiment(**args))
            if self.path == "/api/m_network":
                return self.respond(m_network.experiment(**args))
            if self.path == "/api/m_cascade":
                return self.respond(m_cascade.experiment(**args))
            if self.path == "/api/run_bound":
                return self.respond(run_bound.experiment(**args))
            if self.path == "/api/collective":
                return self.respond(phase_bit.experiment(**args))
            if self.path == "/api/copy_bit":
                return self.respond(copy_bit.experiment(**args))
            if self.path == "/api/registers":
                return self.respond(registers.experiment(**args))
            if self.path == "/api/adder":
                return self.respond(adder.experiment(**args))
            if self.path == "/api/probe":
                return self.respond(probe(**args))
            if self.path == "/api/proof":
                proof = discover(**args)
                if proof and not verify(proof):
                    return self.respond({"error": "Проверка доказательства не прошла."}, 500)
                return self.respond(proof)
            if self.path == "/api/observers":
                return self.respond(experiment(**args))
            if self.path == "/api/geometry":
                return self.respond(measurement(**args))
            if self.path == "/api/volume":
                return self.respond(volumes(**args))
            if self.path == "/api/space":
                return self.respond(assemble_space(**args))
            if self.path == "/api/causal":
                return self.respond(causal.experiment(**args))
            if self.path == "/api/clock":
                return self.respond(local_clock.experiment(**args))
            if self.path == "/api/motion":
                return self.respond(motion.experiment(**args))
            if self.path == "/api/listen":
                return self.respond(listening.experiment(**args))
            if self.path == "/api/chaos":
                return self.respond(chaos.experiment(**args))
            if self.path == "/api/memory":
                return self.respond(memory.experiment(**args))
            if self.path == "/api/change":
                return self.respond(law_change.experiment(**args))
            if self.path == "/api/causes":
                return self.respond(causes.experiment(**args))
            if self.path == "/api/witness":
                return self.respond(witness_lab.experiment(**args))
            if self.path == "/api/researcher":
                return self.respond(researcher.experiment(**args))
            if self.path == "/api/inheritance":
                return self.respond(inheritance.experiment(**args))
            if self.path == "/api/lineage":
                return self.respond(lineage.experiment(**args))
            if self.path == "/api/learning":
                return self.respond(learning.experiment(**args))
            if self.path == "/api/fib_reader":
                return self.respond(fib_reader.experiment(**args))
            if self.path == "/api/fibonacci":
                return self.respond(fibonacci.experiment(**args))
            if self.path == "/api/ripple":
                return self.respond(ripple.experiment(**args))
            if self.path == "/api/tape-frontier":
                return self.respond(nested_lab.window(**args))
            if self.path == "/api/tape-verdict":
                return self.respond(nested_lab.verdict(**args))
            if self.path == "/api/tape-pairs":
                return self.respond(nested_lab.pair_trace(**args))
            if self.path == "/api/tape-access":
                return self.respond(nested_lab.access_trace(**args))
            if self.path == "/api/tape-depth":
                return self.respond(nested_lab.depth_trace(**args))
            if self.path == "/api/tape-blocks":
                return self.respond(nested_lab.block_trace(**args))
            if self.path == "/api/tape":
                n, mode = args.get("n"), args.get("mode")
                if type(n) is not int or not 2 <= n <= 12 or mode not in ("free", "joint", "absolute", "counter"):
                    raise ValueError("Выберите режим ленты и длину от 2 до 12.")
                if mode == "counter":
                    if n < 4 or n % 2:
                        raise ValueError("Для счётчика нужны пары ячеек.")
                    return self.respond(tape_rules.network(n, tape_rules.COUNTER, tape_rules.MOVES))
                if mode == "absolute":
                    return self.respond(tape_rules.network(n, tape_rules.ABSOLUTE))
                return self.respond(tape.network(n, mode == "joint"))
            if self.path == "/api/logic":
                return self.respond(dict(cascade=cascade.example(), circuits=formulas.wiring(),
                                         assembly=assembly.example(), readout=readout.example(),
                                         wake=wake.example(), replay=replay.example(),
                                         rewrite=rewrite.example(), branch=branch.example(),
                                         fused=fused.example(), errorWindows=fib_errors.records()))
            if self.path == "/api/active":
                return self.respond(dict(**active.experiment(**args), cover=observer_cover.example(),
                                         coverCases=boundary.examples(), horizon=horizon.example(),
                                         selfTime=self_time.example(), packets=packet_clock.example(),
                                         relays=relay.example()))
            if self.path == "/api/race":
                return self.respond(clock_race.history(**args))
            if self.path == "/api/pair":
                return self.respond(two_clocks.experiment(**args))
            if self.path == "/api/twins":
                return self.respond(two_clocks.twins())
            if self.path == "/api/common":
                return self.respond(common.experiment(**args))
            if self.path == "/api/causal-phases":
                return self.respond(causal.compare(**args))
            if self.path == "/api/blocks":
                return self.respond(search(**args))
            if self.path == "/api/start":
                return self.respond({"id": launch(config(**args))})
            if self.path == "/api/stop":
                with lock:
                    job = jobs.get(args.get("id"))
                    if job:
                        job.set()
                return self.respond({"stopped": bool(job)})
        except (ValueError, TypeError) as exc:
            return self.respond({"error": str(exc)}, 400)
        return self.respond({}, 404)


if __name__ == "__main__":
    port = int(os.environ.get("ATOMATHIC_PORT", "8765"))
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Atomathic   http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
