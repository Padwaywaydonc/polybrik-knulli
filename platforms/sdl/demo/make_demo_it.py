#!/usr/bin/env python3
"""Writes the PolyBrik demo songs, short original songs, as Impulse Tracker (.it) files that
Tracker CE imports (File > Import Mod; the files go in Mod/ on the SD card). Only the PolyBrik
factory samples are used. The importer keeps 16-bit mono samples, one per instrument, notes and the
volume column (no effects), and takes the tempo from the header. Note 60 plays a sample at its own
pitch. The songs are public domain (CC0).

    python3 make_demo_it.py <PolyBrik Factory samples dir> <out dir>
"""
import math, struct, sys, wave

SR = 44100
ROWS = 64   # 4 bars of 16ths per pattern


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


def pluck(cycle, seconds=0.55, decay=4.5, bright=0.25, dark=0.06, gain=1.6):
    """A single-cycle wave repeated, through a one-pole low-pass, with a plucked decay."""
    out, y = [], 0.0
    n = int(seconds * SR)
    for i in range(n):
        t = i / SR
        cutoff = min(1.0, dark + bright * math.exp(-t * 18))   # brighter attack, darker tail
        y += cutoff * (cycle[i % len(cycle)] - y)
        env = math.exp(-t * decay) * min(1.0, i / 40)
        if i > n - 400: env *= (n - i) / 400
        out.append(y * env * gain)
    return shape(out)


class Song:
    def __init__(self, title, bpm, instruments):
        self.title, self.bpm, self.inst = title, bpm, instruments   # [(name, pcm, root midi)]
        self.root = {i + 1: r for i, (_, _, r) in enumerate(instruments)}

    def empty(self):
        return [dict() for _ in range(ROWS)]   # row -> {channel: (note, inst, vol)}

    def put(self, rows, r, ch, midi, ins, vol=None):
        rows[r][ch] = (60 + midi - self.root[ins], ins, vol)

    def write(self, pats, orders, dst):
        orders = list(orders) + [255]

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

        inst = self.inst
        n_ins = len(inst)
        hdr = bytearray(0xC0)
        hdr[0:4] = b"IMPM"
        hdr[4:30] = name(self.title, 26)
        struct.pack_into("<BBHHHHHHHH", hdr, 0x1E, 4, 16, len(orders), n_ins, n_ins, len(pats), 0x0214, 0x0214, 0x0D, 0)
        hdr[0x30], hdr[0x31], hdr[0x32], hdr[0x33], hdr[0x34] = 128, 48, 6, self.bpm, 128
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
        for i in range(n_ins):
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
        secs = (len(orders) - 1) * ROWS * 60 / (self.bpm * 4)
        print(f"{dst}: {len(out)} bytes, {n_ins} instruments, {len(pats)} patterns, {len(orders) - 1} in the song, about {secs:.0f} s")


