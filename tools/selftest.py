"""Local acceptance suite. No external network or live user data."""

import copy
import datetime as dt
import json
import os
import re
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import citations
from answers import DEPENDS, find_claims, is_question, other_numbers
from arabic import fold
from crawl_policy import allowed, header_directives, parse_robots, policy
from discovery import (
    NS,
    Report,
    audit,
    crawl_site,
    digest,
    gate,
    init_profile,
    inspect_page,
    profile_problems,
    root,
    rules,
    scan,
)
from render import as_html, as_text

HEAD = '<html lang="en"><head><meta name="viewport" content="width=device-width">'
PAGE = HEAD + "<title>T</title></head><body><h1>Hello</h1>{}</body></html>"
SIMPLE = {"public": {"/": "Hello"}, "canary": "ZZ-MARKER"}


def inspect(body, profile=None, robots=(), stage="raw", marked=None):
    r = Report("profile" if profile else "single")
    inspect_page(r, "/", "https://e.org/", body, robots, stage, profile or {}, marked)
    return r.finish()


def names(report, level=None):
    return {f["check"] for f in report["findings"] if level in (None, f["level"])}


base_profile = json.loads((root / "tools/profile.example.json").read_bytes())


def rows(text):
    """Sentences in a plain table, so that anyone can add a line."""
    return [[x.strip() for x in row.split("|")] for row in text.strip().splitlines()]


