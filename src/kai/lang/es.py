"""Spanish."""

from kai.lang import LanguagePack

PACK = LanguagePack(
    code="es",
    name="Spanish",
    intents={
        "media.play_pause": (
            "pausa", "pausar", "pon pausa", "pausa la música", "pausa el video",
            "reproducir", "reproduce", "reanudar", "reanuda", "continúa", "sigue",
            "dale play",
        ),
        "media.next": (
            "siguiente", "siguiente canción", "próxima canción", "salta", "saltar",
            "salta la canción", "siguiente episodio", "siguiente video",
        ),
        "media.previous": ("anterior", "canción anterior", "la anterior", "vuelve a la anterior"),
        "media.volume_up": ("sube el volumen", "subir volumen", "más volumen", "más alto"),
        "media.volume_down": ("baja el volumen", "bajar volumen", "menos volumen", "más bajo"),
        "media.mute": ("silencio", "silenciar", "quita el sonido", "activa el sonido"),
        "launcher.open": ("abre {app}", "abrir {app}", "inicia {app}", "ejecuta {app}"),
        "search.web": ("busca {query}", "buscar {query}", "busca en internet {query}"),
        "dictation.type": ("escribe {text}",),
        "dictation.start": ("empieza a dictar", "iniciar dictado", "modo dictado"),
        "dictation.stop": ("deja de dictar", "termina el dictado", "parar dictado"),
        "reader.clipboard": ("lee el portapapeles", "lee esto", "léelo"),
        "reader.selection": ("lee la selección", "lee el texto seleccionado", "lee eso"),
        "reader.stop": ("deja de leer", "deja de hablar", "cállate"),
        "system.lock": (
            "bloquea la pantalla", "bloquear pantalla", "bloquea el ordenador",
            "bloquea la computadora",
        ),
        "system.screenshot": (
            "haz una captura de pantalla", "captura de pantalla", "captura la pantalla",
        ),
        "system.time": ("qué hora es", "dime la hora"),
        "system.date": ("qué día es hoy", "qué fecha es hoy", "qué fecha es"),
    },
    filler_prefixes=("por favor", "puedes", "podrías", "oye"),
    filler_suffixes=("por favor", "gracias"),
    stopwords=("el", "la", "los", "las", "un", "una", "mi", "este", "esta", "esto", "eso", "lo", "al"),
    yes=("sí", "claro", "vale", "dale", "correcto", "hazlo", "de acuerdo"),
    no=("no", "cancela", "olvídalo", "déjalo", "no gracias"),
    messages={
        "done": "Listo.",
        "launcher.opening": "Abriendo {name}",
        "search.searching": "Buscando {query}",
        "dictation.on": "Dictado activado. Di 'deja de dictar' para terminar.",
        "dictation.off": "Dictado desactivado.",
        "reader.empty": "El portapapeles está vacío.",
        "system.locking": "Bloqueando.",
        "system.screenshot": "Captura guardada en {path}",
        "system.time": "Son las {time}.",
        "system.date": "Hoy es {weekday}, {day} de {month}.",
    },
    persona={
        "kai": {
            "unknown": "Ni idea de qué significa '{text}', jefe.",
            "error": "Eso no funcionó: {error}",
            "greeting": "Aquí Kai. Tú dirás.",
            "suggest": "¿Quisiste decir '{phrase}'? Di sí y me pongo.",
            "never_mind": "Tranqui, olvídalo.",
            "acks": ("¿Sí?", "¿Qué pasa?", "Dime.", "Te escucho."),
        },
    },
    weekdays=("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
    months=(
        "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
        "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ),
)
