#!/usr/bin/env python3
# NBA Live 06 VP6 / EA audio structure report
# Usage: drag .vp6 and/or .dat files onto RUN_EA_SCAN.bat, or:
#   py ea_vp6_scan.py "intro.vp6" "fsffs.dat"

import sys, struct, hashlib
from pathlib import Path

TAGS = (b"MVhd", b"MV0K", b"MV0F", b"SCHl", b"GSTR", b"SCCl",
        b"SCDl", b"SCEl", b"SSTR", b"SHEN", b"SCEN", b"SDEN",
        b"SEEN", b"RIFF", b"WAVE", b"fmt ", b"data")

def u32(b, off, endian):
    if off + 4 > len(b): return None
    return struct.unpack(endian + "I", b[off:off+4])[0]

def occurrences(data, tag):
    out, p = [], 0
    while True:
        p = data.find(tag, p)
        if p < 0: break
        out.append(p); p += 1
    return out

def hexline(data, start, count=64):
    chunk = data[start:start+count]
    return " ".join(f"{x:02X}" for x in chunk)

def analyze(path):
    data = path.read_bytes()
    lines = []
    add = lines.append
    add("=" * 78)
    add(f"FILE: {path.name}")
    add(f"SIZE: {len(data):,} bytes")
    add(f"SHA256: {hashlib.sha256(data).hexdigest()}")
    add(f"FIRST 64: {hexline(data, 0, 64)}")
    add("")
    add("[SIGNATURE OCCURRENCES]")
    for tag in TAGS:
        poss = occurrences(data, tag)
        if not poss: continue
        add(f"{tag.decode('ascii', 'replace'):4s}: count={len(poss)}")
        for p in poss[:12]:
            le, be = u32(data, p+4, "<"), u32(data, p+4, ">")
            add(f"  offset=0x{p:08X} ({p:,})  sizeLE={le}  sizeBE={be}  "
                f"context={hexline(data, max(0,p-8), 32)}")
        if len(poss) > 12: add(f"  ... {len(poss)-12} more")
    add("")
    add("[EA BLOCK CANDIDATES: SCHl / SCCl / SCDl / SCEl]")
    block_tags = (b"SCHl", b"SCCl", b"SCDl", b"SCEl")
    for tag in block_tags:
        poss = occurrences(data, tag)
        valid = 0
        for p in poss:
            for endian, label in (("<","LE"),(">","BE")):
                size = u32(data, p+4, endian)
                if size is not None and 8 <= size <= len(data)-p:
                    # Block-size plausibility; don't assume every hit is genuine.
                    if tag != b"SCDl" or size >= 16:
                        valid += 1
                        if valid <= 20:
                            add(f"  {tag.decode()} {label} offset=0x{p:08X} "
                                f"size={size} end=0x{p+size:08X}")
        add(f"  {tag.decode()} plausible size fields: {valid}")
    add("")
    add("[VP6 MVhd HEADER]")
    for p in occurrences(data, b"MVhd")[:4]:
        if p + 32 <= len(data):
            codec = data[p+8:p+12]
            w, h = struct.unpack("<HH", data[p+12:p+16])
            frames, largest, rate_den, rate_num = struct.unpack("<IIII", data[p+16:p+32])
            add(f"  MVhd at 0x{p:X}; codec={codec!r}; {w}x{h}; "
                f"frames={frames}; largest_frame={largest}; "
                f"rate={rate_num}/{rate_den}")
    add("")
    add("[WAV RIFF FMT CHUNK]")
    for p in occurrences(data, b"fmt "):
        if p >= 8 and data[max(0,p-8):max(0,p-4)] == b"RIFF":
            pass
        if p + 24 <= len(data):
            n = u32(data,p+4,"<")
            if n is not None and n >= 16 and p+8+n <= len(data):
                fmt, ch, sr, br, align, bits = struct.unpack("<HHIIHH", data[p+8:p+24])
                add(f"  fmt at 0x{p:X}; format_tag=0x{fmt:04X}; channels={ch}; "
                    f"sample_rate={sr}; avg_bytes_sec={br}; block_align={align}; bits={bits}")
    add("")
    add("[FIRST 512 BYTES AROUND EACH SCHl / SSTR]")
    for tag in (b"SCHl", b"SSTR"):
        for p in occurrences(data, tag)[:4]:
            add(f"  {tag.decode()} @ 0x{p:X}")
            add("  " + hexline(data, p, 128))
    return "\n".join(lines)

def main():
    args = [Path(x.strip('"')) for x in sys.argv[1:] if x.strip()]
    if not args:
        print("Drag one or more .vp6 / .dat / .wav files onto this script or RUN_EA_SCAN.bat.")
        input("Press Enter to close...")
        return
    reports = []
    for p in args:
        if not p.is_file():
            reports.append(f"FILE NOT FOUND: {p}")
            continue
        try: reports.append(analyze(p))
        except Exception as e: reports.append(f"ERROR {p}: {e}")
    out = Path.cwd() / "EA_VP6_SCAN_REPORT.txt"
    out.write_text("\n\n".join(reports), encoding="utf-8")
    print(f"완료: {out.resolve()}")
    print("이 TXT 파일만 전달하면 돼. 원본 VP6 전체를 업로드할 필요 없어.")
    input("Press Enter to close...")

if __name__ == "__main__":
    main()
