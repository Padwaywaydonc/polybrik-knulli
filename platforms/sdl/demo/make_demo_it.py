#!/usr/bin/env python3
"""Writes "PolyBrik Demo", a short original song, as an Impulse Tracker (.it) file that Tracker CE
imports (Project > Import Mod; the file goes in Mod/ on the SD card). Only the PolyBrik factory
samples are used: the importer keeps 16-bit mono samples, one per instrument, notes and the volume
column (no effects), and takes the tempo from the header. Note 60 plays a sample at its own pitch.

    python3 make_demo_it.py <PolyBrik Factory samples dir> <out.it>
"""
import math, struct, sys, wave

SR = 44100
BPM = 100

def load(path):
    w = wave.open(path)
    ch, n = w.getnchannels(), w.getnframes()
    assert w.getsampwidth() == 2 and w.getframerate() == SR, path
    v = struct.unpack("<%dh" % (n * ch), w.readframes(n))
    return [sum(v[i:i + ch]) / ch for i in range(0, len(v), ch)]

def shape(x, seconds=None, fade=0.0, gain=1.0):
    if seconds: x = x[:int(seconds * SR)]
    n, f = len(x), int(fade * SR)
    out = []
    for i, s in enumerate(x):
        g = gain
        if f and i >= n - f: g *= (n - i) / f
        out.append(max(-32767, min(32767, int(s * g))))
    return out

def pluck_bass(cycle, seconds=0.55):
    """The C2 single-cycle saw repeated, through a one-pole low-pass, with a plucked decay."""
    out, y = [], 0.0
    n = int(seconds * SR)
    for i in range(n):
        t = i / SR
        cutoff = 0.06 + 0.25 * math.exp(-t * 18)   # brighter attack, darker tail
        y += cutoff * (cycle[i % len(cycle)] - y)
        env = math.exp(-t * 4.5) * min(1.0, i / 40)
        if i > n - 400: env *= (n - i) / 400
        out.append(y * env * 1.6)
    return shape(out)

