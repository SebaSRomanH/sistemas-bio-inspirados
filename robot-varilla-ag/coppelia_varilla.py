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

Al terminar guarda varilla_coppelia.csv y varilla_coppelia.png: CoppeliaSim contra la física del notebook.

Modo interactivo (con la ventana de la terminal activa, mirando CoppeliaSim al lado):
    J / L   golpe a la varilla hacia la izquierda / derecha
    A / D   empujón al carro hacia la izquierda / derecha
    R       reiniciar con la varilla colgando
    espacio pausa          Q   salir
"""
import argparse, csv, json, math, os, sys, time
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
class FisicaPropia:
    nombre = 'física del notebook'

    def __init__(self, L, th0):
        self.L, self.th, self.w, self.x, self.v = L, th0, 0.0, 0.0, 0.0

    def estado(self):
        return self.th, self.w, self.x, self.v

    def empujar(self, dw):
        self.w += dw

    def empujar_carro(self, dv):
        self.v += dv

    def reiniciar(self, th0):
        self.th, self.w, self.x, self.v = th0, 0.0, 0.0, 0.0

    def paso(self, a):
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

    def __init__(self, L, th0, host='localhost', port=23000, motor=None, guardar_escena=None):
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
        if guardar_escena:
            sim.saveScene(os.path.abspath(guardar_escena))

        sim.setStepping(True)
        sim.startSimulation()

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

    def paso(self, a):
        # el motor lleva al carro a la velocidad del próximo paso (más el empujón, si lo hay)
        self.sim.setJointTargetVelocity(self.prism, self._v + a * DT + self._dv)
        self._dv = 0.0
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
    ap.add_argument('--interactivo', action='store_true', help='tiempo real con teclado: J/L golpe a la varilla, A/D empujón al carro, R reiniciar, Q salir')
    ap.add_argument('--salida', default='varilla_coppelia')
    a = ap.parse_args()

    red = Red(a.pesos)
    L, th0 = a.largo or red.L, math.radians(a.angulo)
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
