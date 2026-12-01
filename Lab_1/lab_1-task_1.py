import socket, threading

HOST = "0.0.0.0"
PORT = 9001
BUFFER_SIZE = 1024

kv_store: dict[str, str] = {}#dictionary used like database for key-value storage
kv_lock = threading.Lock()#mutual exclusion lock used to guarantee that only one thread at time can operate on the dictionary

def process_command(line: str) -> str:
    """
    Parse and execute a single protocol command.
    Returns the response string (without trailing newline).
    """
    if line == "PING":
        return "PONG"#if the method receive in input the string  "PIGN" it returns exacly the string "PONG"

    if line.startswith("ECHO "):#checks if the input string starts with "ECHO"
        _, text = line.split(" ", 1)#split the input string to obtain the text
        return text

    if line.startswith("SET "):#checks if the input string starts with "SET"
        parts = line.split(" ", 2)#split the input string to obtain the key-value couple
        if len(parts) < 3 or not parts[1] or not parts[2]:#checks if all three parts are presents
            return "ERR"
        key, value = parts[1], parts[2]
        with kv_lock:#obtains the lock to operate on the dictionary
            kv_store[key] = value#writes on the dictionary
        return "OK"

    if line.startswith("GET "):#checks if the input string starts with "GET"
        parts = line.split(" ", 1)#split the input string to obtain the key
        if len(parts) < 2 or not parts[1] or " " in parts[1]:#checks if key is present and if it is non-empty and without spaces
            return "ERR"
        key = parts[1]
        with kv_lock:#obtains the lock to operate on the dictionary
            value = kv_store.get(key)#search the key in memory
        return value if value is not None else "NOT_FOUND"

    return "ERR"

def handle_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    """Handle a single client connection, managing TCP framing and responses."""
    print(f"[+] Connection established from {addr}")
    buffer = ""#for all clients is created a buffer

    with conn:#through using the context manager it can close a connection automatically at the blok end
        while True:
            try:
                raw_data = conn.recv(BUFFER_SIZE)
            except ConnectionResetError:
                print(f"[-] Connection reset by {addr}")
                break

            if not raw_data:#in TCP receive 0 byte means that connection is closed form the client
                print(f"[-] Connection closed by {addr}")
                break

            buffer += raw_data.decode("utf-8", errors="ignore")#decode inputs bytes and add it in the buffer

            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)#takes the first complete line from the buffer
                clean_line = line.strip("\r")

                if not clean_line:#ignore empty lines
                    continue

                response = process_command(clean_line)
                conn.sendall(f"{response}\n".encode("utf-8"))#sell the response complete
                print(f"[{addr}] {clean_line} -> {response}")

def start_server() -> None:
    """Initialize and run the multithreaded TCP server."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:#create the TCP IPv4 socket
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((HOST, PORT))#combine the socket with dedicated address and port
        server_socket.listen()#makes the socket ready for new connections
        print(f"[*] Server listening on {HOST}:{PORT}...")

        while True:
            conn, addr = server_socket.accept()#it waits a connection from a client
            client_thread = threading.Thread(
                target=handle_client,
                args=(conn, addr),
                daemon=True,
            )
            client_thread.start()

if __name__ == "__main__":
    try:
        start_server()
    except KeyboardInterrupt:
        print("\n[*] Server shutting down...")