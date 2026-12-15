"""French."""

from kai.lang import LanguagePack

PACK = LanguagePack(
    code="fr",
    name="French",
    intents={
        "media.play_pause": (
            "pause", "mets en pause", "mets pause", "pause la musique", "lecture",
            "lance la musique", "reprends", "reprendre", "continue", "remets la musique",
        ),
        "media.next": (
            "suivant", "suivante", "chanson suivante", "morceau suivant", "passe",
            "passe à la suivante", "épisode suivant", "vidéo suivante",
        ),
        "media.previous": ("précédent", "précédente", "chanson précédente", "morceau précédent"),
        "media.volume_up": ("monte le son", "monte le volume", "augmente le volume", "plus fort"),
        "media.volume_down": ("baisse le son", "baisse le volume", "diminue le volume", "moins fort"),
        "media.mute": ("coupe le son", "muet", "remets le son"),
        "launcher.open": ("ouvre {app}", "ouvrir {app}", "lance {app}", "démarre {app}"),
        "search.web": ("cherche {query}", "recherche {query}", "cherche sur internet {query}"),
        "dictation.type": ("écris {text}", "tape {text}"),
        "dictation.start": ("commence la dictée", "démarre la dictée", "mode dictée"),
        "dictation.stop": ("arrête la dictée", "fin de la dictée", "stop dictée"),
        "reader.clipboard": ("lis le presse-papiers", "lis le presse papiers", "lis ça", "lis ceci"),
        "reader.selection": ("lis la sélection", "lis le texte sélectionné"),
        "reader.stop": ("arrête de lire", "arrête de parler", "tais-toi", "tais toi"),
        "system.lock": (
            "verrouille l'écran", "verrouiller l'écran", "verrouille l'ordinateur",
        ),
        "system.screenshot": ("fais une capture d'écran", "capture d'écran", "capture l'écran"),
        "system.time": (
            "quelle heure est-il", "quelle heure est il", "il est quelle heure",
            "quelle heure il est",
        ),
        "system.date": (
            "quel jour sommes-nous", "quel jour sommes nous", "quelle est la date",
            "on est quel jour", "quel jour on est",
        ),
    },
    filler_prefixes=(
        "s'il te plaît", "s'il vous plaît", "est-ce que tu peux", "tu peux", "peux-tu",
        "pourrais-tu", "vas-y",
    ),
    filler_suffixes=("s'il te plaît", "s'il vous plaît", "stp", "svp", "merci"),
    stopwords=("le", "la", "les", "un", "une", "mon", "ma", "mes", "ce", "cette", "ça", "du", "de", "des"),
    yes=("oui", "ouais", "d'accord", "vas-y", "exactement", "c'est ça"),
    no=("non", "annule", "laisse tomber", "pas la peine", "non merci"),
    messages={
        "done": "C'est fait.",
        "launcher.opening": "J'ouvre {name}",
        "search.searching": "Je cherche {query}",
        "dictation.on": "Dictée activée. Dis « arrête la dictée » pour finir.",
        "dictation.off": "Dictée désactivée.",
        "reader.empty": "Le presse-papiers est vide.",
        "system.locking": "Je verrouille.",
        "system.screenshot": "Capture enregistrée dans {path}",
        "system.time": "Il est {time}.",
        "system.date": "Nous sommes le {weekday} {day} {month}.",
    },
    persona={
        "kai": {
            "unknown": "Aucune idée de ce que veut dire « {text} », chef.",
            "error": "Ça n'a pas marché : {error}",
            "greeting": "Kai est là. Vas-y.",
            "suggest": "Tu voulais dire « {phrase} » ? Dis oui et j'y vais.",
            "never_mind": "OK, laisse tomber.",
            "acks": ("Oui ?", "Quoi de neuf ?", "Vas-y.", "J'écoute."),
        },
    },
    weekdays=("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"),
    months=(
        "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre",
    ),
)
