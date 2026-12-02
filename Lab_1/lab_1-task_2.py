from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import json

HOST = "0.0.0.0"
PORT = 8080

notes_db: dict[int, str] = {}#in memory dictionary that works like a database
next_id = 1#counter used to assign unique IDs
#Support methods
class MiniAPIHandler(BaseHTTPRequestHandler):
    """HTTP request handler implementing routing, JSON echo, and /notes REST API."""
    def send_json(self, status_code: int, payload: dict) -> None:
        """Serialize a dictionary to JSON and send it with the appropriate headers."""
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_empty(self, status_code: int) -> None:
        """Send an HTTP response without a body"""
        self.send_response(status_code)
        self.end_headers()

    def _is_notes_endpoint(self, path: str) -> bool:
        """Check whether the path targets /notes or a subpath /notes/..."""
        return path == "/notes" or path.startswith("/notes/")

    def _extract_note_id(self, path: str) -> int | None:
        """Extract the numeric note ID from /notes/<id>"""
        raw_id = path[len("/notes/"):]
        return int(raw_id) if raw_id.isdigit() else None
#Requests management
    def do_GET(self) -> None:
        parsed_url = urlparse(self.path)
        path = parsed_url.path#takes the request's path
        query_params = parse_qs(parsed_url.query)#takes the query params

        if path == "/":
            body = b"200 OK\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        elif path == "/echo":
            msg_text = query_params.get("msg", [""])[0]#extract the text from query params
            self.send_json(200, {"msg": msg_text})

        elif path in ("/notes", "/notes/"):
            self.send_json(405, {"error": "Method Not Allowed"})#not allowed in the case of not specified ID

        elif path.startswith("/notes/"):
            note_id = self._extract_note_id(path)#extract the ID, if it is int return status code 200 otherwise return status code 404
            if note_id is None or note_id not in notes_db:
                self.send_json(404, {"error": "Not Found"})
                return
            self.send_json(200, {"id": note_id, "text": notes_db[note_id]})

        else:
            self.send_json(404, {"error": "Not Found"})
#Notes creation
    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path in ("/notes", "/notes/"):
            #1 Validate Content-Type header
            content_type = self.headers.get("Content-Type", "")
            if content_type.split(";")[0].strip().lower() != "application/json":#ignores additional params and verify the media type
                self.send_json(415, {"error": "Unsupported Media Type"})
                return
            #2 Read and parse JSON body
            try:
                content_length = int(self.headers.get("Content-Length", 0))#read the Content-Length from the request
                raw_body = self.rfile.read(content_length)
                data = json.loads(raw_body.decode("utf-8"))#deserializes the request's body
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                self.send_json(400, {"error": "Bad Request"})
                return
            #3 Validate JSON schema
            if not isinstance(data, dict) or not isinstance(data.get("text"), str):#checks if the deserialized object is a dictionary with a 'text' field
                self.send_json(400, {"error": "Bad Request"})
                return
            #4 Store the note and return its assigned ID
            global next_id
            note_id = next_id
            notes_db[note_id] = data["text"]
            next_id += 1

            self.send_json(201, {"id": note_id})

        elif path.startswith("/notes/"):
            self.send_json(405, {"error": "Method Not Allowed"})

        else:
            self.send_json(404, {"error": "Not Found"})
#Notes deletion
    def do_DELETE(self) -> None:
        path = urlparse(self.path).path

        if path in ("/notes", "/notes/"):
            self.send_json(405, {"error": "Method Not Allowed"})#not allowed in the case of not specified ID

        elif path.startswith("/notes/"):
            note_id = self._extract_note_id(path)#extract the ID, if it exists delete the note otherwise return status code 404
            if note_id is None or note_id not in notes_db:
                self.send_json(404, {"error": "Not Found"})
                return

            del notes_db[note_id]
            self.send_empty(204)

        else:
            self.send_json(404, {"error": "Not Found"})

    def _handle_unsupported_method(self) -> None:
        """Return 405 on /notes endpoints and 404 on any other path"""
        path = urlparse(self.path).path
        if self._is_notes_endpoint(path):
            self.send_json(405, {"error": "Method Not Allowed"})
        else:
            self.send_json(404, {"error": "Not Found"})

    def do_PUT(self) -> None:
        self._handle_unsupported_method()

    def do_PATCH(self) -> None:
        self._handle_unsupported_method()


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), MiniAPIHandler)
    print(f"[*] HTTP server listening on {HOST}:{PORT}...")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Server shutting down...")