"""German."""

from kai.lang import LanguagePack

PACK = LanguagePack(
    code="de",
    name="German",
    intents={
        "media.play_pause": (
            "pausieren", "pausiere", "anhalten", "musik pausieren", "abspielen",
            "weiter", "weiterspielen", "fortsetzen", "musik an",
        ),
        "media.next": (
            "nächstes", "nächstes lied", "nächster titel", "überspringen",
            "nächste folge", "nächstes video",
        ),
        "media.previous": ("vorheriges lied", "letztes lied", "vorheriger titel", "zurück"),
        "media.volume_up": ("lauter", "lautstärke hoch", "mach lauter", "dreh lauter"),
        "media.volume_down": ("leiser", "lautstärke runter", "mach leiser", "dreh leiser"),
        "media.mute": ("stumm", "stummschalten", "ton aus", "ton an"),
        "launcher.open": ("öffne {app}", "starte {app}", "{app} öffnen", "{app} starten"),
        "search.web": ("suche nach {query}", "such nach {query}", "suche {query}"),
        "dictation.type": ("schreibe {text}", "schreib {text}", "tippe {text}"),
        "dictation.start": ("diktat starten", "starte das diktat", "diktieren"),
        "dictation.stop": ("diktat beenden", "diktat stoppen", "beende das diktat"),
        "reader.clipboard": ("lies die zwischenablage", "zwischenablage vorlesen", "lies das vor", "lies vor"),
        "reader.selection": ("lies die auswahl", "auswahl vorlesen", "markierten text vorlesen"),
        "reader.stop": ("hör auf zu lesen", "hör auf zu reden", "sei still"),
        "system.lock": ("bildschirm sperren", "sperre den bildschirm", "computer sperren", "sperr den computer"),
        "system.screenshot": ("mach einen screenshot", "screenshot machen", "bildschirmfoto"),
        "system.time": ("wie spät ist es", "wie viel uhr ist es", "uhrzeit"),
        "system.date": (
            "welcher tag ist heute", "welches datum ist heute", "der wievielte ist heute",
            "welches datum haben wir",
        ),
    },
    filler_prefixes=("kannst du bitte", "könntest du", "kannst du", "bitte"),
    filler_suffixes=("bitte", "danke"),
    stopwords=("der", "die", "das", "den", "dem", "ein", "eine", "einen", "mein", "meine", "mal"),
    yes=("ja", "klar", "genau", "mach das", "gerne", "jawohl"),
    no=("nein", "nee", "abbrechen", "vergiss es", "lass es", "nein danke"),
    messages={
        "done": "Erledigt.",
        "launcher.opening": "Öffne {name}",
        "search.searching": "Suche nach {query}",
        "dictation.on": "Diktat an. Sag 'Diktat beenden', wenn du fertig bist.",
        "dictation.off": "Diktat aus.",
        "reader.empty": "Die Zwischenablage ist leer.",
        "system.locking": "Sperre den Bildschirm.",
        "system.screenshot": "Screenshot gespeichert unter {path}",
        "system.time": "Es ist {time} Uhr.",
        "system.date": "Heute ist {weekday}, der {day}. {month}.",
    },
    persona={
        "kai": {
            "unknown": "Keine Ahnung, was '{text}' heißen soll, Chef.",
            "error": "Das hat nicht geklappt: {error}",
            "greeting": "Kai hier. Sag Bescheid.",
            "suggest": "Meintest du '{phrase}'? Sag ja, dann mach ich's.",
            "never_mind": "Alles klar, vergiss es.",
            "acks": ("Ja?", "Was gibt's?", "Schieß los.", "Ich höre."),
        },
    },
    weekdays=("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"),
    months=(
        "Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
        "August", "September", "Oktober", "November", "Dezember",
    ),
)
