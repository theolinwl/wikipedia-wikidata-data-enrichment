from http.server import BaseHTTPRequestHandler, HTTPServer
import json


class NetworkLabHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/ok':
            response = {
                'status': 'ok',
                'message': 'Local server is working'
            }

        elif self.path == '/headers':
            response = {
                'user_agent': self.headers.get('User-Agent'),
                'student_group': self.headers.get('X-Student-Group'),
                'accept': self.headers.get('Accept')
            }

        else:
            self.send_response(404)
            self.end_headers()
            return

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()

        self.wfile.write(
            json.dumps(response).encode('utf-8')
        )


if __name__ == '__main__':
    server = HTTPServer(('localhost', 8000), NetworkLabHandler)
    print('Local server started: http://localhost:8000')
    server.serve_forever()