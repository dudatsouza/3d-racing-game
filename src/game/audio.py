"""Mixer de áudio estéreo em tempo real (miniaudio), com todos os sons sintetizados.

A cada bloco pedido pela placa de som (~70 ms), o gerador `_amostras` soma:
- motor (tom com harmônicos que acompanha o giro e a marcha);
- pneus: chiado ao derrapar ou frear forte, ronco do cascalho fora da pista e
  "shhh" da água em pista molhada;
- ambiente do clima: vento, chuva, pássaros (dia) e grilos (entardecer e noite);
- música do menu (loop) e efeitos pedidos pelo jogo com `tocar` (vinhetas, bipes,
  trovões, sons de interface).
Cada camada muda de volume aos poucos (rampa por bloco), sem estalos. No fim, uma
saturação suave (tanh) evita que a soma passe do limite.
Se não houver saída de áudio, o jogo roda normalmente em silêncio.
"""

from collections import deque
import threading

import numpy as np
import miniaudio

from . import sons

TAXA = sons.TAXA


class Camada:
    """Volume de uma camada com rampa suave entre blocos."""

    def __init__(self):
        self.atual = 0.0
        self.alvo = 0.0

    def rampa(self, n):
        valores = np.linspace(self.atual, self.alvo, n)
        self.atual = self.alvo
        return valores


