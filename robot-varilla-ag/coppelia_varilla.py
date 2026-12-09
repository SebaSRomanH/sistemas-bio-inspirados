"""Robot equilibrista en CoppeliaSim: la red entrenada con el AG controla un carro y una varilla simulados por CoppeliaSim.

Prueba "sim-to-sim": el controlador se entrenó con la física del notebook (GA_robot_varilla.ipynb) y aquí se prueba
en un motor de física distinto (Bullet, ODE, MuJoCo, Newton o Vortex, según CoppeliaSim). La diferencia entre ambos
resultados es la "brecha de realidad" en miniatura.

Requisitos
    - CoppeliaSim 4.6 o posterior, abierto (la ZeroMQ remote API viene activada por defecto, puerto 23000).
    - pip install coppeliasim-zmqremoteapi-client numpy matplotlib
    - pesos_varilla.json (lo genera el notebook al entrenar; también está en el repo).

Uso
    python coppelia_varilla.py                         # CoppeliaSim con su motor de física por defecto
    python coppelia_varilla.py --motor mujoco          # otro motor: bullet, ode, newton, mujoco, vortex
    python coppelia_varilla.py --empujon 6.5 3.0       # golpe a la varilla a los 6,5 s (+3 rad/s)
    python coppelia_varilla.py --largo 0.8             # varilla de otro largo (la red se entrenó con 0,6 m)
    python coppelia_varilla.py --sin-coppelia          # solo la física del notebook (para probar sin CoppeliaSim)
    python coppelia_varilla.py --interactivo           # en tiempo real: golpea la varilla y empuja el carro con el teclado
    python coppelia_varilla.py --web                   # una mano en CoppeliaSim que mueves desde una página web

Al terminar guarda varilla_coppelia.csv y varilla_coppelia.png: CoppeliaSim contra la física del notebook.

Modo interactivo (con la ventana de la terminal activa, mirando CoppeliaSim al lado):
    J / L   golpe a la varilla hacia la izquierda / derecha
    A / D   empujón al carro hacia la izquierda / derecha
    R       reiniciar con la varilla colgando
    espacio pausa          Q   salir

Modo web (--web): aparece una mano en CoppeliaSim y se abre http://localhost:8000. La mano anda por fuera del plano del
robot sin tocar nada: la ubicas moviendo el mouse, y mientras mantienes apretado entra al plano y empuja de verdad el carro
o la varilla. Al soltar, sale. La red intenta recuperarse.
"""
import argparse, csv, json, math, os, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np

# ------------------------------------------------------------------ parámetros (los mismos del notebook)
G_ACC = 9.81            # gravedad (m/s²)
B_EJE = 0.05            # roce en el eje de la varilla (1/s), solo en la física del notebook
DT = 0.01               # paso de control y de simulación (s)
SIGMA = math.radians(12)
W_VERT, W_GIRO, W_CENTRO, PEN_CHOQUE = 1.0, 0.01, 0.05, 2.0
ALTURA_RIEL = 1.0       # altura del riel en la escena (m)
GOLPE_VARILLA = 1.5     # modo interactivo: cambio de velocidad angular de cada golpe a la varilla (rad/s)
EMPUJON_CARRO = 0.4     # modo interactivo: cambio de velocidad de cada empujón al carro (m/s)
# modo web: la mano
Y_MANO = 0.06           # adentro, la mano está en el plano y = 0,06 m: alcanza al carro (|y| < 0,07) y a la varilla (y = 0,10)
Y_FUERA = 0.42          # afuera, la mano está en y = 0,42 m: no toca nada y se puede ubicar en cualquier parte
MANO_REPOSO = (-1.25, 1.45)   # dónde espera la mano (x, z), lejos del robot
FUERZA_MANO = 100.0     # fuerza máxima de cada articulación de la mano (N)
FUERZA_MOTOR_MANO = 60.0      # con la mano, el motor del carro tiene una fuerza realista para que se le pueda empujar (N)
VEL_MANO = 2.5          # rapidez máxima de la mano (m/s)
GANANCIA_MANO = 8.0     # la mano va hacia el punto pedido con velocidad = ganancia x distancia (1/s)
SEPARACION = 0.10       # la varilla cuelga al costado del carro (m), para que no lo atraviese


# ------------------------------------------------------------------ red neuronal (igual que red() del notebook)
class Red:
    def __init__(self, ruta):
        d = json.load(open(ruta))
        self.P = np.array(d['pesos'], float)
        self.h = d['ocultas']
        for k in ('L', 'A_MAX', 'V_MAX', 'K_V', 'TAU_M', 'X_LIM'):
            setattr(self, k, d[k])
        n, h = 5, self.h
        self.W1 = self.P[:n * h].reshape(n, h); self.b1 = self.P[n * h:n * h + h]
        self.W2 = self.P[n * h + h:-1]; self.b2 = self.P[-1]

    def accion(self, th, w, x, v):
        """Estado -> aceleración pedida (m/s²)."""
        s = np.array([math.sin(th), math.cos(th), w / 10, x / self.X_LIM, v / 3])
        return self.A_MAX * math.tanh(float(np.tanh(s @ self.W1 + self.b1) @ self.W2 + self.b2))

    def motor(self, a_ref, v):
        """Motor DC: voltaje necesario (saturado en la batería) y aceleración real que entrega."""
        V = float(np.clip((self.TAU_M * a_ref + v) / self.K_V, -self.V_MAX, self.V_MAX))
        return V, (self.K_V * V - v) / self.TAU_M


