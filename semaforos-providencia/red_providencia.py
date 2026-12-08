"""Etapa 1: red vial de Providencia (Manuel Montt - Pedro de Valdivia - Nueva Providencia - Pocuro) desde OpenStreetMap.

Construye cruces, tramos dirigidos (sentido y pistas), movimientos permitidos (giros y restricciones),
zonas de entrada/salida, el plan base (control actual + supuestos) y los flujos peatonales.
Uso: python red_providencia.py map.osm salida.json
"""
import sys, json, math, collections
import xml.etree.ElementTree as ET
import numpy as np
from matplotlib.path import Path

# ----------------------------------------------------------------------------- CONFIGURACIÓN (supuestos)
CONFIG = dict(
    # Polígono del sector (lat, lon): NO, NE, SE, SO, con 4 % de margen hacia afuera
    poligono=[(-33.4296, -70.6202), (-33.4247, -70.6118), (-33.4361, -70.6076), (-33.4387, -70.6160)],
    margen=1.04,
    calles_limite=('Avenida Manuel Montt', 'Avenida Pedro de Valdivia', 'Avenida Nueva Providencia', 'Avenida Pocuro'),
    margen_bordes=1.35,
    radio_cluster_m=30,          # nodos OSM a menos de esta distancia forman un mismo cruce (incluye cruces compuestos)
    radio_control_m=25,          # pare/ceda mapeado a menos de esta distancia pertenece al cruce
    radio_semaforo_m=40,         # los semáforos se mapean en la línea de detención, a veces lejos del centro en avenidas anchas
    clases_vehiculares=('primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link',
                        'residential', 'unclassified'),
    jerarquia={'primary': 3, 'primary_link': 3, 'secondary': 2, 'secondary_link': 2, 'tertiary': 1,
               'tertiary_link': 1, 'residential': 0, 'unclassified': 0},
    pistas_defecto={'primary': 3, 'secondary': 2, 'tertiary': 2, 'residential': 1, 'unclassified': 1},
    velocidad_defecto={'primary': 50, 'secondary': 50, 'tertiary': 40, 'residential': 30, 'unclassified': 30},
    # Plan base de semáforos (supuesto: OSM no trae tiempos)
    ciclo_base=90, amarillo=3, todo_rojo=1, ancho_pista_m=3.5, vel_peaton=1.2, verde_peaton_inicial=7,
    # Rotonda posible ("hay espacio"): se cruzan al menos dos calles de jerarquía terciaria o mayor,
    # y una de ellas es secundaria o mayor (supuesto aproximado; no mide el espacio real)
    rotonda_jerarquia_mayor=2, rotonda_jerarquia_menor=1,
    # Peatones (peatones/h que cruzan cada acceso; supuestos ajustables)
    corredores_peatonales=('Avenida Manuel Montt', 'Avenida Antonio Varas', 'Avenida Pedro de Valdivia'),
    peatones_alto=1200,   # caminan por el corredor (N-S y S-N) y cruzan las calles transversales
    peatones_medio=400,   # cruzan el corredor
    peatones_bajo=100,    # resto de la red
)

# ----------------------------------------------------------------------------- utilidades
K = math.cos(math.radians(33.43))
def dist_m(a, b): return math.hypot((a[0]-b[0])*111_000, (a[1]-b[1])*111_000*K)
def rumbo(a, b): return math.degrees(math.atan2((b[0]-a[0]), (b[1]-a[1])*K))      # 0 = este, 90 = norte
def giro(h_in, h_out):
    d = (h_out - h_in + 540) % 360 - 180          # >0 izquierda, <0 derecha
    return 'recto' if abs(d) < 35 else ('izquierda' if d > 0 else 'derecha')
def num(v, default):
    try: return float(str(v).split(';')[0].split()[0])
    except Exception: return default


def self_semaforo_supuesto(c_, acc, sal, J, cfg):
    """Cruce sin control mapeado entre una avenida principal y otra calle terciaria o mayor, o entre dos
    avenidas secundarias: se supone semáforo (en la realidad es casi seguro que lo tiene)."""
    jer = {}
    for a in acc + sal: jer[a['nombre']] = max(jer.get(a['nombre'], -1), J.get(a['clase'], 0))
    v = sorted(jer.values(), reverse=True)
    return len(v) >= 2 and ((v[0] >= 3 and v[1] >= 1) or (v[0] >= 2 and v[1] >= 2))


