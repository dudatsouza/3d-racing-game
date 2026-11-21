"""Carro 3D: modelo hierárquico (carroceria + 4 rodas) e física do carro do jogador.

Modelo local: origem no chão, no centro do carro; frente para +Z, teto para +Y.
Hierarquia de transformações de cada roda:
    modelo_carro @ T(posição da roda) @ Ry(esterço) @ Rx(giro) @ malha_da_roda
ou seja, a roda gira em torno do próprio eixo, depois esterça, depois acompanha o carro.
"""

import math

import glfw
import numpy as np

from .. import configuracoes as cfg
from ..graphics.malha import Malha, combinar, criar_caixa, criar_cilindro, transformar
from ..graphics.matematica3d import (direcao_frente, matriz_rotacao_x, matriz_rotacao_y, matriz_rotacao_z,
                          matriz_translacao)

POSICOES_RODAS = [  # (x, z, dianteira?)
    (0.85, 1.30, True), (-0.85, 1.30, True),
    (0.85, -1.30, False), (-0.85, -1.30, False),
]


def gerar_carroceria(cor_lataria):
    w, l = cfg.LARGURA_CARRO, cfg.COMPRIMENTO_CARRO
    pecas = [
        criar_caixa(w, 0.55, l, cor_lataria, centro=(0, 0.62, 0)),                 # chassi
        criar_caixa(w * 0.82, 0.48, l * 0.45, cfg.COR_VIDRO, centro=(0, 1.13, -0.25)),  # cabine (vidros)
        criar_caixa(w * 0.80, 0.06, l * 0.40, cor_lataria, centro=(0, 1.40, -0.25)),    # teto
        criar_caixa(w * 0.95, 0.06, 0.35, cor_lataria, centro=(0, 1.18, -l / 2 + 0.2)),  # aerofólio
        criar_caixa(0.08, 0.30, 0.08, cor_lataria, centro=(0.6, 1.0, -l / 2 + 0.2)),
        criar_caixa(0.08, 0.30, 0.08, cor_lataria, centro=(-0.6, 1.0, -l / 2 + 0.2)),
    ]
    for lado in (-1, 1):
        pecas.append(criar_caixa(0.40, 0.14, 0.05, cfg.COR_LANTERNA, centro=(lado * 0.62, 0.72, -l / 2 - 0.01)))
        pecas.append(criar_caixa(0.35, 0.14, 0.05, cfg.COR_FAROL, centro=(lado * 0.62, 0.70, l / 2 + 0.01)))
    return combinar(pecas)


def gerar_roda():
    """Cilindro deitado (eixo X), centrado na origem; faixas alternadas mostram o giro."""
    largura = 0.32
    vertices, indices = criar_cilindro(cfg.RAIO_RODA, largura, 14,
                                       [cfg.COR_PNEU, cfg.COR_PNEU_FAIXA], cfg.COR_CALOTA)
    # cilindro em pé (Y de 0 a largura) -> centraliza e deita sobre o eixo X
    matriz = matriz_rotacao_z(-math.pi / 2) @ matriz_translacao(0, -largura / 2, 0)
    return transformar(vertices, indices, matriz)


class ModeloCarro:
    """Malhas na GPU de um carro de uma cor; desenhável em qualquer pose."""

    def __init__(self, cor_lataria):
        self.carroceria = Malha(*gerar_carroceria(cor_lataria))
        self.roda = Malha(*gerar_roda())

    def desenhar(self, programa, matriz_modelo, giro_rodas=0.0, esterco=0.0):
        programa.matriz("modelo", matriz_modelo)
        self.carroceria.desenhar()
        for x, z, dianteira in POSICOES_RODAS:
            matriz_roda = (matriz_modelo
                           @ matriz_translacao(x, cfg.RAIO_RODA, z)
                           @ matriz_rotacao_y(esterco if dianteira else 0.0)
                           @ matriz_rotacao_x(giro_rodas))
            programa.matriz("modelo", matriz_roda)
            self.roda.desenhar()


def matriz_pose(posicao, angulo_direcao, arfagem):
    """Modelo do carro no mundo: translada, gira em Y (direção) e inclina em X (subida/descida).
    Rx com ângulo negativo levanta o nariz (+Z local vai para +Y)."""
    return (matriz_translacao(*posicao)
            @ matriz_rotacao_y(angulo_direcao)
            @ matriz_rotacao_x(-arfagem))