def demo(S, dst):
    """PolyBrik Demo: 100 BPM, A minor, Am F C G; 808 drums, saw bass, Jupiter pad, Rhodes."""
    song = Song("PolyBrik Demo", 100, [
        ("Kick 808",    shape(S("PERCUSSIVE/8O8/8O8_BD.wav"), gain=1.0), 60),
        ("Clap 808",    shape(S("PERCUSSIVE/8O8/8O8_CLAP.wav"), gain=0.8), 60),
        ("Hat 909",     shape(S("PERCUSSIVE/9O9/9O9_CHH.wav"), gain=0.55), 60),
        ("Open hat",    shape(S("PERCUSSIVE/8O8/8O8_OHH.wav"), 0.5, 0.15, 0.45), 60),
        ("Crash 808",   shape(S("PERCUSSIVE/8O8/8O8_CRASH.wav"), 2.0, 0.8, 0.5), 60),
        ("Saw bass",    pluck(S("SINGLECYCLE/C_SAW_LO.wav")), 36),
        ("Jupiter pad", shape(S("MELODIC/JUPITERPAD_C.wav"), 2.6, 0.5, 1.6), 48),
        ("Rhodes",      shape(S("MELODIC/RHODES_C.wav"), 2.2, 0.6, 0.8), 72),
        ("Low tom",     shape(S("PERCUSSIVE/8O8/8O8_TOM_LOW.wav"), gain=0.7), 60),
    ])
    KICK, CLAP, HAT, OHH, CRASH, BASS, PAD, RHODES, TOM = range(1, 10)
    put = song.put

    A2, F2, C3, G2 = 45, 41, 48, 43
    chords = [  # bass root, pad voices (third, fifth), per bar
        (A2, (60, 64)), (F2, (57, 60)), (C3, (64, 67)), (G2, (59, 62)),
    ]

    def pattern(drums, bass, pad, melody, fill=False, crash=False, sparse_hats=False):
        rows = song.empty()
        for bar in range(4):
            b = bar * 16
            broot, (p1, p2) = chords[bar]
            if drums:
                for s in (0, 7, 10):
                    put(rows, b + s, 0, 60, KICK, 64 if s == 0 else 52)
                for s in (4, 12):
                    put(rows, b + s, 1, 60, CLAP, 56)
                for s in range(0, 16, 2):
                    put(rows, b + s, 2, 60, HAT, 40 if s % 4 == 0 else 24)
                put(rows, b + 14, 3, 60, OHH, 34)
            elif sparse_hats:
                for s in range(0, 16, 4):
                    put(rows, b + s, 2, 60, HAT, 30)
            if bass:
                for s, oct_, v in ((0, 0, 60), (3, 0, 40), (6, 12, 44), (8, 0, 56), (11, 7, 42), (14, 0, 46)):
                    put(rows, b + s, 4, broot + oct_, BASS, v)
            if pad:
                put(rows, b, 5, p1, PAD, 48)
                put(rows, b, 6, p2, PAD, 42)
        if crash:
            put(rows, 0, 3, 60, CRASH, 40)
        if melody:
            for r, midi, v in melody:
                put(rows, r, 7, midi, RHODES, v)
        if fill:   # last beat: tom run into the next section
            for s, midi in ((56, 60), (58, 57), (60, 55), (62, 53)):
                put(rows, s, 0, midi, TOM, 50)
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
        pattern(drums=False, bass=False, pad=True, melody=None, sparse_hats=True, fill=True),   # 1 intro
        pattern(drums=True, bass=True, pad=True, melody=None),                                   # 2 groove
        pattern(drums=True, bass=True, pad=True, melody=hook, crash=True),                       # 3 full
        pattern(drums=False, bass=True, pad=True, melody=answer, fill=True),                     # 4 break
    ]
    song.write(pats, [0, 1, 2, 2, 3, 2, 1], dst)