def construir(osm_path, cfg=CONFIG):
    root = ET.parse(osm_path).getroot()
    pos, ntag = {}, {}
    for n in root.iter('node'):
        pos[n.get('id')] = (float(n.get('lat')), float(n.get('lon')))
        t = {x.get('k'): x.get('v') for x in n.findall('tag')}
        if t: ntag[n.get('id')] = t
    ways = {}
    for w in root.iter('way'):
        t = {x.get('k'): x.get('v') for x in w.findall('tag')}
        if t.get('highway') in cfg['clases_vehiculares']:
            ways[w.get('id')] = dict(nds=[x.get('ref') for x in w.findall('nd')], tag=t)
    poly = np.array(cfg['poligono']); c = poly.mean(0)
    P = Path(((c + (poly - c) * cfg['margen']))[:, ::-1])
    P_ancho = Path(((c + (poly - c) * cfg['margen_bordes']))[:, ::-1])
    # nodos de las cuatro calles límite: se incluyen aunque la calle se curve fuera del polígono recto
    nodos_borde = {n for w in ways.values() if w['tag'].get('name') in cfg['calles_limite'] for n in w['nds']}
    dentro = lambda nid: P.contains_point(pos[nid][::-1]) or (nid in nodos_borde and P_ancho.contains_point(pos[nid][::-1]))

    # --- grado de cada nodo en el grafo vial
    vecinos = collections.defaultdict(set)
    for wid, w in ways.items():
        for a, b in zip(w['nds'], w['nds'][1:]):
            vecinos[a].add(b); vecinos[b].add(a)
    rot_ways = [w for w in ways.values() if w['tag'].get('junction') in ('roundabout', 'circular')]
    rot_nodes = {n for w in rot_ways for n in w['nds']}
    es_cruce = lambda n: len(vecinos[n]) >= 3 or n in rot_nodes

    # --- agrupar nodos de un mismo cruce (union-find por distancia y por anillo de rotonda)
    cand = [n for n in vecinos if es_cruce(n) and dentro(n)]
    padre = {n: n for n in cand}
    def f(n):
        while padre[n] != n: padre[n] = padre[padre[n]]; n = padre[n]
        return n
    def u(a, b): padre[f(a)] = f(b)
    for i, a in enumerate(cand):
        for b in cand[i+1:]:
            if dist_m(pos[a], pos[b]) < cfg['radio_cluster_m']: u(a, b)
    for w in rot_ways:
        ring = [n for n in w['nds'] if n in padre]
        for a, b in zip(ring, ring[1:]): u(a, b)
    grupos = collections.defaultdict(list)
    for n in cand: grupos[f(n)].append(n)
    cruce_de = {}
    cruces = []
    for k, (r, ns) in enumerate(sorted(grupos.items(), key=lambda kv: (-pos[kv[0]][0], pos[kv[0]][1]))):
        cid = f'C{k:02d}'
        for n in ns: cruce_de[n] = cid
        la, lo = np.mean([pos[n] for n in ns], 0)
        cruces.append(dict(id=cid, lat=float(la), lon=float(lo), osm_nodes=ns))
    C = {c_['id']: c_ for c_ in cruces}

    # --- tramos: recorrer cada vía entre puntos de corte (cruces, fin de vía, salida del polígono)
    tramos, zonas = [], {}
    def zona(nid, tipo):
        if nid not in zonas:
            zonas[nid] = dict(id=f'Z{len(zonas):02d}', osm_node=nid, lat=pos[nid][0], lon=pos[nid][1], tipo=tipo)
        return zonas[nid]['id']
    for wid, w in ways.items():
        nds, t = w['nds'], w['tag']
        cortes = [i for i, n in enumerate(nds) if n in cruce_de]
        if not cortes: continue
        clase = t['highway'].replace('_link', '')
        ow = t.get('oneway', 'no')
        if t.get('junction') in ('roundabout', 'circular'): ow = 'yes'
        lanes_tot = num(t.get('lanes'), None)
        if ow in ('yes', '1', 'true', '-1'):
            pistas_f = pistas_b = int(lanes_tot or cfg['pistas_defecto'].get(clase, 1))
        else:
            pf, pb = num(t.get('lanes:forward'), None), num(t.get('lanes:backward'), None)
            base = max(1, int((lanes_tot or 2 * cfg['pistas_defecto'].get(clase, 1)) // 2))
            pistas_f, pistas_b = int(pf or base), int(pb or base)
        vel = num(t.get('maxspeed'), cfg['velocidad_defecto'].get(clase, 30))
        def agregar(seq):
            a, b = seq[0], seq[-1]
            ca = cruce_de.get(a); cb = cruce_de.get(b)
            if ca and cb and ca == cb: return
            if not ca: ca = zona(a, 'borde' if not dentro(a) else 'interna')
            if not cb: cb = zona(b, 'borde' if not dentro(b) else 'interna')
            L = sum(dist_m(pos[x], pos[y]) for x, y in zip(seq, seq[1:]))
            geom = [pos[x] for x in seq]
            base = dict(largo_m=round(L, 1), clase=clase, nombre=t.get('name', ''), vel_kmh=vel, way=wid)
            if ow in ('yes', '1', 'true'):
                tramos.append(dict(desde=ca, hasta=cb, pistas=pistas_f, geom=geom, **base))
            elif ow == '-1':
                tramos.append(dict(desde=cb, hasta=ca, pistas=pistas_b, geom=geom[::-1], **base))
            else:
                tramos.append(dict(desde=ca, hasta=cb, pistas=pistas_f, geom=geom, **base))
                tramos.append(dict(desde=cb, hasta=ca, pistas=pistas_b, geom=geom[::-1], **base))
        # tramos desde cada corte hasta el siguiente corte, el fin de la vía o la salida del polígono
        idx = sorted(set(cortes))
        puntos = [0] + idx + [len(nds) - 1]
        puntos = sorted(set(puntos))
        for i0, i1 in zip(puntos, puntos[1:]):
            seq = nds[i0:i1+1]
            # recortar en la salida del polígono si el tramo nace o muere afuera
            if nds[i0] not in cruce_de:
                out = [k for k, n in enumerate(seq) if not dentro(n)]
                if not any(n in cruce_de for n in seq): continue
                if out: seq = seq[max(out):]
            if nds[i1] not in cruce_de:
                out = [k for k, n in enumerate(seq) if not dentro(n)]
                if out: seq = seq[:min(out)+1]
            if len(seq) >= 2: agregar(seq)
    # --- unir tramos cortados en la unión de dos vías OSM (la calle sigue, no es un origen/destino real)
    vias_por_nodo = collections.Counter(n for w in ways.values() for n in set(w['nds']))
    uniones = {z['id'] for nid, z in zonas.items() if z['tipo'] == 'interna' and vias_por_nodo[nid] >= 2}
    cambio = True
    while cambio:
        cambio = False
        for zid in uniones:
            ins = [t for t in tramos if t['hasta'] == zid]; outs = [t for t in tramos if t['desde'] == zid]
            if not ins or not outs or len(ins) != len(outs): continue
            usados = set()
            pares = []
            for a in ins:
                h = rumbo(a['geom'][-2], a['geom'][-1])
                cand = [b for b in outs if id(b) not in usados and b['hasta'] != a['desde']]
                if not cand: break
                b = min(cand, key=lambda b: abs((rumbo(b['geom'][0], b['geom'][1]) - h + 180) % 360 - 180))
                usados.add(id(b)); pares.append((a, b))
            if len(pares) != len(ins): continue
            for a, b in pares:
                tramos.remove(a); tramos.remove(b)
                mayor = max((a, b), key=lambda t: cfg['jerarquia'].get(t['clase'], 0))
                tramos.append(dict(desde=a['desde'], hasta=b['hasta'], pistas=min(a['pistas'], b['pistas']),
                                   geom=a['geom'] + b['geom'][1:], largo_m=round(a['largo_m'] + b['largo_m'], 1),
                                   clase=mayor['clase'], nombre=b['nombre'] or a['nombre'], vel_kmh=b['vel_kmh'],
                                   way=b['way'], way_inicio=a.get('way_inicio', a['way'])))
            cambio = True
    usadas = {t['desde'] for t in tramos} | {t['hasta'] for t in tramos}
    zonas = {n: z for n, z in zonas.items() if z['id'] in usadas}
    for k, tr in enumerate(tramos): tr['id'] = f'T{k:03d}'

    # --- restricciones de giro OSM (desde vía, por nodo, hacia vía)
    restr = []
    for r in root.iter('relation'):
        t = {x.get('k'): x.get('v') for x in r.findall('tag')}
        if t.get('type') != 'restriction' or not t.get('restriction'): continue
        m = {x.get('role'): x.get('ref') for x in r.findall('member')}
        if m.get('via') in cruce_de: restr.append((m.get('from'), cruce_de[m['via']], m.get('to'), t['restriction']))

    # --- movimientos en cada cruce
    entra = collections.defaultdict(list); sale = collections.defaultdict(list)
    for tr in tramos: entra[tr['hasta']].append(tr); sale[tr['desde']].append(tr)
    movimientos = []
    for cid in C:
        for a in entra[cid]:
            h_in = rumbo(a['geom'][-2], a['geom'][-1])
            for b in sale[cid]:
                if b['hasta'] == a['desde'] and b.get('way_inicio', b['way']) == a['way']: continue   # sin vuelta en U
                h_out = rumbo(b['geom'][0], b['geom'][1])
                g = giro(h_in, h_out)
                ok = True
                for fw, via, tw, tipo in restr:
                    if via != cid or fw != a['way']: continue
                    if tipo.startswith('no_') and tw == b.get('way_inicio', b['way']): ok = False
                    if tipo.startswith('only_') and tw != b.get('way_inicio', b['way']): ok = False
                if ok: movimientos.append(dict(cruce=cid, desde=a['id'], hacia=b['id'], giro=g))

    # --- plan base: control de cada cruce
    J = cfg['jerarquia']
    sig = [n for n, t in ntag.items() if t.get('highway') == 'traffic_signals']
    senal = [(n, t['highway']) for n, t in ntag.items() if t.get('highway') in ('stop', 'give_way')]
    for c_ in cruces:
        p = (c_['lat'], c_['lon']); cid = c_['id']
        acc = entra[cid]
        c_['calles'] = sorted({a['nombre'] or '(sin nombre)' for a in acc + sale[cid]})
        c_['accesos'] = [a['id'] for a in acc]
        rk = {a['id']: J.get(a['clase'], 0) for a in acc}
        if any(n in rot_nodes for n in c_['osm_nodes']):
            c_['control_base'], c_['origen_control'] = 'rotonda', 'mapeado'
            c_['ceden'] = [a['id'] for a in acc]
        elif any(dist_m(p, pos[n]) < cfg['radio_semaforo_m'] for n in sig):
            c_['control_base'], c_['origen_control'] = 'semaforo', 'mapeado'
            c_['ceden'] = []
        else:
            cerca = [(n, h) for n, h in senal if dist_m(p, pos[n]) < cfg['radio_control_m']]
            if cerca:
                # el acceso que pasa por (o está más cerca de) cada señal es el que cede
                ceden, tipo = set(), set()
                for n, h in cerca:
                    a = min(acc, key=lambda a: min(dist_m(pos[n], g) for g in a['geom'])) if acc else None
                    if a: ceden.add(a['id']); tipo.add(h)
                c_['control_base'] = 'pare' if 'stop' in tipo else 'ceda'
                c_['origen_control'] = 'mapeado'; c_['ceden'] = sorted(ceden)
            elif self_semaforo_supuesto(c_, acc, sale[cid], J, cfg):
                c_['control_base'], c_['origen_control'] = 'semaforo', 'supuesto: cruce de avenidas sin control mapeado'
                c_['ceden'] = []
            elif len({a['nombre'] for a in acc}) <= 1:
                # los autos llegan por una sola calle (la transversal solo sale): nadie cede
                c_['control_base'], c_['origen_control'] = 'ceda', 'supuesto: paso libre (llega una sola calle)'
                c_['ceden'] = []
            else:
                mx = max(rk.values()) if rk else 0
                ceden = [a for a, r in rk.items() if r < mx]
                c_['control_base'] = 'ceda'
                c_['origen_control'] = 'supuesto: cede la calle menor' if ceden else 'supuesto: prioridad a la derecha'
                c_['ceden'] = ceden if ceden else list(rk)
        # fases (dos ejes): el eje de la calle de mayor jerarquía y el transversal
        if acc:
            principal = max(acc, key=lambda a: (rk[a['id']], a['pistas']))
            h0 = rumbo(principal['geom'][-2], principal['geom'][-1]) % 180
            fase = {}
            for a in acc:
                h = rumbo(a['geom'][-2], a['geom'][-1]) % 180
                d = min(abs(h - h0), 180 - abs(h - h0))
                fase[a['id']] = 'A' if d < 45 else 'B'
            c_['fase_acceso'] = fase
        else:
            c_['fase_acceso'] = {}
        # rotonda posible: jerarquía y pistas
        jer_calle = {}
        for a in acc + sale[cid]: jer_calle[a['nombre']] = max(jer_calle.get(a['nombre'], -1), J.get(a['clase'], 0))
        v = sorted(jer_calle.values(), reverse=True)
        c_['rotonda_posible'] = bool(c_['control_base'] == 'rotonda' or
                                     (len(v) >= 2 and v[0] >= cfg['rotonda_jerarquia_mayor'] and v[1] >= cfg['rotonda_jerarquia_menor']))

    # --- peatones: flujo que cruza cada acceso
    corr = set(cfg['corredores_peatonales'])
    for c_ in cruces:
        en_corr = corr & set(c_['calles'])
        ped = {}
        for aid in c_['accesos']:
            a = next(t for t in tramos if t['id'] == aid)
            if en_corr and a['nombre'] not in corr: ped[aid] = cfg['peatones_alto']
            elif en_corr: ped[aid] = cfg['peatones_medio']
            else: ped[aid] = cfg['peatones_bajo']
        c_['peatones_por_acceso'] = ped
        c_['corredor_peatonal'] = sorted(en_corr)

    # --- tiempos base de semáforos: ciclo fijo, verde según pistas y jerarquía, mínimo peatonal
    cyc, perd = cfg['ciclo_base'], 2 * (cfg['amarillo'] + cfg['todo_rojo'])
    for c_ in cruces:
        if c_['control_base'] != 'semaforo' or not c_['accesos']: c_['tiempos_base'] = None; continue
        peso = collections.defaultdict(float); ancho = collections.defaultdict(float)
        for aid, fz in c_['fase_acceso'].items():
            a = next(t for t in tramos if t['id'] == aid)
            peso[fz] = max(peso[fz], a['pistas'] * (1 + J.get(a['clase'], 0)))
            ancho[fz] = max(ancho[fz], a['pistas'] * cfg['ancho_pista_m'])
        verde = cyc - perd
        # el peatón que camina en paralelo a la fase A cruza la calle de la fase B, y viceversa
        gmin = {'A': cfg['verde_peaton_inicial'] + ancho.get('B', 0) / cfg['vel_peaton'],
                'B': cfg['verde_peaton_inicial'] + ancho.get('A', 0) / cfg['vel_peaton']}
        if 'B' not in peso:
            c_['tiempos_base'] = dict(ciclo=cyc, verde_A=verde, verde_B=0, desfase=0); continue
        gA = verde * peso['A'] / (peso['A'] + peso['B'])
        gA = min(max(gA, gmin['A']), verde - gmin['B'])
        c_['tiempos_base'] = dict(ciclo=cyc, verde_A=round(gA, 1), verde_B=round(verde - gA, 1), desfase=0,
                                  verde_min_A=round(gmin['A'], 1), verde_min_B=round(gmin['B'], 1))

    for c_ in cruces: c_.pop('osm_nodes')
    return dict(config={k: v for k, v in cfg.items() if k != 'poligono'} | {'poligono': cfg['poligono']},
                cruces=cruces, tramos=tramos, movimientos=movimientos, zonas=list(zonas.values()),
                restricciones_aplicadas=len(restr))


if __name__ == '__main__':
    red = construir(sys.argv[1])
    json.dump(red, open(sys.argv[2], 'w'), ensure_ascii=False)
    cr = red['cruces']
    print('cruces', len(cr), '| tramos', len(red['tramos']), '| movimientos', len(red['movimientos']),
          '| zonas', collections.Counter(z['tipo'] for z in red['zonas']), '| restricciones', red['restricciones_aplicadas'])
    print('control base', collections.Counter((c['control_base'], c['origen_control']) for c in cr))
    print('rotonda posible', sum(c['rotonda_posible'] for c in cr))
    print('corredor peatonal', sum(bool(c['corredor_peatonal']) for c in cr))
    print('giros', collections.Counter(m['giro'] for m in red['movimientos']))