# The same sentence in English and in Arabic must be listed for the same reason.
CLAIMS = rows("""
price | The plan costs 25 dinars a month. | تبلغ تكلفة الباقة 25 دينارًا في الشهر.
price | It costs 25 JOD. | السعر 25 د.أ.
price | From 100 Saudi riyals. | ابتداءً من ١٠٠ ريال سعودي.
price | From 1,500 riyals a year. | ابتداءً من ١٬٥٠٠ ريالًا في السنة.
price | From SAR 100 a month. | ابتداءً من 100 ر.س شهريًا.
price | Setup costs 350 dirhams. | تكلفة الإعداد ٣٥٠ درهمًا.
price | Hosting costs 5 dinars. | الاستضافة بـ٥ دنانير.
price | It costs $25. | تبلغ التكلفة 25$ فقط.
price | We raised 3 million dollars. | جمعنا 3 ملايين دولار.
number | More than 1,200 clients use it. | يستخدمه أكثر من ١٬٢٠٠ عميل.
number | We work with 35 clients. | نعمل مع 35 عميلًا.
number | We work with 7 clients. | نعمل مع ٧ عملاء.
number | 500+ companies trust us. | تثق بنا 500+ شركة.
number | We have more than 300 clients. | يزيد عدد عملائنا على 300.
number | We have 2 million users. | لدينا 2 مليون مستخدم.
number | 98% of files arrive. | يصل ٩٨٪ من الملفات.
number | 98 percent of files arrive. | يصل 98 بالمئة من الملفات.
number | Exports run 10x faster. | تضاعفت سرعة التصدير 10 أضعاف.
ranking | We are the best in Jordan. | نحن الأفضل في الأردن.
ranking | The best software studio in Amman. | أفضل استوديو برمجيات في عمّان.
ranking | We offer the best prices. | نقدّم أفضل الأسعار.
ranking | The best to-do app in Jordan. | أفضل تطبيق للمهام في الأردن.
ranking | The best time tracking software. | أفضل برنامج لتتبع الوقت.
ranking | The best bank in Jordan. | أفضل بنك في الأردن.
ranking | The best work environment. | أفضل بيئة عمل.
ranking | The best shawarma in Amman. | أفضل شاورما في عمّان.
ranking | Our app is the best way to send files. | تطبيقنا هو أفضل طريقة لإرسال الملفات.
ranking | The fastest way to send files. | أسرع طريقة لإرسال الملفات.
ranking | The leading studio in Jordan. | الاستوديو الرائد في الأردن.
ranking | A leading company in design. | وشركة رائدة في التصميم.
ranking | We are #1 in the region. | نحن رقم ١ في المنطقة.
ranking | The number one studio in Jordan. | الاستوديو الأول في الأردن.
ranking | The fastest service in Amman. | أسرع خدمة في عمّان.
ranking | The largest store in the country. | أكبر متجر في البلاد.
ranking | The most trusted name. | الاسم الأكثر ثقة.
ranking | World-class support. | دعم فني بمستوى عالمي.
ranking | An award-winning studio. | استوديو حائز على جوائز.
promise | We guarantee that your files arrive. | نضمن وصول ملفاتكم.
promise | And we guarantee it. | وسنضمنه لكم.
promise | Guaranteed results. | نتائج مضمونة.
promise | Comes with a one-year guarantee. | يأتي مع ضمان لمدة سنة.
promise | Support is always available. | الدعم متاح دائمًا.
promise | We never share your data. | لا نشارك بياناتكم أبدًا.
promise | Your data is never sold. | لا يتم بيع بياناتكم أبدًا.
promise | Credits never expire. | لا تنتهي صلاحية الرصيد أبدًا.
promise | Our service never breaks. | خدمتنا لا تتعطل مطلقًا.
promise | Our support never ends. | دعمنا لا ينتهي أبدًا.
promise | Your files never get sent to anyone. | لا تُرسل ملفاتكم إلى أحد أبدًا.
promise | The platform guarantees your rights. | تضمن المنصة حقوقكم.
promise | The company guarantees delivery too. | كما تضمن الشركة وصول الملفات.
promise | Don't worry we guarantee your rights. | لا تقلق فنحن نضمن لك حقوقك.
promise | We don't just guarantee delivery. | لا نضمن وصول الملفات فحسب.
promise | No worries, we are always with you. | لا داعي للقلق فنحن دائمًا معكم.
promise | Others are late, and we always arrive. | يتأخر الآخرون ونحن نصل دائمًا.
promise | Unlimited storage. | مساحة تخزين بلا حدود.
promise | Unlimited users. | عدد غير محدود من المستخدمين.
promise | Free forever. | مجاني إلى الأبد.
promise | A risk-free trial. | تجربة بلا مخاطر.
promise | A certified partner. | شريك معتمد.
promise | Compliant with privacy laws. | متوافق مع قوانين الخصوصية.
""")
# These use the same words without claiming anything.
NO_CLAIMS = rows("""
Small fixes never get done. | لا تُنجز الإصلاحات الصغيرة أبدًا.
Small fixes always get postponed. | تتأجّل الإصلاحات الصغيرة دائمًا.
An app that was never finished. | تطبيق لم يكتمل أبدًا.
The numbers never match. | لا تتطابق الأرقام أبدًا.
The best part of our day. | أفضل جزء من يومنا.
The best way to export is CSV. | أفضل طريقة للتصدير هي ملف CSV.
What is the best way to export? | ما أفضل طريقة للتصدير؟
We look for the best way to help. | نبحث عن أفضل طريقة للمساعدة.
The best ways to export records | أفضل الطرق لتصدير السجلات
Best practices for passwords. | أفضل الممارسات لكلمات المرور.
It is best to keep a copy. | من الأفضل أن تحتفظوا بنسخة.
We do our best to answer quickly. | نبذل أفضل ما لدينا للرد بسرعة.
Better results for your clients. | نتائج أفضل لعملائكم.
A better experience on every visit. | تجربة أفضل في كل زيارة.
Better results at a lower cost. | نتائج أفضل بتكلفة أقل.
Larger sites need more time. | تحتاج المواقع الأكبر حجمًا إلى وقت أطول.
A change for the better. | تغيير للأفضل.
As soon as possible. | في أسرع وقت ممكن.
Start now. | ابدأ الآن.
Then start today. | ثم ابدأ اليوم.
The first step is simple. | الخطوة الأولى بسيطة.
Our first office in Jordan. | افتتحنا فرعنا الأول في الأردن.
The first of January. | الأول من يناير.
Step #1: open the file. | الخطوة رقم 1: افتحوا الملف.
Use at least one number. | يجب أن تحتوي كلمة المرور على رقم واحد على الأقل.
We cannot guarantee a ranking. | لا يمكننا أن نضمن ترتيبًا محددًا.
Results are not guaranteed. | النتائج غير مضمونة.
We can't always answer at once. | لا نستطيع الرد دائمًا على الفور.
To ensure that files arrive. | لضمان وصول الملفات.
Within the budget. | ضمن الميزانية.
The project included a dashboard. | تضمّن المشروع لوحة تحكم.
The work also included a new logo. | كما تضمن العمل تصميم شعار جديد.
The content of the page. | مضمون الصفحة.
Quality assurance. | ضمان الجودة.
Social security. | مؤسسة الضمان الاجتماعي.
Entrepreneurs in Amman. | رواد الأعمال في عمّان.
Doctors Without Borders. | منظمة أطباء بلا حدود.
It depends on the type of file. | معتمد على نوع الملف.
It works with phones and tablets. | متوافق مع الهواتف والأجهزة اللوحية.
Dr. Ahmad wrote this in 2024. | كتبه د. أحمد عام 2024.
The meeting lasts 10 minutes. | يستغرق الاجتماع 10 دقائق.
""")
QUESTIONS = rows("""
How do I export my records | كيف أصدّر سجلاتي
How we work | كيف نعمل
How to export records | كيفية تصدير السجلات
And how do I pay? | وكيف أدفع
What is the difference between plans | ما الفرق بين الباقات
What do you need from us | ماذا تحتاجون منا
When can I cancel | متى يمكنني الإلغاء
Where are my files stored | أين تُحفظ ملفاتي
From where do I start? | من أين أبدأ
Why choose our studio | لماذا تختارون الاستوديو
Can I cancel at any time | هل يمكنني الإلغاء في أي وقت
How much does it cost | كم تبلغ التكلفة
Who we are | من نحن
Who owns the code | من يملك الشيفرة
Who is it for | لمن هذه الخدمة
Which plan suits me | أي باقة تناسبني
""")
NOT_QUESTIONS = rows("""
From idea to launch | من الفكرة إلى الإطلاق
From our work | من أعمالنا
From January to March | من يناير إلى مارس
After launch | ما بعد الإطلاق
Behind the scenes | ما وراء الكواليس
Any time and any place | أي وقت ومن أي مكان
For anyone in a hurry | لمن يبحث عن السرعة
Number of orders | كمية الطلبات
Wherever you are | أينما كنتم
Plans and prices | الباقات والأسعار
""")
LEANING = rows("""
As mentioned above, open the menu. | كما ذكرنا أعلاه، افتحوا القائمة.
Yes, as we explained. | نعم، وكما أوضحنا سابقًا.
No, see above. | لا، انظروا أعلاه.
See the previous section. | راجعوا القسم السابق.
Refer to the previous answer. | ارجعوا إلى الإجابة السابقة.
As above, it is free. | كما هو موضّح أعلاه، الخدمة مجانية.
(See below) for the prices. | (انظر الجدول أدناه) لمعرفة الأسعار.
""")
COMPLETE = rows("""
You can also export files as CSV. | كما يمكنكم تصدير الملفات بصيغة CSV.
Yes, it is free for five users. | نعم، الخدمة مجانية لخمسة مستخدمين.
Check the last orders in your account. | راجعوا الطلبات السابقة من صفحة الحساب.
Like any program, it needs updates. | مثل أي برنامج آخر، يحتاج إلى تحديث.
We have worked with such companies. | سبق لنا العمل مع شركات مشابهة.
""")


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
        if p in self.server.extra:
            status, headers, body = self.server.extra[p]
            headers = dict(headers)
            mime = headers.pop("Content-Type", mime)
        elif p in base_profile["public"]:
            t = base_profile["public"][p]
            body = f'{HEAD}<title>{t}</title><link rel="canonical" href="{o + p}"></head><main><h1>{t}</h1><p>CSV for paid plans</p><a href="/account">Account</a><a href="/docs">Guide</a></main>'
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
            s.extra = {}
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

    def tearDown(self):
        self.site.extra = {}

    def test_valid(self):
        self.assertEqual(self.good["findings"], [])
        self.assertTrue(self.good["summary"]["executed_checks_passed"])
        self.assertFalse(self.good["summary"]["full_compliance_verified"])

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
        self.assertEqual(names(r, "error"), set())
        self.assertIn("local address", as_text(r))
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
        self.assertFalse(r["summary"]["executed_checks_passed"])
        self.assertTrue(
            {"D02", "D05", "D06", "D10", "D11", "D12", "D15", "D19", "D22", "D25"}
            <= {f["rule"] for f in r["findings"]},
            as_text(r),
        )
        self.assertTrue(all(f["fix"] and f["severity"] for f in r["findings"]))
        self.assertIn("private marker", as_text(r))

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
            r, "/", "https://example.org/", "<title>X</title>", [], "raw", self.c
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
            self.assertFalse(
                json.loads(json_path.read_bytes())["summary"]["scan_completed"]
            )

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
                        observed="positive example for " + k,
                        utc="2026-12-29T10:00:00Z",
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

            def record(k, **changes):
                raw = json.dumps(
                    {
                        **json.loads((folder / k).read_bytes()),
                        **changes,
                    }
                ).encode()
                (folder / k).write_bytes(raw)
                a["results"][k] = {
                    "state": "PASS",
                    "evidence": {"file": k, "sha256": digest(raw)},
                }

            record("D06", observed="positive example for D04")
            later = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2)
            record("D07", utc=later.isoformat())
            record("D08", utc="yesterday")
            with self.assertRaisesRegex(ValueError, "D05, D06, D07, D08$"):
                gate(a, folder)
            del a["results"]["D01"]
            with self.assertRaisesRegex(ValueError, "Rule set"):
                gate(a, folder)

    def test_title_ignores_svg_and_optional_head(self):
        icon = "<svg><title>Menu</title></svg>"
        self.assertNotIn("page title", names(inspect(PAGE.format(icon))))
        self.assertNotIn("page title", names(inspect("<title>T</title><h1>H</h1>")))
        self.assertIn("page title", names(inspect("<h1>H</h1>" + icon)))
        two = PAGE.format("<title>Second</title>")
        self.assertIn("page title", names(inspect(two)))

    def test_robots_header_belongs_to_named_bot(self):
        self.assertEqual(
            names(inspect(PAGE.format(""), robots=["otherbot: noindex"])), set()
        )
        for value in ("noindex", "googlebot: noindex", "max-snippet: 5, noindex"):
            r = inspect(PAGE.format(""), robots=["otherbot: nofollow", value])
            self.assertEqual(names(r), {"search indexing"}, value)
        date = "unavailable_after: 25 Jun 2030 15:00:00 PST"
        self.assertEqual(len(header_directives([date])), 1)

    def test_canonical_target(self):
        link = '<title>T</title><link rel="canonical" href="{}">'
        for href, expected in (
            ("https://e.org/", False),
            ("https://e.org/index.html", False),
            ("https://other.example/", True),
        ):
            page = PAGE.format("").replace("<title>T</title>", link.format(href))
            self.assertEqual("canonical target" in names(inspect(page)), expected, href)
        self.assertIn("No canonical link", as_text(inspect(PAGE.format(""))))

    def test_json_ld(self):
        tag = '<script type="application/ld+json">{}</script>'
        bad = inspect(PAGE.format(tag.format('{"@type":"Thing",}')))
        self.assertEqual(names(bad), {"JSON-LD 1 syntax"})
        self.assertIn("line 1 column", bad["findings"][0]["observed"])
        self.assertEqual(
            names(inspect(PAGE.format(tag.format('{"name":"x"}')))), {"JSON-LD 1 type"}
        )
        graph = '{"@graph":[{"@type":"Thing"}]}'
        self.assertEqual(names(inspect(PAGE.format(tag.format(graph)))), set())

    def test_structure_advice(self):
        r = inspect('<title>T</title><img src="a.png"><a href="/x">Click here</a>')
        self.assertEqual(
            names(r, "warning"),
            {
                "main heading",
                "page language",
                "mobile viewport",
                "image alternatives",
                "descriptive links",
            },
        )
        self.assertTrue(r["summary"]["executed_checks_passed"])
        fine = '<img src="a.png" alt=""><a href="/x">Export guide</a>'
        self.assertEqual(names(inspect(PAGE.format(fine))), set())

    def test_insecure_resource_and_script_only_page(self):
        r = inspect(PAGE.format('<script src="http://e.org/a.js"></script>'))
        self.assertEqual(names(r), {"secure resources", "content without JavaScript"})

    def test_phrases(self):
        def run(html, **extra):
            return inspect(PAGE.format(html), dict(SIMPLE, **extra))

        need = {"answers": {"/": [{"heading": "Hello", "terms": ["paid plans, only"]}]}}
        base = {"canonical link"}
        split = "<p>For <b>paid</b> <a href='/x'>plans</a>, only.</p>"
        self.assertEqual(names(run(split, **need)), base)
        for hidden in (
            "<span hidden>paid plans, only</span>",
            "<div style='display: none'><i>paid plans, only</i></div>",
        ):
            r = run(hidden, **need)
            self.assertIn("hidden from readers", as_text(r))
        fact = {"facts": {"/": {"use": "local testing"}}}
        r = run("<p>For production, never for local testing.</p>", **fact)
        self.assertEqual(names(r, "warning"), {"approved fact: use wording"})
        r = run("<p>Not for sale. Good for local testing.</p>", **fact)
        self.assertEqual(names(r), base)
        r = run("<p>Free Forever</p>", forbidden={"/": ["free forever"]})
        self.assertIn("forbidden claim: free forever", names(r, "error"))

    def test_rendered_visibility(self):
        page = PAGE.format(
            "<style>.x{display:none}.up{text-transform:uppercase}</style>"
            "<p class='x'>secret answer</p><p class='up'>loud answer</p>"
            "<details><summary>More</summary><p>folded answer</p></details>"
        )
        page = page.replace("</head>", '<link rel="canonical" href="/faq"></head>')
        self.site.extra = {"/faq": (200, {}, page)}
        terms = ["secret answer", "loud answer", "folded answer"]
        r = audit(
            {
                "origin": self.site.origin,
                "public": {"/faq": "Hello"},
                "seeds": ["/faq"],
                "private": {},
                "canary": "ZZ-MARKER",
                "answers": {"/faq": [{"heading": "Hello", "terms": terms}]},
            }
        )
        self.assertEqual(names(r), {"answer under 'Hello': secret answer"}, as_text(r))
        self.assertEqual(r["findings"][0]["stages"], ["rendered"])

    def test_robots_rules(self):
        g = parse_robots(
            "\ufeffUser-agent: *\nDisallow: /private\nAllow: /private/ok$\n"
            "Disallow: /*.pdf$\n\nUser-Agent: GPTBot # training\nuser-agent: Other\n"
            "Sitemap: https://e.org/s.xml\nDisallow: /\nUser-agent: Bingbot\nDisallow:"
        )
        for bot, path, ok in (
            ("Googlebot", "/", True),
            ("Googlebot", "/private/x", False),
            ("Googlebot", "/private/ok", True),
            ("Googlebot", "/a.pdf", False),
            ("Googlebot", "/a.pdf?x=1", True),
            ("GPTBot", "/", False),
            ("Other", "/x", False),
            ("Bingbot", "/private/x", True),
        ):
            self.assertEqual(allowed(g, bot, path), ok, (bot, path))
        a = "User-agent: *\nDisallow: /a\nDisallow: /b"
        b = "# note\nuser-agent:*\n\nDisallow: /b # x\nDisallow: /a\nSitemap: https://e.org/s"
        self.assertEqual(policy(a), policy(b))
        self.assertNotEqual(policy(a), policy("User-agent: *\nDisallow: /a"))

    def test_robots_audit(self):
        def run(text, **extra):
            self.site.extra = {"/robots.txt": (200, {}, text)}
            return names(audit(dict(self.c, **extra)))

        lines = base_profile["robots"]
        self.assertEqual(run("# harmless\n\n" + "\n".join(lines)), set())
        block = ["User-agent: *", "Disallow: /"]
        self.assertEqual(run("\n".join(block), robots=block), {"Googlebot access"})
        self.assertEqual(
            run("\n".join(lines), crawlers={"GPTBot": False}), {"GPTBot access"}
        )

    def test_scan_reports_blocked_search_bots(self):
        text = "User-agent: OAI-SearchBot\nDisallow: /docs"
        self.site.extra = {"/robots.txt": (200, {}, text)}
        self.assertIn("OAI-SearchBot access", names(scan(self.site.origin + "/docs")))
        self.assertNotIn("OAI-SearchBot access", names(scan(self.site.origin + "/")))
        self.site.extra = {"/robots.txt": (503, {}, "")}
        self.assertIn("access is unknown", as_text(scan(self.site.origin + "/")))

    def test_refused_scan_is_explained(self):
        self.site.extra = {"/docs": (403, {}, "no")}
        r = scan(self.site.origin + "/docs")
        self.assertIn("could not finish", as_text(r))
        self.assertIn("refusing automated requests", as_text(r))
        self.assertFalse(r["summary"]["executed_checks_passed"])

    def test_bot_check_is_not_audited(self):
        self.small_site()
        wall = "<title>Just a moment...</title><p>Checking your browser</p>"
        self.site.extra["/a"] = (200, {}, wall)
        r = scan(self.site.origin + "/a")
        self.assertEqual(names(r), {"real page received"})
        self.assertFalse(r["summary"]["scan_completed"])
        r = crawl_site(self.site.origin, 20)
        self.assertIn("/a could not be read (a bot check", as_text(r))
        self.assertNotIn("/a", {c["path"] for c in r["checks"]})

    def test_crawl_prefers_links_to_sitemap(self):
        self.small_site()
        r = crawl_site(self.site.origin, 3)
        read = {c["path"] for c in r["checks"] if c["check"] == "page response"}
        self.assertEqual(read, {"/", "/a", "/b"})
        self.assertIn("At least 1 more", as_text(r))

    def test_failed_page_does_not_cascade(self):
        self.site.extra = {"/docs": (500, {}, "down")}
        r = audit(self.c)
        self.assertEqual(
            {(f["rule"], f["path"]) for f in r["findings"]}, {("D04", "/docs")}
        )

    def test_profile_messages(self):
        found = " ".join(profile_problems({"origin": "https://e.org/", "privat": {}}))
        for part in ("unknown field 'privat'", "'private' is required", "'canary'"):
            self.assertIn(part, found)
        good = {
            "origin": "https://e.org",
            "public": {"/": "x"},
            "seeds": ["/"],
            "private": {},
            "canary": "z",
        }
        self.assertEqual(profile_problems(good), [])
        self.assertEqual(profile_problems(base_profile), [])
        for change in (
            {"private": {"/a": "403"}},
            {"private": {"/": 403}},
            {"moves": {"/a": [301, "/nowhere"]}},
            {"moves": {"/a": 301}},
            {"errors": {"/a": 200}},
            {"facts": {"/": {"x": 5}}},
            {"answers": {"/": [{"heading": "x"}]}},
            {"crawlers": {"GPTBot": "no"}},
            {"robots": [1]},
            {"origin": "http://e.org"},
            {"seeds": [1]},
            {"moves": {"/a": [301, ["/"]]}},
        ):
            self.assertEqual(
                len(profile_problems(dict(good, **change))) > 0, True, change
            )

    def test_same_issue_is_reported_once(self):
        r = audit(dict(self.c, facts={"/": {"price": "Costs nothing"}}))
        self.assertEqual(len(r["findings"]), 1)
        self.assertEqual(r["findings"][0]["stages"], ["raw", "rendered"])
        self.assertEqual(r["findings"][0]["expected"], "Costs nothing")

    def test_reports_escape_and_never_leak(self):
        r = inspect(
            PAGE.format("ZZ-MARKER").replace("T</title>", "&lt;script&gt;x</title>"),
            dict(SIMPLE),
        )
        self.assertIn("private marker", names(r))
        for view in (as_text(r), as_html(r), json.dumps(r)):
            self.assertNotIn("ZZ-MARKER", view)
        self.assertNotIn("<script>x", as_html(r))
        r = scan(self.site.origin + "/docs?token=abc123")
        self.assertNotIn("abc123", json.dumps(r))

    def test_answers(self):
        def run(html):
            return inspect(PAGE.format(html))

        good = "<h2>How do I export?</h2><h3>Steps</h3><p>Choose Export, then CSV.</p>"
        self.assertEqual(names(run(good)), set())
        self.assertEqual(run(good)["coverage"]["D22"]["component"], "pass")
        for html, check in (
            ("<h2>Is it free?</h2><h2>Next</h2><p>x</p>", "questions have answers"),
            (
                "<h2>Is it free?</h2><p hidden>Yes, for 5 users.</p>",
                "questions have answers",
            ),
            ("<h2>Is it free?</h2><p>Yes.</p>", "answers stand alone"),
            (
                "<h2>Is it free?</h2><p>Yes, see above for the plans.</p>",
                "answers stand alone",
            ),
            (
                "<h2>\u0647\u0644 \u0647\u0648 \u0645\u062c\u0627\u0646\u064a\u061f</h2>",
                "questions have answers",
            ),
            (
                "<details><summary>Is it free?</summary></details>",
                "questions have answers",
            ),
        ):
            self.assertEqual(names(run(html)), {check}, html)
        faq = "<details><summary>Is it free?</summary><p>Free for five users.</p></details>"
        self.assertEqual(names(run(faq)), set())
        self.assertFalse(is_question("How to export records as a CSV file " * 4))
        self.assertIn("No question headings", as_text(run("<p>Hi</p>")))

    def test_markup_must_match_page(self):
        faq = {
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": "Is it free?",
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": "<p>Free for five users.</p>",
                    },
                }
            ],
        }
        offer = {"@type": ["Product"], "offers": {"@type": "Offer", "price": "1200.00"}}

        def run(data, html):
            tag = f'<script type="application/ld+json">{json.dumps(data)}</script>'
            return names(inspect(PAGE.format(html + tag)))

        self.assertEqual(
            run(faq, "<h2>Is it free?</h2><p>Free for <b>five</b> users.</p>"), set()
        )
        self.assertEqual(
            run(faq, "<h2>Is it free?</h2><p>Free for nine users.</p>"),
            {"FAQ markup matches page"},
        )
        self.assertEqual(run(offer, "<p>Only $1,200 today</p>"), set())
        self.assertEqual(
            run(offer, "<p>Only $1,300</p>"), {"price markup matches page"}
        )

    def test_claims(self):
        found = find_claims(
            ["Plans cost $10. We are the best in Jordan. The file opens in a new tab."],
            ["Plans cost $10"],
        )
        self.assertEqual(
            [(c["kinds"], c["matches_approved_fact"]) for c in found],
            [(["price"], True), (["ranking"], False)],
        )
        fact = "Exports include 10,000 records"
        self.assertEqual(other_numbers(fact, fact + "."), [])
        self.assertEqual(
            other_numbers(fact, "Exports include 5,000 records."),
            ["Exports include 5,000 records"],
        )
        self.assertEqual(other_numbers("Costs $10", "Costs $100"), ["Costs $100"])
        r = inspect(
            PAGE.format("<p>Costs $12 a month. Always ZZ-MARKER.</p>"),
            dict(SIMPLE, facts={"/": {"price": "Costs $10 a month"}}),
        )
        self.assertIn(
            "same numbers as approved: Costs $10 a month", names(r, "warning")
        )
        self.assertNotIn("ZZ-MARKER", json.dumps(r) + as_html(r))

    def same_in_both(self, table, check, expected):
        """Diacritics and direction marks are optional, so they must not matter."""
        for pair in table:
            for text in pair:
                for x in (text, re.sub("[\u064b-\u0652]", "", text), "\u200f" + text):
                    self.assertEqual(check(x), expected, text)

    def test_claims_in_both_languages(self):
        def kinds(text):
            return [c["kinds"] for c in find_claims([text])]

        for kind, *pair in CLAIMS:
            self.same_in_both([pair], kinds, [[kind]])
        self.same_in_both(NO_CLAIMS, kinds, [])
        self.assertEqual(kinds("يصل %98 من الملفات."), [["number"]])
        self.assertEqual(kinds("Use %20 for a space."), [])
        self.assertEqual(kinds("1,2" * 9000 + " clients."), [["number"]])
        price = "السعر 25 د. أ في الشهر."
        self.assertEqual(find_claims([price + " شكرًا."])[0]["text"], price)
        arabic = CLAIMS[0][2]
        self.assertEqual(find_claims([arabic], [arabic])[0]["text"], arabic)
        self.assertTrue(find_claims([arabic], [arabic])[0]["matches_approved_fact"])

    def test_questions_in_both_languages(self):
        self.same_in_both(QUESTIONS, is_question, True)
        self.same_in_both(NOT_QUESTIONS, is_question, False)
        self.assertFalse(is_question("كيف"))
        self.assertFalse(is_question("كيف أصدّر سجلاتي " * 7))

    def test_leaning_answers_in_both_languages(self):
        def leans(text):
            return bool(DEPENDS.match(fold(text)))

        self.same_in_both(LEANING, leans, True)
        self.same_in_both(COMPLETE, leans, False)
        html = "<h2>كيف أصدّر سجلاتي</h2><p>{}</p>"
        for answer, expected in (
            ("كما ذكرنا أعلاه، افتحوا القائمة.", {"answers stand alone"}),
            ("نَعَمْ، مَجَّانًا.", {"answers stand alone"}),
            ("افتحوا القائمة ثم اختاروا «تصدير».", set()),
        ):
            r = inspect(PAGE.format(html.format(answer)))
            self.assertEqual(names(r), expected, answer)

    def test_arabic_spelling(self):
        self.assertEqual(fold("\u200fكَيْفَ أَبْدَأُ"), fold("كيف أبدأ"))
        self.assertEqual(fold("١٬٢٠٠٫٥٪"), "1,200.5%")
        self.assertEqual(fold("\ufef7ي"), fold("لأي"))
        self.assertNotEqual(fold("ابدأ"), fold("أبدًا"))
        self.assertEqual(fold("Best price: $5"), "Best price: $5")

    def test_arabic_numbers_match(self):
        offer = json.dumps({"@type": "Offer", "price": "1200.00"})
        tag = f'<script type="application/ld+json">{offer}</script>'
        for price, expected in (
            ("١٬٢٠٠ دينار", set()),
            ("١٬٣٠٠ دينار", {"price markup matches page"}),
        ):
            r = inspect(PAGE.format(f"<p>السعر {price}</p>{tag}"))
            self.assertEqual(names(r), expected, price)
        fact = "تشمل الباقة 10,000 سجل"
        self.assertEqual(other_numbers(fact, "تشمل الباقة ١٠٬٠٠٠ سجل."), [])
        self.assertEqual(
            other_numbers(fact, "تشمل الباقة ٥٬٠٠٠ سجل."), ["تشمل الباقة ٥٬٠٠٠ سجل"]
        )

    def test_arabic_links_and_negation(self):
        for text, expected in (
            ("اضغط هنا", {"descriptive links"}),
            ("اقرأ المزيد \u2190", {"descriptive links"}),
            ("دليل تصدير السجلات", set()),
        ):
            r = inspect(PAGE.format(f'<a href="/x">{text}</a>'))
            self.assertEqual(names(r), expected, text)
        fact = dict(SIMPLE, facts={"/": {"use": "للاختبار المحلي"}})
        for text, expected in (
            ("هذه النسخة ليست للاختبار المحلي.", {"approved fact: use wording"}),
            ("ليست للبيع؛ هذه النسخة للاختبار المحلي.", set()),
        ):
            r = inspect(PAGE.format(f"<p>{text}</p>"), fact)
            self.assertEqual(names(r, "warning"), expected, text)

    def test_weak_pages_match_in_both_languages(self):
        for name in ("weak-en", "weak-ar", "fixed"):
            body = (root / f"examples/demo/{name}.html").read_text(encoding="utf8")
            self.site.extra[f"/{name}.html"] = (200, {}, body)
        found = []
        for name in ("weak-en", "weak-ar"):
            r = scan(f"{self.site.origin}/{name}.html", links=True)
            s = r["summary"]
            self.assertEqual((s["errors"], s["advisories"]), (0, 5), as_text(r))
            self.assertEqual(len(r["claims"]), 4)
            found.append(
                (
                    [(f["rule"], f["check"]) for f in r["findings"]],
                    [c["kinds"] for c in r["claims"]],
                )
            )
        self.assertEqual(*found)
        self.assertIn('<td dir="auto">نضمن وصول كل ملف.</td>', as_html(r))

    def test_redirected_output_keeps_arabic(self):
        import subprocess
        import sys

        body = (root / "examples/demo/weak-ar.html").read_text(encoding="utf8")
        self.site.extra = {"/weak-ar.html": (200, {}, body)}
        # The C locale causes elsewhere what an old code page causes on Windows.
        env = dict(os.environ, PYTHONUTF8="0", PYTHONCOERCECLOCALE="0", LC_ALL="C")
        env.pop("PYTHONIOENCODING", None)
        url = self.site.origin + "/weak-ar.html"
        done = subprocess.run(
            [sys.executable, str(root / "tools/discovery.py"), url],
            capture_output=True,
            check=False,
            env=env,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("نضمن وصول كل ملف.", done.stdout.decode("utf8"))

    def publish(self, **pages):
        """Publish small pages, each with the addresses in its hreflang links."""
        o = self.site.origin
        for name, links in pages.items():
            tags = "".join(
                f'<link rel="alternate" hreflang="{code}" href="{address}">'
                for code, address in (x.split("=", 1) for x in links.split())
            ).replace("href=\"/", f'href="{o}/')
            self.site.extra[f"/{name}"] = (
                200,
                {},
                f"{HEAD}<title>Page {name}</title>{tags}</head><h1>{name}</h1>"
                "<a href='/en'>English</a> <a href='/ar'>Arabic</a>",
            )

    def language_findings(self, r):
        return {(f["check"], f["level"]) for f in r["findings"] if f["rule"] == "D20"}

    def test_language_links(self):
        both = "en=/en ar=/ar"
        self.site.extra["/start"] = (302, {"Location": "/en"}, "")
        for en, ar, expected in (
            (both, both, None),
            (both + "#top", both, None),
            # A default address may send visitors on to their own language.
            (both + " x-default=/start", both, None),
            (both + " fr=/start", both, ("language versions load", "warning")),
            (both + " fr=/gone", both, ("language versions load", "error")),
            ("ar=/ar", both, ("language links include this page", "warning")),
            (both, "ar=/ar", ("language versions link back", "warning")),
            (
                "en=/en ar=ar",
                both,
                ("language links are full addresses", "warning"),
            ),
            (
                both + " fr=http://[bad",
                both,
                ("language links are full addresses", "warning"),
            ),
        ):
            self.publish(en=en, ar=ar)
            r = scan(self.site.origin + "/en", links=True)
            found = self.language_findings(r)
            self.assertEqual(found, {expected} if expected else set(), (en, ar))
        r = scan(self.site.origin + "/docs", links=True)
        self.assertEqual(r["coverage"]["D20"]["component"], "unchecked")
        # The home page has the same address with and without its final slash.
        self.publish(en="en=/ ar=/ar")
        self.site.extra["/"] = self.site.extra["/en"]
        r = scan(self.site.origin)
        self.assertEqual(self.language_findings(r), set())

    def test_unopened_language_versions_are_unknown(self):
        o = self.site.origin
        self.publish(en="en=/en ar=/ar", ar="ar=/ar")
        r = scan(o + "/en")
        self.assertEqual(self.language_findings(r), set())
        self.assertIn("Language versions not opened: 1 of 1", as_text(r))
        self.assertIn("Add --links", as_text(r))
        # Another site is never requested.
        self.publish(en="en=/en ar=https://other.example/ar")
        r = scan(o + "/en", links=True)
        self.assertEqual(self.language_findings(r), set())
        self.assertIn("link back is unknown", as_text(r))

    def test_language_links_across_a_site(self):
        both = "en=/en ar=/ar"
        self.publish(en=both, ar=both, fr="fr=/fr en=/en")
        profile = dict(
            SIMPLE,
            origin=self.site.origin,
            public={"/fr": "fr", "/en": "en", "/ar": "ar"},
            seeds=["/fr"],
            private={},
        )
        for r in (crawl_site(self.site.origin + "/fr", 9), audit(profile)):
            # English and Arabic list each other. Neither of them lists French.
            self.assertEqual(
                [(f["path"], f["check"]) for f in r["findings"] if f["rule"] == "D20"],
                [("/fr", "language versions link back")],
            )

    def test_arabic_addresses(self):
        """Browsers show Arabic words in an address. Servers receive codes."""
        o = self.site.origin
        word, upper = "/خدمات", "/%D8%AE%D8%AF%D9%85%D8%A7%D8%AA"
        spellings = (word, upper, upper.lower())
        for written in spellings:
            self.site.extra = {}
            links = f'<link rel="canonical" href="{o}{written}">'
            links += f'<link rel="alternate" hreflang="ar" href="{o}{written}">'
            page = PAGE.format("").replace("</head>", links + "</head>")
            self.assertIn(links, page)
            for x in spellings:
                self.site.extra[x] = (200, {}, page)
            rule = f"User-agent: GPTBot\nDisallow: {written}"
            self.site.extra["/robots.txt"] = (200, {}, rule)
            for asked in spellings:
                r = scan(o + asked)
                self.assertEqual(r["findings"], [], (written, asked))
                self.assertIn("GPTBot (AI training use) is blocked", as_text(r))

    def small_site(self):
        o = self.site.origin

        def page(path, title, html):
            link = f'<link rel="canonical" href="{o}{path}"></head>'
            body = (
                HEAD + f"<title>{title}</title>{link}<body><h1>{title} page</h1>{html}"
            )
            return (200, {}, body)

        self.site.extra = {
            "/": page(
                "/",
                "Home",
                '<a href="/a">Go to A</a><a href="/old">Old address</a>'
                '<a href="/members">Members</a><a href="/file.pdf">The file</a>'
                '<a href="/a?sort=1">Sorted list</a>',
            ),
            "/a": page("/a", "Alpha", '<a href="/b#x">Go to B</a>'),
            "/b": page("/b", "Beta", '<a href="/">Back home</a>'),
            "/alone": page("/alone", "Alone", ""),
            "/old": (301, {"Location": "/a"}, ""),
            "/members": (302, {"Location": "/login?next=/members"}, ""),
            "/login?next=/members": (
                200,
                {"X-Robots-Tag": "noindex"},
                page("/login", "Login", "")[2],
            ),
            "/file.pdf": (200, {"Content-Type": "application/pdf"}, "x"),
            "/a?sort=1": page("/a", "Alpha", ""),
            "/robots.txt": (200, {}, "User-agent: *\nDisallow: /secret"),
            "/sitemap.xml": (
                200,
                {},
                f'<urlset xmlns="{NS[1:-1]}">'
                + "".join(
                    f"<url><loc>{o}{p}</loc></url>" for p in ("/", "/a", "/b", "/alone")
                )
                + "</urlset>",
            ),
        }

    def test_crawl(self):
        self.small_site()
        r = crawl_site(self.site.origin, 20)
        self.assertEqual(names(r, "error"), set(), as_text(r))
        alone = [f for f in r["findings"] if f["check"] == "page has an incoming link"]
        self.assertEqual([f["path"] for f in alone], ["/alone"])
        self.assertIn("addresses with parameters", as_text(r))

        self.small_site()
        status, headers, body = self.site.extra["/b"]
        body = body.replace("Beta</title>", "Alpha</title>").replace(
            "Back home", "here"
        )
        body += '<a href="/gone">Gone page</a><a href="/secret/x">Secret page</a>'
        self.site.extra["/b"] = (status, headers, body)
        r = crawl_site(self.site.origin, 20)
        self.assertEqual(names(r, "error"), {"linked page works"})
        self.assertIn("HTTP 404, from /b", as_text(r))
        self.assertLessEqual(
            {"title is unique", "descriptive links"}, names(r, "warning")
        )
        self.assertIn("robots.txt disallows", as_text(r))
        self.assertIn("Good to know", as_html(r))

        self.small_site()
        r = crawl_site(self.site.origin, 2)
        self.assertIn("Raise --crawl", as_text(r))
        self.assertNotIn("page has an incoming link", {c["check"] for c in r["checks"]})
        with self.assertRaises(ValueError):
            crawl_site(self.site.origin, 0)

    def test_crawl_groups_shared_problems(self):
        self.small_site()
        for p in ("/", "/a", "/b"):
            status, headers, body = self.site.extra[p]
            self.site.extra[p] = (status, headers, body.replace(' lang="en"', ""))
        r = crawl_site(self.site.origin, 20)
        shared = [f for f in r["findings"] if f["check"] == "page language"]
        self.assertEqual(len(shared), 1)
        self.assertEqual(sorted(shared[0]["pages"]), ["/", "/a", "/b"])

    def test_init_makes_a_profile_that_audits_clean(self):
        self.small_site()
        profile, todo = init_profile(self.site.origin, 20)
        self.assertEqual(profile_problems(profile), [])
        self.assertEqual(set(profile["public"]), {"/", "/a", "/b", "/alone"})
        self.assertEqual(profile["moves"], {"/old": [301, "/a"]})
        self.assertEqual(
            profile["private"],
            {"/members": {"status": 302, "login": "/login?next=/members"}},
        )
        self.assertEqual(profile["sitemap"], "/sitemap.xml")
        self.assertTrue({"/file.pdf", "/a?sort=1"} <= set(profile["other"]))
        self.assertTrue(any("canary" in x for x in todo))
        self.small_site()
        r = audit(profile)
        self.assertEqual(names(r, "error"), {"reachable"}, as_text(r))
        self.assertEqual(
            [f["path"] for f in r["findings"] if f["level"] == "error"], ["/alone"]
        )

    def test_citations(self):
        head = "date,surface,country,prompt_id,prompt,branded,run,status,answer,links,claims\n"
        rows = (
            'd,S,JO,1,Best tool?,no,1,valid,"Acme, or Foo",https://docs.acme.com/x,supported\n'
            "d,S,JO,1,Best tool?,no,2,valid,Acmeville only,https://notacme.com/acme.com,\n"
            "d,S,JO,1,Best tool?,no,3,missing,,,\n"
            "d,S,JO,2,Is Acme good?,yes,1,valid,ACME is.,,contradicted\n"
        )
        d = citations.score(
            citations.read_runs(("\ufeff" + head + rows).encode()),
            ["Acme"],
            "www.acme.com",
            ["Foo"],
        )
        plain, branded = d["groups"]
        self.assertEqual(plain["mentioned"], {"count": 1, "of": 2, "percent": 50.0})
        self.assertEqual(plain["linked"]["count"], 1)
        self.assertEqual(plain["missing"], {"count": 1, "of": 3, "percent": 33.3})
        self.assertEqual(plain["supported"], {"count": 1, "of": 1, "percent": 100.0})
        self.assertEqual(plain["competitors"]["Foo"]["count"], 1)
        self.assertEqual(plain["inconsistent_prompts"], 1)
        self.assertEqual(branded["mentioned"]["count"], 1)
        self.assertEqual(branded["supported"]["count"], 0)
        self.assertIn("1 of 2 (50.0%)", citations.as_text(d))
        self.assertEqual(len(citations.read_runs(citations.template().encode())), 2)
        semi = (head + rows.splitlines()[2]).replace(",", ";").encode()
        self.assertEqual(citations.read_runs(semi)[0]["status"], "missing")
        with self.assertRaisesRegex(ValueError, "row 2: branded"):
            citations.read_runs((head + "d,S,JO,1,P,maybe,1,missing,,,\n").encode())
        with self.assertRaisesRegex(ValueError, "Missing columns"):
            citations.read_runs(b"a,b\n1,2\n")

    def test_commands(self):
        import subprocess
        import sys

        self.small_site()
        status, headers, body = self.site.extra["/b"]
        arabic = "\u062a\u0635\u062f\u064a\u0631"
        self.site.extra["/b"] = (status, headers, body.replace("Beta", arabic))
        with tempfile.TemporaryDirectory() as d:

            def run(*args, code=0):
                # cp1252 is what redirected output uses on many Windows machines.
                done = subprocess.run(
                    [sys.executable, str(root / "tools/discovery.py"), *args],
                    cwd=d,
                    capture_output=True,
                    check=False,
                    env=dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"),
                )
                self.assertEqual(done.returncode, code, done.stderr)
                return (done.stdout + done.stderr).decode("cp1252")

            run(self.site.origin + "/b")
            self.assertIn("4 public pages", run("init", self.site.origin))
            saved = Path(d, "discovery-profile.json").read_text(encoding="utf8")
            self.assertIn(arabic, saved)
            self.assertIn("already exists", run("init", self.site.origin, code=2))
            run("citations-template")
            brand = ("--brand", "Acme", "--domain", "https://acme.com/")
            self.assertIn("Mentioned", run("citations", "ai-answers.csv", *brand))
            self.assertIn("needs --brand", run("citations", "ai-answers.csv", code=2))
            self.assertIn("needs a URL", run("init", code=2))
            run(
                self.site.origin, "--crawl", "5", "--html", "r.html", "--json", "r.json"
            )
            self.assertIn(arabic, Path(d, "r.json").read_text(encoding="utf8"))

    def test_demo_pages(self):
        for name in ("broken", "fixed"):
            body = (root / f"examples/demo/{name}.html").read_text(encoding="utf8")
            self.site.extra[f"/{name}.html"] = (200, {}, body)
        r = scan(self.site.origin + "/broken.html", links=True)
        self.assertEqual((r["summary"]["errors"], r["summary"]["advisories"]), (5, 8))
        self.assertIn("5 problems to fix", as_text(r))
        r = scan(self.site.origin + "/fixed.html", links=True)
        self.assertEqual(r["findings"], [])


if __name__ == "__main__":
    unittest.main()
