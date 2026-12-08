# Semáforos, pares, cedas y rotondas en Providencia con un algoritmo genético

Escalamiento de [`semaforos-ag/`](../semaforos-ag/) (Mini-Manhattan) a un barrio real: el sector de Providencia entre **Manuel Montt, Pedro de Valdivia, Nueva Providencia y Pocuro**, construido desde OpenStreetMap. Desarrollado con el apoyo de Claude (Anthropic).

Un algoritmo genético (AG) decide, para los 30 cruces importantes del sector, **qué tipo de control usar** (semáforo, pare, ceda el paso o rotonda donde hay espacio) y **sus tiempos** (ciclo, reparto del verde y desfase). El objetivo es reducir la espera de autos y peatones en la punta mañana.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/semaforos-providencia/AG_semaforos_Providencia.ipynb)

**Simulador web (también en el celular):** [`simulador.html`](simulador.html). El plan actual y el plan del AG recorren la misma hora punta lado a lado: autos circulando y detenidos en cola, grupos de peatones cruzando, la luz de cada semáforo y los pares, cedas y rotondas. Los indicadores (autos en la red, autos detenidos, espera media y viajes por minuto) se grafican a medida que avanza el reloj. El notebook regenera esta misma página con el motor (sección 10) y la muestra dentro de Colab.

![Simulador](fig_simulador.png)

![Red de Providencia](fig_red.png)

## Qué cambia respecto de Mini-Manhattan

| | Mini-Manhattan | Providencia |
|---|---|---|
| Red | Grilla simulada de 6×6 | 89 cruces y 228 tramos reales (OpenStreetMap), con sentidos, pistas y giros prohibidos |
| Controles | Solo semáforos | Semáforo, pare, ceda el paso, rotonda y prioridad a la derecha |
| Qué decide el AG | 6 tiempos para toda la red | Tipo de control y tiempos de cada uno de 30 cruces (120 genes) |
| Demanda | Supuesta | Calibrada con conteos reales de 6 cruces del sector |
| Peatones | No | Sí: bloquean giros y su espera entra al costo |

## Resultados

**Calibración.** Con el plan actual, el modelo reproduce en promedio el 89 % del flujo medido en 6 cruces (entre 69 % y 109 % según el cruce), con la punta mañana muy congestionada.

**El plan base es modelado.** De los 89 cruces, 48 tienen su control mapeado en OpenStreetMap y 41 tienen un control supuesto. Los tiempos de los semáforos son calculados (ciclo de 90 seg. con el verde repartido según la demanda del modelo), no los programados por la UOCT. Las mejoras que siguen son respecto de este plan.

**AG robusto a la regla de desbloqueo.** Cuando un auto lleva un tiempo detenido frente a un tramo lleno, el motor lo deja entrar igual; sin esa regla, la red se traba por completo. Como su valor es un supuesto, cada plan se evalúa con desbloqueo rápido (60 seg.) y lento (240 seg.). El AG se corre 3 veces, en dos variantes: cambiando tipo de control y tiempos, o solo tiempos.

**Validación.** 20 escenarios de demanda que el AG no vio, comparación emparejada con el plan base y tres reglas de desbloqueo. Reducción del costo (media e IC 95 %):

| Desbloqueo tras | AG solo tiempos | AG tipo y tiempos |
|---|---|---|
| 60 seg. | 1,2 % (−1,4 a 3,8) | 4,7 % (2,8 a 6,6) |
| 120 seg. (nominal) | 14,2 % (11,3 a 17,2) | 13,2 % (11,1 a 15,2) |
| 240 seg. | 25,6 % (22,2 a 29,0) | 14,3 % (11,0 a 17,6) |

- **El signo de la mejora es robusto; su tamaño depende del supuesto de desbloqueo.** El plan anterior, entrenado solo con 120 seg., mejoraba 7 % con esa regla pero nada con 60 seg.
- **La mayor parte de la ganancia viene de los tiempos.** Cambiar tipos de control (3 semáforos pasan a pare o ceda) solo ayuda con desbloqueo rápido. El AG no propone rotondas nuevas.
- **La regla de desbloqueo pesa mucho en el modelo:** con 120 seg. hay entre 0,56 y 0,64 entradas forzadas por auto.
- **Las corridas del AG no coinciden:** las 6 corridas mejoran entre 3,9 % y 14,2 % con la regla nominal. La tabla muestra la mejor corrida de cada variante, elegida por su costo de entrenamiento.

![Validación](fig_validacion.png)

![Plan propuesto](fig_plan_ag.png)

**Limitaciones.** El plan base es modelado. Los flujos peatonales son supuestos (1.200, 400 y 100 peatones/h según la calle), y la espera peatonal se promedia en toda la red. El resultado depende de la regla de desbloqueo. La búsqueda es corta y varía entre corridas. El costo no incluye construir rotondas ni instalar o retirar semáforos.

## Archivos

| Archivo | Contenido |
|---|---|
| `simulador.html` | Simulador web autocontenido con los dos planes y los indicadores en vivo (datos incluidos, 2,6 MB) |
| `AG_semaforos_Providencia.ipynb` | Notebook autocontenido: motor de simulación, validación, calibración, AG, resultados y simulador visual. Con `CORRER_AG = False` carga las corridas guardadas y corre en unos 3 min; con `True` corre las 6 corridas del AG (alrededor de 1 hora con 2 núcleos) |
| `red.json` | La red ya construida: cruces, tramos, giros, control actual, peatones y tiempos base |
| `red_providencia.py` | Construye `red.json` desde un archivo de OpenStreetMap: `python red_providencia.py map.osm red.json` |
| `resultado_ag.json` | Las 6 corridas del AG (genoma del mejor plan e historia), con los parámetros, semillas y versiones de las librerías usadas |
| `fig_*.png` | Figuras del notebook |

## Fuentes

- Red vial: © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), bajo licencia ODbL.
- Conteos de vehículos livianos (punta mañana, 08:00-09:00): CIS Asociados Consultores en Transporte, *Estudio de Capacidad Vial y Movilidad Urbana en la Comuna de Providencia*, Municipalidad de Providencia (2022), Cuadro 3.1-3.
- Velocidad de referencia en Pedro de Valdivia (menos de 14 km/h en punta): La Tercera (2018), con datos de la UOCT y Waze.
