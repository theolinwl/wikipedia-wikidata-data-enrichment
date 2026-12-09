from http.server import BaseHTTPRequestHandler, HTTPServer
import requests
from urllib.parse import urlparse

TARGET_SERVER = 'http://127.0.0.1:8766'
PROXY_HOST = '127.0.0.1'
PROXY_PORT = 8877
ALLOWED_NETLOCS = {'127.0.0.1:8766', 'localhost:8766'}


class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        target_url = self.path
        if self.path.startswith('/'):
            target_url = TARGET_SERVER + self.path
        else:
            if urlparse(self.path).netloc not in ALLOWED_NETLOCS:
                self.send_error(403, 'Target not allowed')
                return

        forward_headers = {
            name: self.headers[name]
            for name in ('User-Agent', 'Accept', 'X-Student-Group')
            if self.headers.get(name)
        }

        try:
            response = requests.get(
                target_url,
                headers=forward_headers,
                timeout=10
            )

            self.send_response(response.status_code)
            self.send_header(
                'Content-Type', response.headers.get('Content-Type', 'application/json')
            )
            self.send_header('X-Lab-Proxy', 'passed')
            self.end_headers()

            self.wfile.write(response.content)

        except requests.exceptions.RequestException as e:
            self.send_error(502, str(e))


if __name__ == '__main__':
    server = HTTPServer((PROXY_HOST, PROXY_PORT), ProxyHandler)
    print(f'Local proxy started: http://{PROXY_HOST}:{PROXY_PORT}')
    server.serve_forever()