# ------------------------------------------------------------------ física del notebook (referencia)
def y_objetivo(dentro, pos, objetivo, y):
    """Profundidad pedida para la mano. Entra al plano solo cuando ya llegó por fuera al punto pedido
    (así no arrastra nada en el camino); una vez adentro, se queda adentro mientras se mantenga apretado."""
    afuera = y > (Y_MANO + Y_FUERA) / 2
    cerca = math.hypot(objetivo[0] - pos[0], objetivo[1] - pos[1]) < 0.04
    return Y_MANO if dentro and (not afuera or cerca) else Y_FUERA


class FisicaPropia:
    nombre = 'física del notebook'

    def __init__(self, L, th0):
        self.L, self.th, self.w, self.x, self.v = L, th0, 0.0, 0.0, 0.0
        self.mano, self.objetivo, self.y_mano, self.dentro = list(MANO_REPOSO), list(MANO_REPOSO), Y_FUERA, False

    def estado(self):
        return self.th, self.w, self.x, self.v

    def empujar(self, dw):
        self.w += dw

    def empujar_carro(self, dv):
        self.v += dv

    def reiniciar(self, th0):
        self.th, self.w, self.x, self.v = th0, 0.0, 0.0, 0.0
        self.mano, self.objetivo, self.y_mano, self.dentro = list(MANO_REPOSO), list(MANO_REPOSO), Y_FUERA, False

    # mano sin contacto: solo para probar la página web sin CoppeliaSim
    def mover_mano(self, x, z, dentro=False):
        self.objetivo, self.dentro = [x, z], dentro

    def pos_mano(self):
        return self.mano[0], self.mano[1], self.y_mano

    def paso(self, a):
        for i in (0, 1):
            self.mano[i] += float(np.clip(GANANCIA_MANO * (self.objetivo[i] - self.mano[i]), -VEL_MANO, VEL_MANO)) * DT
        ty = y_objetivo(self.dentro, self.mano, self.objetivo, self.y_mano)
        self.y_mano += float(np.clip(GANANCIA_MANO * (ty - self.y_mano), -VEL_MANO, VEL_MANO)) * DT
        alfa = 1.5 / self.L * (-G_ACC * math.cos(self.th) + a * math.sin(self.th)) - B_EJE * self.w
        self.v += a * DT; self.x += self.v * DT; self.w += alfa * DT; self.th += self.w * DT

    def cerrar(self):
        pass


