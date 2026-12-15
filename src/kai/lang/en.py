"""English: the base every other pack falls back to.

The English command phrases live with the actions themselves
(kai/actions/*.py); this pack holds the reply wording.
"""

from kai.lang import LanguagePack

PACK = LanguagePack(
    code="en",
    name="English",
    yes=(
        "yes", "yeah", "yep", "yup", "ya", "sure", "correct", "right", "do it",
        "go ahead", "yes do it", "thats right", "affirmative", "ok", "okay",
    ),
    no=("no", "nope", "nah", "cancel", "never mind", "nevermind", "no thanks", "stop"),
    messages={
        "done": "Done.",
        "launcher.opening": "Opening {name}",
        "search.searching": "Searching for {query}",
        "dictation.on": "Dictation on. Say 'stop dictation' to finish.",
        "dictation.off": "Dictation off.",
        "reader.empty": "The clipboard is empty.",
        "system.locking": "Locking.",
        "system.screenshot": "Screenshot saved to {path}",
        "system.time": "It's {time}.",
        "system.date": "Today is {weekday}, {month} {day}.",
    },
    weekdays=("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    months=(
        "January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December",
    ),
    time_format="%I:%M %p",
)
