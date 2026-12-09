# Robot equilibrista: levantar y equilibrar una varilla con un algoritmo genético

Por Sebastián Román, desarrollado con el apoyo de Claude (Anthropic).

Un robot se mueve sobre un riel, solo hacia adelante o hacia atrás. Sobre él hay una varilla que gira libre en torno a un eje y que parte colgando. El robot debe **levantarla** (balancearla como un columpio) y **equilibrarla** a 90°. La variable de control es la **aceleración**, que en un robot real se consigue variando el voltaje del motor. El controlador es una red neuronal de 57 pesos, y esos pesos se buscan con un **algoritmo genético (AG)** que maximiza una función de ganancia G.

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/SebaSRomanH/sistemas-bio-inspirados/blob/main/robot-varilla-ag/GA_robot_varilla.ipynb)

**Simulador web (también en el celular):** [`simulador.html`](simulador.html). Cada pieza de G tiene una perilla de 0 a 1 (en 0 queda apagada), y el AG se reentrena ahí mismo en el navegador. También puedes dar empujones y cambiar el largo de la varilla.

**Informe** (dos versiones, con recuadros de intuición y analogías):
- [Versión conceptual](Informe_varilla_AG_conceptual.pdf): las ideas y las ecuaciones esenciales, explicadas en palabras.
- [Versión teórica](Informe_varilla_AG_teorico.pdf): suma la linealización en la vertical, la derivación del modelo del motor DC y la presión selectiva del torneo.

El código fuente en LaTeX está en [`informe/`](informe/). Para compilar la versión teórica: `pdflatex "\def\TEORICO{}\input{informe_varilla}"`.

## Contenido

1. **La física:** por qué importa la aceleración y no la velocidad (la escoba en la palma de la mano).
2. **Del voltaje a la aceleración:** el motor DC y la fuerza contraelectromotriz, V = (τ·a + v)/K_V.
3. **La función de ganancia G:** altura, premio gaussiano a los 90°, castigo al giro, castigo por alejarse del centro y por chocar.
4. **Controlador neuronal y simulador vectorizado:** toda la población se simula en paralelo.
5. **Algoritmo genético:** torneo, cruce BLX-α, mutación gaussiana decreciente, elitismo y reinicio si no converge.
6. **Entrenamiento en vivo** y **resultados:** ángulo, posición, aceleración pedida y real, y voltaje.
7. **Robustez:** otros ángulos iniciales, empujones y varillas de otro largo.
8. **Ablación de G:** qué pasa al apagar piezas de la función de ganancia (aparece el "molinete").
9. **Animación.**
10. **CoppeliaSim:** la misma red probada en otro motor de física (sección 12).

## Resultados de la ejecución guardada

- Levanta la varilla en 1,1 s y luego la mantiene con un desvío máximo de 0,14°.
- Sin el premio a los 90° ni el castigo al giro, la varilla termina dando vueltas: solo pasa el 41 % del tiempo final cerca de la vertical.
- El AG converge en 4 de cada 6 semillas; por eso el notebook reintenta con otra semilla si G queda bajo 1,6.

## La red en CoppeliaSim (sim-to-sim)

[`coppelia_varilla.py`](coppelia_varilla.py) prueba el controlador entrenado en **CoppeliaSim**, un simulador de robótica con motores de física reales (Bullet, ODE, MuJoCo, Newton, Vortex). Se conecta con la ZeroMQ remote API, arma la escena por código (riel, carro con articulación prismática y varilla con articulación libre) y controla el carro paso a paso con la red y el modelo del motor DC. Al final compara CoppeliaSim con la física del notebook: la diferencia es la brecha de realidad que hay que cerrar antes de llevar el controlador a un robot de verdad.

```bash
pip install coppeliasim-zmqremoteapi-client numpy matplotlib
# con CoppeliaSim 4.6+ abierto:
python coppelia_varilla.py                    # motor de física por defecto
python coppelia_varilla.py --motor mujoco --empujon 6.5 3.0
python coppelia_varilla.py --sin-coppelia     # solo la física del notebook
python coppelia_varilla.py --interactivo      # tiempo real: tú golpeas la varilla y empujas el carro
python coppelia_varilla.py --web              # una mano en CoppeliaSim que mueves desde el navegador
```

**La mano (modo web).** Con `--web` aparece una mano en CoppeliaSim y se abre una página en `http://localhost:8000`. La mano anda **por fuera** del plano del robot sin tocar nada: la ubicas moviendo el mouse (arriba de la varilla, al lado del carro, donde quieras). **Mientras mantienes apretado, la mete** al plano y empuja de verdad el carro o la varilla, con fuerza limitada; al soltar, la saca. La red intenta recuperarse. La mano se mueve sobre tres articulaciones invisibles (a lo largo del riel, vertical y de profundidad); en este modo el motor del carro tiene una fuerza realista (60 N) para que la mano (100 N) pueda empujarlo.

**Modo interactivo.** Con `--interactivo` la simulación corre en tiempo real y sin fin, y la perturbas con el teclado (con la ventana de la terminal activa, mirando CoppeliaSim al lado): `J`/`L` golpean la varilla hacia la izquierda o la derecha, `A`/`D` empujan el carro, `R` reinicia con la varilla colgando, espacio pausa y `Q` sale. Un golpe suave la red lo corrige en el acto; con dos golpes seguidos la varilla cae y la red la vuelve a levantar desde abajo.

Los pesos de la red entrenada están en [`pesos_varilla.json`](pesos_varilla.json). Con `--sin-coppelia` el script reproduce el resultado del notebook (G = 1,738).

## Uso

Ejecuta todo en orden en Colab. El entrenamiento tarda cerca de un minuto y la ablación, otro minuto. Solo usa NumPy y Matplotlib.
