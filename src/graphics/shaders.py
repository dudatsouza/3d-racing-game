"""Shaders GLSL (OpenGL 3.3 core) e utilitários para enviar uniforms.

- Mundo: cada vértice traz posição, normal e cor. O vertex shader aplica
  projeção * visão * modelo; o fragment shader calcula iluminação de Phong
  (ambiente + difusa + especular) com uma luz direcional (o sol) e mistura
  o resultado com a cor do céu conforme a distância (neblina linear).
- HUD: um retângulo que cobre a tela inteira, texturizado com a imagem 2D do
  painel (texto), desenhado por cima da cena com transparência.
"""

import numpy as np
from OpenGL.GL import (GL_FRAGMENT_SHADER, GL_TRUE, GL_VERTEX_SHADER, glGetUniformLocation,
                       glUniform1f, glUniform1i, glUniform3f, glUniformMatrix4fv)
from OpenGL.GL.shaders import compileProgram, compileShader

VERTEX_SHADER_MUNDO = """
#version 330 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec3 aCor;

uniform mat4 modelo;
uniform mat4 visao;
uniform mat4 projecao;

out vec3 posicaoMundo;
out vec3 normalMundo;
out vec3 cor;
out float distanciaCamera;

void main() {
    vec4 posMundo = modelo * vec4(aPos, 1.0);
    vec4 posCamera = visao * posMundo;

    posicaoMundo = posMundo.xyz;
    // Matriz normal: inversa transposta da parte 3x3 do modelo
    normalMundo = mat3(transpose(inverse(modelo))) * aNormal;
    cor = aCor;
    distanciaCamera = length(posCamera.xyz);

    gl_Position = projecao * posCamera;
}
"""

FRAGMENT_SHADER_MUNDO = """
#version 330 core
in vec3 posicaoMundo;
in vec3 normalMundo;
in vec3 cor;
in float distanciaCamera;

out vec4 FragColor;

uniform vec3 direcaoLuz;      // direção normalizada PARA o sol
uniform vec3 posicaoCamera;
uniform float intensidadeAmbiente;
uniform float intensidadeDifusa;
uniform float intensidadeEspecular;
uniform float brilho;         // 0 = fosco (grama), 1 = bem brilhante (lataria)
uniform vec3 corNeblina;
uniform float neblinaInicio;
uniform float neblinaFim;

void main() {
    vec3 N = normalize(normalMundo);
    vec3 L = normalize(direcaoLuz);
    vec3 V = normalize(posicaoCamera - posicaoMundo);
    vec3 R = reflect(-L, N);

    float difusa = max(dot(N, L), 0.0);
    float especular = 0.0;
    if (difusa > 0.0) {
        especular = pow(max(dot(R, V), 0.0), 32.0) * brilho;
    }

    vec3 iluminado = cor * (intensidadeAmbiente + intensidadeDifusa * difusa)
                   + vec3(1.0) * intensidadeEspecular * especular;

    float fatorNeblina = clamp((distanciaCamera - neblinaInicio) / (neblinaFim - neblinaInicio), 0.0, 1.0);
    FragColor = vec4(mix(iluminado, corNeblina, fatorNeblina), 1.0);
}
"""

VERTEX_SHADER_HUD = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCord;
out vec2 TexCord;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
    TexCord = aTexCord;
}
"""

FRAGMENT_SHADER_HUD = """
#version 330 core
in vec2 TexCord;
out vec4 FragColor;
uniform sampler2D texturaHud;
void main() {
    FragColor = texture(texturaHud, TexCord);
}
"""


def criar_programa(fonte_vertex, fonte_fragment):
    return compileProgram(
        compileShader(fonte_vertex, GL_VERTEX_SHADER),
        compileShader(fonte_fragment, GL_FRAGMENT_SHADER),
        validate=False,  # Os VAOs são vinculados durante o desenho.
    )


class Programa:
    """Envolve um programa de shader e guarda em cache a localização de cada uniform."""

    def __init__(self, fonte_vertex, fonte_fragment):
        self.id = criar_programa(fonte_vertex, fonte_fragment)
        self._locais = {}

    def _local(self, nome):
        if nome not in self._locais:
            self._locais[nome] = glGetUniformLocation(self.id, nome)
        return self._locais[nome]

    def matriz(self, nome, m):
        # GL_TRUE: o numpy guarda linha-maior e o GLSL espera coluna-maior, então transpomos no envio
        glUniformMatrix4fv(self._local(nome), 1, GL_TRUE, np.ascontiguousarray(m, dtype=np.float32))

    def vec3(self, nome, v):
        glUniform3f(self._local(nome), float(v[0]), float(v[1]), float(v[2]))

    def float(self, nome, valor):
        glUniform1f(self._local(nome), float(valor))

    def inteiro(self, nome, valor):
        glUniform1i(self._local(nome), int(valor))

