from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import time


class NetworkLabHandler(BaseHTTPRequestHandler):
    limited_requests = 0
    unavailable_requests = 0
    error_requests = 0

    def send_json(self, status_code, response, headers=None):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')

        if headers:
            for name, value in headers.items():
                self.send_header(name, value)

        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def do_GET(self):
        if self.path == '/ok':
            response = {
                'status': 'ok',
                'message': 'Local server is working'
            }
            self.send_json(200, response)

        elif self.path == '/headers':
            response = {
                'user_agent': self.headers.get('User-Agent'),
                'student_group': self.headers.get('X-Student-Group'),
                'accept': self.headers.get('Accept')
            }
            self.send_json(200, response)

        elif self.path == '/limited':
            NetworkLabHandler.limited_requests += 1

            if NetworkLabHandler.limited_requests == 1:
                self.send_json(
                    429,
                    {'error': 'Too Many Requests'},
                    {'Retry-After': '2'}
                )
            else:
                self.send_json(200, {'status': 'ok'})

        elif self.path == '/unavailable':
            NetworkLabHandler.unavailable_requests += 1

            if NetworkLabHandler.unavailable_requests <= 2:
                self.send_json(503, {'error': 'Service Unavailable'})
            else:
                self.send_json(200, {'status': 'ok'})

        elif self.path == '/forbidden':
            self.send_json(403, {'error': 'Forbidden'})

        elif self.path == '/missing':
            self.send_json(404, {'error': 'Not Found'})

        elif self.path == '/slow':
            time.sleep(5)
            self.send_json(200, {'status': 'ok'})

        elif self.path == '/error':
            self.send_json(500, {'error': 'Internal Server Error'})

        elif self.path == '/error_recovery':
            NetworkLabHandler.error_requests += 1

            if NetworkLabHandler.error_requests <= 2:
                self.send_json(500, {'error': 'Internal Server Error'})
            else:
                self.send_json(200, {'status': 'ok'})

        elif self.path == '/reset':
            NetworkLabHandler.limited_requests = 0
            NetworkLabHandler.unavailable_requests = 0
            NetworkLabHandler.error_requests = 0
            self.send_json(200, {'status': 'reset'})

        else:
            self.send_json(404, {'error': 'Unknown endpoint'})


if __name__ == '__main__':
    server = HTTPServer(('127.0.0.1', 8766), NetworkLabHandler)
    print('Local server started: http://127.0.0.1:8766')
    server.serve_forever()
