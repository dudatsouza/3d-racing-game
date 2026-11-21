"""Coordenação da simulação, das telas e das passagens OpenGL."""

from collections import deque
import json
import math
from pathlib import Path

import glfw
import numpy as np
from OpenGL import GL as gl
from OpenGL.GL import (GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_DEPTH_TEST, GL_MULTISAMPLE, glClear,
                       glClearColor, glEnable, glUseProgram, glViewport)

from .. import configuracoes as cfg
from .camera import Camera
from .audio import Audio
from .carro import Carro, ModeloCarro
from ..world.cenario import Cenario
from ..graphics.hud import FOCO_INICIAL, OPCOES, SELETORES, Hud, formatar_tempo
from ..graphics.ambiente import Ceu, Sombra, carregar_textura_do_disco
from ..graphics.chuva import Chuva
from ..graphics.poeira import Poeira
from ..graphics.matematica3d import matriz_identidade, matriz_lookat, matriz_perspectiva, normalizar

ARQUIVO_RECORDES = Path(__file__).resolve().parents[2] / cfg.ARQUIVO_RECORDES


def carregar_recordes():
    try:
        return json.loads(ARQUIVO_RECORDES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def salvar_recordes(recordes):
    try:
        ARQUIVO_RECORDES.write_text(json.dumps(recordes, indent=2, ensure_ascii=False), encoding='utf-8')
    except OSError:
        pass  # sem permissão de escrita: os recordes valem só nesta sessão
from ..world.pista import Pista
from ..graphics.shaders import FRAGMENT_SHADER_MUNDO, VERTEX_SHADER_MUNDO, Programa
from .trafego import atualizar_trafego, carregar_trafego, verificar_colisoes


def criar_janela(visivel=True):
    if not glfw.init():
        raise RuntimeError("Erro ao inicializar o GLFW")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)
    glfw.window_hint(glfw.RESIZABLE, glfw.FALSE)
    glfw.window_hint(glfw.SAMPLES, 4)                       # antisserrilhamento (MSAA)
    glfw.window_hint(glfw.VISIBLE, glfw.TRUE if visivel else glfw.FALSE)

    janela = glfw.create_window(cfg.LARGURA_TELA, cfg.ALTURA_TELA, cfg.TITULO_JANELA, None, None)
    if not janela:
        glfw.terminate()
        raise RuntimeError("Erro ao criar a janela (é preciso suporte a OpenGL 3.3)")
    glfw.make_context_current(janela)
    glfw.swap_interval(1)                                   # sincroniza com o monitor (V-Sync)
    return janela


