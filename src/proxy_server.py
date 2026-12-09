from http.server import BaseHTTPRequestHandler, HTTPServer
import requests

TARGET_SERVER = 'http://127.0.0.1:8766'
PROXY_HOST = '127.0.0.1'
PROXY_PORT = 8877


class ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        target_url = self.path

        if self.path.startswith('/'):
            target_url = TARGET_SERVER + self.path

        try:
            response = requests.get(
                target_url,
                headers={
                    'User-Agent': self.headers.get('User-Agent'),
                    'Accept': self.headers.get('Accept')
                },
                timeout=10
            )

            self.send_response(response.status_code)
            self.send_header('Content-Type', response.headers.get('Content-Type'))
            self.send_header('X-Lab-Proxy', 'passed')
            self.end_headers()

            self.wfile.write(response.content)

        except requests.exceptions.RequestException as e:
            self.send_error(502, str(e))


if __name__ == '__main__':
    server = HTTPServer((PROXY_HOST, PROXY_PORT), ProxyHandler)
    print(f'Local proxy started: http://{PROXY_HOST}:{PROXY_PORT}')
    server.serve_forever()