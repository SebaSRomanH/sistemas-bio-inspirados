# Neuroevolución con ABC: una nave entre dos planetas
Analisis de una nave que se pilotea sola (con una Red neuronal), y los pesos de la red son buscados por algoritmo colonia artificial de abejas

Una nave tiene que llegar a un objetivo esquivando la gravedad de dos planetas. Su motor tiene cuatro propulsores (N, S, E, O) y la opción de no encender ninguno. Lo maneja una red neuronal pequeña, y sus pesos se buscan con el algoritmo de Colonia Artificial de Abejas (ABC): **cada abeja es una nave**, un vector θ con todos los pesos de su red.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/nave-gravedad-abc/ABC_nave_gravedad.ipynb)

**Simulador web (también en el celular):** [`simulador.html`](simulador.html). Puedes arrastrar planetas, origen y objetivo, ajustar el peso del combustible y ver a la colmena especializarse en tiempo real.

**Informe** (dos versiones, con recuadros de intuición y analogías):
- [Versión conceptual](Informe_nave_ABC_conceptual.pdf): las ideas y las ecuaciones esenciales, explicadas en palabras.
- [Versión teórica](Informe_nave_ABC_teorico.pdf): la formulación matemática completa, con la gravedad suavizada, el integrador simpléctico y la conservación de la energía, la red con conexión directa, el costo con α, ABC con MR y mini-batch, y el ajuste fino.

El código fuente en LaTeX está en [`informe/`](informe/). Para compilar la versión teórica: `pdflatex "\def\TEORICO{}\input{informe_nave}"`.

## Contenido

1. **El problema:** física con gravedad newtoniana, 17 sensores relativos a la nave, una red 17-8-5 con conexión directa y salida argmax, y la acción "apagado".
2. **Una nave = una abeja:** costo escalonado (llegar < no llegar < chocar), con un parámetro α que reparte el premio entre llegar rápido y gastar poco motor.
3. **ABC para muchos parámetros:** variante con tasa de modificación MR (Akay y Karaboga, 2012), evaluación en lote y escenarios que se renuevan (mini-batch).
4. **Entrenamiento 1, en vivo:** un piloto general entrenado con origen, objetivo y planetas al azar, y una prueba en escenarios nuevos.
5. **Entrenamiento 2, en vivo:** un especialista para tu escenario que parte del piloto general, igual que un *fine-tuning*.
6. **¿Aprende a usar la gravedad?:** dos especialistas, uno apurado (α = 0,05) y otro ahorrador (α = 0,95). En la ejecución guardada, el ahorrador vuela con el motor apagado los primeros 7 segundos y lo usa solo el 19% del vuelo, contra el 100% del apurado.
7. **¿Qué aprendió la red?:** el mapa de la política, con el propulsor que elige en cada punto del espacio.
8. **Simulador interactivo:** eliges la posición del origen, del objetivo y de cada planeta (arrastrando o escribiendo las coordenadas) y el peso del combustible en el costo, y la colmena se especializa en tiempo real.

## Uso

Ejecuta todo en orden en Colab. El entrenamiento general tarda unos 8 minutos. Las vistas en vivo y el simulador necesitan un navegador que ejecute JavaScript, así que no se mueven en la vista previa de GitHub.