class Jogo:
    def __init__(self, janela, audio=None):
        self.janela = janela
        self.audio = audio
        self.som = True
        largura, altura = glfw.get_framebuffer_size(janela)
        self.largura, self.altura = largura, altura

        glEnable(GL_DEPTH_TEST)
        glEnable(GL_MULTISAMPLE)
        glClearColor(0.0, 0.0, 0.0, 1.0)

        self.programa = Programa(VERTEX_SHADER_MUNDO, FRAGMENT_SHADER_MUNDO)
        self.pista = Pista()
        self.cenario = Cenario(self.pista)
        self.carro = Carro(self.pista)
        self.trafego = carregar_trafego(self.pista)
        self.circuito = 0
        self.veiculo = 0
        self.clima_indice = 0
        self.voltas = cfg.VOLTAS_CORRIDA
        self.circuitos = {0: (self.pista, self.cenario, self.trafego)}
        self.modelos = {0: self.carro.modelo}
        self.camera = Camera()
        # Em telas Retina o framebuffer tem mais pixels que a janela; o HUD usa essa escala.
        escala = largura / glfw.get_window_size(janela)[0]
        self.hud = Hud(largura, altura, self.pista.centros, escala)
        self.foco = 0
        self.tela_anterior = 'menu'      # para onde a tela de controles volta
        self.retorno_pausa = 'corrida'   # a pausa pode acontecer na contagem ou na corrida
        self.aviso = ''
        self.tempo_aviso = 0.0
        self.sob_cursor = None           # ação do botão sob o mouse
        self._ultimo_sob_cursor = None
        self.relampago = 0.0             # brilho do relâmpago (tempestades), 0 a 1
        self.proximo_raio = 6.0
        self.giro_largada = 0.0          # giro do motor parado no grid (acelerando em ponto morto)
        self.ceu = Ceu()
        self.sombra = Sombra()
        self.poeira = Poeira()
        self.chuva = Chuva()
        self.relogio = 0.0               # tempo desde a abertura (câmera do menu)
        self.farois = True
        self.recordes = carregar_recordes()
        self.novo_recorde = ()
        self.classificacao = ()
        self.contramao = False
        self.textura_asfalto = carregar_textura_do_disco('asfalto.jpg')
        self.textura_grama = carregar_textura_do_disco('grama.jpg')
        self.refletor = True
        self.replay = deque(maxlen=360)
        self.projecao = matriz_perspectiva(cfg.CAMPO_DE_VISAO_GRAUS, largura / altura,
                                           cfg.PLANO_PERTO, cfg.PLANO_LONGE)
        self._aplicar_clima()
        self.reiniciar()
        self.estado = 'menu'

    @property
    def clima(self):
        return cfg.CLIMAS[self.clima_indice]

    def _aplicar_clima(self):
        self.carro.aderencia_clima = self.clima['aderencia']
        for _, _, trafego in self.circuitos.values():
            for veiculo in trafego:
                veiculo.ritmo = self.clima['ritmo']

    @property
    def chave_recorde(self):
        return f"{cfg.CIRCUITOS[self.circuito][0]} | {self.clima['nome']}"

    def _recorde_atual(self):
        recorde = self.recordes.setdefault(self.chave_recorde, {})
        if 'prova' in recorde:            # formato antigo: um tempo de prova só, de 3 voltas
            recorde.setdefault('provas', {})['3'] = recorde.pop('prova')
        return recorde

    @property
    def estado(self):
        return self._estado

    @estado.setter
    def estado(self, novo):
        # Ao trocar de tela, o foco do teclado volta para a opção principal dela.
        if novo != getattr(self, '_estado', None):
            self._estado = novo
            self.tempo_estado = 0.0
            self.foco = FOCO_INICIAL.get(novo, 0)
            self.sob_cursor = None

    def _som(self, nome, volume=1.0, atraso=0.0):
        if self.audio is not None and self.som:
            self.audio.tocar(nome, volume, atraso)

    def avisar(self, texto):
        self.aviso = texto
        self.tempo_aviso = cfg.DURACAO_AVISO

    def reiniciar(self):
        self.estado = 'largada'
        self.contagem = 3.0
        self.digito_contagem = None
        self.melhor_volta = None
        self.setores_melhor = {}
        self.setor = 0
        self.delta_setor = None
        self.replay.clear()
        self.replay_relogio = 0.0
        self.replay_proxima = 0.0
        self.poeira.particulas.fill(0)
        self.carro.reiniciar()
        for veiculo in self.trafego:
            veiculo.reiniciar()
        self.camera.olho = None
        self.camera.angulo = None
        self.camera.atualizar(self.carro, 0.0)
        self.tempo_total = 0.0
        self.tempo_volta = 0.0
        self.tempos_voltas = []
        self.volta = 1
        self.progresso_volta = 0
        self.indice_anterior = self.carro.consulta.indice
        self.distancia_corrida = self.indice_anterior
        self.posicao_corrida = 3
        self.flash_colisao = 0.0
        self.novo_recorde = ()
        self.classificacao = ()
        self.contramao = False

    # --- Entrada: ações, mouse e teclado ---

    def _trocar_pista(self, passo):
        self.circuito = (self.circuito + passo) % len(cfg.CIRCUITOS)
        if self.circuito not in self.circuitos:
            pista = Pista(cfg.CIRCUITOS[self.circuito][1])
            self.circuitos[self.circuito] = pista, Cenario(pista), carregar_trafego(pista)
        self.pista, self.cenario, self.trafego = self.circuitos[self.circuito]
        self.carro.pista = self.pista
        self.hud.definir_mapa(self.pista.centros)
        self._aplicar_clima()
        self.reiniciar()
        self.estado = 'menu'
        self.foco = OPCOES['menu'].index('pista')

    def _trocar_carro(self, passo):
        self.veiculo = (self.veiculo + passo) % len(cfg.GARAGEM)
        _, cor, escala, atributos = cfg.GARAGEM[self.veiculo]
        if self.veiculo not in self.modelos:
            self.modelos[self.veiculo] = ModeloCarro(cor, escala)
        self.carro.modelo = self.modelos[self.veiculo]
        self.carro.atributos = atributos

    def _trocar_voltas(self, passo):
        indice = cfg.OPCOES_VOLTAS.index(self.voltas) if self.voltas in cfg.OPCOES_VOLTAS else 0
        self.voltas = cfg.OPCOES_VOLTAS[(indice + passo) % len(cfg.OPCOES_VOLTAS)]
        self.hud.voltas = self.voltas    # a tela de resultado reserva uma linha por volta

    def _trocar_clima(self, passo):
        self.clima_indice = (self.clima_indice + passo) % len(cfg.CLIMAS)
        self._aplicar_clima()

    def _pausar(self):
        if self.estado in ('largada', 'corrida'):
            self.retorno_pausa = self.estado
            self.estado = 'pausa'
            self._som('pausa')

    def acionar(self, acao, passo=1):
        """Executa a ação de um botão (pelo clique, pelo Enter ou por um atalho)."""
        if acao in SELETORES:
            self._som('trocar')
        elif acao in ('voltar', 'menu') or (acao == 'replay' and self.estado == 'replay'):
            self._som('voltar')
        elif acao not in ('pausar', 'sair'):
            self._som('confirmar')
        if acao == 'pista' and self.estado == 'menu':
            self._trocar_pista(passo)
        elif acao == 'carro' and self.estado == 'menu':
            self._trocar_carro(passo)
        elif acao == 'clima' and self.estado == 'menu':
            self._trocar_clima(passo)
        elif acao == 'voltas' and self.estado == 'menu':
            self._trocar_voltas(passo)
        elif acao in ('iniciar', 'reiniciar'):
            self.reiniciar()
        elif acao == 'retomar' and self.estado == 'pausa':
            self.estado = self.retorno_pausa
        elif acao == 'pausar':
            self._pausar()
        elif acao == 'controles':
            self.tela_anterior = self.estado
            self.estado = 'controles'
        elif acao == 'voltar':
            self.estado = self.tela_anterior
        elif acao == 'replay':
            if self.estado == 'replay':
                self.estado = 'resultado'
            elif self.replay:
                self.estado = 'replay'
        elif acao == 'menu':
            self.reiniciar()
            self.estado = 'menu'
        elif acao == 'sair':
            glfw.set_window_should_close(self.janela, True)

    def _botao_em(self, x, y):
        """Botão sob o cursor (coordenadas da janela), como (ação, retângulo) ou None."""
        w, _ = glfw.get_window_size(self.janela)
        escala = self.largura / w
        x, y = x * escala, y * escala
        for acao, (x0, y0, x1, y1) in self.hud.botoes(self.estado):
            if x0 <= x <= x1 and y0 <= y <= y1:
                return acao, (x, x0, x1)
        return None

    def mover_cursor(self, x, y):
        """Passar o mouse sobre um botão move o foco para ele (mesmo destaque do teclado)."""
        alvo = self._botao_em(x, y)
        self.sob_cursor = None if alvo is None else alvo[0]
        if alvo is not None:
            opcoes = [acao for acao, _ in self.hud.botoes(self.estado)]
            novo = opcoes.index(alvo[0])
            if novo != self.foco or alvo[0] != self._ultimo_sob_cursor:
                self._som('navegar', .7)
            self.foco = novo
        self._ultimo_sob_cursor = self.sob_cursor
        return alvo is not None

    def clicar(self, x, y):
        alvo = self._botao_em(x, y)
        if alvo is None:
            return
        acao, (cx, x0, x1) = alvo
        # Nos seletores, clicar no terço esquerdo volta uma opção; no resto, avança.
        passo = -1 if acao in SELETORES and cx < x0 + (x1 - x0) * .33 else 1
        self.acionar(acao, passo)

    def perdeu_foco(self):
        """Ao trocar de janela no meio da prova, o jogo pausa sozinho."""
        self._pausar()

    def tecla_pressionada(self, tecla):
        # Atalhos que valem em qualquer tela
        if tecla == glfw.KEY_M:
            self.som = not self.som
            self.avisar('Som ligado' if self.som else 'Som desligado')
            if self.audio is not None:
                self.audio.ligado = self.som
            self._som('confirmar')
            return
        if tecla == glfw.KEY_L:
            self.refletor = not self.refletor
            self.avisar('Refletor ligado' if self.refletor else 'Refletor desligado')
            self._som('trocar', .8)
            return
        if tecla == glfw.KEY_F:
            self.farois = not self.farois
            self.avisar('Faróis ligados' if self.farois else 'Faróis desligados')
            self._som('trocar', .8)
            return

        estado = self.estado
        if estado in ('largada', 'corrida'):
            if tecla in (glfw.KEY_ESCAPE, glfw.KEY_P):
                self._pausar()
            elif tecla == cfg.TECLA_REINICIAR:
                self.reiniciar()
            elif tecla == cfg.TECLA_CAMERA:
                self.camera.proximo_modo()
                self.camera.atualizar(self.carro, 0.0)
                self.avisar(f'Câmera: {self.camera.nome_exibicao}')
                self._som('trocar', .8)
            elif tecla == glfw.KEY_F1:
                self._pausar()
                self.acionar('controles')
        elif estado == 'replay':
            if tecla in (glfw.KEY_ESCAPE, glfw.KEY_P, glfw.KEY_ENTER, glfw.KEY_KP_ENTER, glfw.KEY_BACKSPACE):
                self.acionar('replay')
        elif estado in OPCOES:
            self._navegar_menu(tecla)

    def _navegar_menu(self, tecla):
        estado = self.estado
        opcoes = OPCOES[estado]
        foco = opcoes[self.foco]
        if tecla in (glfw.KEY_UP, glfw.KEY_W):
            self.foco = (self.foco - 1) % len(opcoes)
            self._som('navegar')
        elif tecla in (glfw.KEY_DOWN, glfw.KEY_S, glfw.KEY_TAB):
            self.foco = (self.foco + 1) % len(opcoes)
            self._som('navegar')
        elif tecla in (glfw.KEY_LEFT, glfw.KEY_A, glfw.KEY_RIGHT, glfw.KEY_D):
            if foco in SELETORES:
                self.acionar(foco, -1 if tecla in (glfw.KEY_LEFT, glfw.KEY_A) else 1)
        elif tecla in (glfw.KEY_ENTER, glfw.KEY_KP_ENTER, glfw.KEY_SPACE):
            self.acionar(foco)
        elif tecla == glfw.KEY_ESCAPE:
            if estado == 'menu':
                # Primeiro Esc leva o foco até "Sair"; o segundo confirma.
                if foco == 'sair':
                    self.acionar('sair')
                else:
                    self.foco = opcoes.index('sair')
                    self._som('voltar')
            else:
                self.acionar({'pausa': 'retomar', 'controles': 'voltar', 'resultado': 'menu'}[estado])
        elif tecla == glfw.KEY_P and estado in ('pausa', 'resultado'):
            self.acionar('retomar' if estado == 'pausa' else 'replay')
        elif tecla == cfg.TECLA_REINICIAR and estado in ('pausa', 'resultado'):
            self.acionar('reiniciar')
        elif tecla == glfw.KEY_F1:
            self.acionar('voltar' if estado == 'controles' else 'controles')

    # --- Lógica ---

    def _contar_volta(self):
        """Soma o avanço (com sinal) pelas amostras da pista; a volta só conta ao cruzar a
        largada (amostra 0) para frente depois de ter percorrido boa parte do circuito."""
        n = self.pista.quantidade
        atual = self.carro.consulta.indice
        delta = (atual - self.indice_anterior + n // 2) % n - n // 2
        self.progresso_volta += delta
        self.distancia_corrida += delta
        deslocamento = self.carro.posicao - self.pista.centros[atual]
        fracao = float(deslocamento @ self.pista.tangentes[atual]) / self.pista.espacamento
        progresso = self.distancia_corrida + fracao
        self.posicao_corrida = 1 + sum(v.s > progresso for v in self.trafego)
        cruzou_largada = self.indice_anterior > n * 0.9 and atual < n * 0.1
        if self.setor < 2 and self.progresso_volta >= (self.setor + 1) * n / 3:
            self.setor += 1
            referencia = self.setores_melhor.get(self.setor, self.tempo_volta)
            self.delta_setor = self.tempo_volta - referencia if self.setor in self.setores_melhor else None
            self.setores_melhor[self.setor] = min(referencia, self.tempo_volta)
        if cruzou_largada and self.progresso_volta > n * 0.8:
            anterior = self.melhor_volta
            self.melhor_volta = (self.tempo_volta if self.melhor_volta is None
                                 else min(self.melhor_volta, self.tempo_volta))
            self.tempos_voltas.append(self.tempo_volta)
            self.volta += 1
            if self.volta > self.voltas:
                self.posicao_corrida = 1 + sum(v.s >= self.voltas * n for v in self.trafego)
                self._encerrar_prova()
            else:
                texto = f'Volta {self.volta - 1}  ·  {formatar_tempo(self.tempo_volta)}'
                if anterior is not None:
                    texto += f'  ({self.tempo_volta - anterior:+.1f} s)'.replace('.', ',')
                if self.volta == self.voltas:
                    texto = 'Última volta!  ·  ' + texto
                    self._som('ultima_volta')
                else:
                    self._som('volta')
                self.avisar(texto)
            self.tempo_volta = 0.0
            self.progresso_volta = 0
            self.setor = 0
        self.indice_anterior = atual

    def _atualizar_relampagos(self, dt):
        """Tempestades: de tempos em tempos um relâmpago clareia a cena e, logo depois, vem o
        trovão. Quanto mais perto o raio, menor o atraso e mais alto o som (a luz chega antes)."""
        self.relampago = max(0.0, self.relampago - dt * 3.2)
        if not self.clima['trovoes'] or self.estado in ('pausa', 'controles'):
            return
        self.proximo_raio -= dt
        if self.proximo_raio <= 0:
            distancia = np.random.uniform(.15, 1.0)
            self.relampago = 1.0 - .55 * distancia
            self._som('trovoes', 1.15 - .6 * distancia, atraso=.25 + 2.2 * distancia)
            self.proximo_raio = np.random.uniform(9.0, 22.0)

    def _atualizar_audio(self, dt):
        """Diz ao mixer o que deve soar agora: motor, pneus, ambiente do clima e música."""
        audio = self.audio
        if audio is None:
            return
        estado = self.estado
        carro = self.carro
        clima = self.clima
        rapidez = abs(carro.velocidade)

        # Motor: no grid ele acelera em ponto morto; na corrida segue marcha e giro
        if estado == 'largada':
            acelerando = any(glfw.get_key(self.janela, t) == glfw.PRESS for t in cfg.TECLAS_ACELERAR)
            alvo = .95 if acelerando else .05
            self.giro_largada += (alvo - self.giro_largada) * (1 - math.exp(-dt * (6 if acelerando else 3)))
            audio.motor.update(ligado=True, giro=self.giro_largada, marcha=1, acelerador=float(acelerando))
        elif estado == 'corrida':
            marcha, giro = carro.marcha_e_giro()
            audio.motor.update(ligado=True, giro=giro, marcha=0 if marcha == 'R' else marcha,
                               acelerador=carro.acelerador)
        else:
            audio.motor.update(ligado=False)

        # Pneus: derrapagem lateral ou freada forte, cascalho fora da pista, água na chuva
        if estado == 'corrida' and rapidez > 3:
            na_pista = carro.esta_na_pista()
            derrapagem = np.clip((abs(carro.velocidade_lateral) - .55) / 1.4, 0, 1)
            if carro.freando and rapidez > 22:
                derrapagem = max(derrapagem, .45)
            audio.pneus.update(derrapagem=float(derrapagem) if na_pista else 0.0,
                               cascalho=0.0 if na_pista else min(1.0, rapidez / 25),
                               agua=clima['molhado'] * min(1.0, rapidez / 45) if na_pista else 0.0)
        else:
            audio.pneus.update(derrapagem=0.0, cascalho=0.0, agua=0.0)

        # Ambiente do clima e música, com volumes que dependem da tela
        audio.ambiente.update(clima['sons'], chuva=clima['chuva'])
        volumes = {'menu': (.7, .65), 'largada': (1.0, 0.0), 'corrida': (1.0, 0.0), 'pausa': (.35, .22),
                   'controles': (.35, .22), 'resultado': (.55, .4), 'replay': (.8, .25)}
        audio.volume_ambiente, audio.volume_musica = volumes.get(estado, (1.0, 0.0))
        if estado == 'resultado' and self.tempo_estado < 3.6:
            audio.volume_musica = 0.0          # a música volta só depois da vinheta de chegada
        audio.ligado = self.som

    def _encerrar_prova(self):
        """Fecha a classificação (estimando a chegada de quem ainda está na pista) e
        atualiza os recordes desta pista nesta condição."""
        n = self.pista.quantidade
        total = self.voltas * n
        linhas = [(self.tempo_total, 'Você', cfg.GARAGEM[self.veiculo][1], True)]
        for v in self.trafego:
            if v.chegada is None:
                ritmo = max(v.velocidade_alvo * v.ritmo * .8, 1.0)
                v.chegada = self.tempo_total + (total - v.s) * self.pista.espacamento / ritmo
            linhas.append((v.chegada, v.nome, v.cor, False))
        linhas.sort(key=lambda linha: linha[0])
        lider = linhas[0][0]
        self.classificacao = tuple(
            (nome, tuple(int(c * 255) for c in cor),
             formatar_tempo(tempo) if i == 0 else f'+{tempo - lider:.1f} s'.replace('.', ','), jogador)
            for i, (tempo, nome, cor, jogador) in enumerate(linhas))

        recorde = self._recorde_atual()
        novos = []
        if self.melhor_volta is not None and self.melhor_volta < recorde.get('volta', float('inf')):
            recorde['volta'] = round(self.melhor_volta, 2)
            novos.append('volta')
        provas = recorde.setdefault('provas', {})       # tempo de prova depende do número de voltas
        if self.tempo_total < provas.get(str(self.voltas), float('inf')):
            provas[str(self.voltas)] = round(self.tempo_total, 2)
            novos.append('prova')
        if novos:
            self.recordes[self.chave_recorde] = recorde
            salvar_recordes(self.recordes)
        self.novo_recorde = tuple(novos)
        self.estado = 'resultado'
        self._som('vitoria' if self.classificacao[0][3] else 'podio')
        if novos:
            self._som('recorde', atraso=3.2 if self.classificacao[0][3] else 2.4)

    def atualizar(self, dt):
        self.relogio += dt
        self.tempo_estado += dt
        if self.estado not in ('pausa', 'controles'):
            centro = self.carro.posicao if self.camera.olho is None else self.camera.olho
            self.chuva.atualizar(dt, centro, self.clima['chuva'])
        self._atualizar_relampagos(dt)
        self._atualizar_audio(dt)
        self.tempo_aviso = max(0.0, self.tempo_aviso - dt)
        if self.estado != 'corrida':
            self.flash_colisao = 0.0
        if self.estado == 'replay':
            self.replay_relogio += dt
            while self.replay_relogio >= 1 / 30:
                self.replay.rotate(-1)
                self.replay_relogio -= 1 / 30
            return
        if self.estado == 'largada':
            digito = max(1, math.ceil(self.contagem))
            if digito != self.digito_contagem:
                if self.digito_contagem is None:
                    self._som('vinheta_largada', .9)   # tensão crescente durante os 3 segundos
                self._som('bipe')
                self.digito_contagem = digito
            self.contagem -= dt
            if self.contagem <= 0:
                self.estado = 'corrida'
                self._som('vai')
            return
        if self.estado != 'corrida' or dt <= 0:
            return

        passos = math.ceil(dt / (1 / 120))
        for _ in range(passos):
            self.carro.atualizar(self.janela, dt / passos)
            atualizar_trafego(self.trafego, self.carro, dt / passos)
            for veiculo in self.trafego:
                if veiculo.chegada is None and veiculo.s >= self.voltas * self.pista.quantidade:
                    veiculo.chegada = self.tempo_total
            rapidez_antes = abs(self.carro.velocidade)
            if verificar_colisoes(self.carro, self.trafego) or self.carro.bateu_barreira:
                if self.flash_colisao <= cfg.DURACAO_FLASH_COLISAO * .5:
                    self._som('batida', min(1.0, .35 + rapidez_antes / 40))
                self.flash_colisao = cfg.DURACAO_FLASH_COLISAO
            self.tempo_total += dt / passos
            self.tempo_volta += dt / passos
            self._contar_volta()
            if self.estado != 'corrida':
                break

        self.flash_colisao = max(0.0, self.flash_colisao - dt)
        self.camera.atualizar(self.carro, dt)
        self.poeira.atualizar(self.carro, dt, self.clima['molhado'])
        tangente = self.pista.tangentes[self.carro.consulta.indice]
        self.contramao = (self.carro.velocidade > 4
                          and float(self.carro.frente @ tangente) < -.35)
        if self.tempo_total < self.replay_proxima and self.estado == 'corrida':
            return
        self.replay_proxima = max(self.replay_proxima + 1 / 30, self.tempo_total)
        veiculos = [(self.carro.modelo, self.carro.matriz_modelo(), self.carro.giro_rodas,
                     -self.carro.esterco * cfg.ESTERCO_MAXIMO_RODA, self.carro.posicao.copy(), self.carro.freando)]
        veiculos.extend(v.quadro() for v in self.trafego)
        self.replay.append((self.carro.posicao.copy(), veiculos))

    def _desenhar_cena(self, p, veiculos, com_materiais):
        """Desenha a cena inteira. Sem materiais, serve para a 1ª etapa do shadow mapping."""
        p.matriz('modelo', matriz_identidade())
        molhado = self.clima['molhado'] > 0
        if com_materiais:
            p.material('grama')
            p.inteiro('usarTextura', 1)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.textura_grama)
        self.cenario.terreno.desenhar()
        if com_materiais:
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.textura_asfalto)
            p.material('asfalto_molhado' if molhado else 'asfalto')
        self.pista.asfalto.desenhar()
        if com_materiais:
            p.inteiro('usarTextura', 0)
            p.material('pintura_molhada' if molhado else 'pintura')
        self.pista.desenhar()
        if com_materiais:
            p.material('cenario')
            self.cenario.desenhar(p, .15 + 2.6 * self.clima['luzes'])
        else:
            self.cenario.desenhar()
        luzes = self.clima['luzes'] if self.farois else 0.0
        for modelo, pose, giro, esterco, posicao, freando in veiculos:
            if np.linalg.norm(posicao - self.camera.olho) >= cfg.DISTANCIA_DESENHO_TRAFEGO:
                continue
            modelo.desenhar(p, pose, giro, esterco, materiais=com_materiais, freando=freando, luzes=luzes)

    def desenhar(self):
        centro = self.carro.posicao
        olho = self.camera.olho
        visao = self.camera.matriz_visao()
        replay = self.estado == 'replay' and self.replay
        if replay:
            centro, veiculos = self.replay[0]
            inicio = self.pista.centros[0]
            olho = inicio + self.pista.direitas[0] * 13 + np.array([0, 5, 0])
            visao = matriz_lookat(olho, centro + np.array([0, 1, 0]), (0, 1, 0))
        else:
            veiculos = [(self.carro.modelo, self.carro.matriz_modelo(), self.carro.giro_rodas,
                         -self.carro.esterco * cfg.ESTERCO_MAXIMO_RODA, centro, self.carro.freando)]
            veiculos.extend(v.quadro() for v in self.trafego)

        if self.estado == 'menu':
            olho, visao = self._camera_menu(centro)

        clima = self.clima
        luz_vp = self.sombra.gerar(centro, clima['direcao_luz'],
                                  lambda programa: self._desenhar_cena(programa, veiculos, False))
        glViewport(0, 0, self.largura, self.altura)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        self.ceu.desenhar(clima, self.projecao, visao, olho, self.relampago)
        p = self.programa
        glUseProgram(p.id)
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.sombra.textura)
        p.inteiro('mapaSombra', 1)
        p.inteiro('texturaMaterial', 0)
        p.matriz('luzVP', luz_vp)
        p.matriz('projecao', self.projecao)
        p.matriz('visao', visao)
        p.float('forcaSombra', clima['sombra'])
        p.vec3('posicaoCamera', olho)
        p.vec3('corNeblina', np.array(clima['neblina']) + self.relampago * np.array([.45, .5, .62]))
        p.float('neblinaInicio', clima['neblina_inicio'])
        p.float('neblinaFim', clima['neblina_fim'])

        # Luz direcional (sol ou lua): La, Ld e Ls vêm da condição escolhida
        cor_luz = np.array(clima['cor_luz'])
        p.vec3('sol.direcao', normalizar(np.asarray(clima['direcao_luz'])))
        # O relâmpago clareia tudo por um instante, somando luz ambiente azulada
        p.vec3('sol.ambiente', np.full(3, clima['ambiente']) + self.relampago * np.array([.75, .8, 1.0]))
        p.vec3('sol.difusa', cor_luz * clima['difusa'])
        p.vec3('sol.especular', cor_luz * clima['especular'])

        # Spot 0: refletor do pórtico, apontado para a linha de largada
        p.spot(0, self.pista.centros[0] + np.array([0, 5.5, 0]),
               normalizar(self.pista.tangentes[0] * .45 + np.array([0, -1, 0])),
               cfg.REFLETOR_PORTICO, cfg.REFLETOR_PORTICO['intensidade'] if self.refletor else 0.0)
        # Spot 1: faróis, saindo da frente do carro do jogador (também no replay)
        pose = veiculos[0][1]
        p.spot(1, (pose @ np.array([0, .75, 2.3, 1.0]))[:3], normalizar(pose[:3, 2] - np.array([0, .06, 0])),
               cfg.FAROL, cfg.FAROL['intensidade'] * clima['luzes'] if self.farois else 0.0)
        # Luzes pontuais: os postes mais próximos do carro
        postes = self.cenario.postes_proximos(centro, cfg.POSTES_ILUMINANDO) if clima['luzes'] else ()
        p.vetores3('postes', postes)
        p.inteiro('quantidadePostes', len(postes))
        p.vec3('corPostes', cfg.POSTE['cor'])
        p.float('intensidadePostes', cfg.POSTE['intensidade'] * clima['luzes'])
        p.vec3('atenuacaoPostes', (cfg.POSTE['kc'], cfg.POSTE['kl'], cfg.POSTE['kq']))

        self._desenhar_cena(p, veiculos, True)
        if not replay:
            self.poeira.desenhar(visao, self.projecao, olho)
        self.chuva.desenhar(visao, self.projecao, np.array(clima['neblina']) * .5 + .45)
        self.hud.desenhar(self._dados_hud())

    def _camera_menu(self, centro):
        """Vitrine do menu: a câmera gira devagar em volta do carro parado no grid."""
        angulo = .9 + self.relogio * .16
        frente = self.carro.frente
        lado = np.array([-frente[2], 0, frente[0]])
        orbita = frente * math.cos(angulo) + lado * math.sin(angulo)
        olho = centro + orbita * 9.0 + np.array([0, 2.7, 0])
        direcao = normalizar(centro - olho)
        direita = normalizar(np.cross(direcao, (0, 1, 0)))
        # Desloca o alvo: o carro aparece entre o painel e a ficha da pista, acima da ficha do carro
        alvo = centro + np.array([0, .35, 0]) - direita * 0.9
        return olho, matriz_lookat(olho, alvo, (0, 1, 0))

    def _dados_hud(self):
        n = self.pista.quantidade
        if self.estado == 'largada':
            contagem = str(max(1, math.ceil(self.contagem)))
        elif self.estado == 'corrida' and self.tempo_total < .8:
            contagem = 'VAI!'
        else:
            contagem = ''
        # Nos menus o foco vem do teclado ou do mouse; no botão "Pausar" e no replay, só do mouse.
        acoes = [acao for acao, _ in self.hud.botoes(self.estado)]
        if self.estado in ('corrida', 'replay'):
            foco = self.sob_cursor
        else:
            foco = acoes[self.foco] if self.foco < len(acoes) else None
        clima = self.clima
        nome_carro, cor_carro, _, atributos = cfg.GARAGEM[self.veiculo]
        marcha = self.carro.marcha_e_giro()[0] if self.estado == 'corrida' else 'N'
        marcha = marcha if isinstance(marcha, str) else f'{marcha}ª'
        recorde = self._recorde_atual()
        return dict(
            estado=self.estado, foco=foco,
            tempo_volta=self.tempo_volta, tempo_total=self.tempo_total, melhor=self.melhor_volta,
            tempos=tuple(round(t, 1) for t in self.tempos_voltas), delta=self.delta_setor,
            velocidade=int(abs(self.carro.velocidade) * cfg.FATOR_KMH), marcha=marcha,
            volta=min(self.voltas, self.volta), voltas=self.voltas,
            posicao=self.posicao_corrida, pilotos=len(self.trafego) + 1,
            fora=self.estado == 'corrida' and not self.carro.esta_na_pista(), flash=self.flash_colisao,
            indice=self.carro.consulta.indice,
            rivais=tuple((int(v.s) % n, tuple(int(c * 255) for c in v.cor)) for v in self.trafego),
            contagem=contagem, camera=self.camera.nome_exibicao, refletor=self.refletor, som=self.som,
            farois=self.farois, contramao=self.estado == 'corrida' and self.contramao,
            pista=cfg.CIRCUITOS[self.circuito][0], numero_pista=self.circuito + 1, pistas=len(cfg.CIRCUITOS),
            km=round(n * self.pista.espacamento / 1000, 1),
            desnivel=round(float(np.ptp(self.pista.centros[:, 1]))),
            clima=clima['nome'], descricao_clima=clima['descricao'],
            carro=nome_carro, descricao_carro=atributos['descricao'],
            cor_carro=tuple(int(c * 255) for c in cor_carro),
            atributos=(atributos['velocidade'], atributos['aceleracao'], atributos['aderencia'],
                       atributos['terra']),
            velocidade_maxima=round(cfg.VELOCIDADE_MAXIMA * atributos['velocidade'] * cfg.FATOR_KMH),
            recorde_volta=recorde.get('volta'), recorde_prova=recorde.get('provas', {}).get(str(self.voltas)),
            novo_recorde=self.novo_recorde, classificacao=self.classificacao,
            aviso=self.aviso if self.tempo_aviso > 0 else '',
        )