# ------------------------------------------------------------------ CoppeliaSim
class FisicaCoppelia:
    """Arma la escena por código y la simula paso a paso (modo stepping de la ZeroMQ remote API).

    Jerarquía dinámica: riel (estático) -> articulación prismática (control de velocidad) -> carro
                        -> articulación de giro (libre) -> varilla.
    El ángulo de la varilla se mide como en el notebook: desde el eje +X del riel, positivo hacia arriba;
    -90° es colgando y +90° es vertical.
    """

    def __init__(self, L, th0, host='localhost', port=23000, motor=None, guardar_escena=None, mano=False):
        from coppeliasim_zmqremoteapi_client import RemoteAPIClient
        self.cliente = RemoteAPIClient(host=host, port=port)
        sim = self.sim = self.cliente.require('sim')
        self.L = L
        if sim.getSimulationState() != sim.simulation_stopped:
            sim.stopSimulation()
            while sim.getSimulationState() != sim.simulation_stopped:
                time.sleep(0.05)
        previo = sim.getObject('/VarillaRiel', {'noError': True})      # borra la escena de una corrida anterior
        if previo != -1:
            sim.removeObjects(sim.getObjectsInTree(previo))
        if motor:
            motores = dict(bullet=sim.physics_bullet, ode=sim.physics_ode, vortex=sim.physics_vortex,
                           newton=sim.physics_newton, mujoco=sim.physics_mujoco)
            sim.setInt32Param(sim.intparam_dynamic_engine, motores[motor])
        sim.setFloatParam(sim.floatparam_simulation_time_step, DT)
        self.nombre = f"CoppeliaSim ({motor or 'motor por defecto'})"
        self._v, self._dv = 0.0, 0.0
        self.con_mano, self.objetivo, self.dentro = mano, list(MANO_REPOSO), False
        self._mano = (*MANO_REPOSO, Y_FUERA)

        def caja(tam, pos, color, estatica, densidad, alias):
            h = sim.createPrimitiveShape(sim.primitiveshape_cuboid, tam, 0)
            sim.setObjectPosition(h, pos, sim.handle_world)
            sim.setObjectInt32Param(h, sim.shapeintparam_static, 1 if estatica else 0)
            sim.setObjectInt32Param(h, sim.shapeintparam_respondable, 0)   # no choca con nada; solo la unen las articulaciones
            if not estatica:
                sim.computeMassAndInertia(h, densidad)
            sim.setShapeColor(h, None, sim.colorcomponent_ambient_diffuse, color)
            sim.setObjectAlias(h, alias)
            return h

        z = ALTURA_RIEL
        self.riel = caja([3.4, 0.04, 0.03], [0, 0, z - 0.06], [0.45, 0.45, 0.5], True, 0, 'VarillaRiel')
        self.prism = sim.createJoint(sim.joint_prismatic, sim.jointmode_dynamic, 0, [0.05, 0.02])
        sim.setObjectAlias(self.prism, 'Riel_prismatica')
        sim.setObjectPosition(self.prism, [0, 0, z], sim.handle_world)
        sim.setObjectOrientation(self.prism, [0, math.pi / 2, 0], sim.handle_world)   # su eje z apunta a +X del mundo
        self.carro = caja([0.20, 0.14, 0.08], [0, 0, z], [0.36, 0.66, 0.91], False, 500, 'Carro')
        self.giro = sim.createJoint(sim.joint_revolute, sim.jointmode_dynamic, 0, [0.05, 0.02])
        sim.setObjectAlias(self.giro, 'Eje_varilla')
        sim.setObjectPosition(self.giro, [0, SEPARACION, z], sim.handle_world)
        sim.setObjectOrientation(self.giro, [math.pi / 2, 0, 0], sim.handle_world)    # eje de giro paralelo a Y
        # varilla: su eje largo (z local) apunta del eje a la punta, con el ángulo inicial th0
        cx, cz = math.cos(th0), math.sin(th0)
        self.varilla = caja([0.02, 0.02, L], [L / 2 * cx, SEPARACION, z + L / 2 * cz], [0.95, 0.65, 0.25], False, 400, 'Varilla')
        sim.setObjectOrientation(self.varilla, [0, math.atan2(cx, cz), 0], sim.handle_world)

        sim.setObjectParent(self.prism, self.riel, True)
        sim.setObjectParent(self.carro, self.prism, True)
        sim.setObjectParent(self.giro, self.carro, True)
        sim.setObjectParent(self.varilla, self.giro, True)

        sim.setObjectInt32Param(self.prism, sim.jointintparam_dynctrlmode, sim.jointdynctrl_velocity)
        sim.setJointTargetForce(self.prism, 2000.0)                    # el motor del carro impone la aceleración
        sim.setJointInterval(self.prism, False, [-1.6, 3.2])          # topes al final del riel
        sim.setObjectInt32Param(self.giro, sim.jointintparam_dynctrlmode, sim.jointdynctrl_free)
        if mano:
            self._crear_mano(caja)
        if guardar_escena:
            sim.saveScene(os.path.abspath(guardar_escena))

        sim.setStepping(True)
        sim.startSimulation()

    def _crear_mano(self, caja):
        """Una mano (palma y dedos) sobre tres articulaciones invisibles en control de velocidad y con fuerza limitada:
        a lo largo del riel (X), vertical (Z) y de profundidad (Y), para meterla al plano del robot o sacarla.
        Choca con el carro y la varilla."""
        sim, z, y = self.sim, ALTURA_RIEL, Y_MANO
        for h in (self.carro, self.varilla):                           # ahora el carro y la varilla sí chocan
            sim.setObjectInt32Param(h, sim.shapeintparam_respondable, 1)
        sim.setJointTargetForce(self.prism, FUERZA_MOTOR_MANO)
        base = caja([0.01, 0.01, 0.01], [0, y, z], [0.1, 0.1, 0.1], True, 0, 'Mano_base')
        jx = sim.createJoint(sim.joint_prismatic, sim.jointmode_dynamic, 0, [0.03, 0.01])
        sim.setObjectPosition(jx, [0, y, z], sim.handle_world)
        sim.setObjectOrientation(jx, [0, math.pi / 2, 0], sim.handle_world)       # desliza en X
        eslabon = caja([0.04, 0.04, 0.04], [0, y, z], [0.1, 0.1, 0.1], False, 1500, 'Mano_eslabon')
        jz = sim.createJoint(sim.joint_prismatic, sim.jointmode_dynamic, 0, [0.03, 0.01])
        sim.setObjectPosition(jz, [0, y, z], sim.handle_world)
        sim.setObjectOrientation(jz, [0, 0, 0], sim.handle_world)                  # desliza en Z
        eslabon2 = caja([0.04, 0.04, 0.04], [0, y, z], [0.1, 0.1, 0.1], False, 1500, 'Mano_eslabon2')
        jy = sim.createJoint(sim.joint_prismatic, sim.jointmode_dynamic, 0, [0.03, 0.01])
        sim.setObjectPosition(jy, [0, y, z], sim.handle_world)
        sim.setObjectOrientation(jy, [-math.pi / 2, 0, 0], sim.handle_world)       # desliza en Y (meter y sacar)
        piel = [0.93, 0.76, 0.62]
        partes = [caja([0.035, 0.11, 0.11], [0, y, z], piel, False, 400, 'Palma')]
        for dy, largo in ((-0.04, 0.065), (-0.013, 0.075), (0.014, 0.07), (0.041, 0.055)):
            partes.append(caja([0.03, 0.022, largo], [0, y + dy, z + 0.055 + largo / 2], piel, False, 400, 'Dedo'))
        partes.append(caja([0.03, 0.05, 0.022], [0, y + 0.075, z - 0.005], piel, False, 400, 'Pulgar'))
        self.mano = sim.groupShapes(partes, False)
        sim.setObjectAlias(self.mano, 'Mano')
        sim.setObjectInt32Param(self.mano, sim.shapeintparam_static, 0)
        sim.setObjectInt32Param(self.mano, sim.shapeintparam_respondable, 1)
        sim.computeMassAndInertia(self.mano, 400)
        for h in (eslabon, eslabon2, base):
            sim.setObjectInt32Param(h, sim.objintparam_visibility_layer, 0)          # piezas invisibles
        sim.setObjectParent(jx, base, True); sim.setObjectParent(eslabon, jx, True)
        sim.setObjectParent(jz, eslabon, True); sim.setObjectParent(eslabon2, jz, True)
        sim.setObjectParent(jy, eslabon2, True); sim.setObjectParent(self.mano, jy, True)
        sim.setObjectParent(base, self.riel, True)
        for j in (jx, jz, jy):
            sim.setObjectInt32Param(j, sim.jointintparam_dynctrlmode, sim.jointdynctrl_velocity)
            sim.setJointTargetForce(j, FUERZA_MANO)
        sim.setJointInterval(jx, False, [-1.8, 3.6])
        sim.setJointInterval(jz, False, [-0.75, 1.55])
        sim.setJointInterval(jy, False, [0.0, Y_FUERA - Y_MANO + 0.05])
        sim.setJointPosition(jx, MANO_REPOSO[0])                          # parte en reposo, afuera y lejos del robot
        sim.setJointPosition(jz, MANO_REPOSO[1] - z)
        sim.setJointPosition(jy, Y_FUERA - Y_MANO)
        self.jx, self.jz, self.jy = jx, jz, jy

    def mover_mano(self, x, z, dentro=False):
        self.objetivo, self.dentro = [x, z], dentro

    def pos_mano(self):
        return self._mano

    def _guiar_mano(self):
        """La mano va hacia el punto pedido: velocidad = ganancia x distancia, con un tope. Entra al plano del robot
        solo cuando ya llegó por fuera al punto pedido."""
        sim = self.sim
        px, pz, py = sim.getJointPosition(self.jx), sim.getJointPosition(self.jz), sim.getJointPosition(self.jy)
        pos = (px, ALTURA_RIEL + pz)
        y = Y_MANO + py
        self._mano = (pos[0], pos[1], y)
        ty = y_objetivo(self.dentro, pos, self.objetivo, y)
        v = lambda err: float(np.clip(GANANCIA_MANO * err, -VEL_MANO, VEL_MANO))
        sim.setJointTargetVelocity(self.jx, v(self.objetivo[0] - pos[0]))
        sim.setJointTargetVelocity(self.jz, v(self.objetivo[1] - pos[1]))
        sim.setJointTargetVelocity(self.jy, v(ty - y))

    def estado(self):
        sim = self.sim
        p = sim.getObjectPosition(self.giro, sim.handle_world)
        c = sim.getObjectPosition(self.varilla, sim.handle_world)
        th = math.atan2(c[2] - p[2], c[0] - p[0])
        _, ang = sim.getObjectVelocity(self.varilla, sim.handle_world)
        w = -ang[1]                         # el ángulo crece de +X hacia +Z, es decir, girando en torno a -Y
        x = sim.getObjectPosition(self.carro, sim.handle_world)[0]
        lin, _ = sim.getObjectVelocity(self.carro, sim.handle_world)
        self._v = lin[0]
        return th, w, x, lin[0]

    def empujar(self, dw):
        """Golpe a la varilla: un torque durante un paso que cambia su velocidad angular en dw."""
        m = self.sim.getShapeMass(self.varilla)
        torque_y = -(m * self.L ** 2 / 3) * dw / DT
        self.sim.addForceAndTorque(self.varilla, None, [0, torque_y, 0])

    def empujar_carro(self, dv):
        """Empujón al carro: en el próximo paso su velocidad salta en dv, y la red tiene que corregir."""
        self._dv += dv

    def reiniciar(self, th0):
        """Detener y volver a partir: CoppeliaSim restaura la escena inicial (varilla colgando, carro al centro)."""
        sim = self.sim
        sim.stopSimulation()
        while sim.getSimulationState() != sim.simulation_stopped:
            time.sleep(0.02)
        sim.setStepping(True)
        sim.startSimulation()
        self._dv = 0.0
        self.objetivo, self.dentro, self._mano = list(MANO_REPOSO), False, (*MANO_REPOSO, Y_FUERA)

    def paso(self, a):
        # el motor lleva al carro a la velocidad del próximo paso (más el empujón, si lo hay)
        self.sim.setJointTargetVelocity(self.prism, self._v + a * DT + self._dv)
        self._dv = 0.0
        if self.con_mano:
            self._guiar_mano()
        self.sim.step()

    def cerrar(self):
        self.sim.stopSimulation()
        self.sim.setStepping(False)


