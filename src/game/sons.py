"""Síntese dos sons do jogo com numpy: música do menu, vinhetas, efeitos e ambiente.

Nenhum arquivo de áudio é usado. Cada som é montado somando ondas (senos e harmônicos),
ruído filtrado e envelopes de volume. Os sons curtos são gerados uma vez, na abertura,
e guardados como arrays estéreo (amostras x 2 canais) prontos para mixar.
"""

import numpy as np

TAXA = 44100


# --- Blocos básicos ---

def frequencia(nota_midi):
    """Nota MIDI -> Hz (69 = Lá 440 Hz)."""
    return 440.0 * 2 ** ((nota_midi - 69) / 12)


def tempo(duracao):
    return np.arange(int(duracao * TAXA)) / TAXA


def envelope(n, ataque=.005, queda=.2, sustentacao=None, soltura=.05):
    """Envelope de volume: subida rápida e decaimento exponencial (ou nível sustentado)."""
    t = np.arange(n) / TAXA
    env = np.minimum(1.0, t / max(ataque, 1e-4))
    if sustentacao is None:
        env *= np.exp(-np.maximum(t - ataque, 0) / max(queda, 1e-4))
    else:
        env *= sustentacao + (1 - sustentacao) * np.exp(-np.maximum(t - ataque, 0) / max(queda, 1e-4))
    fim = int(soltura * TAXA)
    if fim and n > fim:
        env[-fim:] *= np.linspace(1, 0, fim)
    return env


def harmonicos(f, t, pesos, desafinacao=0.0):
    """Soma de harmônicos: pesos[k] é a amplitude da (k+1)-ésima harmônica."""
    onda = np.zeros_like(t)
    for k, peso in enumerate(pesos, start=1):
        onda += peso * np.sin(2 * np.pi * f * k * (1 + desafinacao) * t)
    return onda / sum(pesos)


def sino(f, duracao, queda=.4):
    """Timbre de sino: parciais inarmônicas que decaem em velocidades diferentes."""
    t = tempo(duracao)
    onda = (np.sin(2 * np.pi * f * t) * np.exp(-t / queda)
            + .45 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / (queda * .45))
            + .25 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / (queda * .25)))
    return onda * np.minimum(1, t / .003)


def metal(f, duracao, ataque=.03):
    """Timbre de metais (trompete): harmônicos que ficam mais fortes depois do ataque."""
    t = tempo(duracao)
    brilho = np.minimum(1, t / .08)
    onda = sum((1 / k) * (brilho if k > 2 else 1) * np.sin(2 * np.pi * f * k * t) for k in range(1, 8))
    vibrato = 1 + .004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / .3)
    onda = onda * vibrato
    return onda / 2.2 * envelope(len(t), ataque, duracao * .9, sustentacao=.75, soltura=.08)


def media_movel(sinal, largura):
    """Filtro passa-baixa simples: média dos `largura` vizinhos."""
    if largura <= 1:
        return sinal
    return np.convolve(sinal, np.ones(largura) / largura, mode='same')


def ruido(n, rng):
    return rng.uniform(-1, 1, n)


def estereo(mono, pan=0.0):
    """Mono -> estéreo com pan de -1 (esquerda) a 1 (direita), mantendo a potência."""
    angulo = (pan + 1) * np.pi / 4
    return np.column_stack([mono * np.cos(angulo), mono * np.sin(angulo)]) * np.sqrt(2)


def somar(destino, inicio, sinal, circular=False):
    """Soma `sinal` em `destino` a partir de `inicio`; com `circular`, o excesso volta ao começo."""
    n = len(sinal)
    if circular:
        indices = (inicio + np.arange(n)) % len(destino)
        np.add.at(destino, indices, sinal)
    else:
        fim = min(len(destino), inicio + n)
        destino[inicio:fim] += sinal[:fim - inicio]


def normalizar(sinal, pico=.9):
    maximo = np.max(np.abs(sinal))
    return sinal * (pico / maximo) if maximo > 0 else sinal


# --- Percussão ---

