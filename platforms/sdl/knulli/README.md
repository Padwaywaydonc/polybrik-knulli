# PolyBrik for Knulli (Anbernic RG35XX Pro)

PolyBrik runs the [Polyend Tracker Community Edition](https://github.com/polyend/tracker-ce) firmware
(Tracker Mini build, with the Polyend synth engines) as a Knulli **Ports** app on the **Anbernic RG35XX Pro**.
It is the TrimUI Brick port [PolyBrik](https://github.com/boorch/polybrik-public) with a key map for the
RG35XX Pro and a Knulli launcher. Not affiliated with Polyend, TrimUI, Anbernic or Knulli. Free; may not be sold
(see the licenses below).

## Install

1. Download `PolyBrik-knulli.zip` from the [releases](https://github.com/Padwaywaydonc/polybrik-knulli/releases).
2. Unzip it into `roms/ports/` on the SD card (or `/userdata/roms/ports/` over SSH / SMB), so you have
   `roms/ports/PolyBrik.sh` and `roms/ports/polybrik/`.
3. On the device: **Start > Game settings > Update gamelists**, then open **Ports > PolyBrik**.

Your projects, samples and synth patches are kept in `/userdata/polybrik` (on SMB: `share/polybrik`).
Updating replaces only `roms/ports/polybrik`. Put your own samples in `polybrik/Samples/<any folder>`, never in
`Samples/PolyBrik Factory` (that folder belongs to the app and is replaced on updates).

**Quit:** hold **Select + Start** for two seconds. The firmware saves and you are back in Knulli.

## Keys

The RG35XX Pro has no L4 / R4 and no sticks, so its **Menu** button takes the Brick's L4 (the edit layer),
and **Menu + A** opens the action list (the Brick's R4). The legend strip under the screen always shows what
each key does; hold Y, A or Menu to see their shortcuts.

| Key | Alone | Menu held |
|---|---|---|
| D-pad | move | Up / Right / Down / Left: Fn1-Fn4 (pages); with Y held first, Fn5-Fn8 |
| L1 / L2 / R2 / R1 | -1 / -10 / +10 / +1 | copy / paste / insert / preview |
| B | Enter | redo |
| A | column key (Note / Instr / FX1 / FX2) | **action list** (the screen keys) |
| Y | Shift | Shift |
| X | Delete | undo |
| Start | Play | Play |
| Select | Rec | Rec |
| Menu | edit layer (the Brick's L4) | |

**Action list:** Menu + A opens it. Left / Right pick an entry, the shoulders nudge values, B runs the entry,
Menu flips to the next page of entries, Menu + A closes it. Holding A after Menu + A and releasing it runs the
highlighted entry directly.

The rest of the firmware works as in the Polyend Tracker Mini manual. See the main
[README](../../../README.md) for the Brick key map this one is based on.

## Demo songs

Four short songs ship in `Mod/` on the SD card. Load one with **File > Import Mod > the song > B
(Enter)**: File is Y held, then Menu + Down, and Import Mod is in the Menu + A list. Importing
replaces the open project, so save yours first, and keep a song with File > Save As. Start plays
the pattern; for the whole song, open the Song page (Y held, Menu + Up) and pick Song Play.

| Song | Style | What to look at |
|---|---|---|
| `PolyBrik_Demo.it` | 100 BPM groove, A minor | a song built up from intro to full to breakdown |
| `Rainy_Keys.it` | 80 BPM lo-fi hip hop, D minor | chords spread over three tracks, ghost notes, volume dynamics |
| `Square_Run.it` | 140 BPM chiptune, E minor | single-cycle waves as synths, a chord as a fast arpeggio |
| `Night_Shift.it` | 126 BPM techno, G minor | all 8 tracks busy: rolling bass, rave stab, acid line, 6 patterns |

A tracker reads top to bottom: each row is a step (a 16th note here), each column a track. A row
holds a note (C5), the instrument number (01-09) and an effect such as V 39 (volume). Patterns are
4 bars long; the Song screen lists the order they play in. Each song has a `.txt` next to it that
explains its tracks and patterns.

The songs are built from the factory samples by `platforms/sdl/demo/make_demo_it.py` (Impulse
Tracker files, a format Tracker CE imports) and are public domain.

Your own songs: Tracker CE imports ProTracker `.mod` (4 channels, the best fit: notes and the main
effects come across) and Impulse Tracker `.it` (instrument mode, uncompressed samples, up to 8
channels, effects dropped). XM and S3M are not supported. Copy them into `polybrik/Mod/` over the
Knulli network share. Check a song's license before sharing it; The Mod Archive (modarchive.org)
shows one on each song's page.

## Bluetooth headphones

1. Pair them once in Knulli: main menu > controller & Bluetooth settings > pair Bluetooth devices,
   with the headphones in pairing mode (AirPods: open the case, hold the button on its back until
   the light flashes white). Then pick them as the audio output in Knulli's sound settings.
2. Connect them, then start PolyBrik. The log (`/userdata/polybrik/log.txt`) says
   `audio: bluetooth sink ...`.

PolyBrik then sends its sound to Knulli's sound server (PipeWire, through `pw-cat`) instead of
driving the speaker itself. Bluetooth headphones lag, AirPods typically 0.2-0.3 s: fine for
listening, arranging and sound design, late for playing parts in live. Use the speaker or wired
headphones for that.

To choose the output yourself, write one word to `/userdata/polybrik/audio.txt` and restart
PolyBrik: `speaker` (always the speaker), `pipewire` (Knulli's selected output through PipeWire,
the Bluetooth path without headphones). Delete the file to go back to picking automatically.

## Known limitations

- As on the Brick: no MIDI, no USB audio or storage, no audio input (the sample recorder records silence).
- No Menu module grid: pages are reached with Menu + D-pad (Fn keys) or the File / Config pages.
- No screen scale toggle (the Brick's L4 + Menu): the 800 x 480 firmware screen is stretched to the
  RG35XX Pro's 640 px width, with the legend strip below.
- On the speaker and wired headphones, Knulli's sound server is paused while PolyBrik runs (the app
  drives the sound chip directly, for the lowest delay); it resumes when you quit.
- Bluetooth audio is picked when PolyBrik starts: connect the headphones first, and restart PolyBrik
  after connecting or disconnecting them. Bluetooth adds delay (see below).
- Only the RG35XX Pro is mapped. Other H700 Anbernics (RG35XX Plus / H / SP, RG40XX) will likely run it with
  small key-map changes: see Contributing.

## Contributing

Issues and pull requests are welcome. Good first contributions:

- **Another device:** add a `JoySource` table and an entry in `kBrickDevices` (`platforms/sdl/InputMap.cpp`).
  Raw button numbers: Knulli's `gamecontrollerdb.txt` entry for the controller is a good start; check on the
  device. Devices without L4 / R4 can reuse the RG35XX Pro's `ModOverride` (Menu + A as the action list) and
  legend profile (`Legend::kRg35xxPro`). Add a test block like the RG35XX Pro one in `tests/input_test.cpp`.
- Read [AGENTS.md](../../../AGENTS.md) before changing code: it lists the rules for the vendored firmware.

Build: the quickest way needs only Docker (about 1 GB of disk; macOS or Linux, arm64 or x86_64):

```sh
platforms/sdl/knulli/build-docker.sh             # build-knulli/PolyBrik-knulli.zip
platforms/sdl/knulli/build-docker.sh --install   # and install it on a device over SSH (KNULLI_HOST, default root@knulli.local)
```

It uses Arm's GCC 10.3 cross toolchain (the compiler generation of Polyend's synth archives, checksum-checked) in
a Debian container, Debian buster's static glibc 2.28 and static SDL 2.30.8 / alsa-lib 1.1.9 (`t32/deps.sh`, which
also applies `t32/sdl-gamepad-without-xy.patch`). The crosstool-NG recipe of the Brick release
(`platforms/sdl/t32/toolchain/README.md`) works too; it needs about 30 GB of scratch space.

Desktop build and tests (macOS, Homebrew GCC): see [AGENTS.md](../../../AGENTS.md). Run `build-host/tests/input_test`
and `legend_test`, and `platforms/sdl/golden/replay.sh` to check that the Brick screens did not change.

## Licenses

Same as PolyBrik (README, section Licenses): the Tracker CE firmware and the platform code are under the
Polyend Tracker Community Edition License (MIT with a commercial clone restriction), the synth libraries under
Polyend's precompiled library license (free, non-commercial redistribution only), SDL under zlib, alsa-lib and
glibc under LGPL 2.1 (the full source and build scripts are in this repository). Copies are in
`polybrik/LICENSES/`. **This port is free and may not be sold.**