def lofi(S, dst):
    """Rainy Keys: 80 BPM lo-fi hip hop in D minor, Dm7 G7 Cmaj7 A7; real drums, piano, sine bass."""
    song = Song("Rainy Keys", 80, [
        ("Kick",        shape(S("PERCUSSIVE/REALDRUMS/RD_BD2.wav"), gain=1.0), 60),
        ("Snare",       shape(S("PERCUSSIVE/REALDRUMS/RD_SD2.wav"), gain=0.7), 60),
        ("Hat",         shape(S("PERCUSSIVE/REALDRUMS/RD_CHH.wav"), gain=0.5), 60),
        ("Sidestick",   shape(S("PERCUSSIVE/REALDRUMS/RD_SIDESTICK.wav"), 0.4, 0.1, 0.6), 60),
        ("Ride",        shape(S("PERCUSSIVE/REALDRUMS/RD_RIDE.wav"), 1.2, 0.5, 0.4), 60),
        ("Sine bass",   pluck(S("SINGLECYCLE/C_SINE_LO.wav"), 0.9, 2.5, 0.3, 0.3, 1.8), 36),
        ("Piano",       shape(S("MELODIC/PIANO_C.wav"), 2.8, 0.8, 0.7), 72),
        ("Strings",     shape(S("MELODIC/STRINGS_C.wav"), 3.0, 0.8, 0.6), 60),
    ])
    KICK, SNARE, HAT, STICK, RIDE, BASS, PIANO, STR = range(1, 9)
    put = song.put
    # bass root, three piano voices (3rd, 7th, 9th or 5th), per bar
    chords = [(38, (65, 72, 76)), (43, (65, 71, 74)), (36, (64, 71, 74)), (45, (61, 67, 71))]

    def pattern(drums, bass, keys, melody=None, strings=False, stick=False):
        rows = song.empty()
        for bar in range(4):
            b = bar * 16
            root, voices = chords[bar]
            if drums:
                for s, v in ((0, 64), (7, 44), (10, 56)):
                    put(rows, b + s, 0, 60, KICK, v)
                put(rows, b + 4, 1, 60, STICK if stick else SNARE, 54)
                put(rows, b + 12, 1, 60, STICK if stick else SNARE, 58)
                for s in range(0, 16, 2):   # lazy hats: soft upbeats
                    put(rows, b + s, 2, 60, HAT, 34 if s % 4 == 0 else 18)
                if bar == 3:
                    put(rows, b + 15, 1, 60, SNARE, 26)   # ghost note into the next bar
            if bass:
                for s, d, v in ((0, 0, 60), (6, 0, 40), (10, 7, 44), (14, 12, 36)):
                    put(rows, b + s, 3, root + d, BASS, v)
            lift = 0 if drums else 14   # without drums the keys carry the section
            if keys:   # chord on the one, a softer stab on the "and" of 2
                for i, n in enumerate(voices):
                    put(rows, b + 0, 4 + i, n, PIANO, 46 - 4 * i + lift)
                    put(rows, b + 6, 4 + i, n, PIANO, 26 - 2 * i + lift)
            if strings:
                put(rows, b, 7, voices[1] - 12, STR, 50)
        if melody:
            for r, midi, v in melody:
                put(rows, r, 7, midi, PIANO, v)
        if drums and not stick:
            put(rows, 0, 2, 60, RIDE, 30)
        return rows

    D5, E5, F5, G5, A5, C6 = 74, 76, 77, 79, 81, 84
    tune = [
        (0, A5, 50), (3, G5, 40), (4, F5, 44), (8, D5, 46),
        (16, G5, 48), (19, F5, 38), (20, E5, 42), (24, D5, 40), (28, E5, 34),
        (32, E5, 48), (36, G5, 44), (40, A5, 46), (44, C6, 40),
        (48, A5, 46), (52, G5, 38), (56, E5, 42), (60, D5, 34),
    ]
    pats = [
        pattern(drums=False, bass=False, keys=True, strings=True),          # 1 intro: keys and strings
        pattern(drums=True, bass=True, keys=True, stick=True),              # 2 verse: sidestick groove
        pattern(drums=True, bass=True, keys=True, melody=tune),             # 3 hook: piano melody
        pattern(drums=False, bass=True, keys=True, strings=True),           # 4 break
    ]
    song.write(pats, [0, 1, 1, 2, 3, 2, 0], dst)