def bumbo(rng, duracao=.35):
    t = tempo(duracao)
    f = 45 + 75 * np.exp(-t / .045)
    fase = 2 * np.pi * np.cumsum(f) / TAXA
    return np.sin(fase) * np.exp(-t / .13) + .15 * ruido(len(t), rng) * np.exp(-t / .006)


def chimbal(rng, duracao=.06):
    t = tempo(duracao)
    n = ruido(len(t), rng)
    return (n - media_movel(n, 3)) * np.exp(-t / .018)


def palma(rng, duracao=.25):
    t = tempo(duracao)
    n = ruido(len(t), rng)
    corpo = media_movel(n, 2) - media_movel(n, 12)
    batidas = sum(np.exp(-np.maximum(t - d, 0) / .01) * (t >= d) for d in (0, .012, .024))
    return corpo * (batidas * .6 + np.exp(-t / .07)) * .8 + .2 * np.sin(2 * np.pi * 185 * t) * np.exp(-t / .05)


# --- Música do menu ---

def musica_menu(semente=3):
    """Loop de 8 compassos a 100 BPM em Lá menor: Am F C G | Am F C E.
    Camadas: pad, baixo, arpejo e bateria (a bateria entra só na segunda metade, então o
    loop alterna uma parte calma e outra mais animada). O fim emenda com o começo."""
    rng = np.random.default_rng(semente)
    batida = 60 / 100
    compasso = 4 * batida
    acordes = [(57, 60, 64), (53, 57, 60), (55, 60, 64), (55, 59, 62),
               (57, 60, 64), (53, 57, 60), (55, 60, 64), (56, 59, 64)]
    baixos = [45, 41, 48, 43, 45, 41, 48, 40]
    total = int(len(acordes) * compasso * TAXA)
    saida = np.zeros((total, 2))

    for c, (acorde, baixo) in enumerate(zip(acordes, baixos)):
        inicio = int(c * compasso * TAXA)
        # Pad: notas do acorde levemente desafinadas entre os canais (som "largo")
        t = tempo(compasso + .8)
        env = envelope(len(t), .35, 1.0, sustentacao=.85, soltura=.8)
        for nota in acorde:
            f = frequencia(nota)
            esquerda = harmonicos(f, t, (1, .45, .2, .08), -.0018) * env
            direita = harmonicos(f, t, (1, .45, .2, .08), .0018) * env
            somar(saida, inicio, np.column_stack([esquerda, direita]) * .055, circular=True)
        # Baixo em colcheias, com a oitava nos contratempos
        for k in range(8):
            nota = baixo + (12 if k % 2 else 0)
            t = tempo(batida / 2)
            som = harmonicos(frequencia(nota), t, (1, .5, .25)) * envelope(len(t), .004, .16, soltura=.02)
            somar(saida, inicio + int(k * batida / 2 * TAXA), estereo(som * .16), circular=True)
        # Arpejo em semicolcheias com as notas do acorde uma oitava acima
        padrao = [0, 1, 2, 3, 2, 1, 0, 1, 0, 1, 2, 3, 2, 3, 2, 1]
        notas = [n + 12 for n in acorde] + [acorde[0] + 24]
        for k, i in enumerate(padrao):
            t = tempo(.32)
            som = harmonicos(frequencia(notas[i]), t, (1, .0, .11, .0, .04)) * envelope(len(t), .003, .11)
            somar(saida, inicio + int(k * batida / 4 * TAXA), estereo(som * .07, .45 if k % 2 else -.45),
                  circular=True)
        # Bateria só nos compassos 5 a 8
        if c >= 4:
            for b in range(4):
                posicao = inicio + int(b * batida * TAXA)
                somar(saida, posicao, estereo(bumbo(rng) * (.30 if b % 2 == 0 else .18)), circular=True)
                if b % 2:
                    somar(saida, posicao, estereo(palma(rng) * .11, .1), circular=True)
                somar(saida, posicao + int(batida / 2 * TAXA), estereo(chimbal(rng) * .07, .3), circular=True)
    return normalizar(saida, .5).astype(np.float32)


# --- Vinhetas ---

