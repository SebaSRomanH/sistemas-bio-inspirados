# Colonia Artificial de Abejas (ABC) — control de nivel de un estanque

Notebook didáctico del algoritmo ABC (Karaboga, 2005), de la intuición a una aplicación de control.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/colonia-abejas-abc/ABC_control_nivel_estanque.ipynb)

**Simulador web (también en el celular):** [`simulador.html`](simulador.html). Puedes mover la referencia y el consumo en vivo, ajustar el PID u optimizarlo con ABC en el navegador.

**Informe** (dos versiones, con recuadros de intuición y analogías):
- [Versión conceptual](Informe_estanque_ABC_conceptual.pdf): las ideas y las ecuaciones esenciales, explicadas en palabras.
- [Versión teórica](Informe_estanque_ABC_teorico.pdf): la formulación matemática completa, con la planta (balance de masa, Torricelli, válvulas y su linealización), el PID con anti-windup y rango dividido, la función objetivo, ABC y el análisis del ruido en el término derivativo.

El código fuente en LaTeX está en [`informe/`](informe/). Para compilar la versión teórica: `pdflatex "\def\TEORICO{}\input{informe_estanque}"`.

## Contenido

1. **Fundamentos**: analogía biológica, ecuaciones y pseudocódigo.
2. **Implementación** de ABC en NumPy.
3. **Parte A**: un ciclo hecho a mano sobre f(x) = x².
4. **Parte B**: ABC frente al descenso de gradiente y la búsqueda aleatoria en la función de Rastrigin.
5. **Parte C**: sintonía de un PID para mantener el nivel de un estanque alimentado por tres llaves de 1/2", 3/4" y 1", con consumo variable y sensor con ruido.
6. **Conclusiones** y ejercicios propuestos.
7. **Simulación animada**: el estanque en tiempo real (PID manual vs ABC) y la evolución de la población ciclo a ciclo.

## Resultado principal

| Controlador | Kp | Ki | Kd | Costo J | Sobrepaso |
|---|---|---|---|---|---|
| PID manual | 5,00 | 0,050 | 0,00 | 22,06 | 19,5% |
| PID con ABC | 21,08 | 0,398 | 0,00 | 2,87 | 2,5% |

El notebook se guarda ejecutado (unos 12 MB por las animaciones). Corre completo en Colab en menos de un minuto.