def chip(S, dst):
    """Square Run: 140 BPM chiptune in E minor, Em C G D; square lead, triangle arp and bass."""
    tri, sq, nsaw = S("SINGLECYCLE/C_TRIANGLE_MID.wav"), S("SINGLECYCLE/C_SQUARE_MID.wav"), S("SINGLECYCLE/C_NOISYSAW_MID.wav")
    song = Song("Square Run", 140, [
        ("Kick 909",    shape(S("PERCUSSIVE/9O9/9O9_BD.wav"), gain=0.9), 60),
        ("Snare 909",   shape(S("PERCUSSIVE/9O9/9O9_SD.wav"), gain=0.6), 60),
        ("Hat 808",     shape(S("PERCUSSIVE/8O8/8O8_CHH.wav"), gain=0.45), 60),
        ("Tri bass",    pluck(S("SINGLECYCLE/C_TRIANGLE_LO.wav"), 0.3, 6, 1.0, 1.0, 1.5), 36),
        ("Tri arp",     pluck(tri, 0.12, 14, 1.0, 1.0, 0.7), 60),
        ("Square lead", pluck(sq, 0.45, 3.5, 1.0, 0.5, 0.5), 60),
        ("Buzz",        pluck(nsaw, 0.2, 10, 1.0, 0.7, 0.35), 60),
        ("Crash",       shape(S("PERCUSSIVE/9O9/9O9_CRASH.wav"), 1.2, 0.5, 0.4), 60),
    ])
    KICK, SNARE, HAT, BASS, ARP, LEAD, BUZZ, CRASH = range(1, 9)
    put = song.put
    chords = [(40, (64, 67, 71)), (36, (60, 64, 67)), (43, (67, 71, 74)), (38, (62, 66, 69))]   # Em C G D

    def pattern(drums, arp, lead=None, buzz=False, crash=False, half=False):
        rows = song.empty()
        for bar in range(4):
            b = bar * 16
            root, triad = chords[bar]
            if drums:
                kicks = (0, 8) if half else (0, 6, 8, 11)
                for s in kicks:
                    put(rows, b + s, 0, 60, KICK, 60)
                for s in (4, 12):
                    put(rows, b + s, 1, 60, SNARE, 50)
                for s in range(2, 16, 4):
                    put(rows, b + s, 2, 60, HAT, 36)
            for s in range(0, 16, 2):   # octave-jumping bass on 8ths
                put(rows, b + s, 3, root + (12 if s % 4 == 2 else 0), BASS, 52 if s % 4 == 0 else 40)
            if arp:   # chord tones up and down, one per 16th
                seq = [triad[0], triad[1], triad[2], triad[0] + 12, triad[2], triad[1]]
                for s in range(16):
                    put(rows, b + s, 4, seq[(b + s) % len(seq)] + 12, ARP, 30)
            if buzz:
                for s in (0, 3, 6, 10, 13):
                    put(rows, b + s, 6, triad[0], BUZZ, 30)
        if lead:
            for r, midi, v in lead:
                put(rows, r, 5, midi, LEAD, v)
        if crash:
            put(rows, 0, 7, 60, CRASH, 44)
        return rows

    E5, Fs5, G5, A5, B5, D6, E6 = 76, 78, 79, 81, 83, 86, 88
    lead = [
        (0, B5, 52), (4, G5, 44), (6, A5, 46), (8, B5, 50), (12, D6, 44), (14, B5, 40),
        (16, E6, 52), (20, D6, 44), (22, B5, 42), (24, G5, 46), (28, A5, 40),
        (32, B5, 50), (34, D6, 44), (36, B5, 42), (40, G5, 48), (44, A5, 40),
        (48, Fs5, 50), (52, A5, 44), (56, D6, 48), (60, E6, 40),
    ]
    pats = [
        pattern(drums=False, arp=True),                                   # 1 intro: bass and arp
        pattern(drums=True, arp=True, buzz=True),                         # 2 groove
        pattern(drums=True, arp=True, lead=lead, crash=True),             # 3 lead
        pattern(drums=True, arp=False, lead=lead, buzz=True, half=True),  # 4 half-time
    ]
    song.write(pats, [0, 1, 2, 2, 3, 2, 1], dst)


