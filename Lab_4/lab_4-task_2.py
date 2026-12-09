import struct
import zlib
from scapy.all import rdpcap
from scapy.layers.bluetooth4LE import BTLE
from scapy.layers.bluetooth import ATT_Hdr

PCAP_PATH = "capture-6.pcap"

HANDLE_CHALLENGE = 0x0040
HANDLE_COMMAND   = 0x0043
HANDLE_STATUS    = 0x0045

OP_READ_RESP = 0x0B
OP_WRITE_REQ = 0x12
OP_NOTIFY    = 0x1B


def xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def load_sessions(pcap_path: str) -> list[dict]:
    packets = rdpcap(pcap_path)
    t0 = float(packets[0].time)
    sessions: dict[int, dict] = {}

    for pkt in packets:
        if not (pkt.haslayer(BTLE) and pkt.haslayer(ATT_Hdr)):
            continue

        aa = pkt[BTLE].access_addr
        s = sessions.setdefault(aa, {"aa": aa, "time": float(pkt.time) - t0})

        op = pkt[ATT_Hdr].opcode
        payload = bytes(pkt[ATT_Hdr].payload)

        if op == OP_READ_RESP and len(payload) == 2:
            s["counter_read"] = struct.unpack("<H", payload)[0]
        elif op == OP_NOTIFY and len(payload) >= 2:
            handle = struct.unpack("<H", payload[:2])[0]
            if handle == HANDLE_CHALLENGE:
                s["challenge"] = payload[2:]
            elif handle == HANDLE_STATUS:
                s["status"] = payload[2:]
        elif op == OP_WRITE_REQ and len(payload) >= 2:
            handle = struct.unpack("<H", payload[:2])[0]
            if handle == HANDLE_COMMAND:
                s["cmd"] = payload[2:]

    return list(sessions.values())


def recover_key(sessions: list[dict]):
    for offset in (0, 1):
        for cnt_e in ("<", ">"):
            for crc_e in ("<", ">"):
                keys = set()
                for s in sessions:
                    cnt = s["counter_read"] + offset
                    pt7 = b"\x00" + struct.pack(cnt_e + "H", cnt) + s["challenge"]
                    crc = zlib.crc32(pt7) & 0xFFFFFFFF
                    pt_status = pt7 + struct.pack(crc_e + "I", crc)
                    keys.add(xor_bytes(s["status"], pt_status))

                if len(keys) == 1:
                    return keys.pop(), offset, cnt_e, crc_e

    raise RuntimeError("Nessuna chiave costante trovata sulle 7 sessioni.")


if __name__ == "__main__":
    sessions = load_sessions(PCAP_PATH)
    print(f"Sessioni estratte: {len(sessions)}")

    key, offset, cnt_e, crc_e = recover_key(sessions)
    print(f"Chiave trovata ({len(key)} B): {key.hex()}")
    print(f"Parametri: counter_offset=+{offset}, counter_endian='{cnt_e}', crc_endian='{crc_e}'\n")

    prev_t = None
    for idx, s in enumerate(sessions, 1):
        pt_cmd = xor_bytes(s["cmd"], key)
        cmd_op = pt_cmd[0]
        cmd_cnt = struct.unpack(cnt_e + "H", pt_cmd[1:3])[0]
        cmd_chal = pt_cmd[3:7]
        cmd_crc = struct.unpack(crc_e + "I", pt_cmd[7:11])[0]
        calc_crc = zlib.crc32(pt_cmd[:7]) & 0xFFFFFFFF

        dt = 0.0 if prev_t is None else s["time"] - prev_t
        prev_t = s["time"]

        print(
            f"#{idx} t={s['time']:6.1f}s (+{dt:5.1f}s) | "
            f"read={s['counter_read']} -> cmd_cnt={cmd_cnt} | "
            f"op=0x{cmd_op:02x} | "
            f"chal_ok={cmd_chal == s['challenge']} | "
            f"crc_ok={cmd_crc == calc_crc}"
        )