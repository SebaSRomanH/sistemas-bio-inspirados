# Persecución con Colonia Artificial de Abejas: conejo, ciervo y tú

Por Sebastián Román, desarrollado con el apoyo de Claude (Anthropic).

Un perseguidor controla su rapidez y su ángulo respecto al eje X (de ahí salen vx y vy), con aceleración limitada y un giro que depende de su inercia. También puede parar por completo y reorientarse. Tiene que atrapar a tres presas:
- un **conejo** que corre recto a su cueva y hace quiebres bruscos e impredecibles cuando lo alcanzan;
- un **ciervo** que huye con saltos hacia el espacio abierto, es intocable en el aire y se cansa;
- un **humano**, que eres tú con el teclado.

**Física del giro.** Para girar hace falta una fuerza centrípeta m·v·ω, y la fuerza lateral es limitada, así que el giro máximo es ω_max = F_lat / (m·v): detenido se puede girar hacia cualquier lado (360°), y a toda velocidad casi no se puede. La regla es la misma para todos y solo cambia la masa:

| | Masa | Giro a su rapidez máxima |
|---|---|---|
| Perseguidor | 1,0 | 1,3 rad/s (90° en 1,2 s) |
| Conejo | 0,2 | 7,9 rad/s (90° en 0,2 s) |
| Ciervo | 1,8 | 0,8 rad/s corriendo; se salva saltando |
| Tú | 1,0 | 1,7 rad/s, o 1,0 en sprint |

El perseguidor es el más rápido, pero para seguir un quiebre tiene que frenar antes.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/persecucion-abc/ABC_persecucion.ipynb)

**Simulador web (también en el celular):** [`simulador.html`](simulador.html). Puedes jugar como presa con el teclado o, en el celular, con un joystick táctil y un botón de sprint.

**Informe** (dos versiones, 7 páginas cada una, con recuadros de intuición y analogías):
- [Versión conceptual](Informe_persecucion_ABC_conceptual.pdf): las ideas y las ecuaciones esenciales, explicadas en palabras.
- [Versión teórica](Informe_persecucion_ABC_teorico.pdf): la formulación matemática completa, con dinámica, intercepción, modelos de presa, ABC, neuroevolución y control predictivo.

El código fuente en LaTeX de ambas está en [`informe/`](informe/).

> Los informes describen el modelo anterior, con giro máximo fijo (2,2 rad/s para el perseguidor, 8 para el conejo y 5 para el ciervo). El notebook y el simulador ya usan la física del giro según la inercia.

## Dos formas de usar ABC

| | Red entrenada | ABC en vivo |
|---|---|---|
| Una abeja es | Los pesos de una red 15-8-3 (155 números): ángulo, rapidez y parar | Una jugada: rapidez y ángulo de anticipación |
| Se optimiza | Antes, contra conejos y ciervos | Durante la persecución, cada 0,2 s |

## Resultados (60 persecuciones de prueba)

| Perseguidor | Conejo: capturas | Ciervo: capturas | Ciervo: tiempo medio |
|---|---|---|---|
| Directo (sin ABC) | 53% | 3% | 14,3 s |
| Red entrenada con ABC | 57% | 0% | — |
| ABC en vivo | 53% | 33% | 13,4 s |

El perseguidor puede **parar**: frena a fondo (frena más fuerte que acelera) y, ya detenido, gira libre hacia donde quiera antes de volver a arrancar. Contra el conejo, eso hace que incluso el directo atrape a la mitad. Contra el ciervo, el ABC en vivo es prácticamente el único que lo logra, porque administra cuándo frenar y cuándo cerrar. La red entrenada usa la opción de parar en cerca del 1 % de los pasos.

## Simulador

Al final del notebook hay un simulador donde eliges la presa (conejo, ciervo o tú) y el perseguidor (red, ABC en vivo o directo). Si eres la presa, te mueves con las flechas o WASD, y Shift es un sprint con energía limitada. El simulador necesita un navegador que ejecute JavaScript (Colab o Jupyter), así que no se mueve en la vista previa de GitHub. El entrenamiento de la red tarda unos 10 minutos en Colab.
