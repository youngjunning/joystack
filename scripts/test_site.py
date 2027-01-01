"""Exercise a clean site build without touching the preview directory."""
from html.parser import HTMLParser
from pathlib import Path
import runpy
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.text = path.read_text()
        self.feed(self.text)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        for key in ("src", "href"):
            if key in values and not values[key].startswith("https://"):
                self.links.append(values[key])


class Site(unittest.TestCase):
    def test_clean_build(self):
        build = runpy.run_path(str(ROOT / "site/build.py"))["build"]
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            build.__globals__["OUT"] = out
            build()
            pages = {url: Page(out / url.strip("/") / "index.html")
                     for url in ("/", "/modules/", "/workflow/", "/contract/")}
            for url, page in pages.items():
                for link in page.links:
                    path, _, anchor = link.partition("#")
                    if not path or path.endswith("/"):
                        target = pages[path or url]
                        if anchor:
                            self.assertIn(anchor, target.ids)
                    else:
                        self.assertTrue((out / path.lstrip("/")).is_file())
            self.assertIn("install", pages["/"].ids)
            self.assertIn("/hero.js", pages["/"].links)
            self.assertIn('aria-label="暂停主视觉动画"', pages["/"].text)
            for url in ("/workflow/", "/contract/", "/modules/"):
                self.assertNotIn("/hero.js", pages[url].links)
            self.assertTrue({"lab", "payload", "execute", "start"} <= pages["/"].ids)
            source = ROOT / "skills/joy-git/scripts/worktree_delivery_links.mjs"
            self.assertEqual((out / source.name).read_bytes(), source.read_bytes())
            self.assertIn(f"import('./{source.name}')", (out / "lab.js").read_text())
            command = "npx skills add youngjunning/joystack"
            self.assertIn(command, pages["/"].text)
            self.assertIn(command, (ROOT / "README.zh-CN.md").read_text())
            actual = {key for key in pages["/modules/"].ids if key.startswith("joy-")}
            self.assertEqual(actual, set(build.__globals__["MODULES"]))