# ------------------------------------------------------------------ un episodio (mismo cálculo de G que el notebook)
def desvio(th):
    return (th - math.pi / 2 + math.pi) % (2 * math.pi) - math.pi


def correr(fisica, red, T, empujon=None):
    filas, G, k_emp = [], 0.0, (int(empujon[0] / DT) if empujon else None)
    for k in range(int(T / DT)):
        th, w, x, v = fisica.estado()
        a_ref = red.accion(th, w, x, v)
        V, a = red.motor(a_ref, v)
        if k == k_emp:
            fisica.empujar(empujon[1])
        fisica.paso(a)
        th, w, x, v = fisica.estado()
        r = (1 + math.sin(th)) / 2 + W_VERT * math.exp(-(desvio(th) / SIGMA) ** 2) - W_GIRO * w ** 2 - W_CENTRO * (x / red.X_LIM) ** 2
        G += r * DT / T
        filas.append(((k + 1) * DT, th, w, x, v, a_ref, a, V))
        if abs(x) > red.X_LIM:
            G -= PEN_CHOQUE * (1 - (k + 1) * DT / T)
            print(f'  choque con el final del riel a los {(k + 1) * DT:.2f} s')
            break
    return G, np.array(filas)


class Teclado:
    """Lee teclas sin bloquear (Windows, Mac y Linux)."""

    def __init__(self):
        self.win = os.name == 'nt'
        if self.win:
            import msvcrt
            self.msvcrt = msvcrt
        else:
            import termios, tty
            self.termios, self.fd = termios, sys.stdin.fileno()
            self.viejo = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)

    def leer(self):
        teclas = []
        if self.win:
            while self.msvcrt.kbhit():
                c = self.msvcrt.getwch()
                if c in ('\x00', '\xe0'):          # teclas especiales (flechas): se descarta el segundo código
                    self.msvcrt.getwch(); continue
                teclas.append(c.lower())
        else:
            import select
            while select.select([sys.stdin], [], [], 0)[0]:
                teclas.append(sys.stdin.read(1).lower())
        return teclas

    def cerrar(self):
        if not self.win:
            self.termios.tcsetattr(self.fd, self.termios.TCSADRAIN, self.viejo)