def vinheta_largada(duracao=3.0, semente=5):
    """Tensão crescente durante a contagem: tom subindo e ruído cada vez mais brilhante."""
    rng = np.random.default_rng(semente)
    t = tempo(duracao)
    progresso = t / duracao
    f = 110 * 2 ** (2 * progresso)                          # sobe duas oitavas
    fase = 2 * np.pi * np.cumsum(f) / TAXA
    tom = np.sin(fase) + .5 * np.sin(2 * fase) + .25 * np.sin(3 * fase)
    n = ruido(len(t), rng)
    brilho = progresso[:, None]
    chiado = (media_movel(n, 24) * (1 - brilho[:, 0]) + media_movel(n, 3) * brilho[:, 0])
    volume = progresso ** 2
    mono = (tom * .45 + chiado * .5) * volume
    return estereo(normalizar(mono, .35)).astype(np.float32)


def bipe(f=880.0, duracao=.17):
    t = tempo(duracao)
    onda = np.sign(np.sin(2 * np.pi * f * t)) * .35 + np.sin(2 * np.pi * f * t) * .65
    return estereo(media_movel(onda, 4) * envelope(len(t), .002, .08, sustentacao=.6, soltura=.03) * .32)


def vai(semente=6):
    """Largada: acorde agudo, batida grave e prato."""
    rng = np.random.default_rng(semente)
    t = tempo(1.4)
    acorde = sum(np.sin(2 * np.pi * frequencia(n) * t) for n in (81, 85, 88))
    acorde *= envelope(len(t), .003, .35, sustentacao=.0)
    n = ruido(len(t), rng)
    prato = (n - media_movel(n, 4)) * np.exp(-t / .45)
    mono = acorde * .22 + prato * .22
    somar(mono, 0, bumbo(rng, .5) * .7)
    return estereo(mono * .6)


def vitoria():
    """Fanfarra: tercina de Sol, depois Dó - Sol - Dó - Mi e um Sol longo sobre o acorde de Dó."""
    roteiro = [(67, 0, .13), (67, .14, .13), (67, .28, .13), (72, .42, .38), (67, .82, .18),
               (72, 1.02, .18), (76, 1.22, .26), (79, 1.5, 1.6)]
    total = int(3.4 * TAXA)
    mono = np.zeros(total)
    for nota, inicio, duracao in roteiro:
        somar(mono, int(inicio * TAXA), metal(frequencia(nota), duracao))
    for nota in (60, 64, 67, 72):                            # acorde de apoio no fim
        somar(mono, int(1.5 * TAXA), metal(frequencia(nota), 1.6, ataque=.12) * .45)
    rng = np.random.default_rng(9)
    for k in range(6):                                       # rufar de tímpano até o acorde
        somar(mono, int((1.2 + k * .05) * TAXA), bumbo(rng, .4) * .25)
    saida = np.column_stack([mono, np.roll(mono, int(.012 * TAXA))])   # leve atraso: ambiência
    return normalizar(saida, .55).astype(np.float32)


def podio():
    """Chegada em 2º ou 3º: frase curta e simpática com timbre de sino."""
    roteiro = [(67, 0), (72, .16), (76, .32), (74, .52), (72, .72), (79, 1.0)]
    mono = np.zeros(int(2.6 * TAXA))
    for nota, inicio in roteiro:
        somar(mono, int(inicio * TAXA), sino(frequencia(nota), 1.4, .5))
    for nota in (60, 64, 67):
        t = tempo(1.6)
        somar(mono, int(1.0 * TAXA), harmonicos(frequencia(nota), t, (1, .3)) * envelope(len(t), .05, .7) * .35)
    return estereo(normalizar(mono, .45)).astype(np.float32)


def recorde():
    """Brilho ascendente rápido para recorde batido."""
    mono = np.zeros(int(1.3 * TAXA))
    for k, nota in enumerate((84, 88, 91, 96, 100)):
        somar(mono, int(k * .07 * TAXA), sino(frequencia(nota), .9, .35))
    return estereo(normalizar(mono, .32)).astype(np.float32)


def volta():
    mono = np.zeros(int(.9 * TAXA))
    somar(mono, 0, sino(frequencia(88), .8, .35))
    somar(mono, int(.12 * TAXA), sino(frequencia(95), .8, .4))
    return estereo(normalizar(mono, .3)).astype(np.float32)


