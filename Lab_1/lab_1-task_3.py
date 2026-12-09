import ssl, json, secrets, threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie

sessions = {}#dictionary that stores active sessions

class HTTPSHandler(BaseHTTPRequestHandler):

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")#serializes and encode a python object in JSON
        self.send_response(status)
        self.send_header("Content-Type", "application/json")#response data type, json
        self.send_header("Content-Length", str(len(body)))#response length in byte
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):#handles all HTTP GET requests on port 8443
        if self.path == '/':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'200 OK\n')
            return

        if self.path == '/me':
            cookie_header = self.headers.get("Cookie", "")#takes the cookie from the HTTP request
            cookies = SimpleCookie()
            cookies.load(cookie_header)
            session_cookie = cookies.get("session")#takes the session cookie
            if session_cookie is None:
                self.send_json(401, {"error": "Unauthorized"})
                return
            token = session_cookie.value
            user = sessions.get(token)
            if user is None:
                self.send_json(401, {"error": "Unauthorized"})
                return
            self.send_json(200, {"user": user})
            return
        self.send_json(404, {"error": "Not Found"})

    def do_POST(self):
        if self.path != '/login':
            self.send_json(404, {"error": "Not Found"})#discard all paths that are not '/login'
            return

        length = int(self.headers.get("Content-Length", 0))#read the body length
        body = self.rfile.read(length)

        try:
            data = json.loads(body)
            if not isinstance(data, dict):#checks is the deserialized object is a dictionary
                self.send_json(400, {"error": "Invalid JSON"})
                return
        except json.JSONDecodeError:
            self.send_json(400, {"error": "Invalid JSON"})
            return

        user = data.get("user")
        password = data.get("password")

        if not isinstance(user, str) or not user or password != "netsec":
            self.send_json(401, {"error": "Unauthorized"})
            return

        token = secrets.token_urlsafe(32)#generate a random web-safe 32 byte token
        sessions[token] = user
        response = json.dumps({"user": user}).encode("utf-8")#create the response adding the session cookie and the other headers
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Set-Cookie", f"session={token}; Path=/; Secure; HttpOnly; SameSite=Strict")
        self.end_headers()
        self.wfile.write(response)

class MTLSHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path != '/whoami':
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'404 Not Found\n')
            return

        cert = self.connection.getpeercert()#get the client certificate

        common_name = None#extract the Common Name

        for rdn in cert.get('subject', ()):#double for cycle because 'subject' have a nested tuples structure
            for key, value in rdn:
                if key == 'commonName':
                    common_name = value

        if common_name is None:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Client certificate has no CN\n')
            return

        body = common_name.encode('utf-8')#return the client certificate CN

        self.send_response(200)
        self.send_header('Content-Type', 'text/plain')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

server = HTTPServer(('0.0.0.0', 8443), HTTPSHandler)#create the HTTP server

context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)#create TLS context

context.load_cert_chain(certfile='certs/server.crt', keyfile='certs/server.key')#loads the server's certificate and key

server.socket = context.wrap_socket(server.socket, server_side=True)

print("HTTPS server listening on port 8443")

server_8444 = HTTPServer(('0.0.0.0', 8444), MTLSHandler)#create the mTLS server

context_8444 = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)#create TLS context for client authentication

context_8444.load_cert_chain(certfile='certs/server.crt', keyfile='certs/server.key')#load the server certificate

context_8444.load_verify_locations(cafile='certs/ca.crt')#load the CA that can authenticate clients

context_8444.verify_mode = ssl.CERT_REQUIRED#require a valid client certificate

server_8444.socket = context_8444.wrap_socket(server_8444.socket, server_side=True)#enable TLS on port 8444

print("mTLS server listening on port 8444")

threading.Thread(target=server.serve_forever, daemon=True).start()#start HTTPS server on port 8443 in a separate secondary thread

server_8444.serve_forever()#start the mTLS server on port 8444 in a primary thread