def main():
    janela = criar_janela()
    audio = None
    try:
        audio = Audio()
        jogo = Jogo(janela, audio)
        cursor_mao = glfw.create_standard_cursor(glfw.HAND_CURSOR)

        def callback_teclado(_janela, tecla, _scancode, acao, _mods):
            if acao == glfw.PRESS:
                jogo.tecla_pressionada(tecla)

        def callback_mouse(window, botao, acao, _mods):
            if botao == glfw.MOUSE_BUTTON_LEFT and acao == glfw.PRESS:
                jogo.clicar(*glfw.get_cursor_pos(window))

        def callback_cursor(window, x, y):
            sobre_botao = jogo.mover_cursor(x, y)
            glfw.set_cursor(window, cursor_mao if sobre_botao else None)

        def callback_foco(_janela, focada):
            if not focada:
                jogo.perdeu_foco()

        glfw.set_mouse_button_callback(janela, callback_mouse)
        glfw.set_cursor_pos_callback(janela, callback_cursor)
        glfw.set_window_focus_callback(janela, callback_foco)
        glfw.set_key_callback(janela, callback_teclado)
        tempo_anterior = glfw.get_time()
        while not glfw.window_should_close(janela):
            agora = glfw.get_time()
            dt = min(agora - tempo_anterior, 0.05)
            tempo_anterior = agora
            glfw.poll_events()
            jogo.atualizar(dt)
            jogo.desenhar()
            glfw.swap_buffers(janela)
    finally:
        if audio is not None:
            audio.fechar()
        glfw.terminate()
