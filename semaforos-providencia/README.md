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

**AG.** Plan base y plan del AG, comparados en 6 escenarios de demanda que el AG no vio:

| Plan | Costo | Espera por auto | Espera por peatón | Autos sin terminar |
|---|---|---|---|---|
| Actual (plan base) | 444 | 279 seg. | 24,1 seg. | 436 |
| Algoritmo genético | 409 | 261 seg. | 25,5 seg. | 368 |

El AG baja el costo medio un 8 %, con mejoras de entre 1 % y 12 % según el escenario. La mayor parte de la ganancia viene de ajustar ciclos, repartos y desfases. Además reemplaza 5 semáforos de calles transversales con poco tránsito por pare o ceda, y no propone rotondas nuevas.

![Validación](fig_validacion.png)

![Plan propuesto](fig_plan_ag.png)

**Limitaciones.** Los flujos peatonales son supuestos (1.200, 400 y 100 peatones/h según la calle), y la espera peatonal se promedia en toda la red. El borde norte (Avenida Providencia y Nueva Providencia) tiene tramos muy cortos y depende de una regla de desbloqueo. El costo no incluye construir rotondas ni instalar o retirar semáforos.

## Archivos

| Archivo | Contenido |
|---|---|
| `simulador.html` | Simulador web autocontenido con los dos planes y los indicadores en vivo (datos incluidos, 2,6 MB) |
| `AG_semaforos_Providencia.ipynb` | Notebook autocontenido: motor de simulación, validación, calibración, AG, resultados y simulador visual. Con `CORRER_AG = False` carga el plan guardado y corre en menos de 1 min; con `True` corre el AG completo (unos 10 min con 2 núcleos) |
| `red.json` | La red ya construida: cruces, tramos, giros, control actual, peatones y tiempos base |
| `red_providencia.py` | Construye `red.json` desde un archivo de OpenStreetMap: `python red_providencia.py map.osm red.json` |
| `resultado_ag.json` | Mejor plan encontrado (genoma), historia de la evolución y validación |
| `fig_*.png` | Figuras del notebook |

## Fuentes

- Red vial: © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), bajo licencia ODbL.
- Conteos de vehículos livianos (punta mañana, 08:00-09:00): CIS Asociados Consultores en Transporte, *Estudio de Capacidad Vial y Movilidad Urbana en la Comuna de Providencia*, Municipalidad de Providencia (2022), Cuadro 3.1-3.
- Velocidad de referencia en Pedro de Valdivia (menos de 14 km/h en punta): La Tercera (2018), con datos de la UOCT y Waze.
