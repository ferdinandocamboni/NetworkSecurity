import socket
import struct
import sys
import zlib

HOST = "0.0.0.0"          # Ascolta su tutte le interfacce (inclusa la VPN)
PORT = 9101

KEY = bytes.fromhex("077487662556ba33f99edc")
HANDLE_CHALLENGE = 0x0040
HANDLE_COMMAND   = 0x0043
HANDLE_STATUS    = 0x0045


def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def build_frame(op: int, counter: int, challenge: bytes) -> bytes:
    pt7 = struct.pack("<BH", op, counter) + challenge
    crc = zlib.crc32(pt7) & 0xFFFFFFFF
    plaintext = pt7 + struct.pack("<I", crc)
    return xor_bytes(plaintext, KEY)


def parse_frame(ciphertext: bytes) -> tuple[int, int, bytes, bool]:
    pt = xor_bytes(ciphertext, KEY)
    op, counter = struct.unpack("<BH", pt[:3])
    challenge = pt[3:7]
    crc_recv = struct.unpack("<I", pt[7:11])[0]
    crc_calc = zlib.crc32(pt[:7]) & 0xFFFFFFFF
    return op, counter, challenge, (crc_recv == crc_calc)


def handle_connection(conn: socket.socket, op_unlock: int, counter: int) -> None:
    with conn, conn.makefile("r", encoding="utf-8") as reader:
        line = reader.readline()
        if not line:
            print("[!] Connessione chiusa senza dati.")
            return

        line = line.strip()
        print(f"[<-] {line}")

        parts = line.split()
        if len(parts) != 3 or parts[0] != "NOTIFY":
            print(f"[!] Formato inatteso: {line!r}")
            return

        recv_handle = int(parts[1], 16)
        challenge = bytes.fromhex(parts[2])
        if recv_handle != HANDLE_CHALLENGE or len(challenge) != 4:
            print(f"[!] Handle (0x{recv_handle:04x}) o lunghezza challenge ({len(challenge)}) inattesi.")
            return

        frame = build_frame(op_unlock, counter, challenge)
        reply = f"WRITE 0x{HANDLE_COMMAND:04x} {frame.hex()}\n"
        conn.sendall(reply.encode("utf-8"))
        print(f"[->] {reply.strip()}  (op=0x{op_unlock:02x}, counter={counter})")

        # Legge lo status frame di risposta (e eventuali messaggi successivi)
        for resp in reader:
            resp = resp.strip()
            if not resp:
                continue
            print(f"[<-] {resp}")
            rparts = resp.split()
            if len(rparts) == 3 and rparts[0] == "NOTIFY" and int(rparts[1], 16) == HANDLE_STATUS:
                status_raw = bytes.fromhex(rparts[2])
                if len(status_raw) == 11:
                    st_code, st_cnt, st_chal, crc_ok = parse_frame(status_raw)
                    print(
                        f"     decifrato: status=0x{st_code:02x} | "
                        f"counter={st_cnt} | chal_ok={st_chal == challenge} | crc_ok={crc_ok}"
                    )


def main() -> None:
    op_unlock = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x01
    counter = int(sys.argv[2], 0) if len(sys.argv) > 2 else 828

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((HOST, PORT))
        srv.listen(5)
        print(f"[*] In ascolto su {HOST}:{PORT} | op=0x{op_unlock:02x} | counter iniziale={counter}")

        while True:
            conn, addr = srv.accept()
            print(f"\n[+] Connessione da {addr[0]}:{addr[1]}")
            handle_connection(conn, op_unlock, counter)
            counter += 1


if __name__ == "__main__":
    main()