def main(src, dst):
    S = lambda p: load(f"{src}/{p}")
    # name, PCM, root (MIDI note the sample sounds at, measured)
    inst = [
        ("Kick 808",    shape(S("PERCUSSIVE/8O8/8O8_BD.wav"), gain=1.0), 60),
        ("Clap 808",    shape(S("PERCUSSIVE/8O8/8O8_CLAP.wav"), gain=0.8), 60),
        ("Hat 909",     shape(S("PERCUSSIVE/9O9/9O9_CHH.wav"), gain=0.55), 60),
        ("Open hat",    shape(S("PERCUSSIVE/8O8/8O8_OHH.wav"), 0.5, 0.15, 0.45), 60),
        ("Crash 808",   shape(S("PERCUSSIVE/8O8/8O8_CRASH.wav"), 2.0, 0.8, 0.5), 60),
        ("Saw bass",    pluck_bass(S("SINGLECYCLE/C_SAW_LO.wav")), 36),
        ("Jupiter pad", shape(S("MELODIC/JUPITERPAD_C.wav"), 2.6, 0.5, 1.6), 48),
        ("Rhodes",      shape(S("MELODIC/RHODES_C.wav"), 2.2, 0.6, 0.8), 72),
        ("Low tom",     shape(S("PERCUSSIVE/8O8/8O8_TOM_LOW.wav"), gain=0.7), 60),
    ]
    KICK, CLAP, HAT, OHH, CRASH, BASS, PAD, RHODES, TOM = range(1, 10)
    root = {i + 1: r for i, (_, _, r) in enumerate(inst)}

    A2, F2, C3, G2, E2, D3 = 45, 41, 48, 43, 40, 50
    chords = [  # bass root, pad voices (third, fifth), per bar
        (A2, (60, 64)), (F2, (57, 60)), (C3, (64, 67)), (G2, (59, 62)),
    ]
    ROWS = 64

    def pattern(drums, bass, pad, melody, fill=False, crash=False, sparse_hats=False):
        rows = [dict() for _ in range(ROWS)]   # row -> {channel: (note, inst, vol)}
        def put(r, ch, midi, ins, vol=None):
            note = 60 + midi - root[ins]
            rows[r][ch] = (note, ins, vol)
        for bar in range(4):
            b = bar * 16
            broot, (p1, p2) = chords[bar]
            if drums:
                for s in (0, 7, 10):
                    put(b + s, 0, 60, KICK, 64 if s == 0 else 52)
                for s in (4, 12):
                    put(b + s, 1, 60, CLAP, 56)
                for s in range(0, 16, 2):
                    put(b + s, 2, 60, HAT, 40 if s % 4 == 0 else 24)
                put(b + 14, 3, 60, OHH, 34)
            elif sparse_hats:
                for s in range(0, 16, 4):
                    put(b + s, 2, 60, HAT, 30)
            if bass:
                for s, oct_, v in ((0, 0, 60), (3, 0, 40), (6, 12, 44), (8, 0, 56), (11, 7, 42), (14, 0, 46)):
                    put(b + s, 4, broot + oct_, BASS, v)
            if pad:
                put(b, 5, p1, PAD, 48)
                put(b, 6, p2, PAD, 42)
        if crash:
            put(0, 3, 60, CRASH, 40)
        if melody:
            for r, midi, v in melody:
                put(r, 7, midi, RHODES, v)
        if fill:   # last beat: tom run into the next section
            for s, midi in ((56, 60), (58, 57), (60, 55), (62, 53)):
                put(s, 0, midi, TOM, 50)
        return rows

    E4, G4, A4, B4, C5, D5, E5, G5, A5 = 64, 67, 69, 71, 72, 74, 76, 79, 81
    hook = [  # (row, note, volume) over the four bars
        (0, E5, 56), (3, G5, 44), (6, A5, 50), (10, G5, 40), (12, E5, 46),
        (16, C5, 52), (20, D5, 42), (22, E5, 48), (26, C5, 40),
        (32, E5, 54), (34, G5, 40), (36, E5, 44), (38, D5, 46), (40, C5, 48), (44, D5, 40),
        (48, B4, 50), (52, D5, 44), (56, G5, 52), (60, A5, 36),
    ]
    answer = [
        (0, A4, 50), (4, C5, 44), (8, E5, 48), (14, D5, 36),
        (16, C5, 48), (20, A4, 40), (24, C5, 44), (28, D5, 36),
        (32, E5, 50), (36, G5, 44), (40, E5, 40), (44, C5, 36),
        (48, D5, 48), (52, B4, 40), (56, G4, 44),
    ]
    pats = [
        pattern(drums=False, bass=False, pad=True, melody=None, sparse_hats=True, fill=True),   # 0 intro
        pattern(drums=True, bass=True, pad=True, melody=None),                                   # 1 groove
        pattern(drums=True, bass=True, pad=True, melody=hook, crash=True),                       # 2 full
        pattern(drums=False, bass=True, pad=True, melody=answer, fill=True),                     # 3 break
    ]
    orders = [0, 1, 2, 2, 3, 2, 1] + [255]

    def pack(rows):
        out = bytearray()
        for r in rows:
            for ch in sorted(r):
                note, ins, vol = r[ch]
                mask = 1 | 2 | (4 if vol is not None else 0)
                out += bytes([(ch + 1) | 0x80, mask, note, ins]) + (bytes([vol]) if vol is not None else b"")
            out.append(0)
        return bytes(struct.pack("<HH4x", len(out), ROWS)) + bytes(out)

    def name(s, n):
        b = s.encode("ascii")[: n - 1]
        return b + bytes(n - len(b))

    def instrument(nm, sample_no):
        b = bytearray(554)
        b[0:4] = b"IMPI"
        b[0x11] = 0          # NNA cut
        b[0x14:0x16] = struct.pack("<H", 256)
        b[0x18] = 128        # global volume
        b[0x19] = 32 | 128   # default pan, unused
        b[0x1C:0x1E] = struct.pack("<H", 0x0214)
        b[0x1E] = 1
        b[0x20:0x20 + 26] = name(nm, 26)
        b[0x3A] = 0x7F       # filter off
        for n in range(120):
            b[0x40 + 2 * n] = n
            b[0x41 + 2 * n] = sample_no
        return bytes(b)

    def sample_header(nm, length, ptr):
        b = bytearray(0x50)
        b[0:4] = b"IMPS"
        b[0x11] = 64          # global volume
        b[0x12] = 0x01 | 0x02 # has sample, 16-bit
        b[0x13] = 64          # volume
        b[0x14:0x14 + 26] = name(nm, 26)
        b[0x2E] = 0x01        # signed
        b[0x2F] = 32
        struct.pack_into("<IIIIIII", b, 0x30, length, 0, length, SR, 0, 0, ptr)
        return bytes(b)

    title = "PolyBrik Demo"
    n_ins = len(inst)
    hdr = bytearray(0xC0)
    hdr[0:4] = b"IMPM"
    hdr[4:30] = name(title, 26)
    struct.pack_into("<BBHHHHHHHH", hdr, 0x1E, 4, 16, len(orders), n_ins, n_ins, len(pats), 0x0214, 0x0214, 0x0D, 0)
    hdr[0x30], hdr[0x31], hdr[0x32], hdr[0x33], hdr[0x34] = 128, 48, 6, BPM, 128
    for c in range(64):
        hdr[0x40 + c] = 32 if c < 8 else 32 | 128
        hdr[0x80 + c] = 64
    table_len = len(orders) + 4 * (2 * n_ins + len(pats))
    pos = 0xC0 + table_len
    ins_off, smp_off, pat_off = [], [], []
    blobs = []
    for nm, _, _ in inst:
        ins_off.append(pos); blobs.append(instrument(nm, len(ins_off))); pos += 554
    smp_hdr_pos = pos
    pos += 0x50 * n_ins
    pat_blobs = [pack(p) for p in pats]
    for pb in pat_blobs:
        pat_off.append(pos); pos += len(pb)
    pcm_pos = []
    for _, pcm, _ in inst:
        pcm_pos.append(pos); pos += 2 * len(pcm)
    for i, (nm, pcm, _) in enumerate(inst):
        smp_off.append(smp_hdr_pos + 0x50 * i)
    out = bytearray(hdr) + bytes(orders)
    out += b"".join(struct.pack("<I", o) for o in ins_off + smp_off + pat_off)
    out += b"".join(blobs)
    out += b"".join(sample_header(nm, len(pcm), pcm_pos[i]) for i, (nm, pcm, _) in enumerate(inst))
    out += b"".join(pat_blobs)
    for _, pcm, _ in inst:
        out += struct.pack("<%dh" % len(pcm), *pcm)
    assert len(out) == pos
    with open(dst, "wb") as f:
        f.write(out)
    secs = (len(orders) - 1) * ROWS * 60 / (BPM * 4)
    print(f"{dst}: {len(out)} bytes, {n_ins} instruments, {len(pats)} patterns, {len(orders) - 1} in the song, about {secs:.0f} s")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
