#!/usr/bin/env python3
"""Local preview: serve the site and proxy /img/v1/* to the image dataset,
   so the grid and the studio show real pictures on localhost.
   python3 tools/preview-server.py [port]"""
import http.server, socketserver, urllib.request, urllib.parse, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REMOTE = 'https://huggingface.co/datasets/Nick021402/ansarabilal-art-images/resolve/main/v1/'
REMOTE = 'https://huggingface.co/datasets/Nick021402/ansaribilal-art-images/resolve/main/v1/'

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)
    def do_GET(self):
        if self.path.startswith('/img/v1/'):
            rest = self.path[len('/img/v1/'):]
            url = REMOTE + urllib.parse.quote(rest)
            try:
                with urllib.request.urlopen(url, timeout=20) as r:
                    data = r.read()
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'public, max-age=86400')
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                self.send_response(404); self.end_headers()
            return
        return super().do_GET()
    def log_message(self, *a):
        pass

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(('127.0.0.1', port), H) as s:
        print('http://127.0.0.1:%d' % port, flush=True)
        s.serve_forever()