class Audio:
    taxa = TAXA

    def __init__(self):
        # Estado vindo do jogo (atualizado a cada quadro)
        self.motor = dict(ligado=False, giro=0.0, marcha=1, acelerador=0.0)
        self.pneus = dict(derrapagem=0.0, cascalho=0.0, agua=0.0)
        self.ambiente = dict(vento=0.0, chuva=0.0, passaros=0.0, grilos=0.0)
        self.volume_ambiente = 1.0
        self.volume_musica = 0.0
        self.ligado = True              # tecla M
        self.fila = deque()             # efeitos pedidos pelo jogo: (array, volume, atraso)
        self.efeitos = None
        self.musica = None
        self.dispositivo = None
        try:
            self.dispositivo = miniaudio.PlaybackDevice(
                output_format=miniaudio.SampleFormat.FLOAT32, nchannels=2,
                sample_rate=self.taxa, buffersize_msec=70,
            )
        except (miniaudio.MiniaudioError, OSError):
            self.dispositivo = None
            return
        # A síntese da música e dos efeitos leva quase 1 s: roda em segundo plano para não
        # atrasar a abertura da janela. Até terminar, o mixer toca só o que é gerado ao vivo.
        threading.Thread(target=self._sintetizar, daemon=True).start()
        try:
            amostras = self._amostras()
            next(amostras)
            self.dispositivo.start(amostras)
        except (miniaudio.MiniaudioError, OSError):
            self.fechar()

    def _sintetizar(self):
        efeitos = sons.gerar_efeitos()
        self.musica = sons.musica_menu()
        self.efeitos = efeitos

    @property
    def disponivel(self):
        return self.dispositivo is not None and self.efeitos is not None

    def fechar(self):
        if self.dispositivo is not None:
            self.dispositivo.close()
            self.dispositivo = None

    def tocar(self, nome, volume=1.0, atraso=0.0):
        """Agenda um efeito curto. `atraso` em segundos (ex.: trovão depois do relâmpago)."""
        if not self.disponivel or not self.ligado:
            return
        som = self.efeitos[nome]
        if isinstance(som, list):
            som = som[np.random.randint(len(som))]
        self.fila.append((som, volume, int(atraso * TAXA)))

    # --- Geração ---

    def _amostras(self):
        rng = np.random.default_rng()
        camadas = {nome: Camada() for nome in (
            'mestre', 'motor', 'derrapagem', 'cascalho', 'agua', 'vento', 'chuva', 'passaros', 'grilos', 'musica')}
        fase_motor, freq_motor = 0.0, 40.0
        fase_pneu = 0.0
        relogio = 0                      # amostras tocadas desde o início
        posicao_musica = 0
        ativos = []                      # [array, posição, volume]
        proximo_passaro = 0
        cauda_vento = np.zeros(119)
        cauda_ruido = np.zeros(11)
        quantidade = yield b''
        while True:
            if quantidade <= 0:
                quantidade = yield b''
                continue
            n = quantidade
            t = (relogio + np.arange(n)) / TAXA
            saida = np.zeros((n, 2))

            camadas['mestre'].alvo = 1.0 if self.ligado else 0.0
            amb = self.ambiente
            va = self.volume_ambiente

            # Motor: frequência pelo giro dentro da marcha; um pouco mais grave nas marchas altas
            m = self.motor
            camadas['motor'].alvo = (.085 + .05 * m['acelerador']) if m['ligado'] else 0.0
            vol = camadas['motor'].rampa(n)
            alvo_freq = 34 + 70 * m['giro'] + 4 * m['marcha'] + 10 * m['acelerador']
            freqs = np.linspace(freq_motor, alvo_freq, n)
            angulos = fase_motor + np.cumsum(freqs * (2 * np.pi / TAXA))
            fase_motor, freq_motor = angulos[-1] % (2 * np.pi), alvo_freq
            if vol.any():
                ronco = (.62 * np.sin(angulos) + .34 * np.sin(2 * angulos) + .2 * np.sin(3 * angulos)
                         + .1 * np.sin(4.02 * angulos) * (.4 + .6 * m['acelerador']))
                saida += (vol * ronco)[:, None]

            # Ruído base do bloco (continua o do bloco anterior para os filtros não estalarem)
            branco = rng.uniform(-1, 1, n)
            continuo = np.concatenate([cauda_ruido, branco])
            cauda_ruido = continuo[-len(cauda_ruido):]

            # Pneus
            p = self.pneus
            camadas['derrapagem'].alvo = .11 * p['derrapagem']
            vol = camadas['derrapagem'].rampa(n)
            if vol.any():
                banda = (np.convolve(continuo, np.ones(3) / 3, 'valid')[-n:]
                         - np.convolve(continuo, np.ones(12) / 12, 'valid')[-n:])
                fpn = 980 + 60 * np.sin(2 * np.pi * 7 * t)
                fases = fase_pneu + np.cumsum(fpn * 2 * np.pi / TAXA)
                fase_pneu = fases[-1] % (2 * np.pi)
                saida += (vol * (banda * .9 + .35 * np.sin(fases)))[:, None]
            camadas['cascalho'].alvo = .16 * p['cascalho']
            vol = camadas['cascalho'].rampa(n)
            if vol.any():
                grave = np.convolve(continuo, np.ones(12) / 12, 'valid')[-n:]
                estalos = (rng.random(n) < .004) * rng.uniform(-1, 1, n)
                saida += (vol * (grave * 2.2 + estalos))[:, None]
            camadas['agua'].alvo = .06 * p['agua']
            vol = camadas['agua'].rampa(n)
            if vol.any():
                agudo = branco - np.convolve(continuo, np.ones(4) / 4, 'valid')[-n:]
                saida += (vol * agudo)[:, None]

            # Vento: ruído bem filtrado com rajadas lentas
            camadas['vento'].alvo = .16 * amb['vento'] * va
            vol = camadas['vento'].rampa(n)
            vento_ruido = np.concatenate([cauda_vento, branco])
            cauda_vento = vento_ruido[-len(cauda_vento):]
            if vol.any():
                filtrado = np.convolve(vento_ruido, np.ones(120) / 120, 'valid')[-n:] * 9
                rajada = .55 + .3 * np.sin(2 * np.pi * .07 * t) + .15 * np.sin(2 * np.pi * .19 * t + 1.3)
                saida[:, 0] += vol * filtrado * rajada
                saida[:, 1] += vol * filtrado * (1.1 - rajada * .2)

            # Chuva: chiado + pingos esparsos
            camadas['chuva'].alvo = .11 * amb['chuva'] * va
            vol = camadas['chuva'].rampa(n)
            if vol.any():
                chiado = np.convolve(continuo, np.ones(10) / 10, 'valid')[-n:] * 2.0
                pingos = (rng.random((n, 2)) < .002) * rng.uniform(-1, 1, (n, 2))
                saida += vol[:, None] * (chiado[:, None] * np.array([1.0, .93]) + pingos * .9)

            # Grilos: tom agudo pulsado, em grupos ("cri-cri"), dois grilos em lados diferentes
            camadas['grilos'].alvo = .028 * amb['grilos'] * va
            vol = camadas['grilos'].rampa(n)
            if vol.any():
                for freq, pulso, grupo, pan, desloc in ((4400, 32, .9, .2, 0.0), (4850, 27, 1.3, .8, .37)):
                    portadora = np.sin(2 * np.pi * freq * t)
                    tremulo = (np.sin(2 * np.pi * pulso * t) > .2)
                    chirp = ((t / grupo + desloc) % 1.0) < .38
                    som = vol * portadora * tremulo * chirp
                    saida[:, 0] += som * (1 - pan)
                    saida[:, 1] += som * pan

            # Pássaros: um canto de cada vez, em posições aleatórias
            camadas['passaros'].alvo = amb['passaros'] * va
            vol_passaros = camadas['passaros'].rampa(n)[-1]
            if vol_passaros > .01 and relogio >= proximo_passaro:
                canto = sons.canto_passaro(rng)
                ativos.append([sons.estereo(canto, rng.uniform(-.9, .9)).astype(np.float32), 0,
                               .05 * vol_passaros * rng.uniform(.5, 1)])
                proximo_passaro = relogio + int(rng.uniform(.5, 2.8) * TAXA)

            # Música do menu (loop contínuo; a posição segue andando mesmo em silêncio)
            camadas['musica'].alvo = self.volume_musica if self.musica is not None else 0.0
            vol = camadas['musica'].rampa(n)
            if self.musica is not None:
                indices = (posicao_musica + np.arange(n)) % len(self.musica)
                posicao_musica = (posicao_musica + n) % len(self.musica)
                if vol.any():
                    saida += self.musica[indices] * vol[:, None]

            # Efeitos agendados
            while self.fila:
                som, volume, atraso = self.fila.popleft()
                ativos.append([som, -atraso, volume])
            restantes = []
            for item in ativos:
                som, posicao, volume = item
                inicio = max(0, -posicao)
                if inicio < n:
                    trecho = som[max(posicao, 0):max(posicao, 0) + n - inicio]
                    saida[inicio:inicio + len(trecho)] += trecho * volume
                item[1] = posicao + n
                if item[1] < len(som):
                    restantes.append(item)
            ativos = restantes

            saida *= camadas['mestre'].rampa(n)[:, None]
            saida = np.tanh(saida * 1.1) * .95          # saturação suave: nunca passa de ±1
            relogio += n
            quantidade = yield saida.astype(np.float32).tobytes()