def interactivo(fisica, red, th0, teclado=None, max_pasos=None):
    """Simulación en tiempo real y sin fin: golpes a la varilla y empujones al carro con el teclado."""
    print('\nModo interactivo (deja activa esta ventana y mira CoppeliaSim):')
    print('  J / L  golpe a la varilla   A / D  empujón al carro   R  reiniciar   espacio  pausa   Q  salir\n')
    teclado = teclado or Teclado()
    k, pausa, inicio = 0, False, time.perf_counter()
    try:
        while max_pasos is None or k < max_pasos:
            for c in teclado.leer():
                if c == 'q':
                    print('\nFin.'); return
                elif c == ' ':
                    pausa = not pausa; print('\n' + ('pausa' if pausa else 'sigue'))
                    inicio = time.perf_counter() - k * DT
                elif c == 'j':
                    fisica.empujar(+GOLPE_VARILLA); print('\n<- golpe a la varilla')
                elif c == 'l':
                    fisica.empujar(-GOLPE_VARILLA); print('\ngolpe a la varilla ->')
                elif c == 'a':
                    fisica.empujar_carro(-EMPUJON_CARRO); print('\n<- empujón al carro')
                elif c == 'd':
                    fisica.empujar_carro(+EMPUJON_CARRO); print('\nempujón al carro ->')
                elif c == 'r':
                    fisica.reiniciar(th0); print('\nreinicio')
                    k, inicio = 0, time.perf_counter()
            if pausa:
                time.sleep(0.05); continue
            th, w, x, v = fisica.estado()
            a_ref = red.accion(th, w, x, v)
            V, a = red.motor(a_ref, v)
            fisica.paso(a)
            k += 1
            if abs(x) > red.X_LIM:
                print('\n¡Choque con el final del riel! Reinicio.')
                fisica.reiniciar(th0); k, inicio = 0, time.perf_counter(); continue
            if k % 10 == 0:
                print(f'\r  t {k * DT:6.1f} s | desvío de la vertical {math.degrees(desvio(th)):7.1f}° | '
                      f'carro {x:+.2f} m | voltaje {V:+5.1f} V   ', end='', flush=True)
            espera = inicio + k * DT - time.perf_counter()       # ir al ritmo del reloj real
            if espera > 0:
                time.sleep(espera)
    finally:
        teclado.cerrar()


