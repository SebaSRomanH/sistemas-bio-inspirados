# Proyecto final: optimización de semáforos con AG y ABC (Modalidad 2, experimentación)

Sistemas Bio-Inspirados · Israel Leiva, Juan Rojas, Sebastián Román y Alejandro Seguel · Diciembre de 2026

Estudio experimental de dos metaheurísticas, un algoritmo genético (AG) y una colonia artificial de abejas (ABC), que programan
los cruces de una red urbana: tipo de control, ciclo, reparto del verde y desfase. Para cada algoritmo se aplica un diseño OFAT
(un parámetro a la vez, 3 semillas por configuración) y se comparan las mejores soluciones en escenarios de demanda nuevos.

## Contenido

| Archivo | Qué es |
|---|---|
| `Proyecto_final_semaforos_AG_ABC.ipynb` | Notebook completo: motor de simulación, algoritmos, barrido OFAT, análisis, pruebas estadísticas y exportación del simulador |
| `Informe_proyecto_final.pdf` | Informe (7 secciones de la pauta) |
| `simulador.html` | Simulador en tiempo real: plan base, mejor AG y mejor ABC lado a lado, con selector de mapa |
| `plantilla_simulador.html` | Plantilla que usa el notebook para regenerar el simulador |
| `resultados/*.jsonl.gz` | Resultados crudos del barrido (una línea por corrida, con su historia y su validación) |
| `informe/` | Fuentes LaTeX, figuras y scripts del informe |

## Cómo reproducir

1. Abrir el notebook en Google Colab y ejecutar todo.
2. En la celda de configuración elegir el mapa:
   - `MAPA = 'dummy'`: grilla de 2×2 cruces. Corre el barrido completo en alrededor de un minuto; sirve para probar funciones, vistas y formatos.
   - `MAPA = 'minimanhattan'`: grilla de 6×6 del Taller 1.
   - `MAPA = 'providencia'`: barrio real de Providencia (OpenStreetMap, 89 cruces), red de la carpeta `semaforos-providencia/`,
     con la demanda ajustada a flujos informados (Carlos Antúnez ~500 autos/h, Valenzuela Castillo ~200 autos/h, zona de comercio y oficinas).
3. `CORRER_BARRIDO = 'auto'` corre el barrido en el mapa dummy y, en los otros dos, carga los resultados guardados en
   `resultados/`, y además comprueba que una corrida corta del notebook reproduce exactamente la guardada. Con `True` se
   recalcula todo; en Providencia son unas 2 horas con 2 núcleos.

El ciclo de simulación está escrito en C y se compila al ejecutar el notebook (gcc viene en Colab). El notebook verifica que
da exactamente el mismo resultado que la versión en Python.

## Advertencias

- El plan base de Providencia es un plan *modelado*: 41 de los 89 controles son supuestos y los tiempos de los semáforos son calculados.
  Las mejoras son respecto de ese modelo, no del tránsito real.
- El costo no incluye seguridad vial: el optimizador puede cambiar un semáforo por un pare o un ceda el paso en una avenida si eso
  reduce la espera en el modelo. El informe discute esta limitación.
