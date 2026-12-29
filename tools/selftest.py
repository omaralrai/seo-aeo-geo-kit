import json,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from discovery import audit,gate,rules,root
c=json.loads((root/'tools/profile.example.json').read_text())
class Fixture(BaseHTTPRequestHandler):
    fault=''
    def log_message(self,*args): pass
    def do_GET(self):
        p=self.path
        o=c['origin']
        status=200
        body=''
        if p in c['public']:
            t=c['public'][p]
            body=f'<head><title>{t}</title><meta name="description" content="{t}"><link rel="canonical" href="{o+p}"></head><main><h1>{t}</h1><a href="/docs">Guide</a></main>'
        elif p=='/robots.txt':body='\n'.join(c['robots'])
        elif p=='/sitemap.xml':
            body='<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{o+x}</loc></url>' for x in c['public'])+'</urlset>'
        elif p=='/guide':status=301
        elif p=='/account':status=200 if self.fault=='private' else 401
        else:status=404
        self.send_response(status)
        self.send_header('Content-Type','text/html')
        if status==301:self.send_header('Location','/docs')
        if self.fault=='directive':self.send_header('X-Robots-Tag','noindex')
        self.end_headers()
        self.wfile.write(body.encode())
class Tests(unittest.TestCase):
    def test_web(self):
        with ThreadingHTTPServer(('127.0.0.1',0),Fixture) as server:
            c['origin']='http://127.0.0.1:'+str(server.server_port)
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                self.assertEqual(audit(c),['/','/docs'])
                for fault,reason in [('private','boundary'),('directive','robots')]:
                    Fixture.fault=fault
                    with self.assertRaisesRegex(ValueError,reason):audit(c)
            finally:server.shutdown()
    def test_gate(self):
        a=dict(commit='fixture',environment='local',inventory='fixture',scope_review='fixture',results={r['id']:dict(state='PASS',evidence='synthetic') for r in rules})
        gate(a)
        a['results']['D04']={'state':'WAIVED','expires':'2000-01-01','owner':'x','mitigation':'x','approval':'x','reason':'x'}
        with self.assertRaisesRegex(ValueError,'D04'):gate(a)
        del a['results']['D01']
        with self.assertRaisesRegex(ValueError,'rule set'):gate(a)
unittest.main()
