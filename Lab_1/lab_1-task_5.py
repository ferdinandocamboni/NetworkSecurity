from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

last_token = ""#global variable that store the last token received from endpoint POST /claim


class OnionHandler(BaseHTTPRequestHandler):

    def send_text(self, status, text):
        body = text.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.send_text(200, "Onion service online")

        elif self.path == "/claim":
            self.send_text(200, last_token)

        else:
            self.send_text(404, "Not found")

    def do_POST(self):
        global last_token

        if self.path != "/claim":
            self.send_text(404, "Not found")
            return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)

        last_token = body.decode("utf-8")
        self.send_text(200, "Claim received")

def run_server(address, port):#it creates a dedicated thread for any input request
    server = ThreadingHTTPServer(
        (address, port),
        OnionHandler
    )

    print(f"Server listening on {address}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    Thread(
        target=run_server,
        args=("127.0.0.1", 8080),
        daemon=True
    ).start()

    run_server("10.8.0.20", 8090)