"""Local acceptance suite. No external network or live user data."""

import copy
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from discovery import (
    NS,
    Report,
    audit,
    digest,
    gate,
    inspect_page,
    output,
    root,
    rules,
    scan,
)

base_profile = json.loads((root / "tools/profile.example.json").read_bytes())


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        p = self.path
        o = self.server.origin
        status = 200
        headers = {}
        body = ""
        mime = "text/html"
        if p in base_profile["public"]:
            t = base_profile["public"][p]
            body = f'<head><title>{t}</title><link rel="canonical" href="{o + p}"></head><main><h1>{t}</h1><p>CSV for paid plans</p><a href="/account">Account</a><a href="/docs">Guide</a></main>'
            if self.server.asset:
                body += f'<script src="{self.server.asset}/asset.js"></script>'
            if self.server.bad:
                body = body.replace("<title>", "<title></title><title>").replace(
                    '/docs">Guide', '/broken">Guide'
                )
                body += '<script type="application/ld+json">{</script>'
                headers["X-Robots-Tag"] = "noindex"
        elif p == "/asset.js":
            mime = "application/javascript"
            body = "document.body.insertAdjacentHTML('beforeend','<p>CDN loaded</p>')"
            self.server.loaded = True
        elif p == "/robots.txt":
            body = "\n".join(base_profile["robots"])
        elif p == "/sitemap.xml":
            body = f'<sitemapindex xmlns="{NS[1:-1]}"><sitemap><loc>{o}/part.xml</loc></sitemap></sitemapindex>'
        elif p == "/part.xml":
            body = (
                f'<urlset xmlns="{NS[1:-1]}">'
                + "".join(
                    f"<url><loc>{o + x}</loc></url>" for x in base_profile["public"]
                )
                + "</urlset>"
            )
        elif p == "/guide":
            status = 301
            headers["Location"] = "/docs"
        elif p == "/account":
            status = 302
            headers["Location"] = "/login"
            if self.server.bad:
                status = 200
                body = base_profile["canary"]
        else:
            status = 404
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Type", mime)
        self.end_headers()
        self.wfile.write(body.encode())


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def start():
            s = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
            s.origin = f"http://127.0.0.1:{s.server_port}"
            s.asset = None
            s.bad = False
            s.loaded = False
            threading.Thread(target=s.serve_forever, daemon=True).start()
            cls.addClassCleanup(s.server_close)
            cls.addClassCleanup(s.shutdown)
            return s

        cls.site = start()
        cls.cdn = start()
        cls.site.asset = cls.cdn.origin
        cls.c = dict(
            base_profile,
            origin=cls.site.origin,
            asset_origins=[cls.cdn.origin],
            private={"/account": {"status": 302, "login": "/login"}},
            answers={
                "/docs": [{"heading": "Export data", "terms": ["CSV", "paid plans"]}]
            },
            facts={"/": {"plan": "paid plans"}},
        )
        cls.good = audit(cls.c)

    def test_valid(self):
        self.assertTrue(self.good["passed"], self.good["findings"])

    def test_login(self):
        self.assertEqual(self.good["coverage"]["D02"]["component"], "pass")

    def test_private_links(self):
        self.assertEqual(self.good["coverage"]["D12"]["component"], "pass")

    def test_index(self):
        self.assertEqual(self.good["coverage"]["D13"]["component"], "pass")

    def test_cdn(self):
        self.assertTrue(self.cdn.loaded)

    def test_optional_description(self):
        self.assertEqual(self.good["coverage"]["D15"]["component"], "pass")

    def test_single_page(self):
        r = scan(self.site.origin + "/")
        self.assertEqual([i["rule"] for i in r["findings"]], ["D17"])
        self.assertEqual(r["coverage"]["D02"]["component"], "unchecked")

    def test_collect_all(self):
        self.site.bad = True
        c = copy.deepcopy(self.c)
        c["answers"]["/docs"][0]["terms"] = ["missing"]
        c["facts"]["/"]["plan"] = "missing"
        c["robots"] = []
        c["errors"]["/missing-test"] = 410
        c["moves"]["/guide"][0] = 308
        c["private"]["/account"] = 401
        c["require_description"] = True
        try:
            r = audit(c)
        finally:
            self.site.bad = False
        self.assertFalse(r["passed"])
        self.assertTrue(
            {"D02", "D05", "D06", "D10", "D11", "D12", "D15", "D19", "D22", "D25"}
            <= {f["rule"] for f in r["findings"]},
            output(r),
        )
        self.assertTrue(all(f["fix"] and f["severity"] for f in r["findings"]))
        self.assertIn("private marker", output(r))

    def test_malformed_index_and_wrong_login(self):
        r = audit(
            dict(
                self.c,
                sitemap="/missing",
                private={"/account": {"login": "/different", "status": 302}},
            )
        )
        self.assertEqual({i["rule"] for i in r["findings"]}, {"D02", "D13"})

    def test_wrong_canonical_and_missing_content(self):
        r = Report("profile")
        inspect_page(
            r, "/", "https://example.org/", "<title>X</title>", {}, "raw", self.c
        )
        self.assertTrue({"D08", "D14"} <= {x["rule"] for x in r.finish()["findings"]})

    def test_cli_reports(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as d:
            json_path = Path(d) / "results.json"
            html_path = Path(d) / "results.html"
            result = subprocess.run(
                [
                    sys.executable,
                    str(root / "tools/discovery.py"),
                    self.site.origin + "/missing",
                    "--json",
                    str(json_path),
                    "--html",
                    str(html_path),
                ],
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("D04", html_path.read_text(encoding="utf8"))
            self.assertFalse(json.loads(json_path.read_bytes())["passed"])

    def test_profile_typo(self):
        with self.assertRaises(ValueError):
            audit(dict(self.c, answers={"/unknown": []}))

    def test_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scope = {
                "commit": "a" * 40,
                "environment": "test",
                "inventory": "fixture-v1",
            }
            a = dict(**scope, scope_review="local test", results={})
            for rule in rules:
                k = rule["id"]
                raw = json.dumps(
                    dict(
                        **scope,
                        rule=k,
                        state="PASS",
                        review_type=rule["owner"],
                        reviewer="fixture reviewer",
                        observed="positive example",
                        procedure="test only",
                    )
                ).encode()
                (folder / k).write_bytes(raw)
                a["results"][k] = {
                    "state": "PASS",
                    "evidence": {"file": k, "sha256": digest(raw)},
                }
            gate(a, folder)
            (folder / "D01").write_bytes(b"changed")
            a["results"]["D02"]["evidence"] = "synthetic"
            a["results"]["D03"]["evidence"] = a["results"]["D04"]["evidence"]
            a["results"]["D05"] = {
                "state": "WAIVED",
                "owner": "x",
                "approval": "x",
                "reason": "x",
                "mitigation": "x",
                "expires": "2000-01-01",
            }
            with self.assertRaisesRegex(ValueError, "D01, D02, D03, D05"):
                gate(a, folder)
            del a["results"]["D01"]
            with self.assertRaisesRegex(ValueError, "Rule set"):
                gate(a, folder)


if __name__ == "__main__":
    unittest.main()
