"""Optional local Web Serial origin. Serves only public application files."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        route={'/':('index.html','text/html'),'/analysis.js':('analysis.js','text/javascript')}
        for filename in ('screening.js','gait-model.js','relative-model.js'):
            route['/'+filename]=(filename,'text/javascript')
        if self.path not in route:
            self.send_error(404)
            return
        name,mime=route[self.path]
        data=Path(__file__).with_name(name).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as server:
        print('Open http://127.0.0.1:8765/ in Chrome or Edge. Ctrl+C stops the server.')
        webbrowser.open('http://127.0.0.1:8765/')
        try: server.serve_forever()
        except KeyboardInterrupt: pass
