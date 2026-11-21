# 3D Racing Game

Jogo de corrida 3D desenvolvido para o trabalho final de Computação Gráfica. O projeto usa Python, GLFW e OpenGL 3.3 para renderizar um circuito com relevo, carros animados e tráfego. O jogador pode alternar entre câmeras e acompanhar a velocidade e o tempo de volta no HUD.

## Como executar

Use Python 3.14, um ambiente gráfico com suporte a OpenGL 3.3 e Bash. Na raiz do projeto, execute:

```bash
./run.sh
```

O script cria o ambiente virtual local em `.venv/` e instala as dependências de `requirements.txt` na primeira execução ou quando o arquivo mudar. Depois da instalação, também é possível abrir o jogo com `.venv/bin/python -m src.main`.

## Controles

| Tecla | Ação |
| --- | --- |
| W / ↑ | Acelerar |
| S / ↓ | Frear ou dar ré |
| A / ← e D / → | Esterçar |
| C | Alternar a câmera |
| R | Reiniciar |
| Esc | Sair |

## Estrutura

| Caminho | Responsabilidade |
| --- | --- |
| `src/main.py` | Ponto de entrada |
| `src/game/` | Janela, laço do jogo, carro, câmera e tráfego |
| `src/world/` | Circuito, terreno e elementos do cenário |
| `src/graphics/` | Malhas, matemática 3D, shaders e HUD |
| `src/configuracoes.py` | Parâmetros do jogo e da cena |
| `run.sh` | Preparação do ambiente e execução |
| `requirements.txt` | Dependências Python |

## Conceitos de Computação Gráfica

- **Curvas e modelagem.** O circuito é uma malha gerada a partir de uma curva fechada de Catmull–Rom.
- **Transformações hierárquicas.** As rodas do carro se movem em relação à carroceria.
- **Câmera e projeção.** A cena usa projeção em perspectiva e matriz de visão construída com `lookAt`.
- **Renderização.** Os shaders aplicam iluminação de Phong e neblina. O teste de profundidade resolve a visibilidade entre superfícies.
