"""Trabalho Final de CG - jogo de corrida em 3D (OpenGL 3.3 + GLFW + shaders).

Cena 3D de verdade: pista modelada como malha a partir de uma curva de Catmull-Rom
fechada, terreno com relevo, árvores, carros 3D com rodas animadas (hierarquia de
transformações), câmera perspectiva com lookAt, z-buffer, iluminação de Phong e
neblina. Mesma jogabilidade da versão anterior: curvas e morros, tráfego para
desviar, velocímetro, cronômetro e voltas.

Controles: W/↑ acelera, S/↓ freia/ré, A/← e D/→ esterçam,
           C troca a câmera, R reinicia, ESC sai.

Rodar na raiz do projeto com ./run.sh.
"""

import glfw
import numpy as np
from OpenGL.GL import (GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_DEPTH_TEST, GL_MULTISAMPLE, glClear,
                       glClearColor, glEnable, glUseProgram, glViewport)

from .. import configuracoes as cfg
from .camera import Camera
from .carro import Carro
from ..world.cenario import Cenario
from ..graphics.hud import Hud
from ..graphics.matematica3d import matriz_identidade, matriz_perspectiva, normalizar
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
    def __init__(self, janela):
        self.janela = janela
        largura, altura = glfw.get_framebuffer_size(janela)
        self.largura, self.altura = largura, altura

        glEnable(GL_DEPTH_TEST)
        glEnable(GL_MULTISAMPLE)
        glClearColor(*cfg.COR_CEU, 1.0)

        self.programa = Programa(VERTEX_SHADER_MUNDO, FRAGMENT_SHADER_MUNDO)
        self.pista = Pista()
        self.cenario = Cenario(self.pista)
        self.carro = Carro(self.pista)
        self.trafego = carregar_trafego(self.pista)
        self.camera = Camera()
        self.hud = Hud(largura, altura)
        self.projecao = matriz_perspectiva(cfg.CAMPO_DE_VISAO_GRAUS, largura / altura,
                                           cfg.PLANO_PERTO, cfg.PLANO_LONGE)
        self.melhor_volta = None
        self.reiniciar()

    def reiniciar(self):
        self.carro.reiniciar()
        for veiculo in self.trafego:
            veiculo.reiniciar()
        self.camera.olho = None
        self.camera.atualizar(self.carro, 0.0)
        self.tempo_total = 0.0
        self.tempo_volta = 0.0
        self.volta = 1
        self.progresso_volta = 0
        self.indice_anterior = self.carro.consulta.indice
        self.flash_colisao = 0.0

    def tecla_pressionada(self, tecla):
        if tecla == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(self.janela, True)
        elif tecla == cfg.TECLA_CAMERA:
            self.camera.proximo_modo()
        elif tecla == cfg.TECLA_REINICIAR:
            self.reiniciar()

    # --- Lógica ---

    def _contar_volta(self):
        """Soma o avanço (com sinal) pelas amostras da pista; a volta só conta ao cruzar a
        largada (amostra 0) para frente depois de ter percorrido boa parte do circuito."""
        n = self.pista.quantidade
        atual = self.carro.consulta.indice
        delta = (atual - self.indice_anterior + n // 2) % n - n // 2
        self.progresso_volta += delta
        cruzou_largada = self.indice_anterior > n * 0.9 and atual < n * 0.1
        if cruzou_largada and self.progresso_volta > n * 0.5:
            self.melhor_volta = (self.tempo_volta if self.melhor_volta is None
                                 else min(self.melhor_volta, self.tempo_volta))
            self.volta += 1
            self.tempo_volta = 0.0
            self.progresso_volta = 0
        self.indice_anterior = atual

    def atualizar(self, dt):
        self.carro.atualizar(self.janela, dt)
        atualizar_trafego(self.trafego, self.carro, dt)
        if verificar_colisoes(self.carro, self.trafego):
            self.flash_colisao = cfg.DURACAO_FLASH_COLISAO
        self.flash_colisao = max(0.0, self.flash_colisao - dt)
        self._contar_volta()
        self.tempo_total += dt
        self.tempo_volta += dt
        self.camera.atualizar(self.carro, dt)

    # --- Desenho ---

    def desenhar(self):
        glViewport(0, 0, self.largura, self.altura)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        p = self.programa
        glUseProgram(p.id)
        p.matriz("projecao", self.projecao)
        p.matriz("visao", self.camera.matriz_visao())
        p.vec3("direcaoLuz", normalizar(cfg.DIRECAO_LUZ))
        p.vec3("posicaoCamera", self.camera.olho)
        p.float("intensidadeAmbiente", cfg.INTENSIDADE_AMBIENTE)
        p.float("intensidadeDifusa", cfg.INTENSIDADE_DIFUSA)
        p.float("intensidadeEspecular", cfg.INTENSIDADE_ESPECULAR)
        p.vec3("corNeblina", cfg.COR_CEU)
        p.float("neblinaInicio", cfg.NEBLINA_INICIO)
        p.float("neblinaFim", cfg.NEBLINA_FIM)

        # Objetos estáticos: já estão em coordenadas de mundo (modelo = identidade)
        p.matriz("modelo", matriz_identidade())
        p.float("brilho", 0.0)
        self.cenario.desenhar()
        p.float("brilho", 0.15)
        self.pista.desenhar()

        # Carros: cada um com a sua matriz de modelo
        p.float("brilho", 1.0)
        for veiculo in self.trafego:
            if np.linalg.norm(veiculo.posicao - self.camera.olho) < cfg.DISTANCIA_DESENHO_TRAFEGO:
                veiculo.desenhar(p)
        if self.camera.nome_modo != "CAPO":
            self.carro.desenhar(p)

        self.hud.desenhar(self.tempo_total, int(abs(self.carro.velocidade) * cfg.FATOR_KMH), self.volta,
                          self.melhor_volta, not self.carro.esta_na_pista(), self.flash_colisao,
                          self.camera.nome_modo)


def main():
    janela = criar_janela()
    jogo = Jogo(janela)

    def callback_teclado(_janela, tecla, _scancode, acao, _mods):
        if acao == glfw.PRESS:
            jogo.tecla_pressionada(tecla)

    glfw.set_key_callback(janela, callback_teclado)

    tempo_anterior = glfw.get_time()
    while not glfw.window_should_close(janela):
        agora = glfw.get_time()
        dt = min(agora - tempo_anterior, 0.05)   # limita o passo se o quadro travar
        tempo_anterior = agora

        glfw.poll_events()
        jogo.atualizar(dt)
        jogo.desenhar()
        glfw.swap_buffers(janela)

    glfw.terminate()
