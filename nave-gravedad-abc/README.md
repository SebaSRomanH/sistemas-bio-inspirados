# Neuroevolución con ABC: una nave entre dos planetas
Analisis de una nave que se pilotea sola (con una Red neuronal), y los pesos de la red son buscados por algoritmo colonia artificial de abejas
Una nave tiene que llegar a un objetivo esquivando la gravedad de dos planetas. Su motor tiene cuatro propulsores (N, S, E, O) y lo maneja una red neuronal pequeña. Los pesos de la red se buscan con el algoritmo de Colonia Artificial de Abejas (ABC): **cada abeja es una nave**, un vector θ con todos los pesos de su red.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/nave-gravedad-abc/ABC_nave_gravedad.ipynb)

## Contenido

1. **El problema:** física con gravedad newtoniana, 17 sensores y una red 17-6-5 con salida argmax.
2. **Una nave = una abeja:** el costo escalonado de un vuelo (llegar < no llegar < chocar).
3. **ABC para muchos parámetros:** variante con tasa de modificación MR (Akay y Karaboga, 2012) y evaluación en lote.
4. **Entrenamiento 1, en vivo:** un piloto general que aprende a volar hacia objetivos al azar, y una prueba de generalización con objetivos nuevos.
5. **Entrenamiento 2, en vivo:** un especialista para tu punto (`OBJETIVO` en la configuración), que parte del piloto general, igual que un *fine-tuning*.
6. **¿Qué aprendió la red?:** el mapa de la política, con el propulsor que elige en cada punto del espacio.
7. **Simulador interactivo:** el mismo modelo en JavaScript. Haces clic para marcar el objetivo o el origen (Shift + clic también marca el origen), y la colmena se especializa en tiempo real.

## Uso

Ejecuta todo en orden en Colab. El entrenamiento general tarda unos 5 minutos. Las animaciones en vivo y el simulador necesitan un navegador que ejecute JavaScript, así que no se mueven en la vista previa de GitHub.