def techno(S, dst):
    """Night Shift: 126 BPM techno in G minor, all 8 tracks busy; 909 drums, rolling bass, rave stab, acid."""
    song = Song("Night Shift", 126, [
        ("Kick 909",    shape(S("PERCUSSIVE/9O9/9O9_BD2.wav"), gain=1.0), 60),
        ("Clap 909",    shape(S("PERCUSSIVE/9O9/9O9_CLAP.wav"), gain=0.7), 60),
        ("Hat 909",     shape(S("PERCUSSIVE/9O9/9O9_CHH.wav"), gain=0.5), 60),
        ("Open hat",    shape(S("PERCUSSIVE/9O9/9O9_OHH.wav"), 0.35, 0.1, 0.45), 60),
        ("Rim 808",     shape(S("PERCUSSIVE/8O8/8O8_RIM.wav"), gain=0.6), 60),
        ("Clave 808",   shape(S("PERCUSSIVE/8O8/8O8_CLAVA.wav"), gain=0.45), 60),
        ("Ride 909",    shape(S("PERCUSSIVE/9O9/9O9_RIDE.wav"), 1.0, 0.4, 0.4), 60),
        ("Roll bass",   pluck(S("SINGLECYCLE/C_SAW_LO.wav"), 0.18, 9, 0.5, 0.08, 1.7), 36),
        ("Rave stab",   shape(S("MELODIC/CELLO_C_MIN.wav"), 0.32, 0.12, 0.8), 36),
        ("Acid",        pluck(S("SINGLECYCLE/C_NOISYSAW_MID.wav"), 0.16, 12, 0.9, 0.12, 0.7), 60),
        ("Crash 909",   shape(S("PERCUSSIVE/9O9/9O9_CRASH.wav"), 1.6, 0.6, 0.45), 60),
        ("Snare 909",   shape(S("PERCUSSIVE/9O9/9O9_SD.wav"), gain=0.55), 60),
    ])
    KICK, CLAP, HAT, OHH, RIM, CLAVE, RIDE, BASS, STAB, ACID, CRASH, SNARE = range(1, 13)
    put = song.put
    roots = [43, 43, 41, 41]   # G2 G2 F2 F2: bass roots and stab chords (minor), per bar

    def pattern(kick=True, clap=False, hats=True, ohh=False, perc=None, bass=False, stab=False,
                acid=None, crash=False, roll=False, ride=False, fade_kick=False):
        rows = song.empty()
        for bar in range(4):
            b, root = bar * 16, roots[bar]
            if kick and not (fade_kick and bar == 3):
                for s in (0, 4, 8, 12):
                    put(rows, b + s, 0, 60, KICK, 64)
            if clap:
                for s in (4, 12):
                    put(rows, b + s, 1, 60, CLAP, 54)
            if hats:   # 16ths, offbeat 8ths accented
                for s in range(16):
                    put(rows, b + s, 2, 60, HAT, 38 if s % 4 == 2 else (20 if s % 2 else 26))
            if ohh:
                for s in (2, 6, 10, 14):
                    put(rows, b + s, 3, 60, OHH, 36)
            if perc == "rim":
                for s, ins, v in ((3, RIM, 40), (7, CLAVE, 34), (10, RIM, 36), (13, CLAVE, 30), (15, RIM, 26)):
                    put(rows, b + s, 4, 60 + (5 if ins == CLAVE else 0), ins, v)
            elif perc == "ride":
                for s in range(2, 16, 4):
                    put(rows, b + s, 4, 60, RIDE, 30)
            if bass:   # rolling 16ths that skip the kick
                for s in range(16):
                    if s % 4 == 0: continue
                    put(rows, b + s, 5, root + (12 if s % 4 == 3 else 0), BASS, 50 if s % 4 == 2 else 38)
            if stab:
                for s, v in ((3, 44), (10, 40)) if stab is True else ((0, 46),):
                    put(rows, b + s, 6, root + 12, STAB, v)
        if acid:
            for r, d, v in acid:
                put(rows, r, 7, 55 + d, ACID, v)
        if crash:
            put(rows, 0, 3, 60, CRASH, 46)
        if roll:   # snare roll on the last bar, every 16th in the last beat, getting louder
            for k, s in enumerate(list(range(48, 56, 2)) + list(range(56, 64))):
                put(rows, s, 1, 60, SNARE, 24 + 3 * k)
        return rows

    def acid_line(steps, notes, vols):
        return [(r, notes[i % len(notes)], vols[i % len(vols)]) for i, r in enumerate(steps)]
    riff = acid_line([r for r in range(64) if r % 16 in (0, 2, 3, 6, 8, 10, 11, 14)],
                     [0, 12, 0, 3, 0, 7, 10, 12, 0, 12, 0, 3, 5, 3, 0, -2], [52, 34, 40, 44, 50, 36, 42, 38])
    riff2 = acid_line([r for r in range(64) if r % 16 in (0, 1, 3, 4, 6, 9, 11, 12, 14, 15)],
                      [0, 0, 12, 10, 7, 3, 0, 12, 15, 12], [54, 30, 44, 36, 46, 32, 40, 48, 36, 30])
    sparse = acid_line(list(range(0, 64, 4)), [12, 10, 7, 3], [36, 30, 34, 28])
    pats = [
        pattern(hats=True, perc=None),                                                    # 1 intro
        pattern(clap=True, ohh=True, perc="rim", bass=True, roll=True),                   # 2 build
        pattern(clap=True, ohh=True, perc="rim", bass=True, stab=True, acid=riff, crash=True),   # 3 drop
        pattern(kick=False, hats=False, stab="long", acid=sparse, roll=True),             # 4 breakdown
        pattern(clap=True, ohh=True, perc="ride", bass=True, stab=True, acid=riff2, crash=True), # 5 drop 2
        pattern(clap=True, perc="rim", bass=True, fade_kick=True),                        # 6 outro
    ]
    song.write(pats, [0, 1, 2, 2, 3, 4, 4, 5], dst)


def main(src, out):
    S = lambda p: load(f"{src}/{p}")
    demo(S, f"{out}/PolyBrik_Demo.it")
    lofi(S, f"{out}/Rainy_Keys.it")
    chip(S, f"{out}/Square_Run.it")
    techno(S, f"{out}/Night_Shift.it")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
