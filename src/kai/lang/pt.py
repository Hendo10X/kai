"""Portuguese (Brazilian and European wording both included)."""

from kai.lang import LanguagePack

PACK = LanguagePack(
    code="pt",
    name="Portuguese",
    intents={
        "media.play_pause": (
            "pausa", "pausar", "pausa a música", "toca", "tocar música", "continua",
            "continuar", "retomar", "dá play",
        ),
        "media.next": (
            "próxima", "próximo", "próxima música", "pula", "pular música",
            "próximo episódio", "próximo vídeo", "seguinte",
        ),
        "media.previous": ("música anterior", "volta uma música"),
        "media.volume_up": ("aumenta o volume", "aumentar volume", "sobe o volume"),
        "media.volume_down": ("diminui o volume", "diminuir volume", "abaixa o volume", "baixa o volume"),
        "media.mute": ("mudo", "tira o som", "ativa o som"),
        "launcher.open": ("abre {app}", "abrir {app}", "inicia {app}"),
        "search.web": ("pesquisa {query}", "pesquisar {query}", "procura {query}"),
        "dictation.type": ("escreve {text}", "digita {text}"),
        "dictation.start": ("começa o ditado", "iniciar ditado", "modo ditado"),
        "dictation.stop": ("para o ditado", "parar ditado", "termina o ditado"),
        "reader.clipboard": ("lê a área de transferência", "lê isto", "lê isso"),
        "reader.selection": ("lê a seleção", "lê o texto selecionado"),
        "reader.stop": ("para de ler", "para de falar", "fica quieto"),
        "system.lock": (
            "bloqueia a tela", "bloquear tela", "bloqueia o computador", "bloqueia o ecrã",
        ),
        "system.screenshot": ("tira uma captura de tela", "captura de tela", "tira um print"),
        "system.time": ("que horas são", "me diz as horas"),
        "system.date": ("que dia é hoje", "qual é a data de hoje", "que data é hoje"),
    },
    filler_prefixes=("por favor", "você pode", "pode", "podes", "consegue"),
    filler_suffixes=("por favor", "obrigado", "obrigada"),
    stopwords=("o", "a", "os", "as", "um", "uma", "meu", "minha", "este", "esta", "isso", "isto"),
    yes=("sim", "claro", "pode ser", "beleza", "certo", "isso mesmo", "vai"),
    no=("não", "cancela", "deixa pra lá", "esquece", "não obrigado"),
    messages={
        "done": "Pronto.",
        "launcher.opening": "Abrindo {name}",
        "search.searching": "Pesquisando {query}",
        "dictation.on": "Ditado ligado. Diga 'para o ditado' para terminar.",
        "dictation.off": "Ditado desligado.",
        "reader.empty": "A área de transferência está vazia.",
        "system.locking": "Bloqueando.",
        "system.screenshot": "Captura salva em {path}",
        "system.time": "São {time}.",
        "system.date": "Hoje é {weekday}, {day} de {month}.",
    },
    persona={
        "kai": {
            "unknown": "Não faço ideia do que é '{text}', chefe.",
            "error": "Não deu certo: {error}",
            "greeting": "Kai aqui. Manda.",
            "suggest": "Você quis dizer '{phrase}'? Diga sim que eu faço.",
            "never_mind": "Beleza, esquece.",
            "acks": ("Sim?", "Fala.", "Pode falar.", "Tô ouvindo."),
        },
    },
    weekdays=(
        "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo",
    ),
    months=(
        "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
        "agosto", "setembro", "outubro", "novembro", "dezembro",
    ),
)
