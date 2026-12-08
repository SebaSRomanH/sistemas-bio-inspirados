# ¿Puede un algoritmo genético replicar mi voz?

Por Sebastián Román, desarrollado con el apoyo de Claude (Anthropic).

Se graban tus cinco vocales **desde el mismo Colab** (micrófono del navegador) y un **algoritmo genético (AG)** ajusta los 17 parámetros de un sintetizador físico de voz, el modelo fuente-filtro, hasta que suene lo más parecido posible a ti. No hay red neuronal ni muestras pegadas: el AG tiene que descubrir el tono, la forma del pulso glotal y las resonancias (formantes) de tu tracto vocal.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/voz-genetico/GA_replicar_voz.ipynb)

**Informe** (dos versiones, con recuadros de intuición y analogías):
- [Versión conceptual](Informe_voz_AG_conceptual.pdf): las ideas y las ecuaciones esenciales, explicadas en palabras.
- [Versión teórica](Informe_voz_AG_teorico.pdf): suma los polos de los resonadores, la identificabilidad de los parámetros, la comparación formal con LPC, la normalización del ruido de fricción y cómo evitar clics con filtros que cambian en el tiempo.

Ambas versiones incluyen la sección "De vocales a frases": la rama paralela de fricción, la estructura de las oclusivas y la coarticulación.

El código fuente en LaTeX está en [`informe/`](informe/). Para compilar la versión teórica: `pdflatex "\def\TEORICO{}\input{informe_voz}"`.

## Contenido

1. **Grabación** de las vocales a, e, i, o, u con cuenta regresiva (o subir archivos, o usar una voz de ejemplo).
2. **Modelo fuente-filtro:** la trompeta como analogía.
3. **El sintetizador:** pulso glotal KLGLOTT88, cinco formantes, radiación de los labios y piso de ruido.
4. **Aptitud:** diferencia de espectro mel promedio más error de tono; formantes por LPC como referencia independiente.
5. **Algoritmo genético** con evolución en vivo por vocal.
6. **Resultados:** escuchar original frente a sintético, espectros, triángulo vocálico.
7. **AG frente a ABC** con el mismo presupuesto.
8. **De vocales a frases:** rama paralela de ruido de fricción (como el sintetizador de Klatt) y amplitudes AV, AF y AH con transiciones rápidas para fricativas ("s", "f", "j") y oclusivas ("p", "t", "k"). `sintetizar_secuencia` acepta texto en español, aplica las reglas de la ortografía (c/z/qu, g/j/gu, ll, ch, rr, "h" muda) y usa las tildes como acento. Tus vocales cantadas y las frases de `FRASES` se descargan en WAV.
9. **Validación** con una voz de parámetros conocidos.

## Resultados de la ejecución guardada (voz de ejemplo)

- Formantes F1–F3 recuperados con un error medio de 0,5 %, frente a 4,4 % de LPC.
- Con el mismo número de evaluaciones, el AG termina con un costo de 0,41 y ABC con 0,58.

Las salidas guardadas en el notebook corresponden a la voz de ejemplo; al ejecutarlo en Colab con tu micrófono se reemplazan por las tuyas.

## Uso

Ejecuta en orden en Colab y acepta el permiso del micrófono. Sostén cada vocal de forma pareja, en el mismo tono. Cada vocal tarda unos 20 s en evolucionar.

**Nota ética:** el experimento está pensado para tu propia voz. Para usar la de otra persona, pide su consentimiento explícito.