PAGINA = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>La mano: empuja el robot en CoppeliaSim</title>
<style>
  body { margin:0; background:#111418; color:#e6e6e6; font:14px system-ui, sans-serif; }
  main { max-width:900px; margin:0 auto; padding:14px; }
  h1 { font-size:18px; margin:0 0 4px; } p { color:#8a8f98; margin:0 0 10px; }
  canvas { width:100%; aspect-ratio: 2.25; display:block; background:#0b0e11; border:1px solid #2a313a; border-radius:10px;
           touch-action:none; cursor:grab; }
  canvas:active { cursor:grabbing; }
  .barra { display:flex; gap:10px; align-items:center; flex-wrap:wrap; margin-top:10px; }
  button { background:#232a33; color:#e6e6e6; border:1px solid #2a313a; border-radius:8px; padding:8px 14px; font:inherit; cursor:pointer; }
  button:hover { border-color:#5DA9E9; }
  .dato { color:#8a8f98; font-variant-numeric:tabular-nums; } .dato b { color:#e6e6e6; font-weight:600; }
</style></head><body><main>
<h1>Empuja el robot con la mano</h1>
<p>Mueve el mouse para ubicar la mano: anda <b>por fuera</b> y no toca nada. <b>Mantén apretado</b> para meterla y empujar
el carro o la varilla; suelta para sacarla. En el celular: toca, mantén y arrastra. La red intenta recuperarse.</p>
<canvas id="c" width="1800" height="800"></canvas>
<div class="barra">
  <button id="retirar">Retirar mano</button><button id="reiniciar">Reiniciar</button><button id="pausa">Pausa</button>
  <span class="dato">t <b id="t">0,0</b> s</span><span class="dato">desvío <b id="dev">0</b>°</span>
  <span class="dato">carro <b id="x">0,00</b> m</span><span class="dato">voltaje <b id="v">0,0</b> V</span>
</div>
</main><script>
const cv = document.getElementById('c'), g = cv.getContext('2d');
const X0 = -1.85, X1 = 1.85, Z0 = 0.2, Z1 = 1.85;
const W = cv.width, H = cv.height, esc = Math.min(W / (X1 - X0), H / (Z1 - Z0));
const px = x => W / 2 + x * esc, pz = z => H - (z - Z0) * esc - (H - (Z1 - Z0) * esc) / 2;
const mundo = (ev) => { const r = cv.getBoundingClientRect(), sx = (ev.clientX - r.left) * W / r.width, sy = (ev.clientY - r.top) * H / r.height;
  const off = (H - (Z1 - Z0) * esc) / 2; return [(sx - W / 2) / esc, Z0 + (H - off - sy) / esc]; };
let E = null, puntero = null, apretado = false, ultimoEnvio = 0;
const enviar = (ruta, datos) => fetch(ruta, { method: 'POST', body: JSON.stringify(datos || {}) });
function mandar(forzar) { if (!puntero) return; const ahora = performance.now();
  if (forzar || ahora - ultimoEnvio > 33) { ultimoEnvio = ahora; enviar('/mano', { x: puntero[0], z: puntero[1], dentro: apretado }); } }
cv.addEventListener('pointermove', ev => { puntero = mundo(ev); mandar(false); });
cv.addEventListener('pointerdown', ev => { cv.setPointerCapture(ev.pointerId); puntero = mundo(ev); apretado = true; mandar(true); });
const soltar = () => { apretado = false; mandar(true); };
cv.addEventListener('pointerup', soltar); cv.addEventListener('pointercancel', soltar);
document.getElementById('retirar').onclick = () => enviar('/orden', { orden: 'retirar' });
document.getElementById('reiniciar').onclick = () => enviar('/orden', { orden: 'reiniciar' });
document.getElementById('pausa').onclick = () => enviar('/orden', { orden: 'pausa' });
function dibujarMano(x, z, a, contorno) {
  g.save(); g.translate(px(x), pz(z)); g.scale(esc, -esc); g.globalAlpha = a;
  g.fillStyle = contorno ? 'rgba(0,0,0,0)' : '#eec29e'; g.strokeStyle = contorno ? '#eec29e' : '#b98a66'; g.lineWidth = contorno ? 0.006 : 0.004;
  if (contorno) g.setLineDash([0.012, 0.01]);
  const caja = (cx, cz, w, h) => { g.beginPath(); g.roundRect(cx - w / 2, cz - h / 2, w, h, 0.008); g.fill(); g.stroke(); };
  caja(0, 0, 0.11, 0.11);
  [[-0.04, 0.065], [-0.013, 0.075], [0.014, 0.07], [0.041, 0.055]].forEach(([dy, l]) => caja(dy, 0.055 + l / 2, 0.022, l));
  caja(0.075, -0.005, 0.05, 0.022); g.restore();
}
function dibujar() {
  g.clearRect(0, 0, W, H);
  if (!E) { g.fillStyle = '#8a8f98'; g.font = '32px system-ui'; g.fillText('Conectando con la simulación...', 40, 60); return; }
  g.strokeStyle = '#3a4048'; g.lineWidth = 10; g.beginPath(); g.moveTo(px(-E.xlim - 0.1), pz(E.altura - 0.06)); g.lineTo(px(E.xlim + 0.1), pz(E.altura - 0.06)); g.stroke();
  g.fillStyle = '#E8615A'; [-E.xlim, E.xlim].forEach(x => g.fillRect(px(x) - 4, pz(E.altura) - 30, 8, 50));
  const cx = px(E.x), cz = pz(E.altura);
  g.fillStyle = '#5DA9E9'; g.fillRect(cx - 0.10 * esc, cz - 0.04 * esc, 0.20 * esc, 0.08 * esc);
  g.strokeStyle = '#F2A541'; g.lineWidth = 0.022 * esc; g.lineCap = 'round'; g.beginPath(); g.moveTo(cx, cz);
  g.lineTo(px(E.x + E.L * Math.cos(E.th)), pz(E.altura + E.L * Math.sin(E.th))); g.stroke();
  g.fillStyle = '#e6e6e6'; g.beginPath(); g.arc(cx, cz, 7, 0, 7); g.fill();
  if (puntero) dibujarMano(puntero[0], puntero[1], 0.35, true);
  const adentro = E.dentro > 0.5;
  dibujarMano(E.mano[0], E.mano[1], 0.3 + 0.7 * E.dentro, false);
  g.fillStyle = adentro ? '#9BD17A' : '#8a8f98'; g.font = '28px system-ui';
  g.fillText(adentro ? 'mano adentro: empujando' : 'mano afuera: no toca nada', px(E.mano[0]) - 120, pz(E.mano[1]) - 0.17 * esc);
  if (E.pausa) { g.fillStyle = '#e6e6e6'; g.font = '40px system-ui'; g.fillText('Pausa', 40, 70); }
  const f = (v, d) => v.toFixed(d).replace('.', ',');
  document.getElementById('t').textContent = f(E.t, 1); document.getElementById('dev').textContent = f(E.desvio, 1);
  document.getElementById('x').textContent = f(E.x, 2); document.getElementById('v').textContent = f(E.V, 1);
}
async function bucle() {
  try { E = await (await fetch('/estado')).json(); } catch (e) { E = null; }
  dibujar(); setTimeout(bucle, 40);
}
bucle();
</script></body></html>"""


class Servidor:
    """Servidor web local: entrega la página, publica el estado del robot y recibe la posición de la mano."""

    def __init__(self, puerto):
        self.lock, self.estado, self.objetivo, self.ordenes = threading.Lock(), {}, None, []
        yo = self

        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _responder(self, cuerpo, tipo):
                datos = cuerpo.encode('utf-8')
                self.send_response(200); self.send_header('Content-Type', tipo)
                self.send_header('Content-Length', str(len(datos))); self.send_header('Cache-Control', 'no-store')
                self.end_headers(); self.wfile.write(datos)

            def do_GET(self):
                if self.path.startswith('/estado'):
                    with yo.lock:
                        self._responder(json.dumps(yo.estado), 'application/json')
                else:
                    self._responder(PAGINA, 'text/html; charset=utf-8')

            def do_POST(self):
                n = int(self.headers.get('Content-Length') or 0)
                try:
                    d = json.loads(self.rfile.read(n) or b'{}')
                except ValueError:
                    d = {}
                with yo.lock:
                    if self.path == '/mano' and 'x' in d and 'z' in d:
                        yo.objetivo = (float(d['x']), float(d['z']), bool(d.get('dentro', False)))
                    elif self.path == '/orden' and 'orden' in d:
                        yo.ordenes.append(str(d['orden']))
                self._responder('{}', 'application/json')

        self.http = ThreadingHTTPServer(('0.0.0.0', puerto), Manejador)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def tomar(self):
        with self.lock:
            obj, ords = self.objetivo, self.ordenes
            self.objetivo, self.ordenes = None, []
        return obj, ords

    def publicar(self, est):
        with self.lock:
            self.estado = est

    def cerrar(self):
        self.http.shutdown()


def modo_web(fisica, red, th0, puerto=8000, abrir=True, max_pasos=None):
    """Tiempo real sin fin: la página mueve la mano y la red controla el carro."""
    srv = Servidor(puerto)
    url = f'http://localhost:{puerto}'
    print(f'\nModo web: abre {url} (se abre solo) y arrastra sobre el dibujo para mover la mano.')
    print('Ctrl+C en esta terminal para terminar.\n')
    if abrir:
        webbrowser.open(url)
    k, pausa, inicio, V = 0, False, time.perf_counter(), 0.0
    try:
        while max_pasos is None or k < max_pasos:
            obj, ordenes = srv.tomar()
            if obj is not None:
                fisica.mover_mano(*obj)
            for o in ordenes:
                if o == 'retirar':
                    fisica.mover_mano(*MANO_REPOSO, False)
                elif o == 'reiniciar':
                    fisica.reiniciar(th0); k, inicio = 0, time.perf_counter()
                elif o == 'pausa':
                    pausa = not pausa; inicio = time.perf_counter() - k * DT
            th, w, x, v = fisica.estado()
            if not pausa:
                a_ref = red.accion(th, w, x, v)
                V, a = red.motor(a_ref, v)
                fisica.paso(a)
                k += 1
                if abs(x) > red.X_LIM + 0.05:
                    print('¡Choque con el final del riel! Reinicio.')
                    fisica.reiniciar(th0); k, inicio = 0, time.perf_counter(); continue
            if k % 2 == 0 or pausa:
                srv.publicar(dict(t=k * DT, th=th, x=x, V=V, desvio=math.degrees(desvio(th)), mano=list(fisica.pos_mano()[:2]),
                                  dentro=float(np.clip((Y_FUERA - fisica.pos_mano()[2]) / (Y_FUERA - Y_MANO), 0, 1)),
                                  L=fisica.L, altura=ALTURA_RIEL, xlim=red.X_LIM, pausa=pausa))
            espera = inicio + k * DT - time.perf_counter() if not pausa else 0.04
            if espera > 0:
                time.sleep(espera)
    except KeyboardInterrupt:
        print('\nFin.')
    finally:
        srv.cerrar()


def resumen(nombre, G, H):
    dev = np.degrees([desvio(t) for t in H[:, 1]])
    arriba = np.flatnonzero(np.abs(dev) < 10)
    t_arriba = f'{H[arriba[0], 0]:.2f} s' if len(arriba) else 'nunca'
    ult = np.abs(dev[H[:, 0] > H[-1, 0] - 3])
    print(f'{nombre:32s} G = {G:.3f} | llega a ±10° en {t_arriba} | últimos 3 s: desvío máximo {ult.max():.2f}° '
          f'| recorrido [{H[:, 3].min():.2f}, {H[:, 3].max():.2f}] m')


def graficar(resultados, archivo):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.style.use('dark_background')
    fig, ej = plt.subplots(3, 1, figsize=(10, 7.5), sharex=True, facecolor='#111418')
    colores = ['#8a8f98', '#5DA9E9']
    for (nombre, G, H), c in zip(resultados, colores):
        d = np.degrees([desvio(t) for t in H[:, 1]]); d[1:][np.abs(np.diff(d)) > 180] = np.nan
        ej[0].plot(H[:, 0], d, color=c, lw=1.4, label=f'{nombre} (G = {G:.3f})')
        ej[1].plot(H[:, 0], H[:, 3], color=c, lw=1.4)
        ej[2].plot(H[:, 0], H[:, 7], color=c, lw=1.0)
    ej[0].axhline(0, color='#9BD17A', ls='--', lw=1); ej[0].set_ylim(-185, 185); ej[0].set_ylabel('θ − 90° (°)')
    ej[0].legend(loc='lower right', fontsize=9)
    ej[1].set_ylabel('x del carro (m)'); ej[2].set_ylabel('voltaje (V)'); ej[2].set_xlabel('tiempo (s)')
    for e in ej:
        e.set_facecolor('#111418'); e.grid(alpha=0.15)
    fig.suptitle('La misma red en dos físicas: el notebook y CoppeliaSim')
    fig.tight_layout(); fig.savefig(archivo, dpi=130)
    print('gráfico:', archivo)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pesos', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pesos_varilla.json'))
    ap.add_argument('--host', default='localhost'); ap.add_argument('--port', type=int, default=23000)
    ap.add_argument('--motor', choices=['bullet', 'ode', 'newton', 'mujoco', 'vortex'])
    ap.add_argument('--tiempo', type=float, default=8.0, help='duración del episodio (s)')
    ap.add_argument('--angulo', type=float, default=-90.0, help='ángulo inicial de la varilla (°): -90 = colgando')
    ap.add_argument('--largo', type=float, help='largo de la varilla (m); por defecto, el del entrenamiento')
    ap.add_argument('--empujon', type=float, nargs=2, metavar=('T', 'DW'), help='golpe a la varilla: tiempo (s) y Δω (rad/s)')
    ap.add_argument('--guardar-escena', help='guarda la escena armada como .ttt')
    ap.add_argument('--sin-coppelia', action='store_true', help='solo la física del notebook')
    ap.add_argument('--web', action='store_true', help='una mano en CoppeliaSim que mueves desde una página web')
    ap.add_argument('--puerto', type=int, default=8000, help='puerto de la página web')
    ap.add_argument('--interactivo', action='store_true', help='tiempo real con teclado: J/L golpe a la varilla, A/D empujón al carro, R reiniciar, Q salir')
    ap.add_argument('--salida', default='varilla_coppelia')
    a = ap.parse_args()

    red = Red(a.pesos)
    L, th0 = a.largo or red.L, math.radians(a.angulo)
    if a.web:
        if a.sin_coppelia:
            print('Aviso: sin CoppeliaSim la mano no toca nada; sirve solo para probar la página.')
            fis = FisicaPropia(L, th0)
        else:
            try:
                fis = FisicaCoppelia(L, th0, a.host, a.port, a.motor, a.guardar_escena, mano=True)
            except Exception as e:
                sys.exit(f'No pude conectarme a CoppeliaSim en {a.host}:{a.port}. ¿Está abierto? ({e})')
        try:
            modo_web(fis, red, th0, a.puerto)
        finally:
            fis.cerrar()
        return
    if a.interactivo:
        if a.sin_coppelia:
            sys.exit('El modo interactivo necesita CoppeliaSim para ver la varilla (quita --sin-coppelia).')
        try:
            fis = FisicaCoppelia(L, th0, a.host, a.port, a.motor, a.guardar_escena)
        except Exception as e:
            sys.exit(f'No pude conectarme a CoppeliaSim en {a.host}:{a.port}. ¿Está abierto? ({e})')
        try:
            interactivo(fis, red, th0)
        finally:
            fis.cerrar()
        return
    print(f'Red de {len(red.P)} pesos | varilla de {L} m | parte en {a.angulo:.0f}° | {a.tiempo:.0f} s')
    resultados = [('física del notebook', *correr(FisicaPropia(L, th0), red, a.tiempo, a.empujon))]
    if not a.sin_coppelia:
        try:
            fis = FisicaCoppelia(L, th0, a.host, a.port, a.motor, a.guardar_escena)
        except Exception as e:
            sys.exit(f'No pude conectarme a CoppeliaSim en {a.host}:{a.port}. ¿Está abierto? ({e})')
        try:
            resultados.append((fis.nombre, *correr(fis, red, a.tiempo, a.empujon)))
        finally:
            fis.cerrar()
    for nombre, G, H in resultados:
        resumen(nombre, G, H)
    nombre, G, H = resultados[-1]
    with open(a.salida + '.csv', 'w', newline='') as f:
        wr = csv.writer(f); wr.writerow(['t', 'theta', 'omega', 'x', 'v', 'a_pedida', 'a_real', 'voltaje'])
        wr.writerows(np.round(H, 6).tolist())
    graficar(resultados, a.salida + '.png')


if __name__ == '__main__':
    main()
