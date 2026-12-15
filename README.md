# Kai

**Talk to your computer from across the room.** You're on the couch, a show is playing on your PC, and the keyboard is out of reach. Say "hey kai, pause it" and it pauses.

Kai is a voice assistant for the small stuff: play and pause, skip, turn it down, open the browser, lock the screen, and any chore you teach it. Everything runs on your machine. No cloud, no accounts, nothing leaves your computer.

## Just talk normally

You don't have to learn exact phrases. "Pause it", "could you pause the show?" and "pause my show please" all do the same thing, and so does a slightly misheard "next truck". When Kai isn't sure, it checks first:

```
» turn it down a bit
Did you mean 'turn it down'? Say yes and I'm on it.
» yeah
```

Say yes (or "yeah", "do it") to run the guess, no to drop it, or just say something else.

## Download

Standalone builds — no Python needed:

- [Windows (x64)](https://github.com/Hendo10X/kai/releases/latest/download/kai-windows-x64.exe)
- [macOS (Apple Silicon)](https://github.com/Hendo10X/kai/releases/latest/download/kai-macos-arm64.tar.gz)
- [macOS (Intel)](https://github.com/Hendo10X/kai/releases/latest/download/kai-macos-x64.tar.gz)
- [Linux (x64)](https://github.com/Hendo10X/kai/releases/latest/download/kai-linux-x64.tar.gz)

**Windows:** double-click `kai-windows-x64.exe` — the assistant starts right away. Because the build is unsigned, SmartScreen may show "Windows protected your PC": click **More info → Run anyway**.

**macOS / Linux:** extract and run:

```bash
tar -xzf kai-macos-arm64.tar.gz
./kai run
```

On macOS the first launch is blocked by Gatekeeper (unsigned build): right-click `kai` → **Open** → Open, or run `xattr -d com.apple.quarantine kai`.

The Whisper speech model downloads automatically on first use (~75 MB).

## Install from source

```bash
# Core (text mode — works everywhere, no audio needed)
pip install -e .

# + desktop actions (media keys, typing, screenshots, TTS, tray icon)
pip install -e ".[desktop]"

# + voice (wake word, local speech recognition, push-to-talk)
pip install -e ".[voice]"

# optional: offline voices in many languages (Piper, GPL-3.0)
pip install -e ".[piper]"

# optional: match commands by meaning, in any language
pip install -e ".[multilingual]"
```

Or with pipx: `pipx install ".[desktop,voice]"`.

## Wake word & voice

Wake Kai by saying **"hey kai"**. The default wake engine (`namespot`) transcribes short speech snippets with a tiny local Whisper model and fuzzy-matches the name — accent-tolerant, and any wake name works via `wake_word.keyword`. Alternatives: `openwakeword` (lower CPU, but limited to its pre-trained phrases like "hey jarvis") and `porcupine` (needs a Picovoice key; the free tier was retired in June 2026 — install `.[porcupine]`). Run `kai hear` to see live mic levels and what the spotter hears.

**Nigerian voices:** set `tts.engine: yarngpt` and add an API key from [yarnpgt.ai](https://www.yarngpt.ai) to have Kai speak with a Nigerian-accented voice (Tayo by default; pick any of YarnGPT's 16 voices with `tts.yarngpt.voice`). Note this sends Kai's *replies* to the YarnGPT cloud API (never your microphone audio); synthesized clips are cached locally so repeated phrases cost one call. The default `pyttsx3` engine remains fully offline.

## Any language

Talk to Kai in the language you think in. Speech recognition detects the language of each command, offline, and Kai answers in it.

- **Built-in commands** understand English, Spanish, French, Portuguese, German and Chinese out of the box: "mets en pause", "qué hora es", "abre spotify", "打开微信". Accents don't matter ("arrete la musique" works).
- **Any other language:** add your own phrases for any command under `language.phrases`, or give a custom command a list of `phrases`. Whisper hears about 100 languages.
- **Meaning-based matching** (`pip install kai[multilingual]`, then `language.semantic.enabled: true`): a small local model matches what you meant, in any language, when no phrase fits. It asks "did you mean ...?" before running anything it guessed.
- **Answers in your language:** Kai's replies are translated for every bundled language. The default OS voices switch to a voice for that language when your system has one; for good offline voices in many languages use Piper (`tts.engine: piper`, see below).
- **Short commands** give the detector little to go on. List the languages you speak in `stt.languages` (e.g. `[en, fr]`) and Kai only picks among those.

`kai languages` shows what Kai hears, matches and answers in, and where Piper voices go.

```yaml
stt:
  model: base               # multilingual; base.en / small.en hear English only, a bit faster
  language: auto            # or pin one: fr
  languages: [en, fr]       # optional: only pick among these
language:
  reply: auto               # answer in the language you spoke (or always: en)
  phrases:
    it:
      system.time: ["che ore sono"]
tts:
  engine: piper
  piper:
    voices: {en: en_US-lessac-medium, fr: fr_FR-siwis-medium}
```

Piper voices download once (`python -m piper.download_voices fr_FR-siwis-medium --data-dir <folder from kai languages>`), then speak with no internet. Languages without a Piper voice fall back to the OS voices.

Adding a bundled language is one file: copy `src/kai/lang/es.py`, translate it, and list it in `src/kai/lang/__init__.py`.

## Quick start

```bash
kai config --init      # create the config file
kai repl               # try it in text mode first
kai run                # full assistant: say "hey kai", then your command
kai tray               # same, minimized to the system tray
```

Things to say (or type), from the couch or the desk:

| You say | Kai does |
|---|---|
| `pause it` / `play` / `pause the show` | toggles whatever is playing |
| `next episode` / `skip` / `go back a song` | media keys |
| `turn it down` / `louder` / `mute` | volume |
| `open firefox` | launches the app |
| `search for rust lifetimes` | opens a web search |
| `lock screen` / `what time is it` | system controls |
| `take a screenshot` | saves to Pictures/kai |
| `read clipboard` | reads it aloud |
| `type hello world` / `start dictation` … `stop dictation` | types for you |

`kai commands` lists everything, including your custom commands and plugins.

## Teach it your chores

Anything you do often can become a voice command. Edit the config file (`kai config` shows the path):

```yaml
commands:
  - phrase: empty the recycle bin
    run: powershell -NoProfile -Command "Clear-RecycleBin -Force"
  - phrase: show my notifications
    keys: win+n
  - phrase: put on youtube
    open: https://www.youtube.com
  - phrase: ping {host}
    run: "ping -n 1 {host}"
```

Each command needs a `phrase` (with optional `{slots}`) and exactly one action: `run` (shell), `open` (file/app/URL), `keys` (hotkey), or `say` (response). Custom commands get the same loose matching as the built-ins, so "could you empty recycle bin" works too. Shell (`run`) commands are the exception to "just do it": on a near miss Kai always asks before running them. Spoken `{slot}` values only go into a `run` command if they are plain words, numbers and `. , : @ + = / _ -`, so something like "ping x && calc" is refused instead of reaching your shell.

## Plugins

Drop a `.py` file into `<config dir>/plugins/`:

```python
def register(registry, ctx):
    registry.register(
        "greeter.hello", ["say hello"],
        lambda slots, ctx: "Hello from my plugin!",
        source="greeter",
    )
```

See [examples/plugins/timer.py](examples/plugins/timer.py) for a slot-based example. Installed packages can also register via the `kai.plugins` entry-point group.

## Configuration

`kai config --init` writes a commented starter file. Highlights:

```yaml
persona: kai
wake_word:
  engine: auto              # namespot (any name) | openwakeword | porcupine
  sensitivity: 0.5          # higher = triggers more easily
stt:
  model: base               # multilingual; tiny/small for speed/accuracy, *.en for English only
  languages: []             # e.g. [en, fr]: the languages you speak
push_to_talk:
  hotkey: ctrl+shift+space
apps:
  notes: notepad.exe        # aliases for "open notes"
matching:
  fuzzy: true               # match near misses and misheard words
  auto_threshold: 0.9       # at or above: just do it
  suggest_threshold: 0.72   # between the two: ask "did you mean ...?"
```

## How it works

```
Wake Word → Speech Recognition → Intent Engine → Action Registry → Plugin System → Execution Layer
```

## Development

```bash
pip install -e ".[dev]"
pytest
```

Layout:

```
src/kai/
  intent.py        # phrase → intent matching: exact, filler-stripped, fuzzy (no cloud, no LLM)
  config.py        # YAML config, deep-merged over defaults
  app.py           # orchestrator: wires the whole pipeline
  cli.py           # kai run/tray/listen/exec/repl/commands/config
  actions/         # action registry + built-in packs
  audio/           # wake word, STT, TTS, mic — all optional at runtime
  plugins/         # plugin base class + loader
```

## Roadmap

V1 core assistant (this) → V1.5 context awareness & custom commands → V2 plugin SDK → V2.5 workflow engine → V3 optional local LLM → V4 community marketplace.

## License

MIT
