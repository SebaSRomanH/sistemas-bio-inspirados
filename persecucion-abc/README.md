# Persecución con Colonia Artificial de Abejas: conejo, ciervo y tú

Por Sebastián Román, desarrollado con el apoyo de Claude (Anthropic).

Un perseguidor controla su rapidez y su ángulo respecto al eje X (de ahí salen vx y vy), con aceleración y giro limitados. Tiene que atrapar a tres presas:
- un **conejo** que corre recto a su cueva y hace quiebres bruscos e impredecibles cuando lo alcanzan;
- un **ciervo** que huye con saltos hacia el espacio abierto, es intocable en el aire y se cansa;
- un **humano**, que eres tú con el teclado.

Las presas giran más cerrado que el perseguidor, y el perseguidor es más rápido.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/persecucion-abc/ABC_persecucion.ipynb)

**Simulador web (también en el celular):** [`simulador.html`](simulador.html). Puedes jugar como presa con el teclado o, en el celular, con un joystick táctil y un botón de sprint.

**Informe** (dos versiones, 7 páginas cada una, con recuadros de intuición y analogías):
- [Versión conceptual](Informe_persecucion_ABC_conceptual.pdf): las ideas y las ecuaciones esenciales, explicadas en palabras.
- [Versión teórica](Informe_persecucion_ABC_teorico.pdf): la formulación matemática completa, con dinámica, intercepción, modelos de presa, ABC, neuroevolución y control predictivo.

El código fuente en LaTeX de ambas está en [`informe/`](informe/).

## Dos formas de usar ABC

| | Red entrenada | ABC en vivo |
|---|---|---|
| Una abeja es | Los pesos de una red 15-8-2 (146 números) | Una jugada: rapidez y ángulo de anticipación |
| Se optimiza | Antes, contra conejos y ciervos | Durante la persecución, cada 0,2 s |

## Resultados (60 persecuciones de prueba)

| Perseguidor | Conejo: capturas | Ciervo: capturas | Ciervo: tiempo medio |
|---|---|---|---|
| Directo (sin ABC) | 33% | 67% | 9,7 s |
| Red entrenada con ABC | 37% | 73% | 7,7 s |
| ABC en vivo | 63% | 70% | 10,4 s |

## Simulador

Al final del notebook hay un simulador donde eliges la presa (conejo, ciervo o tú) y el perseguidor (red, ABC en vivo o directo). Si eres la presa, te mueves con las flechas o WASD, y Shift es un sprint con energía limitada. El simulador necesita un navegador que ejecute JavaScript (Colab o Jupyter), así que no se mueve en la vista previa de GitHub. El entrenamiento de la red tarda unos 10 minutos en Colab.
