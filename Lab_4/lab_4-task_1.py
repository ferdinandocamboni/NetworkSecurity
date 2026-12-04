import struct
from scapy.all import rdpcap
from scapy.layers.bluetooth4LE import BTLE
from scapy.layers.bluetooth import ATT_Hdr

PCAP_PATH = "capture-6.pcap"
TARGET_AA = 0xE8D59FC2      # Access Address di ENV-MeetingRoom
TARGET_HANDLE = 0x002E      # Characteristic Value Handle di Log Data
ATT_OP_NOTIFY = 0x1B        # Handle Value Notification


def extract_log(pcap_path: str) -> str:
    packets = rdpcap(pcap_path)
    chunks: dict[int, str] = {}
    duplicates = 0

    for pkt in packets:
        if not (pkt.haslayer(BTLE) and pkt.haslayer(ATT_Hdr)):
            continue

        if pkt[BTLE].access_addr != TARGET_AA:
            continue

        if pkt[ATT_Hdr].opcode != ATT_OP_NOTIFY:
            continue

        # Payload dopo l'opcode ATT: handle (2B LE) | seq (2B LE) | text
        raw_payload = bytes(pkt[ATT_Hdr].payload)
        if len(raw_payload) < 4:
            continue

        handle, seq = struct.unpack("<HH", raw_payload[:4])
        if handle != TARGET_HANDLE:
            continue

        text = raw_payload[4:].decode("utf-8", errors="replace")

        if seq in chunks:
            duplicates += 1
            if chunks[seq] != text:
                print(f"[!] Conflitto sul seq {seq}: {chunks[seq]!r} != {text!r}")
        else:
            chunks[seq] = text

    if not chunks:
        raise ValueError("Nessun frammento trovato: controlla PCAP_PATH, TARGET_AA o TARGET_HANDLE.")

    # Verifica che non ci siano buchi nella sequenza
    ordered_seqs = sorted(chunks.keys())
    expected_seqs = list(range(ordered_seqs[0], ordered_seqs[-1] + 1))
    missing = set(expected_seqs) - set(ordered_seqs)

    print(f"Frammenti unici: {len(chunks)} | Duplicati ignorati: {duplicates}")
    print(f"Range seq: {ordered_seqs[0]}..{ordered_seqs[-1]} | Mancanti: {sorted(missing)}\n")

    return "".join(chunks[s] for s in ordered_seqs)


if __name__ == "__main__":
    log_text = extract_log(PCAP_PATH)
    print(log_text)