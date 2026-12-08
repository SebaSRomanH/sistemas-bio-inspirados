# Semáforos de Mini-Manhattan con un algoritmo genético

Por Sebastián Román, Israel Leiva, Alejandro Seguel y Juan Rojas, desarrollado con el apoyo de Claude (Anthropic).

Una ciudad simulada de 6×6 cruces en hora punta (lunes, 08:00). Un algoritmo genético (AG) busca tiempos de semáforo que reduzcan la espera de los autos. El plan tiene seis números: cuatro tiempos de verde (avenidas y calles locales, en cada sentido) y dos desfases que coordinan los semáforos por columna y por fila.

El foco del taller es **cómo ajustar el propio AG**: tamaño de población, número de generaciones y probabilidades de cruce y de mutación, con 10 valores por parámetro y 5 semillas por configuración (200 corridas).

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/semaforos-ag/AG_semaforos_MiniManhattan.ipynb)

**Informe** (dos versiones):
- [Versión conceptual](Informe_semaforos_AG_conceptual.pdf): las ideas y los resultados explicados en palabras, con recuadros de intuición.
- [Versión teórica](Informe_semaforos_AG_teorico.pdf): la formulación matemática completa del simulador, la función de costo, los operadores del AG y el diseño experimental.

El código fuente en LaTeX de ambas está en [`informe/`](informe/).

## Resultados principales

| Parámetro | Efecto |
|---|---|
| Probabilidad de mutación | El más importante. Con 0,02 la población se vuelve homogénea (40% de éxito); con 0,4 o más, ninguna corrida tiene éxito |
| Generaciones | Solo importa por debajo de 20; desde ahí el mejor costo se estanca |
| Tamaño de población | Efecto menor que la variación entre corridas |
| Probabilidad de cruce | Efecto menor que la variación entre corridas; sin cruce también se logra 100% de éxito |

**Configuración recomendada:** población 30, 20 generaciones, cruce 0,7 y mutación 0,1, partiendo del plan convencional. Logra éxito en las 5 corridas con 467 evaluaciones.

## Comparación en 30 escenarios de tráfico nuevos

| Plan | Costo | Autos en cola | Espera por auto | Viajes terminados |
|---|---|---|---|---|
| Al azar | 219,2 | 150,6 | 170,2 seg. | 71,7% |
| Convencional (30 seg. de verde, sin desfase) | 83,0 | 49,8 | 56,4 seg. | 93,7% |
| Algoritmo genético | 76,0 | 44,8 | 50,7 seg. | 94,0% |

Los planes del AG son mejores que el convencional en los 30 escenarios (8,4% menos costo en promedio).

## Notebook

El notebook es autocontenido y solo usa NumPy, pandas y Matplotlib (joblib e ipywidgets son opcionales). Sus secciones:

1. Configuración: día, hora, semillas y umbral de éxito.
2. La ciudad y los seis genes.
3. Motor de simulación de colas.
4. Algoritmo genético.
5. Diseño experimental y barrido OFAT (unos 10 minutos con 12 núcleos).
6. Resultados.
7. Comprobaciones de reproducibilidad.
8. Experimentos complementarios: sin sembrado, configuración combinada, sensibilidad del umbral y validación en 30 demandas nuevas.
9. Laboratorio de operaciones: panel de 15 minutos y animación, plan convencional contra un plan del AG.
10. Comparación: plan aleatorio, plan convencional y planes del AG.

Las secciones 8 y 10 no tienen salidas guardadas: hay que ejecutarlas en Colab después del barrido. Es un modelo de colas simplificado (mesoscópico), con demanda sintética; no representa el tráfico real de ninguna ciudad.
