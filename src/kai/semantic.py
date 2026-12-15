"""Meaning-based command matching with a small local multilingual model.

Optional (``pip install kai[multilingual]``, then ``language.semantic.enabled:
true``). When a command matches nothing exactly or closely, Kai compares
what you said with every command phrase by meaning, across languages: "can
you stop the song for a sec" or "arrête la musique" lands on "pause music"
with no phrase written for it. Phrases with {slots} are skipped, since
meaning alone can't fill a slot.

The model (about 220 MB by default) downloads once on first use and is then
loaded from disk with no internet. Matches below ``auto_threshold`` are
asked about ("did you mean ...?") rather than run.
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from platformdirs import user_data_dir

from kai.intent import Intent, Match, normalize

log = logging.getLogger(__name__)

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

Embedder = Callable[[list[str]], Sequence[Sequence[float]]]


def default_cache_dir() -> Path:
    return Path(user_data_dir("kai", appauthor=False)) / "models"


def _unit(vector: Sequence[float]) -> list[float]:
    values = [float(v) for v in vector]
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def _fastembed_embedder(model_name: str, cache_dir: Path) -> Embedder:
    try:
        from fastembed import TextEmbedding
    except ImportError as exc:
        raise RuntimeError(
            "Meaning-based matching requires fastembed — "
            "install with: pip install kai[multilingual]"
        ) from exc
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        # Already downloaded: load from disk without touching the network.
        model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir), local_files_only=True)
    except Exception:
        log.info("Downloading embedding model %s (one time)...", model_name)
        try:
            model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir))
        except Exception as exc:
            raise RuntimeError(f"Couldn't load embedding model {model_name}: {exc}") from exc
    return lambda texts: list(model.embed(texts))


class SemanticMatcher:
    def __init__(self, embed: Embedder) -> None:
        self._embed = embed
        self._entries: list[tuple[Intent, str, list[float]]] = []
        self.indexed = False

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "SemanticMatcher":
        model = str(config.get("model") or DEFAULT_MODEL)
        cache_dir = Path(config.get("cache_dir") or default_cache_dir()).expanduser()
        return cls(_fastembed_embedder(model, cache_dir))

    def index(self, intents: Iterable[Intent]) -> int:
        """Embed every slot-free phrase. Returns how many were indexed."""
        pairs = [
            (intent, pattern)
            for intent in intents
            for pattern in intent.patterns
            if "{" not in pattern
        ]
        vectors = self._embed([normalize(p) for _, p in pairs]) if pairs else []
        self._entries = [(i, p, _unit(v)) for (i, p), v in zip(pairs, vectors)]
        self.indexed = True
        return len(self._entries)

    def match(self, text: str, min_score: float = 0.0) -> Match | None:
        """The phrase closest in meaning to *text*, if at least *min_score*."""
        text = normalize(text)
        if not text or not self._entries:
            return None
        query = _unit(self._embed([text])[0])
        best: tuple[float, Intent, str] | None = None
        for intent, pattern, vector in self._entries:
            score = sum(a * b for a, b in zip(query, vector))
            if best is None or score > best[0]:
                best = (score, intent, pattern)
        if best is None or best[0] < min_score:
            return None
        # Capped below 1.0 so a meaning match is never treated as exact.
        confidence = round(min(best[0], 0.999), 3)
        return Match(intent=best[1], slots={}, confidence=confidence, pattern=best[2])
