"""Guard the paths shared by the lab, the articles and the CLI examples."""
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

import lab
from experiments.models import evolution
from experiments.observers import lineage
from experiments.paths import DATA_DIR, ROOT, TRIALS


class LayoutTests(unittest.TestCase):
    def test_lab_resources(self):
        for url, (location, _) in lab.FILES.items():
            with self.subTest(url=url):
                self.assertTrue((ROOT / location).is_file(), location)
        self.assertEqual(ROOT / lab.FILES["/worlds.csv"][0], DATA_DIR / "worlds.csv")
        self.assertEqual(evolution.RUNS, ROOT / ".lab")
        for path in (lineage.DATA, lineage.CATALOG, TRIALS / "race_trials.json",
                     TRIALS / "motion_trials.json"):
            self.assertTrue(path.is_file(), path)

    def test_unique_ui_ids_and_post_routes(self):
        html = (ROOT / 'web/index.html').read_text(encoding='utf-8')
        server = (ROOT / 'lab.py').read_text(encoding='utf-8')
        for keys in (re.findall(r'\bid="([^"]+)"', html),
                     re.findall(r'if self.path == "(/api/[^"]+)"', server)):
            self.assertTrue(keys)
            self.assertEqual(len(keys), len(set(keys)), {k for k in keys if keys.count(k) > 1})

    def test_documentation(self):
        docs = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]
        articles = {f: f.read_text(encoding="utf-8-sig") for f in docs}
        anchors = {}
        for file, text in articles.items():
            ids = set(re.findall(r'<a (?:id|name)="([^"]+)"', text))
            for heading in re.findall(r"^#{1,6} +(.+)$", text, re.MULTILINE):
                ids.add(re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-"))
            anchors[file] = ids
        for file, text in articles.items():
            for href in re.findall(r"\]\(([^()\s]+)\)", text):
                url = urlsplit(href)
                if url.scheme or url.netloc:
                    continue
                target = (file.parent / unquote(url.path)).resolve() if url.path else file
                with self.subTest(article=file.relative_to(ROOT), link=href):
                    self.assertTrue(target.exists(), target)
                    if url.fragment and target in articles:
                        self.assertIn(unquote(url.fragment), anchors[target])
            modules = re.findall(r"\bpython -m (experiments\.[\w.]+)", text)
            modules.extend(re.findall(r"\btests\.test_\w+", text))
            for name in modules:
                entry = ROOT / Path(*name.split(".")).with_suffix(".py")
                self.assertTrue(entry.is_file(), (file, name))
            for script in re.findall(r"\bpython ([\w./-]+\.py)\b", text):
                self.assertTrue((ROOT / script).is_file(), (file, script))
            for source in re.findall(r"\bg\+\+.*?(\S+\.cpp) -o ", text):
                self.assertTrue((ROOT / source).is_file(), (file, source))
