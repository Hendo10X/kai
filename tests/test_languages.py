"""Other languages: phrase packs, accent-insensitive matching, replies in
the language you spoke, language detection and offline voices."""

import string
import sys
import types
from datetime import datetime

import pytest

from kai import lang
from kai.app import PENDING_KEY, KaiApp
from kai.audio.stt import Transcriber, pick_language
from kai.config import DEFAULTS
from kai.intent import Intent, IntentEngine, fold, normalize, strip_filler
from kai.personas import KAI
from kai.semantic import SemanticMatcher

SLOT_SAMPLES = {"app": "spotify", "query": "pizza", "text": "hola"}


def make_app(**overrides):
    cfg = {**DEFAULTS, **overrides, "plugins": {"enabled": False}}
    return KaiApp(config=cfg, enable_tts=False)


@pytest.fixture
def app():
    return make_app()


@pytest.fixture
def pressed(monkeypatch):
    from kai.actions import media

    keys = []
    monkeypatch.setattr(media, "_press", lambda key, times=1: keys.append(key))
    return keys


def _fields(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


# ------------------------------------------------------------- the packs

PACKS = [p for p in lang.BUILTIN_PACKS.values() if p.code != "en"]


@pytest.mark.parametrize("pack", PACKS, ids=lambda p: p.code)
def test_pack_intents_exist(pack, app):
    names = {i.name for i in app.registry.list_intents()}
    assert set(pack.intents) <= names


@pytest.mark.parametrize("pack", PACKS, ids=lambda p: p.code)
def test_every_pack_phrase_runs_its_own_command(pack, app):
    for name, phrases in pack.intents.items():
        for phrase in phrases:
            said = phrase.format(**SLOT_SAMPLES) if "{" in phrase else phrase
            match = app.registry.resolve(said)
            assert match is not None, f"{pack.code}: {said!r} matched nothing"
            assert match.intent.name == name, f"{pack.code}: {said!r} -> {match.intent.name}"
            if "{" in phrase:
                assert set(match.slots.values()) <= set(SLOT_SAMPLES.values())


@pytest.mark.parametrize("pack", PACKS, ids=lambda p: p.code)
def test_pack_replies_match_english(pack):
    english = lang.ENGLISH.messages
    for key, template in pack.messages.items():
        assert key in english, f"{pack.code}: unknown message {key}"
        assert _fields(template) == _fields(english[key]), f"{pack.code}: {key}"
    for persona_name, lines in pack.persona.items():
        for key, value in lines.items():
            assert hasattr(KAI, key), f"{pack.code}: persona key {key}"
            if isinstance(value, str):
                assert _fields(value) == _fields(getattr(KAI, key)), f"{pack.code}: {key}"
    assert len(pack.weekdays) == 7 and len(pack.months) == 12


def test_missing_reply_falls_back_to_english(monkeypatch):
    assert lang.translate("done", "fr") == "C'est fait."
    assert lang.translate("done", "xx") == "Done."
    assert lang.translate("launcher.opening", "zh", name="微信") == "正在打开微信"


def test_dates_in_each_language():
    day = datetime(2026, 12, 15, 9, 5)
    assert lang.format_date(day, "en") == "Today is Tuesday, December 15."
    assert lang.format_date(day, "fr") == "Nous sommes le mardi 15 décembre."
    assert lang.format_date(day, "de") == "Heute ist Dienstag, der 15. Dezember."
    assert lang.format_date(day, "zh") == "今天是12月15日，星期二。"
    assert lang.format_time(day, "en") == "9:05 AM"
    assert lang.format_time(day, "es") == "9:05"


def test_select_packs():
    assert [p.code for p in lang.select_packs(["fr"])] == ["en", "fr"]
    assert [p.code for p in lang.select_packs(["xx", "es"])] == ["en", "es"]
    assert lang.select_packs("auto")[0].code == "en"


# ---------------------------------------------------- accents and scripts


def test_fold_drops_latin_accents_only():
    assert fold("arrête l'écran") == "arrete l'ecran"
    assert fold("größer") == "großer"  # ß has no accent to drop
    assert fold("打开微信") == "打开微信"
    assert len(fold("ñandú ça")) == len("ñandú ça")


def test_accents_dont_matter_but_slots_keep_them():
    engine = IntentEngine()
    engine.register(Intent("open", ["ouvre {app}", "arrête la musique"], lambda s, c: None))
    assert engine.resolve("arrete la musique").pattern == "arrête la musique"
    assert engine.resolve("Ouvre Café").slots == {"app": "café"}


def test_unspaced_scripts_match_without_spaces():
    engine = IntentEngine(extra_filler=["请"])
    engine.register(Intent("launcher.open", ["打开{app}"], lambda s, c: None))
    assert engine.resolve("打开微信").slots == {"app": "微信"}
    assert engine.resolve("打开 微信").slots == {"app": "微信"}
    assert engine.resolve("请打开微信。").slots == {"app": "微信"}


def test_spaced_patterns_still_need_the_space():
    engine = IntentEngine()
    engine.register(Intent("launcher.open", ["open {app}"], lambda s, c: None))
    assert engine.resolve("opens the door") is None


def test_filler_in_other_languages(app):
    assert app.registry.resolve("abre spotify por favor").slots == {"app": "spotify"}
    assert app.registry.resolve("tu peux ouvrir firefox s'il te plait").slots == {"app": "firefox"}
    assert strip_filler(normalize("kannst du bitte lauter"), ["kannst du bitte"]) == "lauter"


def test_near_miss_in_french_is_matched(app, pressed):
    # "mets en pose" (misheard) is close to "mets en pause"
    reply = app.respond("mets en pose")
    assert pressed == ["playpause"] or "mets en pause" in reply


# ----------------------------------------------------------------- replies


def test_reply_in_the_language_of_the_phrase(app):
    assert app.respond("quelle heure est-il").startswith("Il est ")
    assert app.respond("qué día es hoy").startswith("Hoy es ")
    assert app.respond("what time is it").startswith("It's ")


def test_heard_language_wins_over_phrase_language(app):
    # Whisper heard French; the words happen to be an English phrase.
    assert app.respond("what time is it", language="fr").startswith("Il est ")


def test_heard_language_without_a_pack_answers_in_default(app):
    assert app.respond("what time is it", language="ja").startswith("It's ")


def test_unknown_command_answered_in_heard_language(app):
    assert app.respond("blabla", language="es") == "Ni idea de qué significa 'blabla', jefe."
    assert app.respond("blabla", language="pt-BR").startswith("Não faço ideia")


def test_fixed_reply_language(monkeypatch):
    app = make_app(language={**DEFAULTS["language"], "reply": "en"})
    assert app.respond("quelle heure est-il").startswith("It's ")


def always_ask():
    return make_app(matching={**DEFAULTS["matching"], "auto_threshold": 1.01})


def test_did_you_mean_in_french_and_yes_in_french(pressed):
    app = always_ask()
    reply = app.respond("mets en pose")
    assert reply.startswith("Tu voulais dire « mets en pause »")
    assert PENDING_KEY in app.ctx.state
    app.respond("oui")
    assert pressed == ["playpause"]


def test_no_in_spanish_drops_the_guess(pressed):
    app = always_ask()
    app.respond("pausa la musica por favorr")
    assert app.respond("no") == "Tranqui, olvídalo."
    assert pressed == []


def test_user_phrases_for_a_language_without_a_pack():
    app = make_app(language={**DEFAULTS["language"], "phrases": {"it": {"system.time": ["che ore sono"]}}})
    reply = app.respond("che ore sono")
    assert reply.startswith("It's ")  # no Italian replies yet, so English


def test_user_phrases_for_an_unknown_command_are_skipped(caplog):
    make_app(language={**DEFAULTS["language"], "phrases": {"fr": {"nope.nothing": ["rien"]}}})
    assert "no command named" in caplog.text


def test_only_chosen_packs_load():
    app = make_app(language={**DEFAULTS["language"], "packs": ["fr"]})
    assert app.registry.resolve("quelle heure est-il") is not None
    assert app.registry.resolve("qué hora es") is None


def test_custom_command_with_several_phrases_and_a_language():
    app = make_app(commands=[
        {"phrases": ["bonjour kai", "salut kai"], "say": "Salut !", "language": "fr"},
    ])
    assert app.respond("salut kai") == "Salut !"
    assert app.ctx.language == "fr"


# ----------------------------------------------------- language detection


@pytest.mark.parametrize(
    "detected, prob, all_probs, allowed, min_prob, fallback, expected",
    [
        ("fr", 0.9, [], [], 0.0, None, "fr"),  # trust detection by default
        ("fr", 0.2, [], [], 0.5, "en", "en"),  # unsure -> fallback
        ("fr", 0.2, [], [], 0.5, None, "fr"),  # unsure, no fallback -> keep it
        ("nn", 0.6, [("nn", 0.6), ("en", 0.3)], ["en", "fr"], 0.0, None, "en"),  # not allowed
        ("nn", 0.6, [("nn", 0.6)], ["en", "fr"], 0.0, None, "en"),  # nothing allowed scored
        ("fr", 0.3, [("fr", 0.3), ("en", 0.2)], ["en", "fr"], 0.5, None, "en"),  # unsure -> first allowed
    ],
)
def test_pick_language(detected, prob, all_probs, allowed, min_prob, fallback, expected):
    assert pick_language(detected, prob, all_probs, allowed, min_prob, fallback) == expected


class FakeWhisper:
    """Stands in for faster_whisper.WhisperModel."""

    def __init__(self, detected="nn", prob=0.7, all_probs=(("nn", 0.7), ("fr", 0.2))):
        self.calls = []
        self.info = types.SimpleNamespace(
            language=detected, language_probability=prob, all_language_probs=list(all_probs)
        )

    def transcribe(self, audio, beam_size=1, language=None):
        self.calls.append(language)
        segment = types.SimpleNamespace(text=f" said in {language or self.info.language} ")
        return iter([segment]), self.info


def _transcriber(config, model):
    t = Transcriber(config)
    t._model = model
    return t


def test_english_only_model_always_hears_english():
    model = FakeWhisper()
    t = _transcriber({"model": "base.en", "language": "fr"}, model)
    heard = t.transcribe_detailed([0.0] * 10)
    assert heard.language == "en" and model.calls == ["en"]


def test_multilingual_model_detects_language():
    model = FakeWhisper(detected="fr", prob=0.95, all_probs=[("fr", 0.95)])
    heard = _transcriber({"model": "base"}, model).transcribe_detailed([0.0] * 10)
    assert (heard.text, heard.language) == ("said in fr", "fr")
    assert model.calls == [None]


def test_detection_limited_to_your_languages_reruns_in_the_best_one():
    model = FakeWhisper()  # detects Norwegian, French is second
    t = _transcriber({"model": "base", "languages": ["en", "fr"]}, model)
    heard = t.transcribe_detailed([0.0] * 10)
    assert heard.language == "fr" and heard.text == "said in fr"
    assert model.calls == [None, "fr"]


def test_pinned_language():
    model = FakeWhisper()
    heard = _transcriber({"model": "small", "language": "de"}, model).transcribe_detailed([0.0])
    assert heard.language == "de" and model.calls == ["de"]


def test_listen_once_answers_in_detected_language(monkeypatch, app):
    from kai.audio import mic, stt

    monkeypatch.setattr(mic, "record_utterance", lambda **kw: [0.0] * 10)

    class FakeTranscriber:
        def __init__(self, cfg):
            pass

        def transcribe_detailed(self, audio):
            return stt.Transcript("wie spät ist es", "de", 0.9)

    monkeypatch.setattr(stt, "Transcriber", FakeTranscriber)
    assert app.listen_once().startswith("Es ist ")


# --------------------------------------------------- meaning-based matching

VOCAB = ["stop", "pause", "music", "song", "time", "hour", "clock", "musique", "arrête"]
# Toy "meaning": arrête ~ stop ~ pause, musique ~ song ~ music, hour/clock ~ time.
SYNONYMS = {"arrête": "pause", "stop": "pause", "musique": "music", "song": "music",
            "hour": "time", "clock": "time"}


def fake_embed(texts):
    out = []
    for text in texts:
        words = [SYNONYMS.get(w, w) for w in text.split()]
        out.append([float(words.count(v)) for v in ("pause", "music", "time")] + [0.01])
    return out


def test_semantic_matcher_finds_closest_meaning(app):
    matcher = SemanticMatcher(fake_embed)
    assert matcher.index(app.registry.list_intents()) > 50
    match = matcher.match("arrête la musique")
    assert match.intent.name == "media.play_pause"
    assert match.confidence < 1.0 and not match.exact


def test_semantic_matcher_skips_slot_phrases(app):
    matcher = SemanticMatcher(fake_embed)
    matcher.index(app.registry.list_intents())
    assert all("{" not in pattern for _, pattern, _ in matcher._entries)


def test_app_uses_meaning_when_nothing_else_matches(pressed):
    app = make_app(
        matching={**DEFAULTS["matching"], "fuzzy": False},
        language={**DEFAULTS["language"],
                  "semantic": {"enabled": True, "auto_threshold": 1.0, "suggest_threshold": 0.5}},
    )
    app._semantic = SemanticMatcher(fake_embed)
    reply = app.respond("stop the song for a sec")
    assert "Did you mean" in reply  # meaning matches are asked about, not run
    app.respond("yes")
    assert pressed == ["playpause"]


def test_semantic_off_by_default(app):
    assert app._semantic_match("stop music") is None


def test_semantic_missing_dependency_is_a_warning(monkeypatch, caplog):
    import kai.semantic as semantic

    def boom(cfg):
        raise RuntimeError("Meaning-based matching requires fastembed")

    monkeypatch.setattr(semantic.SemanticMatcher, "from_config", classmethod(lambda cls, cfg: boom(cfg)))
    app = make_app(language={**DEFAULTS["language"], "semantic": {"enabled": True}})
    assert app._semantic_match("stop music") is None
    assert app._semantic is False
    assert "fastembed" in caplog.text


# ------------------------------------------------------------------ voices


def test_find_os_voice_by_language_tag_or_name():
    from kai.audio.tts import find_voice

    voices = [
        types.SimpleNamespace(id="en", name="David", languages=[b"\x05en-us"]),
        types.SimpleNamespace(id="fr", name="Hortense", languages=[b"\x05fr-fr"]),
        types.SimpleNamespace(id="de-id", name="Microsoft Hedda Desktop - German", languages=[]),
    ]
    assert find_voice(voices, "fr") == "fr"
    assert find_voice(voices, "de", "German") == "de-id"
    assert find_voice(voices, "zh", "Chinese") is None


def test_piper_voice_path_explains_the_download(tmp_path):
    from kai.audio.piper import resolve_voice_path

    (tmp_path / "fr_FR-siwis-medium.onnx").write_bytes(b"")
    assert resolve_voice_path("fr_FR-siwis-medium", tmp_path).name == "fr_FR-siwis-medium.onnx"
    with pytest.raises(RuntimeError, match="python -m piper.download_voices es_ES-davefx-medium"):
        resolve_voice_path("es_ES-davefx-medium", tmp_path)


@pytest.fixture
def piper(monkeypatch, tmp_path):
    """A PiperSpeaker with fake voices and no audio device."""
    from kai.audio import piper as piper_module

    for name in ("numpy", "sounddevice"):
        if name not in sys.modules:
            try:
                __import__(name)
            except Exception:
                monkeypatch.setitem(sys.modules, name, types.ModuleType(name))

    spoken = []

    class FakeVoice:
        def __init__(self, path):
            self.path = path

        def synthesize_wav(self, text, wav_file):
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(b"\x00\x00")
            spoken.append((self.path, text))

    monkeypatch.setattr(
        piper_module, "_import_piper_voice",
        lambda: types.SimpleNamespace(load=lambda path: FakeVoice(path)),
    )
    monkeypatch.setattr(piper_module, "play_wav", lambda wav: None)
    for name in ("en_US-lessac-medium", "fr_FR-siwis-medium"):
        (tmp_path / f"{name}.onnx").write_bytes(b"")

    class FallbackSpeaker:
        def __init__(self):
            self.spoken = []

        def _speak(self, text, language=None):
            self.spoken.append((language, text))

        def _interrupt(self):
            pass

    fallback = FallbackSpeaker()
    speaker = piper_module.PiperSpeaker(
        {"piper": {"voices": {"en": "en_US-lessac-medium", "fr": "fr_FR-siwis-medium"},
                   "voices_dir": str(tmp_path)}},
        fallback=fallback,
    )
    yield speaker, spoken, fallback
    speaker.close()


def test_piper_speaks_each_language_with_its_voice(piper):
    speaker, spoken, fallback = piper
    speaker.say_sync("Il est trois heures.", language="fr", timeout=5)
    speaker.say_sync("It's three.", language="en", timeout=5)
    speaker.say_sync("Hi.", timeout=5)
    assert [p.endswith(n) for (p, _), n in zip(spoken, ("fr_FR-siwis-medium.onnx",
                                                       "en_US-lessac-medium.onnx",
                                                       "en_US-lessac-medium.onnx"))] == [True] * 3


def test_piper_hands_languages_without_a_voice_to_os_voices(piper):
    speaker, spoken, fallback = piper
    speaker.say_sync("Es ist drei Uhr.", language="de", timeout=5)
    assert fallback.spoken == [("de", "Es ist drei Uhr.")]
    assert spoken == []


def test_piper_needs_a_voice():
    from kai.audio import piper as piper_module

    with pytest.raises(RuntimeError):
        piper_module.PiperSpeaker({"piper": {"voices": {}}})