class Carro:
    def __init__(self, pista):
        self.pista = pista
        self.modelo = ModeloCarro(cfg.COR_CARRO_JOGADOR)
        self.reiniciar()

    def reiniciar(self):
        centro = self.pista.centros[2]
        tangente = self.pista.tangentes[2]
        self.angulo_direcao = math.atan2(tangente[0], tangente[2])
        self.posicao = np.array(centro + self.pista.direitas[2] * cfg.DESLOCAMENTO_FAIXA, dtype=np.float32)
        self.velocidade = 0.0
        self.esterco = 0.0      # -1 (esquerda) .. +1 (direita), suavizado
        self.arfagem = 0.0
        self.giro_rodas = 0.0
        self.consulta = self.pista.consultar(self.posicao[0], self.posicao[2])

    @property
    def frente(self):
        return direcao_frente(self.angulo_direcao)

    def esta_na_pista(self):
        return abs(self.consulta.lateral) <= cfg.LARGURA_PISTA / 2 + cfg.LARGURA_ZEBRA

    def atualizar(self, janela, dt):
        pressionada = lambda teclas: any(glfw.get_key(janela, t) == glfw.PRESS for t in teclas)
        acelerando = pressionada(cfg.TECLAS_ACELERAR)
        freando = pressionada(cfg.TECLAS_FRENAR)
        alvo_esterco = pressionada(cfg.TECLAS_VIRAR_DIREITA) - pressionada(cfg.TECLAS_VIRAR_ESQUERDA)

        self._atualizar_velocidade(acelerando, freando, dt)
        self._atualizar_direcao(alvo_esterco, dt)

        self.posicao[0] += self.frente[0] * self.velocidade * dt
        self.posicao[2] += self.frente[2] * self.velocidade * dt
        self._seguir_terreno(dt)

        self.giro_rodas += self.velocidade * dt / cfg.RAIO_RODA

    def _atualizar_velocidade(self, acelerando, freando, dt):
        if acelerando:
            self.velocidade += cfg.ACELERACAO * dt
        elif freando:
            self.velocidade -= cfg.FRENAGEM * dt
        else:
            atrito = cfg.ATRITO * dt
            self.velocidade = max(0.0, self.velocidade - atrito) if self.velocidade > 0 else min(0.0, self.velocidade + atrito)

        # Na grama a velocidade cai aos poucos até o limite fora da pista (não de uma vez)
        if not self.esta_na_pista() and self.velocidade > cfg.VELOCIDADE_MAXIMA_FORA_PISTA:
            self.velocidade = max(cfg.VELOCIDADE_MAXIMA_FORA_PISTA, self.velocidade - cfg.ATRITO_FORA_PISTA * dt)
        self.velocidade = max(-cfg.VELOCIDADE_MAXIMA_RE, min(cfg.VELOCIDADE_MAXIMA, self.velocidade))

    def _atualizar_direcao(self, alvo_esterco, dt):
        passo = cfg.TAXA_ESTERCO * dt
        self.esterco += max(-passo, min(passo, alvo_esterco - self.esterco))

        rapidez = abs(self.velocidade)
        fator_partida = min(1.0, rapidez / cfg.VELOCIDADE_GIRO_PLENO)          # parado não gira
        fator_alta = 1.0 - cfg.REDUCAO_GIRO_ALTA_VELOCIDADE * rapidez / cfg.VELOCIDADE_MAXIMA
        sentido = 1.0 if self.velocidade >= 0 else -1.0                       # de ré o volante inverte
        # Girar para a direita = diminuir o ângulo (a direita do carro é -X local)
        self.angulo_direcao -= self.esterco * cfg.VELOCIDADE_GIRO * fator_partida * fator_alta * sentido * dt

    def _seguir_terreno(self, dt):
        self.consulta = self.pista.consultar(self.posicao[0], self.posicao[2], self.consulta.indice)

        # Parede invisível longe da pista: empurra de volta e perde velocidade
        if abs(self.consulta.lateral) > cfg.LIMITE_LATERAL:
            excesso = abs(self.consulta.lateral) - cfg.LIMITE_LATERAL
            direita = self.pista.direitas[self.consulta.indice]
            self.posicao[0] -= direita[0] * excesso * np.sign(self.consulta.lateral)
            self.posicao[2] -= direita[2] * excesso * np.sign(self.consulta.lateral)
            self.velocidade *= 0.5
            self.consulta = self.pista.consultar(self.posicao[0], self.posicao[2], self.consulta.indice)

        altura = self.pista.altura_chao(self.consulta, self.posicao[0], self.posicao[2])
        suave = 1.0 - math.exp(-dt * 20.0)
        self.posicao[1] += (altura - self.posicao[1]) * suave

        # Arfagem (nariz para cima/baixo): compara a altura do chão na frente e atrás do carro
        meio = cfg.COMPRIMENTO_CARRO / 2
        frente = self.posicao + self.frente * meio
        tras = self.posicao - self.frente * meio
        consulta_frente = self.pista.consultar(frente[0], frente[2], self.consulta.indice)
        consulta_tras = self.pista.consultar(tras[0], tras[2], self.consulta.indice)
        dif = (self.pista.altura_chao(consulta_frente, frente[0], frente[2])
               - self.pista.altura_chao(consulta_tras, tras[0], tras[2]))
        alvo = math.atan2(dif, cfg.COMPRIMENTO_CARRO)
        self.arfagem += (alvo - self.arfagem) * (1.0 - math.exp(-dt * cfg.SUAVIZACAO_ARFAGEM))

    def matriz_modelo(self):
        return matriz_pose(self.posicao, self.angulo_direcao, self.arfagem)

    def desenhar(self, programa):
        self.modelo.desenhar(programa, self.matriz_modelo(), self.giro_rodas,
                             -self.esterco * cfg.ESTERCO_MAXIMO_RODA)
