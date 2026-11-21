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
from ..graphics.superficies import gerar_malha, superficie_bezier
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
        criar_caixa(w * 0.80, 0.06, l * 0.40, cor_lataria, centro=(0, 1.40, -0.25)),    # teto
        criar_caixa(w * 0.95, 0.06, 0.35, cor_lataria, centro=(0, 1.18, -l / 2 + 0.2)),  # aerofólio
        criar_caixa(0.08, 0.30, 0.08, cor_lataria, centro=(0.6, 1.0, -l / 2 + 0.2)),
        criar_caixa(0.08, 0.30, 0.08, cor_lataria, centro=(-0.6, 1.0, -l / 2 + 0.2)),
    ]
    for lado in (-1, 1):
        pecas.append(criar_caixa(.25, .12, .24, cor_lataria, (lado * w * .52, 1.02, .35)))
        pecas.append(criar_caixa(.05, .07, .19, cfg.COR_VIDRO, (lado * w * .585, 1.02, .35)))
    pecas.append(gerar_capo(cor_lataria))
    return combinar(pecas)


def gerar_capo(cor):
    """Capô como superfície de Bézier bicúbica (Aula 22): rede de 4 x 4 pontos de controle,
    S(u, v) = Σ Σ B_i^3(u) B_j^3(v) P_ij, com u na largura e v no comprimento do carro.
    As alturas do meio da rede formam o "bojo" do capô."""
    w, l = cfg.LARGURA_CARRO, cfg.COMPRIMENTO_CARRO
    alturas = np.array([[.88, .91, .90, .83], [.90, 1.12, 1.04, .87],
                       [.90, 1.12, 1.04, .87], [.88, .91, .90, .83]])
    x, z = np.meshgrid(np.linspace(-w / 2, w / 2, 4), np.linspace(.42, l / 2, 4), indexing='ij')
    controle = np.stack((x, alturas, z), axis=-1)
    # dS/du (largura) x dS/dv (comprimento) aponta para baixo; invertemos para a normal sair do capô
    return gerar_malha(lambda u, v: superficie_bezier(controle, u, v), 8, 8, cor, inverter=True)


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

    def __init__(self, cor_lataria, escala=(1, 1, 1)):
        self.escala = np.diag([*escala, 1]).astype(np.float32)
        self.carroceria = Malha(*gerar_carroceria(cor_lataria))
        self.roda = Malha(*gerar_roda())
        w, l = cfg.LARGURA_CARRO, cfg.COMPRIMENTO_CARRO
        self.vidro = Malha(*criar_caixa(w * .82, .48, l * .45, cfg.COR_VIDRO, (0, 1.13, -.25)))
        self.lanternas = Malha(*combinar([
            criar_caixa(.40, .14, .06, (1, .12, .055), (lado * .62, .72, -l / 2 - .015))
            for lado in (-1, 1)
        ]))
        self.farois = Malha(*combinar([
            criar_caixa(0.35, 0.14, 0.05, cfg.COR_FAROL, centro=(lado * 0.62, 0.70, l / 2 + 0.01))
            for lado in (-1, 1)
        ]))

    def desenhar(self, programa, matriz_modelo, giro_rodas=0.0, esterco=0.0, *, materiais=True, freando=False,
                 luzes=0.0):
        """`luzes` (0..1) acende faróis e lanternas: à noite elas brilham mesmo sem frear."""
        programa.matriz("modelo", matriz_modelo @ self.escala)
        if materiais:
            programa.material('lataria')
        self.carroceria.desenhar()
        if materiais:
            programa.material('vidro')
        self.vidro.desenhar()
        if materiais:
            programa.material('farol', emissao=1.4 if freando else .14 + .9 * luzes)
        self.lanternas.desenhar()
        if materiais:
            programa.material('farol', emissao=.05 + 2.2 * luzes)
        self.farois.desenhar()
        if materiais:
            programa.material('borracha')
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
        self.atributos = cfg.GARAGEM[0][3]
        self.aderencia_clima = 1.0
        self.reiniciar()

    def reiniciar(self):
        centro = self.pista.centros[2]
        tangente = self.pista.tangentes[2]
        self.angulo_direcao = math.atan2(tangente[0], tangente[2])
        self.posicao = np.array(centro + self.pista.direitas[2] * cfg.DESLOCAMENTO_FAIXA, dtype=np.float32)
        self.velocidade = 0.0
        self.taxa_guinada = 0.0
        self.esterco = 0.0      # -1 (esquerda) .. +1 (direita), suavizado
        self.arfagem = 0.0
        self.rolagem = 0.0
        self.velocidade_lateral = 0.0
        self.velocidade_vertical = 0.0
        self.acelerador = 0.0
        self.freando = False
        self.bateu_barreira = False
        self.giro_rodas = 0.0
        self.consulta = self.pista.consultar(self.posicao[0], self.posicao[2])

    @property
    def frente(self):
        return direcao_frente(self.angulo_direcao)

    def marcha_e_giro(self):
        """Câmbio de 6 marchas simulado só para o som e o painel: a velocidade máxima do carro
        é dividida em faixas; dentro de cada faixa o giro vai de ~0,25 a 1."""
        rapidez = abs(self.velocidade)
        if self.velocidade < -.5:
            return 'R', min(1.0, rapidez / cfg.VELOCIDADE_MAXIMA_RE)
        maxima = cfg.VELOCIDADE_MAXIMA * self.atributos['velocidade']
        limites = [maxima * f for f in (0.0, .17, .32, .48, .64, .82, 1.02)]
        for marcha in range(1, 7):
            if rapidez < limites[marcha] or marcha == 6:
                baixo, alto = limites[marcha - 1], limites[marcha]
                return marcha, .25 + .75 * min(1.0, (rapidez - baixo) / (alto - baixo))
        return 6, 1.0

    def esta_na_pista(self):
        return abs(self.consulta.lateral) <= cfg.LARGURA_PISTA / 2 + cfg.LARGURA_ZEBRA

    def atualizar(self, janela, dt):
        pressionada = lambda teclas: any(glfw.get_key(janela, t) == glfw.PRESS for t in teclas)
        acelerando = pressionada(cfg.TECLAS_ACELERAR)
        freando = pressionada(cfg.TECLAS_FRENAR)
        alvo_esterco = pressionada(cfg.TECLAS_VIRAR_DIREITA) - pressionada(cfg.TECLAS_VIRAR_ESQUERDA)

        self.acelerador = float(acelerando)
        self.freando = freando and self.velocidade > 0
        self.bateu_barreira = False
        self._atualizar_velocidade(acelerando, freando, dt)
        self._atualizar_direcao(alvo_esterco, dt)

        frente = self.frente
        direita = np.array([-frente[2], 0.0, frente[0]])
        self.posicao += (frente * self.velocidade + direita * self.velocidade_lateral) * dt
        self._seguir_terreno(dt)

        self.giro_rodas += self.velocidade * dt / cfg.RAIO_RODA

    def _atualizar_velocidade(self, acelerando, freando, dt):
        maxima = cfg.VELOCIDADE_MAXIMA * self.atributos['velocidade']
        if acelerando:
            self.velocidade += cfg.ACELERACAO * self.atributos['aceleracao'] * dt
        elif freando:
            self.velocidade -= cfg.FRENAGEM * dt
        else:
            atrito = cfg.ATRITO * dt
            self.velocidade = max(0.0, self.velocidade - atrito) if self.velocidade > 0 else min(0.0, self.velocidade + atrito)

        arrasto = 0.0022 * self.velocidade ** 2 * dt
        self.velocidade = math.copysign(max(0.0, abs(self.velocidade) - arrasto), self.velocidade)
        # Na grama a velocidade cai aos poucos até o limite fora da pista (não de uma vez)
        limite_terra = cfg.VELOCIDADE_MAXIMA_FORA_PISTA * self.atributos['terra']
        if not self.esta_na_pista() and self.velocidade > limite_terra:
            self.velocidade = max(limite_terra, self.velocidade - cfg.ATRITO_FORA_PISTA * dt)
        self.velocidade = max(-cfg.VELOCIDADE_MAXIMA_RE, min(maxima, self.velocidade))

    def _atualizar_direcao(self, alvo_esterco, dt):
        # Resposta exponencial evita mudanças bruscas ao pressionar e soltar teclas.
        resposta = 7.5 if alvo_esterco else 10.0
        self.esterco += (alvo_esterco - self.esterco) * (1 - math.exp(-resposta * dt))
        rapidez = abs(self.velocidade)
        lateral = abs(self.consulta.lateral)
        meia = cfg.LARGURA_PISTA / 2
        aderencia = 13.5 if lateral <= meia else (9.0 if self.esta_na_pista() else 5.0 * self.atributos['terra'])
        aderencia *= self.atributos['aderencia'] * self.aderencia_clima
        angulo_roda = self.esterco * 0.48 / (1.0 + (rapidez / 26.0) ** 2)
        giro_desejado = self.velocidade * math.tan(angulo_roda) / 2.60
        limite_giro = aderencia / max(rapidez, 1.0)
        giro_alvo = limite_giro * math.tanh(giro_desejado / limite_giro)
        self.taxa_guinada += (giro_alvo - self.taxa_guinada) * (1 - math.exp(-dt * 11))
        self.angulo_direcao -= self.taxa_guinada * dt
        # A perda de aderência produz deslizamento progressivo.
        excesso = (giro_desejado - giro_alvo) * rapidez
        alvo_lateral = float(np.clip(-excesso * .10, -2.5, 2.5))
        self.velocidade_lateral += (alvo_lateral - self.velocidade_lateral) * (1 - math.exp(-dt * 7))

    def _seguir_terreno(self, dt):
        anterior = self.consulta
        self.consulta = self.pista.consultar(self.posicao[0], self.posicao[2], anterior.indice)

        limite_rail = cfg.LARGURA_PISTA / 2 + cfg.LARGURA_ZEBRA + 2 - cfg.LARGURA_CARRO / 2
        cruzou_rail = (abs(anterior.lateral) <= limite_rail < abs(self.consulta.lateral)
                       and self.pista.tem_guard_rail(self.consulta.indice))
        limite = limite_rail if cruzou_rail else cfg.LIMITE_LATERAL
        if abs(self.consulta.lateral) > limite:
            self.bateu_barreira = True
            excesso = abs(self.consulta.lateral) - limite
            direita = self.pista.direitas[self.consulta.indice]
            self.posicao[0] -= direita[0] * excesso * np.sign(self.consulta.lateral)
            self.posicao[2] -= direita[2] * excesso * np.sign(self.consulta.lateral)
            self.velocidade *= 0.5
            self.velocidade_lateral *= -.2
            self.consulta = self.pista.consultar(self.posicao[0], self.posicao[2], self.consulta.indice)

        frente = self.frente
        eixo_x = np.array([frente[2], 0, -frente[0]])
        alturas = []
        for x, z, _ in POSICOES_RODAS:
            ponto = self.posicao + eixo_x * x + frente * z
            consulta = self.pista.consultar(ponto[0], ponto[2], self.consulta.indice)
            alturas.append(self.pista.altura_chao(consulta, ponto[0], ponto[2]))

        fd, fe, td, te = alturas
        altura = sum(alturas) / len(alturas)
        self.velocidade_vertical += ((altura - self.posicao[1]) * 100 - 16 * self.velocidade_vertical) * dt
        self.posicao[1] += self.velocidade_vertical * dt
        suave = 1 - math.exp(-dt * cfg.SUAVIZACAO_ARFAGEM)
        self.arfagem += (math.atan2((fd + fe - td - te) / 2, 2.60) - self.arfagem) * suave
        alvo_rolagem = math.atan2((fd + td - fe - te) / 2, 1.70)
        alvo_rolagem += self.esterco * min(.055, abs(self.velocidade) * .002)
        self.rolagem += (alvo_rolagem - self.rolagem) * suave

    def matriz_modelo(self):
        return matriz_pose(self.posicao, self.angulo_direcao, self.arfagem) @ matriz_rotacao_z(self.rolagem)
