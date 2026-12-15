"""Looser matching: filler stripping, fuzzy fallback, and "did you mean"."""

import pytest

from kai import app as app_module
from kai.app import PENDING_KEY, KaiApp
from kai.config import DEFAULTS
from kai.intent import Intent, IntentEngine, fuzzy_score, normalize, strip_filler


def make_intent(name, patterns, **kw):
    return Intent(name=name, patterns=patterns, handler=lambda s, c: name, **kw)


def make_app(**overrides):
    cfg = {**DEFAULTS, **overrides, "plugins": {"enabled": False}}
    return KaiApp(config=cfg, enable_tts=False)


@pytest.fixture
def pressed(monkeypatch):
    """Record media key presses instead of sending them."""
    from kai.actions import media

    keys = []
    monkeypatch.setattr(media, "_press", lambda key, times=1: keys.append(key))
    return keys


# ------------------------------------------------------------ filler


@pytest.mark.parametrize(
    "said, expected",
    [
        ("could you open firefox", "open firefox"),
        ("can you please pause it for me", "pause it"),
        ("pause it please", "pause it"),
        ("go ahead and lock screen thanks", "lock screen"),
        ("please", "please"),  # never strips to nothing
    ],
)
def test_strip_filler(said, expected):
    assert strip_filler(normalize(said)) == expected


def test_polite_phrasing_resolves_exactly():
    engine = IntentEngine()
    engine.register(make_intent("launcher.open", ["open {app}"]))
    match = engine.resolve("Could you open Firefox, please?")
    assert match.intent.name == "launcher.open"
    assert match.slots == {"app": "firefox"}  # not "firefox please"
    assert match.exact


def test_filler_shaped_slot_values_survive():
    engine = IntentEngine()
    engine.register(make_intent("dictation.type", ["type {text}"]))
    engine.register(make_intent("search.web", ["search for {query}"]))
    assert engine.resolve("type thank you").slots == {"text": "thank you"}
    assert engine.resolve("search for right now").slots == {"query": "right now"}


def test_filler_can_be_switched_off():
    engine = IntentEngine(strip_filler=False)
    engine.register(make_intent("media.next", ["next track"]))
    assert engine.resolve("could you next track") is None


def test_slot_needs_a_word_boundary():
    engine = IntentEngine()
    engine.register(make_intent("launcher.open", ["open {app}"]))
    assert engine.resolve("opens the door") is None


def test_wake_name_left_in_transcript_is_ignored(pressed):
    app = make_app()
    app.respond("hey kai, could you pause the show please")
    assert pressed == ["playpause"]


# ------------------------------------------------------------- fuzzy


def test_fuzzy_score_handles_mishearing_and_slots():
    score, slots = fuzzy_score("next track", "next truck")
    assert score >= 0.9 and slots == {}
    score, slots = fuzzy_score("search for {query}", "serch for rust lifetimes")
    assert score > 0.8 and slots == {"query": "rust lifetimes"}
    assert fuzzy_score("open {app}", "open") is None  # slot needs a word


def test_small_words_dont_matter_much():
    engine = IntentEngine()
    engine.register(make_intent("system.lock", ["lock screen"]))
    match = engine.suggest("lock the screen")
    assert match.intent.name == "system.lock"
    assert 0.9 <= match.confidence < 1.0


def test_suggest_respects_min_score():
    engine = IntentEngine()
    engine.register(make_intent("media.next", ["next track"]))
    assert engine.suggest("make me a sandwich", min_score=0.72) is None


def test_confident_fuzzy_match_just_runs(pressed):
    app = make_app()
    assert app.respond("pause my show") == ""
    assert pressed == ["playpause"]
    assert PENDING_KEY not in app.ctx.state


def test_unknown_command_still_gets_persona_reply():
    app = make_app()
    assert app.respond("make me a sandwich") == "No idea what 'make me a sandwich' means, boss."


def test_fuzzy_can_be_switched_off():
    app = make_app(matching={"fuzzy": False})
    assert "No idea" in app.respond("lock the screen")


# ------------------------------------------------------ did you mean


def test_middling_match_asks_then_runs_on_yes(pressed):
    app = make_app()
    reply = app.respond("stop the video")
    assert reply == "Did you mean 'pause the video'? Say yes and I'm on it."
    assert pressed == []
    app.respond("yeah")
    assert pressed == ["playpause"]
    assert PENDING_KEY not in app.ctx.state


def test_no_cancels_the_guess(pressed):
    app = make_app()
    app.respond("stop the video")
    assert app.respond("nope") == "Cool, forget it."
    assert pressed == []


def test_new_command_replaces_the_guess(pressed):
    app = make_app()
    app.respond("stop the video")
    app.respond("next track")
    assert pressed == ["nexttrack"]
    assert "No idea" in app.respond("yes")  # guess is gone


def test_guess_expires(pressed, monkeypatch):
    app = make_app()
    app.respond("stop the video")
    later = app_module.time.monotonic() + app_module.PENDING_TTL_SECONDS + 1
    monkeypatch.setattr(app_module.time, "monotonic", lambda: later)
    app.respond("yes")
    assert pressed == []


def test_custom_shell_commands_always_ask(monkeypatch):
    ran = []
    from kai.actions import custom

    monkeypatch.setattr(
        custom.subprocess, "run",
        lambda *a, **kw: ran.append(a[0]) or type("R", (), {"stdout": "ok", "stderr": ""})(),
    )
    app = make_app(commands=[{"phrase": "deploy status", "run": "kubectl get pods"}])
    reply = app.respond("deploy statues")  # very close, but it's a shell command
    assert "deploy status" in reply and ran == []
    assert app.respond("yes") == "ok"
    assert ran == ["kubectl get pods"]


def test_custom_say_commands_match_loosely():
    app = make_app(commands=[{"phrase": "empty the recycle bin", "say": "emptied"}])
    assert app.respond("could you empty recycle bin") == "emptied"