def ultima_volta():
    mono = np.zeros(int(1.2 * TAXA))
    for k in range(3):
        somar(mono, int(k * .16 * TAXA), sino(frequencia(93), .7, .3))
    return estereo(normalizar(mono, .34)).astype(np.float32)


# --- Interface ---

def blip(f0, f1, duracao, volume):
    t = tempo(duracao)
    f = np.linspace(f0, f1, len(t))
    fase = 2 * np.pi * np.cumsum(f) / TAXA
    return estereo(np.sin(fase) * envelope(len(t), .002, duracao * .35) * volume)


def batida(semente=4):
    rng = np.random.default_rng(semente)
    t = tempo(.32)
    n = media_movel(ruido(len(t), rng), 3)
    mono = (n * .55 + np.sin(2 * np.pi * 62 * t) * .5) * np.exp(-t / .07)
    return estereo(mono * .55)


# --- Clima ---

def trovao(semente):
    """Trovão: estalo inicial e um ronco grave com várias rajadas que somem devagar."""
    rng = np.random.default_rng(semente)
    duracao = rng.uniform(4.5, 6.5)
    t = tempo(duracao)
    branco = ruido(len(t), rng)
    grave = np.cumsum(branco)                               # ruído "marrom": energia nos graves
    grave = grave - media_movel(grave, 2000)
    grave = media_movel(grave, 18)
    grave /= np.max(np.abs(grave))
    rajadas = np.zeros(len(t))
    for _ in range(rng.integers(4, 8)):
        inicio = rng.uniform(0, duracao * .55)
        rajadas += rng.uniform(.4, 1) * np.exp(-np.maximum(t - inicio, 0) / rng.uniform(.3, 1.2)) * (t >= inicio)
    corpo = grave * (rajadas / max(rajadas.max(), 1e-6)) * np.minimum(1, t / .04)
    estalo = (branco - media_movel(branco, 3)) * np.exp(-t / .05) * .5
    mono = corpo * np.exp(-t / (duracao * .45)) + estalo
    return np.column_stack([mono, np.roll(mono, int(.02 * TAXA))]).astype(np.float32) * .7


def canto_passaro(rng):
    """Duas a quatro sílabas curtas, cada uma um assobio que desliza de tom."""
    silabas = rng.integers(2, 5)
    base = rng.uniform(2600, 4200)
    partes = []
    for _ in range(silabas):
        duracao = rng.uniform(.05, .13)
        t = tempo(duracao)
        f = np.linspace(base * rng.uniform(.85, 1.1), base * rng.uniform(1.05, 1.5), len(t))
        f *= 1 + .03 * np.sin(2 * np.pi * rng.uniform(30, 60) * t)
        fase = 2 * np.pi * np.cumsum(f) / TAXA
        partes.append(np.sin(fase) * np.sin(np.pi * np.arange(len(t)) / len(t)) ** 2)
        partes.append(np.zeros(int(rng.uniform(.03, .09) * TAXA)))
    return np.concatenate(partes).astype(np.float32)


def gerar_efeitos():
    """Todos os sons curtos, gerados uma vez."""
    return {
        'vinheta_largada': vinheta_largada(),
        'bipe': bipe(880.0).astype(np.float32),
        'vai': vai().astype(np.float32),
        'vitoria': vitoria(),
        'podio': podio(),
        'recorde': recorde(),
        'volta': volta(),
        'ultima_volta': ultima_volta(),
        'navegar': blip(1500, 1650, .035, .10).astype(np.float32),
        'trocar': blip(1050, 1500, .06, .13).astype(np.float32),
        'confirmar': (np.vstack([blip(880, 900, .07, .16), blip(1320, 1340, .11, .16)])).astype(np.float32),
        'voltar': (np.vstack([blip(1320, 1300, .06, .13), blip(880, 860, .09, .13)])).astype(np.float32),
        'pausa': blip(700, 420, .14, .16).astype(np.float32),
        'batida': batida().astype(np.float32),
        'trovoes': [trovao(s) for s in (21, 22, 23)],
    }
