# Sistemas Bio-Inspirados

Notebooks y trabajos del curso Sistemas Bio-Inspirados (Magíster en IA, UAI).

## Contenido

| Carpeta | Tema |
|---|---|
| [`colonia-abejas-abc/`](colonia-abejas-abc/) | Algoritmo de Colonia Artificial de Abejas (ABC) aplicado al control de nivel de un estanque con tres llaves |
| [`nave-gravedad-abc/`](nave-gravedad-abc/) | Neuroevolución con ABC: una nave controlada por una red neuronal aprende a llegar a un objetivo entre dos planetas, con simulador interactivo |
| [`persecucion-abc/`](persecucion-abc/) | Persecución con ABC: un perseguidor con inercia caza a un conejo, a un ciervo o a ti, con red entrenada y con ABC en vivo. Incluye informe en PDF |
| [`semaforos-ag/`](semaforos-ag/) | Algoritmo genético para coordinar los semáforos de una ciudad simulada de 6×6 cruces, con un estudio de cómo influyen sus parámetros. Incluye informe conceptual y teórico en PDF |
| [`semaforos-providencia/`](semaforos-providencia/) | Escalamiento de semaforos-ag a un barrio real de Providencia desde OpenStreetMap: el AG decide el tipo de cada cruce (semáforo, pare, ceda o rotonda) y sus tiempos, con demanda calibrada con conteos reales y peatones. Incluye simulador |
| [`robot-varilla-ag/`](robot-varilla-ag/) | Algoritmo genético que entrena una red neuronal para levantar y equilibrar una varilla sobre un robot que solo acelera hacia adelante o hacia atrás (control por voltaje del motor). Incluye simulador e informe conceptual y teórico en PDF |
| [`voz-genetico/`](voz-genetico/) | ¿Puede un algoritmo genético replicar tu voz? Se graban las vocales desde Colab y el AG ajusta un sintetizador fuente-filtro. Incluye informe conceptual y teórico en PDF |
| [`proyecto-final-transito/`](proyecto-final-transito/) | Proyecto final (Modalidad 2, experimentación): AG frente a ABC para programar los semáforos de Providencia, con diseño OFAT de sus parámetros en tres mapas (dummy, Mini-Manhattan y Providencia). Incluye informe en PDF y simulador en tiempo real que compara el plan base con la mejor solución de cada algoritmo |

Todos los notebooks están pensados para correr en Google Colab y solo usan NumPy y Matplotlib (el de semáforos usa además pandas).

## Simuladores web

Cada tema trae un `simulador.html` autónomo y responsivo, que funciona en el computador y en el celular. [`index.html`](index.html) los reúne en una sola página de inicio.
