#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OROCHIMARU · EDO TENSEI   (versión Pygame, pixel art)

Ejecutar:   python orochimaru_pygame.py
Opciones:   --mudo   --fps=N   --ventana=ANCHOxALTO   --entero=0   --tactil   (ver README.md)

Controles
  Clic izq.                  atacar (mordisco de serpiente / brazo / espada Kusanagi)
  Clic der. sobre Orochimaru mantenido: moverlo      (también WASD / flechas)
  Clic der. sobre un Hokage  1.º ataque básico, 2.º secundario, 3.º especial (carga 2 s)
  1-6 jutsus                 6 de nuevo: despedir a los Hokages
  P  solo el Hokage seleccionado     Z X C  ataque básico/secundario/especial de los 4
  M sonido   R chakra   H ayuda   I escalado entero   F11 pantalla completa   Q / Esc salir

Táctil (Android / pantalla táctil, o --tactil): joystick flotante a la izquierda, botones ATK/ESQ/Z/X/C/F/E/T a la derecha,
  barra de jutsus de abajo tocable, tocar un Hokage lo selecciona, tocar el mundo ataca ahí, botón II = pausa.

Todo el arte (sprites, fondos, efectos) y el sonido se generan por código al arrancar:
no hace falta ningún archivo externo.
"""
import array
import json
import math
import os
import random
import sys

try:
    import pygame
except ImportError:
    sys.exit('Falta Pygame.\n  Instálalo con:   pip install pygame-ce     (o:  pip install pygame)')

from pygame import Surface, Rect

# ───────────────────────── constantes ─────────────────────────
LW, LH = 640, 360                  # resolución lógica (pixel art); se escala a la ventana
SC = LW / 384.0                    # factor respecto al diseño original (los sprites de personajes no cambian de tamaño)
SPD = 1.3                          # velocidad extra de proyectiles (el campo es más grande)
FPS = 60
HOR = int(128 * SC)                # línea del horizonte
YMIN, YMAX = 246, 316              # franja del suelo por la que se camina (pies)
XMIN, XMAX = 30, LW - 30
CHMAX = 60.0
COST = (8, 14, 18, 30, 45, 55, 12, 26, 24, 22, 40)
SPECIAL_CHARGE = 2.0
JN = ('Hebi Ráfaga', 'Brazo Serpiente', 'Kusanagi', 'Manda', 'Yamata no Orochi', 'Edo Tensei',
      'Kawarimi', 'Hebi no Kuchi', 'Mokuton', 'Tsuchigumo', 'Cambio de cuerpo')
JKEY = ('1', '2', '3', '4', '5', '6', '7', '8', '9', '0', 'V')
# elementos: fuego > viento > rayo > tierra > agua > fuego (el que gana hace x1.4; el que pierde, x0.75)
BEATS = {'fuego': 'viento', 'viento': 'rayo', 'rayo': 'tierra', 'tierra': 'agua', 'agua': 'fuego'}
EL_COL = {'fuego': (255, 110, 40), 'agua': (70, 150, 255), 'rayo': (255, 240, 90), 'tierra': (170, 120, 70), 'viento': (150, 255, 200)}
EL_NAME = {'fuego': 'Fuego', 'agua': 'Agua', 'rayo': 'Rayo', 'tierra': 'Tierra', 'viento': 'Viento'}
rnd = random.Random()
G = None                           # juego (se crea en main)
AU = None                          # audio


# ───────────────────────── utilidades ─────────────────────────
def clamp(v, a, b): return a if v < a else b if v > b else v
def lerp(a, b, t): return a + (b - a) * t
def mixc(a, b, t): return (int(lerp(a[0], b[0], t)), int(lerp(a[1], b[1], t)), int(lerp(a[2], b[2], t)))
def tint(c, f): return (clamp(int(c[0] * f), 0, 255), clamp(int(c[1] * f), 0, 255), clamp(int(c[2] * f), 0, 255))
def ease_out(t): return 1 - (1 - clamp(t, 0, 1)) ** 3
def ease_in(t): return clamp(t, 0, 1) ** 2.2
def norm(dx, dy):
    d = math.hypot(dx, dy) or 1e-6
    return dx / d, dy / d
def sgn(v): return 1 if v >= 0 else -1


def R(s, c, x, y, w, h): s.fill(c, (int(x), int(y), int(w), int(h)))
def poly(s, c, pts): pygame.draw.polygon(s, c, [(int(round(x)), int(round(y))) for x, y in pts])
def line(s, c, a, b, w=1): pygame.draw.line(s, c, (int(round(a[0])), int(round(a[1]))), (int(round(b[0])), int(round(b[1]))), w)
def disc(s, c, p, r): pygame.draw.circle(s, c, (int(round(p[0])), int(round(p[1]))), max(1, int(r)))
def ring(s, c, p, rx, ry, w=1):
    rx, ry = max(2, int(rx)), max(1, int(ry))
    pygame.draw.ellipse(s, c, Rect(int(p[0]) - rx, int(p[1]) - ry, rx * 2, ry * 2), w)


_GL = {}
def glow(dst, x, y, r, col, k=1.0):
    """Resplandor aditivo posterizado (mantiene la estética pixel art)."""
    r = max(3, int(r) // 2 * 2)
    col = tuple(clamp(int(c * k), 0, 255) // 16 * 16 for c in col)
    if col == (0, 0, 0): return
    key = (r, col)
    sp = _GL.get(key)
    if sp is None:
        if len(_GL) > 500: _GL.clear()
        sp = Surface((r * 2 + 1, r * 2 + 1)); sp.fill((0, 0, 0))
        for rr in range(r, 0, -1):
            f = round(((1 - rr / r) ** 1.4) * 6) / 6
            pygame.draw.circle(sp, (int(col[0] * f), int(col[1] * f), int(col[2] * f)), (r, r), rr)
        _GL[key] = sp
    dst.blit(sp, (int(x) - r, int(y) - r), special_flags=pygame.BLEND_RGB_ADD)


# ───────────────────────── partículas ─────────────────────────
PART = []   # x, y, vx, vy, vida, vida_max, color, tamaño, gravedad, brillo, rozamiento

def emit(x, y, n, col, spd=40., life=.6, size=1, grav=0., ang=0., spread=math.tau, glw=False, drag=0.):
    if len(PART) > 900: del PART[:150]
    for _ in range(n):
        a = ang + rnd.uniform(-spread / 2, spread / 2); v = spd * rnd.uniform(.25, 1)
        PART.append([x, y, math.cos(a) * v, math.sin(a) * v, life * rnd.uniform(.6, 1.1), life, col, size, grav, glw, drag])

def update_particles(dt):
    keep = []
    for p in PART:
        p[4] -= dt
        if p[4] <= 0: continue
        k = max(0., 1 - p[10] * dt)
        p[2] *= k; p[3] = p[3] * k + p[8] * dt
        p[0] += p[2] * dt; p[1] += p[3] * dt
        keep.append(p)
    PART[:] = keep

def draw_particles(w):
    for p in PART:
        a = clamp(p[4] / p[5], 0, 1); c = p[6]; sz = p[7]
        if p[9]:
            w.fill((int(c[0] * a), int(c[1] * a), int(c[2] * a)), (int(p[0]), int(p[1]), sz, sz), pygame.BLEND_RGB_ADD)
        else:
            if a < .3: sz = max(1, sz - 1)
            w.fill(c, (int(p[0]), int(p[1]), sz, sz))


# ───────────────────────── audio sintetizado ─────────────────────────
SR = 22050

def _synth(dur, fn):
    n = int(SR * dur); buf = array.array('h', [0]) * n
    for i in range(n):
        buf[i] = int(max(-1.0, min(1.0, fn(i / SR, i / n))) * 28000)
    return pygame.mixer.Sound(buffer=buf.tobytes())

def _lp(k):
    st = [0.0]
    def f():
        st[0] += (rnd.uniform(-1, 1) - st[0]) * k
        return st[0]
    return f


class Audio:
    def __init__(self, on=True, vol=.8):
        self.ok = False; self.mute = not on; self.vol = vol; self.snd = {}; self.koto = []; self.voice = {}
        self.nt = 1.5; self.bt = 0.; self.beat = 0
        try:
            pygame.mixer.quit(); pygame.mixer.init(SR, -16, 1, 512)
            self.build(); self.ok = True
        except Exception as e:                      # sin dispositivo de audio
            print('Sonido desactivado:', e)

    def build(self):
        S = self.snd; sin = math.sin; pi = math.pi
        n = _lp(.5);  S['whoosh'] = _synth(.4, lambda t, u: n() * sin(pi * u) ** 1.5 * .55)
        n = _lp(.9);  S['snake'] = _synth(.4, lambda t, u: n() * sin(pi * u) * (.6 + .4 * sin(70 * t)) * .4)
        n = _lp(.4);  S['hit'] = _synth(.25, lambda t, u: sin(2 * pi * (170 - 110 * u) * t) * (1 - u) ** 2 * .8 + n() * (1 - u) ** 4 * .5)
        n = _lp(.95); S['slash'] = _synth(.3, lambda t, u: n() * (1 - u) ** 2 * .5 + sin(2 * pi * 2400 * t) * (1 - u) ** 7 * .2)
        n = _lp(.22); S['fire'] = _synth(.6, lambda t, u: n() * (.65 + .35 * sin(55 * t)) * sin(pi * u) ** .6 * .9)
        n = _lp(.38); S['water'] = _synth(.6, lambda t, u: n() * (1 + .6 * sin(2 * pi * 16 * t)) * sin(pi * u) ** .7 * .55)
        n = _lp(.3);  S['wood'] = _synth(.35, lambda t, u: n() * (1 - u) ** 3 * .7 + sin(2 * pi * 95 * t) * (1 - u) ** 3 * .6)
        n = _lp(.15); S['boom'] = _synth(1.0, lambda t, u: sin(2 * pi * (62 - 38 * u) * t) * (1 - u) ** 1.6 * .9 + n() * (1 - u) ** 2 * .6)
        S['charge'] = _synth(2.0, lambda t, u: (sin(2 * pi * (180 + 720 * u * u) * t) * .22 + sin(2 * pi * (90 + 300 * u * u) * t) * .2) * (.4 + .6 * u) * (.75 + .25 * sin(2 * pi * (6 + 10 * u) * t)))
        n = _lp(.2);  S['summon'] = _synth(1.0, lambda t, u: (sin(2 * pi * (110 - 40 * u) * t) * .5 + sin(2 * pi * (165 - 60 * u) * t) * .3) * sin(pi * u) ** .7 + n() * sin(pi * u) * .25)
        n = _lp(.2);  S['puff'] = _synth(.5, lambda t, u: n() * sin(pi * u) * .6)
        S['zap'] = _synth(.22, lambda t, u: sin(2 * pi * (3200 - 2600 * u) * t) * (1 - u) * .35)
        n = _lp(.1);  S['roar'] = _synth(.9, lambda t, u: (sin(2 * pi * 62 * t) + .6 * sin(2 * pi * (124 + 20 * sin(9 * t)) * t)) * (.5 + .5 * n()) * sin(pi * u) ** .8 * .5)
        S['ui'] = _synth(.09, lambda t, u: sin(2 * pi * 880 * t) * (1 - u) * .3)
        S['no'] = _synth(.16, lambda t, u: sin(2 * pi * 180 * t) * (1 - u) * .4)
        n = _lp(.15); S['taiko'] = _synth(.32, lambda t, u: sin(2 * pi * (95 - 55 * u) * t) * (1 - u) ** 2 * .9 + n() * (1 - u) ** 6 * .3)
        n = _lp(.35); S['thunder'] = _synth(1.1, lambda t, u: n() * (1 - u) ** 1.2 * (.5 + .5 * sin(37 * t)) * .8 + sin(2 * pi * (55 - 20 * u) * t) * (1 - u) * .5)
        S['heal'] = _synth(.8, lambda t, u: (sin(2 * pi * (520 + 400 * u) * t) * .3 + sin(2 * pi * (780 + 600 * u) * t) * .2) * sin(pi * u))
        for f in (220, 246.94, 261.63, 329.63, 349.23, 440, 493.88, 523.25):   # koto: escala hirajoshi
            self.koto.append(self._pluck(f))

    @staticmethod
    def _pluck(f, dur=1.8):
        n = int(SR * dur); N = max(2, int(SR / f)); ring_ = [rnd.uniform(-1, 1) for _ in range(N)]
        buf = array.array('h', [0]) * n; j = 0
        for i in range(n):
            v = ring_[j]; ring_[j] = (v + ring_[(j + 1) % N]) * .4985; j = (j + 1) % N
            buf[i] = int(v * 9000 * (1 - i / n))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def play(self, name, vol=1.0):
        if not self.ok or self.mute: return
        s = self.snd.get(name)
        if s: s.set_volume(vol * self.vol); s.play()

    def shout(self, f0):
        """Grito sintetizado (vocal con dos formantes); cada personaje tiene su tono."""
        if not self.ok or self.mute: return
        s = self.voice.get(f0)
        if s is None:
            n = _lp(.6)
            def fn(t, u):
                f = f0 * (1.1 - .25 * u); v = 0.
                for h in range(1, 9):
                    fr = h * f; a = math.exp(-((fr - 750) / 350) ** 2) + .6 * math.exp(-((fr - 1250) / 400) ** 2) + .15 / h
                    v += a * math.sin(2 * math.pi * fr * t)
                return (v * .18 + n() * .12) * min(1, u * 12) * (1 - u) ** .6
            s = self.voice[f0] = _synth(.32, fn)
        s.set_volume(.5 * self.vol); s.play()

    def tick(self, dt, inten=0):
        """Música dinámica: koto ambiental y tambores taiko que suben con el combate (0, 1, 2)."""
        if not self.ok or self.mute: return
        self.nt -= dt
        if self.nt <= 0:
            self.nt = rnd.uniform(.7, 2.6) if inten == 0 else rnd.uniform(.3, .8)
            k = rnd.choice(self.koto); k.set_volume(.3 * self.vol); k.play()
        if inten:
            self.bt -= dt
            if self.bt <= 0:
                self.bt = .52 if inten == 1 else .36; self.beat += 1
                self.play('taiko', (.55 if self.beat % 4 else .9)); 
                if inten == 2 and self.beat % 2: self.play('taiko', .3)

    def close(self):
        if self.ok: pygame.mixer.quit()


# ───────────────────────── sprites pixel art (generados por código) ─────────────────────────
# Cada personaje se dibuja a 48x64 px en varias poses; se guardan como hojas de sprites
# (idle, walk, cast, attack, charge) en ambas orientaciones y con contorno automático.
OUTL = (16, 10, 26, 255)

def outline(s):
    m = pygame.mask.from_surface(s)
    sil = m.to_surface(setcolor=OUTL, unsetcolor=(0, 0, 0, 0))
    o = Surface(s.get_size(), pygame.SRCALPHA)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        o.blit(sil, (dx, dy))
    o.blit(s, (0, 0))
    return o


def arm(s, sh, side, a1, a2, col, col_sh, skin, wide=0, fore=None, l1=8, l2=8):
    """Brazo de dos segmentos. Ángulos en grados medidos desde 'abajo' hacia fuera/arriba."""
    r1, r2 = math.radians(a1), math.radians(a2)
    p1 = (sh[0] + side * math.sin(r1) * l1, sh[1] + math.cos(r1) * l1)
    p2 = (p1[0] + side * math.sin(r2) * l2, p1[1] + math.cos(r2) * l2)
    dx, dy = norm(p2[0] - p1[0], p2[1] - p1[1]); nx, ny = -dy, dx
    line(s, col, sh, p1, 4)
    if wide:                                              # manga ancha
        w0, w1 = 3, 3 + wide
        poly(s, col, [(p1[0] + nx * w0, p1[1] + ny * w0), (p1[0] - nx * w0, p1[1] - ny * w0),
                      (p2[0] - nx * w1, p2[1] - ny * w1), (p2[0] + nx * w1, p2[1] + ny * w1)])
        line(s, col_sh, (p2[0] + nx * w1, p2[1] + ny * w1), (p2[0] - nx * w1, p2[1] - ny * w1), 1)
        line(s, col_sh, (p1[0] + nx * 2, p1[1] + ny * 2), (p2[0] + nx * 2, p2[1] + ny * 2), 1)
    else:
        line(s, fore or col, p1, p2, 3)
        line(s, col_sh, (p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny), 1)
    hand = (p2[0] + dx * 3, p2[1] + dy * 3)
    disc(s, skin, hand, 2)
    return hand


def legs(s, cx, top, bot, pants, psh, shoe, lift):
    for side, lf in ((0, lift[0]), (1, lift[1])):
        x = cx - 6 if side == 0 else cx + 1
        h = bot - top - lf
        R(s, pants, x, top, 5, h); R(s, psh, x + 3, top, 2, h)
        R(s, shoe, x - 1, bot - 2 - lf, 7, 3); R(s, tint(shoe, 1.6), x, bot - 2 - lf, 4, 1)


def head(s, cx, ty, F, p):
    """Cabeza con rostro: ojos, cejas, nariz y boca según la pose."""
    x0 = cx - 7; sk, ss = F['skin'], F['sh']
    R(s, ss, cx - 2, ty + 13, 4, 3)                                           # cuello
    R(s, sk, x0 + 1, ty, 12, 1); R(s, sk, x0, ty + 1, 14, 11); R(s, sk, x0 + 1, ty + 12, 12, 1)
    R(s, ss, x0 + 12, ty + 1, 2, 11); R(s, ss, x0 + 11, ty + 12, 2, 1); R(s, ss, x0 + 3, ty + 13, 8, 1)
    R(s, sk, x0 - 1, ty + 6, 1, 3); R(s, ss, x0 + 14, ty + 6, 1, 3)           # orejas
    look, mode = p['look'], p['eyes']
    for k, e in enumerate((x0 + 2, x0 + 8)):
        if mode == 2:                                                         # parpadeo
            R(s, F['lash'], e, ty + 8, 4, 1)
        else:
            top = ty + (7 if mode == 0 else 8); hh = 2 if mode == 0 else 1
            if F.get('shadow'):
                R(s, F['shadow'], e - 1, top - 1, 6, 1); R(s, F['shadow'], e, ty + 9, 3, 1)
            if F.get('slit'):                                                 # ojo de serpiente
                R(s, F['iris'], e, top, 4, hh); R(s, (12, 6, 16), e + 1 + (1 if look > 0 else 0), top, 1, hh)
            else:
                R(s, F['sclera'], e, top, 4, hh); ix = e + 1 + look
                R(s, F['iris'], ix, top, 2, hh)
                if F.get('shine') and mode == 0: R(s, (255, 255, 255), ix, top, 1, 1)
            R(s, F['lash'], e, top - 1, 4, 1)
        by = ty + 4                                                           # cejas
        R(s, F['brow'], e, by, 4, 1)
        if F.get('thick'): R(s, F['brow'], e + (0 if k == 0 else 1), by - 1, 3, 1)
        if F.get('angry'): R(s, F['brow'], e + 3 if k == 0 else e, by + 1, 1, 1)
    R(s, ss, cx, ty + 10, 1, 1)                                               # nariz
    mc, m = F['mouth'], p['mouth']
    if m == 0:
        R(s, mc, cx - 2, ty + 11, 4, 1)
        if F.get('smirk'): R(s, mc, cx + 2, ty + 10, 1, 1)
    elif m == 1:
        R(s, (58, 18, 32), cx - 2, ty + 11, 4, 2); R(s, (206, 84, 104), cx - 1, ty + 12, 2, 1)
    else:
        R(s, (58, 18, 32), cx - 3, ty + 11, 6, 2); R(s, (240, 240, 240), cx - 3, ty + 11, 6, 1); R(s, (206, 84, 104), cx - 1, ty + 12, 2, 1)


def mir(pts, cx): return [(2 * cx - 1 - x, y) for x, y in pts]


def flames(s, y, x_a, x_b, col_a, col_b, step=3, h=6):
    """Dobladillo de llamas (capa de Hokage)."""
    x = x_a; k = 0
    while x < x_b:
        hh = h - 1 + (k * 5) % 4
        poly(s, col_a, [(x, y), (x + step + 1, y), (x + step / 2, y - hh)])
        poly(s, col_b, [(x + 1, y), (x + step, y), (x + step / 2, y - hh * .55)])
        x += step; k += 1


# ── Orochimaru ──
def build_oro(p):
    s = Surface((48, 64), pygame.SRCALPHA); cx = 24; b = p['b']; sw = p['sway']; ty = 9 + b; x0 = cx - 7
    skin, ssh = (238, 232, 224), (190, 180, 188)
    hair, hhi = (22, 18, 30), (66, 58, 90)
    robe, rsh, rdk = (220, 216, 212), (166, 162, 170), (112, 108, 126)
    pur, phi, pdk = (126, 68, 158), (172, 112, 204), (74, 38, 98)
    poly(s, hair, [(cx - 9, ty + 2), (cx + 9, ty + 2), (cx + 9 + sw, ty + 30), (cx + 6 + sw, ty + 38), (cx - 6 + sw, ty + 37), (cx - 9 + sw, ty + 30)])
    R(s, hhi, cx + 5, ty + 8, 1, 18)
    legs(s, cx, 44, 59, (66, 62, 86), (46, 42, 62), (38, 32, 48), p['lift'])
    poly(s, robe, [(cx - 8, 25 + b), (cx + 8, 25 + b), (cx + 9 + sw, 53), (cx - 9 + sw, 53)])
    R(s, rsh, cx + 4, 26 + b, 4, 19); R(s, rsh, cx - 3 + sw // 2, 46, 1, 7); R(s, rsh, cx + 2 + sw, 44, 1, 9)
    R(s, pdk, cx - 9 + sw, 52, 18, 2)
    for i in range(3): R(s, skin, cx - 3 + i, 25 + b + i, 6 - 2 * i, 1)      # pecho en V
    for i in range(4): R(s, rdk, cx - 4 + i, 25 + b + i, 1, 1); R(s, rdk, cx + 3 - i, 25 + b + i, 1, 1)
    R(s, pur, cx - 8, 37 + b, 16, 3); R(s, pdk, cx - 8, 40 + b, 16, 1)         # cuerda púrpura
    for x in range(cx - 8, cx + 8, 3): R(s, phi, x, 37 + b, 1, 1)
    R(s, pur, cx + 1, 36 + b, 6, 5); R(s, phi, cx + 2, 37 + b, 3, 1); R(s, pdk, cx + 1, 40 + b, 6, 1)
    R(s, pur, cx + 2, 41 + b, 2, 7); R(s, pur, cx + 5, 41 + b, 2, 6); R(s, pdk, cx + 3, 42 + b, 1, 6)
    hl = arm(s, (cx - 7, 28 + b), -1, p['L'][0], p['L'][1], robe, rsh, skin, wide=3)
    hr = arm(s, (cx + 7, 28 + b), 1, p['R'][0], p['R'][1], robe, rsh, skin, wide=3)
    F = dict(skin=skin, sh=ssh, iris=(232, 196, 40), lash=(64, 22, 74), slit=True, shadow=(150, 52, 160),
             brow=(34, 26, 44), angry=1, mouth=(150, 72, 154), smirk=True)
    head(s, cx, ty, F, p)
    poly(s, hair, [(x0 - 1, ty - 2), (x0 + 15, ty - 2), (x0 + 15, ty + 1), (x0 - 1, ty + 1)])
    poly(s, hair, [(x0 - 1, ty + 1), (x0 + 5, ty + 1), (x0 + 2, ty + 6), (x0 - 1, ty + 9)])
    poly(s, hair, mir([(x0 - 1, ty + 1), (x0 + 5, ty + 1), (x0 + 2, ty + 6), (x0 - 1, ty + 9)], cx))
    R(s, hair, x0 - 2, ty + 2, 3, 20 + (sw > 0)); R(s, hair, x0 + 13, ty + 2, 3, 20 + (sw > 0))
    R(s, hhi, x0 + 2, ty - 1, 4, 1); R(s, hhi, x0 - 1, ty + 8, 1, 8); R(s, hhi, x0 + 14, ty + 10, 1, 8)
    return outline(s), hl, hr


# ── Hashirama ──
def build_hash(p):
    s = Surface((48, 64), pygame.SRCALPHA); cx = 24; b = p['b']; sw = p['sway']; ty = 9 + b; x0 = cx - 7
    skin, ssh = (228, 186, 150), (184, 140, 112)
    hair, hhi = (46, 30, 30), (96, 66, 56)
    red, rsh, rhi = (178, 40, 44), (122, 26, 36), (228, 92, 84)
    navy, nsh, steel = (38, 44, 88), (24, 28, 60), (150, 158, 174)
    poly(s, hair, [(cx - 10, ty + 2), (cx + 10, ty + 2), (cx + 11 + sw, ty + 30), (cx + 7 + sw, ty + 38), (cx - 7 + sw, ty + 38), (cx - 11 + sw, ty + 30)])
    legs(s, cx, 44, 59, navy, nsh, (30, 26, 34), p['lift'])
    R(s, navy, cx - 7, 26 + b, 14, 18)
    R(s, red, cx - 7, 26 + b, 14, 11); R(s, rsh, cx + 3, 26 + b, 4, 11); R(s, rhi, cx - 6, 27 + b, 5, 1)
    R(s, rsh, cx, 26 + b, 1, 11); R(s, rsh, cx - 7, 31 + b, 14, 1); R(s, rsh, cx - 7, 35 + b, 14, 1)
    R(s, (44, 32, 34), cx - 8, 37 + b, 16, 3); R(s, (216, 174, 66), cx - 2, 37 + b, 4, 3)
    for k in range(3):                                                         # faldón de placas
        x = cx - 7 + k * 5
        R(s, red, x, 40 + b, 4, 6); R(s, rsh, x + 3, 40 + b, 1, 6); R(s, rhi, x, 40 + b, 3, 1)
    for sd in (-1, 1):                                                         # hombreras
        x = cx - 12 if sd < 0 else cx + 6
        R(s, red, x, 24 + b, 6, 5); R(s, rhi, x, 24 + b, 6, 1); R(s, rsh, x, 28 + b, 6, 1)
    hl = arm(s, (cx - 7, 29 + b), -1, p['L'][0], p['L'][1], navy, nsh, skin, fore=steel)
    hr = arm(s, (cx + 7, 29 + b), 1, p['R'][0], p['R'][1], navy, nsh, skin, fore=steel)
    F = dict(skin=skin, sh=ssh, sclera=(240, 236, 232), iris=(70, 42, 28), lash=(38, 22, 20), brow=(36, 22, 20),
             thick=1, angry=1, mouth=(150, 84, 76), shine=1)
    head(s, cx, ty, F, p)
    poly(s, hair, [(x0 - 2, ty + 3), (x0 - 1, ty - 3), (x0 + 3, ty - 1), (x0 + 5, ty - 4), (x0 + 8, ty - 1),
                   (x0 + 11, ty - 4), (x0 + 13, ty - 1), (x0 + 16, ty - 3), (x0 + 16, ty + 3)])
    R(s, hair, x0 - 2, ty + 3, 3, 18); R(s, hair, x0 + 13, ty + 3, 3, 18)
    poly(s, hair, [(x0, ty + 1), (x0 + 5, ty + 1), (x0 + 3, ty + 5), (x0, ty + 7)])
    poly(s, hair, mir([(x0, ty + 1), (x0 + 5, ty + 1), (x0 + 3, ty + 5), (x0, ty + 7)], cx))
    R(s, hhi, x0 + 3, ty - 2, 2, 1); R(s, hhi, x0 + 9, ty - 2, 2, 1); R(s, hhi, x0 - 1, ty + 8, 1, 7)
    return outline(s), hl, hr


# ── Tobirama ──
def build_tobi(p):
    s = Surface((48, 64), pygame.SRCALPHA); cx = 24; b = p['b']; sw = p['sway']; ty = 9 + b; x0 = cx - 7
    skin, ssh = (234, 202, 174), (190, 152, 128)
    hair, hhi, hsh = (230, 232, 242), (255, 255, 255), (158, 162, 186)
    arm_c, ash, ahi = (46, 90, 170), (28, 60, 128), (100, 154, 230)
    navy, nsh = (30, 36, 70), (20, 24, 50)
    fur, fsh, steel = (246, 246, 250), (190, 194, 210), (192, 202, 218)
    R(s, hair, cx - 8, ty + 2, 16, 14)
    legs(s, cx, 44, 59, (34, 40, 76), (22, 26, 54), (50, 52, 64), p['lift'])
    R(s, navy, cx - 7, 27 + b, 14, 17)
    R(s, arm_c, cx - 7, 27 + b, 14, 11); R(s, ash, cx + 3, 27 + b, 4, 11); R(s, ash, cx, 27 + b, 1, 11); R(s, ahi, cx - 6, 28 + b, 4, 1)
    R(s, ash, cx - 7, 33 + b, 14, 1)
    R(s, (96, 62, 42), cx - 8, 37 + b, 16, 2); R(s, (196, 44, 44), cx + 3 + sw, 39 + b, 3, 9); R(s, (140, 28, 34), cx + 5 + sw, 39 + b, 1, 9)
    for k in range(3): R(s, arm_c, cx - 7 + k * 5, 39 + b, 4, 5); R(s, ash, cx - 4 + k * 5, 39 + b, 1, 5)
    for sd in (-1, 1):
        x = cx - 12 if sd < 0 else cx + 6
        R(s, arm_c, x, 25 + b, 6, 5); R(s, ahi, x, 25 + b, 6, 1); R(s, ash, x, 29 + b, 6, 1)
    hl = arm(s, (cx - 7, 29 + b), -1, p['L'][0], p['L'][1], navy, nsh, skin, fore=steel)
    hr = arm(s, (cx + 7, 29 + b), 1, p['R'][0], p['R'][1], navy, nsh, skin, fore=steel)
    R(s, fur, cx - 9, 24 + b, 18, 4); R(s, fsh, cx - 9, 27 + b, 18, 1)       # cuello de piel
    R(s, fur, cx - 10, 25 + b, 2, 3); R(s, fur, cx + 8, 25 + b, 2, 3)
    for k in range(6): R(s, fur, cx - 8 + k * 3, 28 + b, 2, 1)
    F = dict(skin=skin, sh=ssh, sclera=(244, 240, 238), iris=(170, 40, 34), lash=(70, 40, 40), brow=(200, 202, 216),
             thick=1, angry=1, mouth=(150, 90, 84), shine=1)
    head(s, cx, ty, F, p)
    R(s, (192, 40, 44), x0, ty + 10, 2, 1); R(s, (192, 40, 44), x0 + 12, ty + 10, 2, 1)   # marcas rojas de las mejillas
    poly(s, hair, [(x0 - 1, ty + 4), (x0 - 2, ty - 2), (x0 + 2, ty - 1), (x0 + 4, ty - 5), (x0 + 7, ty - 2),
                   (x0 + 10, ty - 5), (x0 + 12, ty - 1), (x0 + 16, ty - 2), (x0 + 15, ty + 4)])
    R(s, hair, x0 - 1, ty + 3, 2, 6); R(s, hair, x0 + 13, ty + 3, 2, 6)
    R(s, hhi, x0 + 3, ty - 3, 1, 2); R(s, hhi, x0 + 10, ty - 3, 1, 2); R(s, hsh, x0 + 12, ty + 1, 3, 2)
    R(s, (38, 54, 116), x0, ty + 1, 14, 3); R(s, steel, cx - 4, ty + 1, 8, 3); R(s, (84, 96, 130), cx - 1, ty + 2, 2, 1)
    return outline(s), hl, hr


# ── Hiruzen ──
def build_hiru(p):
    s = Surface((48, 64), pygame.SRCALPHA); cx = 24; b = p['b']; sw = p['sway']; ty = 9 + b; x0 = cx - 7
    skin, ssh = (214, 172, 142), (170, 128, 104)
    hair = (156, 156, 166)
    white, wsh = (240, 238, 232), (184, 180, 182)
    red, rdk, orange = (180, 40, 42), (120, 26, 32), (244, 136, 44)
    under = (58, 58, 74)
    legs(s, cx, 46, 59, (60, 56, 70), (42, 38, 52), (44, 36, 36), p['lift'])
    poly(s, white, [(cx - 8, 25 + b), (cx + 8, 25 + b), (cx + 10 + sw, 54), (cx - 10 + sw, 54)])
    R(s, wsh, cx + 4, 26 + b, 4, 20); R(s, wsh, cx - 4, 46, 1, 8); R(s, wsh, cx + 3 + sw, 46, 1, 8)
    R(s, under, cx - 2, 26 + b, 4, 27); R(s, red, cx - 4, 25 + b, 2, 29); R(s, red, cx + 2, 25 + b, 2, 29)
    R(s, red, cx - 8, 37 + b, 16, 3); R(s, rdk, cx - 8, 40 + b, 16, 1)
    flames(s, 54, cx - 10 + sw, cx + 10 + sw, red, orange, 3, 7)
    hl = arm(s, (cx - 7, 28 + b), -1, p['L'][0], p['L'][1], white, red, skin, wide=2)
    hr = arm(s, (cx + 7, 28 + b), 1, p['R'][0], p['R'][1], white, red, skin, wide=2)
    F = dict(skin=skin, sh=ssh, sclera=(232, 226, 216), iris=(60, 40, 32), lash=(70, 50, 50), brow=(140, 140, 150),
             angry=0, mouth=(132, 72, 66))
    head(s, cx, ty, F, p)
    R(s, ssh, x0 + 2, ty + 9, 2, 1); R(s, ssh, x0 + 10, ty + 9, 2, 1); R(s, ssh, x0, ty + 8, 1, 1); R(s, ssh, x0 + 13, ty + 8, 1, 1)
    R(s, hair, x0 - 1, ty + 3, 2, 8); R(s, hair, x0 + 13, ty + 3, 2, 8)
    R(s, hair, cx - 3, ty + 10, 6, 1); R(s, hair, cx - 2, ty + 13, 4, 3)       # bigote y perilla
    poly(s, white, [(cx - 12, ty + 1), (cx - 6, ty - 6), (cx + 6, ty - 6), (cx + 12, ty + 1)])
    R(s, white, cx - 13, ty, 26, 2); R(s, wsh, cx + 5, ty - 5, 6, 6); R(s, red, cx - 13, ty + 1, 26, 1)
    for ry, row in enumerate(('..#..', '#.#.#', '.###.', '..#..', '.#.#.')):   # kanji del fuego (simplificado)
        for rx, ch in enumerate(row):
            if ch == '#': R(s, red, cx - 2 + rx, ty - 5 + ry, 1, 1)
    return outline(s), hl, hr


# ── Minato ──
def build_mina(p):
    s = Surface((48, 64), pygame.SRCALPHA); cx = 24; b = p['b']; sw = p['sway']; ty = 9 + b; x0 = cx - 7
    skin, ssh = (244, 210, 180), (204, 164, 136)
    hair, hhi, hsh = (252, 212, 64), (255, 244, 144), (206, 152, 36)
    cloak, csh = (242, 242, 248), (188, 188, 208)
    fl_a, fl_b = (208, 46, 36), (246, 134, 44)
    vest, vsh, vhi = (74, 110, 70), (48, 80, 52), (112, 154, 98)
    under, blue = (30, 38, 76), (36, 44, 88)
    R(s, csh, cx - 10, 27 + b, 20, 26); flames(s, 54, cx - 10 + sw, cx + 10 + sw, fl_a, fl_b, 3, 6)
    legs(s, cx, 46, 59, blue, (24, 30, 64), (34, 56, 112), p['lift'])
    R(s, under, cx - 6, 26 + b, 12, 18); R(s, vest, cx - 6, 26 + b, 12, 16); R(s, vsh, cx, 26 + b, 1, 16)
    R(s, vsh, cx - 5, 33 + b, 4, 4); R(s, vsh, cx + 1, 33 + b, 4, 4); R(s, vhi, cx - 5, 27 + b, 1, 7)
    R(s, (40, 30, 30), cx - 6, 41 + b, 12, 2)
    poly(s, cloak, [(cx - 10, 25 + b), (cx - 5, 25 + b), (cx - 5, 53), (cx - 10 + sw, 53)])
    poly(s, cloak, [(cx + 5, 25 + b), (cx + 10, 25 + b), (cx + 10 + sw, 53), (cx + 5, 53)])
    R(s, csh, cx + 7, 26 + b, 3, 26); R(s, csh, cx - 8, 40, 1, 12)
    flames(s, 54, cx - 10 + sw, cx - 4 + sw, fl_a, fl_b, 3, 6); flames(s, 54, cx + 4 + sw, cx + 10 + sw, fl_a, fl_b, 3, 6)
    R(s, cloak, cx - 10, 25 + b, 20, 3)
    hl = arm(s, (cx - 7, 28 + b), -1, p['L'][0], p['L'][1], cloak, csh, skin, wide=1)
    hr = arm(s, (cx + 7, 28 + b), 1, p['R'][0], p['R'][1], cloak, csh, skin, wide=1)
    R(s, hair, cx - 8, ty + 3, 16, 8)
    F = dict(skin=skin, sh=ssh, sclera=(246, 246, 250), iris=(60, 142, 232), lash=(110, 80, 30), brow=(196, 146, 36),
             shine=1, mouth=(174, 98, 90))
    head(s, cx, ty, F, p)
    poly(s, hair, [(x0 - 1, ty + 4), (x0 - 3, ty - 2), (x0 + 1, ty - 1), (x0 + 2, ty - 6), (x0 + 5, ty - 2), (x0 + 8, ty - 7),
                   (x0 + 10, ty - 2), (x0 + 13, ty - 5), (x0 + 14, ty - 1), (x0 + 17, ty - 2), (x0 + 15, ty + 4)])
    lock = [(x0 - 1, ty + 3), (x0 + 4, ty + 1), (x0 + 3, ty + 8), (x0 + 1, ty + 14), (x0 - 1, ty + 10)]
    poly(s, hair, lock); poly(s, hair, mir(lock, cx))
    R(s, hhi, x0 + 2, ty - 3, 1, 3); R(s, hhi, x0 + 9, ty - 4, 1, 3); R(s, hsh, x0 - 1, ty + 8, 1, 5)
    R(s, (38, 46, 104), x0, ty + 2, 14, 3); R(s, (196, 206, 222), cx - 4, ty + 2, 8, 3); R(s, (84, 96, 130), cx - 1, ty + 3, 2, 1)
    return outline(s), hl, hr


# ── poses y animaciones ──
def _P(b=0, L=(6, 8), Rt=(6, 8), lift=(0, 0), mouth=0, eyes=0, look=0, sway=0):
    return dict(b=b, L=L, R=Rt, lift=lift, mouth=mouth, eyes=eyes, look=look, sway=sway)

def make_poses():
    idle = [_P(0), _P(0), _P(1, (8, 10), (8, 10), sway=1), _P(1, (8, 10), (8, 10), sway=1), _P(1, (7, 9), (7, 9)), _P(0, eyes=2)]
    walk = []
    for k in range(6):
        sn = math.sin(k / 6 * math.tau); l = max(0, round(3 * sn)); r = max(0, round(-3 * sn))
        walk.append(_P(1 if max(l, r) >= 2 else 0, (6 + round(4 * sn), 10), (6 - round(4 * sn), 10), (l, r), sway=round(2 * sn)))
    cast = [_P(0, (30, 40), (30, 40)), _P(0, (70, 90), (70, 90), mouth=1), _P(0, (120, 140), (120, 140), mouth=1),
            _P(1, (150, 170), (150, 170), mouth=2)]
    attack = [_P(0, (12, 18), (120, 170), mouth=1), _P(0, (12, 18), (100, 110), mouth=1), _P(0, (14, 20), (55, 35), mouth=2),
              _P(0, (14, 20), (50, 40), mouth=1), _P(0, (10, 14), (30, 40))]
    charge = [_P(0, (15, -80), (15, -80)), _P(1, (18, -78), (18, -78), eyes=1)]
    hurt = [_P(0, (35, 30), (35, 30), mouth=2, eyes=2, sway=2), _P(1, (30, 25), (30, 25), mouth=2, eyes=2, sway=-1)]
    down = [_P(6, (60, 20), (60, 20), eyes=2, mouth=1)]
    win = [_P(0, (150, 170), (150, 170), mouth=1), _P(1, (160, 175), (160, 175), mouth=1)]
    return dict(idle=idle, walk=walk, cast=cast, attack=attack, charge=charge, hurt=hurt, down=down, win=win)


def make_sheet(builder, poses):
    sheet = {}
    for name, plist in poses.items():
        fr = {'r': [], 'l': []}
        for p in plist:
            surf, hl, hr = builder(p); surf = surf.convert_alpha()
            fr['r'].append((surf, hr, hl))                                   # (imagen, mano de ataque, otra mano)
            fr['l'].append((pygame.transform.flip(surf, True, False), (47 - hr[0], hr[1]), (47 - hl[0], hl[1])))
        sheet[name] = fr
    return sheet


# ── máscaras de disolución (Edo Tensei: aparecer / desvanecerse en ceniza) ──
_DM = []
def dissolve_masks():
    if _DM: return _DM
    r = random.Random(3)
    nz = [[r.random() * .6 + (y / 64) * .4 for _ in range(48)] for y in range(64)]
    for k in range(9):
        m = Surface((48, 64), pygame.SRCALPHA)
        for y in range(64):
            for x in range(48):
                if nz[y][x] >= k / 8: m.set_at((x, y), (255, 255, 255, 255))
        _DM.append(m)
    return _DM

_DC = {}
def dissolved(surf, k):
    k = clamp(int(k), 0, 8)
    if k == 0: return surf
    key = (id(surf), k)
    o = _DC.get(key)
    if o is None:
        o = surf.copy(); o.blit(dissolve_masks()[k], (0, 0), special_flags=pygame.BLEND_RGBA_MULT); _DC[key] = o
    return o


# ── otros sprites ──
def build_coffin():
    s = Surface((26, 50), pygame.SRCALPHA)
    wood, wsh, whi = (80, 54, 38), (48, 30, 24), (120, 86, 60)
    poly(s, wood, [(7, 0), (19, 0), (25, 12), (25, 49), (1, 49), (1, 12)])
    R(s, wsh, 18, 3, 7, 46); R(s, whi, 3, 12, 2, 36); R(s, wsh, 1, 14, 24, 1); R(s, wsh, 1, 40, 24, 1)
    R(s, (232, 222, 190), 4, 5, 18, 5)
    for x in range(5, 21, 3): R(s, (170, 36, 44), x, 6, 1, 3)
    pygame.draw.circle(s, (170, 36, 44), (13, 27), 6, 1); R(s, (170, 36, 44), 12, 22, 2, 10); R(s, (170, 36, 44), 8, 26, 10, 2)
    return outline(s).convert_alpha()

def build_dummy():
    s = Surface((30, 48), pygame.SRCALPHA)
    wood, wsh = (128, 90, 56), (88, 58, 38)
    R(s, wood, 13, 12, 5, 33); R(s, wsh, 16, 12, 2, 33); R(s, wood, 3, 20, 24, 4); R(s, wsh, 3, 23, 24, 1)
    for x in (3, 24): R(s, (210, 180, 96), x - 1, 18, 3, 8)                     # paja en los brazos
    disc(s, (212, 182, 98), (15, 9), 8); R(s, (170, 140, 70), 8, 13, 14, 2)
    for a in range(0, 360, 45): line(s, (226, 198, 112), (15, 9), (15 + 9 * math.cos(math.radians(a)), 9 + 9 * math.sin(math.radians(a))), 1)
    disc(s, (206, 52, 52), (15, 9), 5); disc(s, (244, 236, 224), (15, 9), 3); disc(s, (206, 52, 52), (15, 9), 1)
    R(s, (176, 146, 94), 12, 27, 7, 2); R(s, (176, 146, 94), 12, 31, 7, 2)
    R(s, (92, 92, 104), 8, 43, 15, 4); R(s, (66, 66, 80), 8, 46, 15, 1); R(s, (120, 120, 132), 9, 43, 6, 1)
    return outline(s).convert_alpha()


def serpent_head(main, dark, hi, eye, horn, scar=False, scale=1.0, open_=False):
    """Cabeza de serpiente gigante mirando a la derecha (Manda / Yamata)."""
    s = Surface((50, 44), pygame.SRCALPHA)
    jaw_y = 6 if open_ else 0
    poly(s, dark, [(4, 24 + jaw_y), (44, 22 + jaw_y), (40, 30 + jaw_y), (18, 33 + jaw_y), (6, 30 + jaw_y)])      # mandíbula
    for x in (14, 24, 33): poly(s, (244, 244, 240), [(x, 22 + jaw_y), (x + 3, 22 + jaw_y), (x + 1.5, 18 + jaw_y)])  # colmillos inferiores
    poly(s, dark, [(2, 18), (14, 6), (30, 7), (44, 16), (46, 20), (44, 22), (4, 25)])                          # cráneo
    poly(s, main, [(3, 18), (14, 7), (30, 8), (43, 16), (44, 19), (6, 21)])
    R(s, hi, 15, 8, 14, 1); R(s, hi, 30, 10, 8, 1)
    poly(s, (244, 244, 240), [(30, 21), (34, 21), (32, 27)]); poly(s, (244, 244, 240), [(40, 21), (43, 21), (41.5, 26)])
    poly(s, horn, [(12, 8), (6, 0), (9, 0), (19, 7)]); poly(s, horn, [(20, 7), (16, 0), (19, 0), (27, 7)])
    R(s, eye, 24, 11, 6, 3); R(s, (14, 8, 18), 27, 11, 1, 3)
    if scar: line(s, (236, 226, 236), (22, 8), (31, 17), 1); line(s, (170, 40, 56), (23, 8), (32, 17), 1)
    R(s, (20, 10, 24), 42, 15, 2, 1)
    if open_: poly(s, (190, 50, 70), [(24, 22), (44, 22), (46, 26), (30, 24)])
    s = outline(s)
    if scale != 1.0: s = pygame.transform.scale(s, (int(50 * scale), int(44 * scale)))
    return s.convert_alpha()


def dragon_head(style, big=False):
    pal = {'wood': ((112, 76, 44), (72, 46, 28), (160, 120, 70), (190, 255, 140), (70, 170, 70)),
           'water': ((64, 144, 238), (34, 96, 190), (176, 228, 255), (255, 255, 255), (200, 240, 255)),
           'fire': ((232, 74, 32), (150, 34, 24), (255, 196, 64), (255, 246, 170), (255, 220, 80)),
           'sand': ((210, 172, 102), (150, 116, 64), (238, 216, 152), (60, 40, 20), (190, 150, 80))}[style]
    m, d, h, e, hn = pal
    s = Surface((36, 28), pygame.SRCALPHA)
    poly(s, d, [(2, 14), (10, 7), (25, 7), (33, 13), (33, 17), (25, 21), (8, 22)])
    poly(s, m, [(3, 13), (10, 6), (25, 6), (32, 12), (32, 14), (7, 16)])
    R(s, h, 9, 7, 12, 1)
    R(s, (40, 14, 14), 14, 15, 18, 2)
    for x in (18, 23, 28): R(s, (240, 240, 236), x, 14, 1, 2)
    poly(s, hn, [(10, 7), (4, 1), (7, 1), (15, 6)]); poly(s, hn, [(17, 6), (14, 0), (17, 0), (23, 6)])
    R(s, e, 20, 9, 3, 2)
    if style == 'fire': poly(s, (255, 150, 40), [(32, 15), (36, 12), (35, 17)])
    if style == 'wood':
        for pt in ((5, 2), (14, 1), (3, 5)): R(s, (90, 200, 90), pt[0], pt[1], 2, 2)
    s = outline(s)
    if big: s = pygame.transform.scale(s, (54, 42))
    return s.convert_alpha()


_HR = {}
def rotated_head(key, spr, ang):
    """Cabeza orientada según 'ang' (rad); se vuelca si mira a la izquierda para no quedar boca abajo."""
    left = math.cos(ang) < 0
    q = int(round(math.degrees(ang) / 12.0))
    k = (key, q, left)
    r = _HR.get(k)
    if r is None:
        if len(_HR) > 400: _HR.clear()
        base = pygame.transform.flip(spr, False, True) if left else spr
        r = pygame.transform.rotate(base, -q * 12.0)
        _HR[k] = r
    return r


SHEETS = {}; COFFIN = None; DUMMY = None; DUMMY_FLASH = None; HEADS = {}


# ───────────────────────── personajes adicionales (constructor genérico) ─────────────────────────
STY = {   # peinados: puntas de la cresta (x, y) relativas a la cabeza, largo de patillas, melena trasera
    'naruto': dict(tips=[(-3, -1), (0, -7), (4, -3), (7, -8), (10, -3), (14, -7), (17, -1)], sl=7),
    'duck': dict(tips=[(-2, -2), (2, -5), (6, -4), (10, -7), (14, -4), (17, -3)], sl=8, back=('spikes',)),
    'silver': dict(tips=[(-3, -3), (1, -8), (5, -5), (9, -9), (13, -6), (17, -4)], sl=6),
    'itachi': dict(tips=[(-2, -1), (3, -3), (8, -4), (13, -3), (17, -1)], sl=12, back=('tail',)),
    'gaara': dict(tips=[(-2, -3), (2, -5), (7, -3), (11, -6), (15, -4), (17, -2)], sl=5),
    'pain': dict(tips=[(-3, -3), (0, -8), (4, -5), (8, -10), (12, -5), (16, -8), (18, -2)], sl=6),
    'long_w': dict(tips=[(-3, -2), (1, -8), (5, -4), (9, -9), (13, -4), (17, -7), (19, -1)], sl=16, back=('sheet', 11, 36)),
    'tsunade': dict(tips=[(-2, -1), (3, -3), (8, -3), (13, -3), (17, -1)], sl=10, back=('pigtails',)),
    'grunt': dict(tips=[(-2, -1), (3, -4), (8, -5), (13, -4), (17, -1)], sl=5),
}

SPECS = {
    'naruto': dict(kind='naruto', skin=(240, 200, 160), hair=(252, 214, 60), hs='naruto', top=(240, 130, 34), top2=(28, 28, 48), pants=(236, 124, 32), shoe=(40, 50, 100), eye=(60, 140, 230), band=(40, 60, 130), whisk=1),
    'sasuke': dict(kind='sasuke', skin=(244, 214, 190), hair=(24, 24, 40), hs='duck', top=(48, 56, 110), top2=(232, 232, 244), pants=(236, 236, 246), shoe=(40, 40, 70), eye=(30, 24, 36), angry=1),
    'jiraiya': dict(kind='jiraiya', skin=(230, 186, 150), hair=(238, 238, 244), hs='long_w', top=(70, 140, 84), top2=(192, 44, 44), pants=(70, 70, 110), shoe=(80, 56, 40), eye=(60, 40, 30), band=(70, 70, 92), lines=1, thick=1),
    'kakashi': dict(kind='kakashi', skin=(240, 206, 176), hair=(214, 218, 230), hs='silver', top=(36, 44, 90), top2=(84, 114, 78), pants=(36, 44, 90), shoe=(40, 44, 70), eye=(30, 24, 30), band=(40, 56, 120), mask=(34, 40, 84), cover=1),
    'itachi': dict(kind='cloak', skin=(238, 204, 176), hair=(26, 22, 30), hs='itachi', top=(22, 20, 30), top2=(196, 36, 44), pants=(30, 28, 40), shoe=(30, 26, 40), eye=(214, 34, 44), band=(50, 50, 72), tears=1),
    'gaara': dict(kind='gaara', skin=(240, 214, 196), hair=(196, 44, 44), hs='gaara', top=(86, 70, 74), top2=(170, 44, 44), pants=(70, 60, 66), shoe=(50, 44, 52), eye=(120, 200, 190), rings=1, love=1),
    'tsunade': dict(kind='tsunade', skin=(244, 212, 186), hair=(240, 208, 96), hs='tsunade', top=(62, 136, 76), top2=(120, 124, 140), pants=(50, 56, 90), shoe=(60, 50, 60), eye=(150, 100, 60), diamond=1),
    'naruto_sabio': dict(kind='sagecloak', skin=(240, 200, 160), hair=(252, 214, 60), hs='naruto', top=(196, 48, 34), top2=(28, 24, 34), pants=(236, 124, 32), shoe=(40, 50, 100), eye=(236, 200, 60), band=(40, 60, 130), whisk=1, shadow=(236, 110, 30), slit=1),
    'naruto_kcm': dict(kind='naruto', skin=(255, 226, 150), hair=(255, 236, 110), hs='naruto', top=(255, 196, 40), top2=(30, 20, 10), pants=(255, 176, 30), shoe=(110, 70, 20), eye=(255, 255, 200), band=(120, 90, 30), whisk=1, shadow=(230, 120, 20), slit=1, tails=1, marks=1),
    'sasuke_cs': dict(kind='sasuke', skin=(178, 172, 194), hair=(20, 16, 34), hs='long_w', top=(48, 56, 110), top2=(232, 232, 244), pants=(236, 236, 246), shoe=(40, 40, 70), eye=(220, 40, 50), angry=1, wings=1, marks=1),
    'sasuke_6p': dict(kind='cloak', skin=(244, 214, 190), hair=(24, 24, 40), hs='duck', top=(236, 236, 244), top2=(80, 64, 130), pants=(40, 36, 60), shoe=(40, 36, 60), eye=(176, 124, 214), noclouds=1, angry=1),
    'pain': dict(kind='cloak', skin=(232, 196, 170), hair=(236, 118, 36), hs='pain', top=(22, 20, 30), top2=(196, 36, 44), pants=(30, 28, 40), shoe=(30, 26, 40), eye=(176, 124, 214), pierce=1, angry=1),
    'e_genin': dict(kind='grunt', skin=(228, 190, 156), hair=(90, 64, 48), hs='grunt', top=(78, 92, 78), top2=(130, 130, 140), pants=(70, 70, 86), shoe=(40, 40, 50), eye=(40, 30, 30), band=(110, 110, 130), angry=1),
    'e_lanzador': dict(kind='grunt', skin=(228, 190, 156), hair=(30, 30, 40), hs='grunt', top=(40, 40, 56), top2=(60, 60, 80), pants=(34, 34, 48), shoe=(30, 30, 40), eye=(40, 30, 30), anbu=1),
    'e_escudo': dict(kind='grunt', skin=(210, 170, 130), hair=(40, 40, 48), hs='grunt', top=(90, 96, 110), top2=(60, 64, 76), pants=(60, 60, 74), shoe=(40, 40, 50), eye=(40, 30, 30), band=(130, 130, 150), angry=1, brute=1, shield=1),
    'e_veloz': dict(kind='grunt', skin=(220, 184, 150), hair=(60, 30, 90), hs='grunt', top=(60, 40, 100), top2=(40, 30, 70), pants=(50, 36, 80), shoe=(30, 24, 50), eye=(255, 60, 120), angry=1, band=(200, 60, 200)),
    'e_invocador': dict(kind='cloak', skin=(224, 190, 160), hair=(30, 70, 60), hs='grunt', top=(40, 110, 100), top2=(230, 220, 160), pants=(30, 70, 70), shoe=(30, 50, 50), eye=(255, 220, 80), noclouds=1),
    'e_bomba': dict(kind='grunt', skin=(226, 186, 150), hair=(150, 60, 30), hs='grunt', top=(190, 70, 40), top2=(236, 150, 60), pants=(120, 50, 40), shoe=(60, 30, 30), eye=(255, 240, 100), band=(240, 230, 200), angry=1, tags=1),
    'kisame': dict(kind='cloak', skin=(104, 146, 196), hair=(34, 44, 70), hs='pain', top=(22, 20, 30), top2=(196, 36, 44), pants=(30, 28, 40), shoe=(30, 26, 40), eye=(20, 20, 30), gills=1, bigsword=1, angry=1),
    'e_bruto': dict(kind='grunt', skin=(210, 160, 120), hair=(60, 30, 24), hs='grunt', top=(140, 52, 44), top2=(90, 40, 36), pants=(66, 50, 50), shoe=(40, 30, 30), eye=(40, 20, 20), thick=1, scar=1, angry=1, brute=1),
}


def hair_front(s, x0, ty, cx, c, st):
    hi = tint(c, 1.3); tips = st['tips']; pts = [(x0 - 1, ty + 4)]
    for k, (tx_, ty_) in enumerate(tips):
        if k: pts.append((x0 + (tips[k - 1][0] + tx_) / 2, ty - 1))
        pts.append((x0 + tx_, ty + ty_))
    pts.append((x0 + 15, ty + 4)); poly(s, c, pts)
    R(s, c, x0 - 1, ty + 1, 16, 3); sl = st['sl']; R(s, c, x0 - 2, ty + 3, 3, sl); R(s, c, x0 + 13, ty + 3, 3, sl)
    lock = [(x0, ty + 2), (x0 + 6, ty + 1), (x0 + 4, ty + 6), (x0, ty + 8)]
    poly(s, c, lock); poly(s, c, mir(lock, cx))
    for tx_, ty_ in tips[1:4]: R(s, hi, x0 + tx_, ty + ty_ + 1, 1, 2)


def build_ninja(p, sp):
    s = Surface((48, 64), pygame.SRCALPHA); cx = 24; b = p['b']; sw = p['sway']; ty = 9 + b; x0 = cx - 7
    k = sp['kind']; skin = sp['skin']; ssh = tint(skin, .78); hair = sp['hair']; st = STY[sp['hs']]
    top, top2 = sp['top'], sp['top2']; tsh = tint(top, .7); t2sh = tint(top2, .75)
    back = st.get('back')
    if back:
        if back[0] == 'sheet': poly(s, hair, [(cx - back[1], ty + 2), (cx + back[1], ty + 2), (cx + back[1] + 1 + sw, ty + back[2] - 6), (cx + 6 + sw, ty + back[2]), (cx - 6 + sw, ty + back[2]), (cx - back[1] - 1 + sw, ty + back[2] - 6)])
        elif back[0] == 'tail': poly(s, hair, [(cx + 3, ty + 3), (cx + 10, ty + 8), (cx + 11 + sw, ty + 30), (cx + 8 + sw, ty + 35), (cx + 6 + sw, ty + 20)])
        elif back[0] == 'pigtails':
            lk = [(x0 - 2, ty + 6), (x0 - 6, ty + 10), (x0 - 7 + sw, ty + 32), (x0 - 3 + sw, ty + 35), (x0 - 1, ty + 14)]; poly(s, hair, lk); poly(s, hair, mir(lk, cx))
        else: poly(s, hair, [(x0 + 1, ty + 2), (x0 - 4, ty + 9), (x0 + 18, ty + 9), (x0 + 13, ty + 2)])
    if sp.get('bigsword'): poly(s, (150, 154, 170), [(cx + 5, 6 + b), (cx + 17, 2 + b), (cx + 19, 52), (cx + 7, 56)]); [line(s, (236, 236, 240), (cx + 6, yy + b), (cx + 18, yy - 4 + b), 2) for yy in range(12, 52, 8)]
    if sp.get('tails'):                                                           # nueve colas de chakra
        for i in range(9):
            a_ = -2.75 + i * .27; line(s, (255, 150, 30), (cx, 46 + b), (cx + math.cos(a_) * 23, 46 + b + math.sin(a_) * 23 - 6), 4); line(s, (255, 226, 120), (cx, 46 + b), (cx + math.cos(a_) * 22, 46 + b + math.sin(a_) * 22 - 6), 1)
    if sp.get('wings'):                                                           # alas del sello maldito
        wl = [(cx - 6, 30 + b), (cx - 20, 16 + b), (cx - 23, 28 + b), (cx - 18, 34 + b), (cx - 22, 45 + b), (cx - 10, 40 + b)]
        poly(s, (52, 34, 80), wl); poly(s, (52, 34, 80), mir(wl, cx)); line(s, (120, 70, 160), wl[1], wl[2], 1); line(s, (120, 70, 160), mir([wl[1]], cx)[0], mir([wl[2]], cx)[0], 1)
    if k == 'gaara':                                                              # calabaza de arena
        pygame.draw.ellipse(s, (206, 170, 100), Rect(cx + 3, 24 + b, 13, 22)); pygame.draw.ellipse(s, (160, 124, 70), Rect(cx + 10, 26 + b, 6, 18)); R(s, (110, 70, 40), cx + 5, 25 + b, 3, 3)
    legs(s, cx, 44, 59, sp['pants'], tint(sp['pants'], .7), sp['shoe'], p['lift'])
    wide = 0; sleeve, slsh, fore = top, tsh, None
    if k == 'cloak':
        poly(s, top, [(cx - 8, 25 + b), (cx + 8, 25 + b), (cx + 10 + sw, 54), (cx - 10 + sw, 54)]); R(s, tsh, cx + 4, 26 + b, 4, 28); R(s, top2, cx - 1, 28 + b, 2, 26)
        for ccx, ccy in (() if sp.get('noclouds') else ((-4, 34), (4, 42), (-5, 48))): disc(s, (236, 236, 240), (cx + ccx, ccy + b // 2), 3); disc(s, top2, (cx + ccx, ccy + b // 2), 2)
        R(s, top2, cx - 6, 24 + b, 12, 3); R(s, tint(top2, .7), cx - 6, 27 + b, 12, 1); wide = 2; slsh = top2
    elif k == 'sagecloak':
        R(s, (236, 124, 32), cx - 7, 25 + b, 14, 19); R(s, (166, 86, 22), cx + 3, 25 + b, 4, 19); R(s, (30, 30, 60), cx - 7, 25 + b, 14, 3)
        poly(s, top, [(cx - 10, 25 + b), (cx - 5, 25 + b), (cx - 5, 54), (cx - 10 + sw, 54)]); poly(s, top, [(cx + 5, 25 + b), (cx + 10, 25 + b), (cx + 10 + sw, 54), (cx + 5, 54)])
        R(s, tsh, cx + 7, 26 + b, 3, 26); R(s, top, cx - 10, 25 + b, 20, 3); flames(s, 54, cx - 10 + sw, cx - 4 + sw, top2, (240, 120, 30), 3, 6); flames(s, 54, cx + 4 + sw, cx + 10 + sw, top2, (240, 120, 30), 3, 6)
        wide = 1; slsh = top2
    elif k == 'naruto':
        R(s, top, cx - 7, 25 + b, 14, 19); R(s, tsh, cx + 3, 25 + b, 4, 19); R(s, top2, cx - 7, 25 + b, 14, 3); R(s, top2, cx, 28 + b, 1, 14); R(s, (30, 30, 60), cx - 7, 39 + b, 14, 2)
    elif k == 'sasuke':
        R(s, top, cx - 7, 25 + b, 14, 19); R(s, tsh, cx + 3, 25 + b, 4, 19); R(s, (74, 84, 144), cx - 6, 24 + b, 12, 4)
        R(s, (130, 90, 170), cx - 8, 36 + b, 16, 3); R(s, (100, 64, 140), cx + 3, 38 + b, 4, 6)
    elif k == 'jiraiya':
        poly(s, top, [(cx - 8, 25 + b), (cx + 8, 25 + b), (cx + 10 + sw, 53), (cx - 10 + sw, 53)]); R(s, tsh, cx + 4, 26 + b, 4, 26)
        R(s, top2, cx - 8, 25 + b, 5, 22); R(s, top2, cx + 3, 25 + b, 5, 22); R(s, (50, 40, 60), cx - 8, 38 + b, 16, 3); wide = 1; slsh = top2
    elif k == 'kakashi':
        R(s, top, cx - 7, 25 + b, 14, 19); R(s, top2, cx - 6, 25 + b, 12, 16); R(s, tint(top2, .7), cx, 25 + b, 1, 16)
        R(s, tint(top2, .7), cx - 5, 33 + b, 4, 4); R(s, tint(top2, .7), cx + 1, 33 + b, 4, 4); R(s, sp['mask'], cx - 4, 24 + b, 8, 3); fore = (190, 196, 212)
    elif k == 'gaara':
        R(s, top, cx - 7, 25 + b, 14, 19); R(s, tsh, cx + 3, 25 + b, 4, 19); R(s, tint(top, 1.25), cx - 6, 24 + b, 12, 4)
        line(s, top2, (cx - 7, 25 + b), (cx + 6, 40 + b), 2); R(s, (50, 40, 46), cx - 8, 38 + b, 16, 3)
    elif k == 'tsunade':
        R(s, top2, cx - 6, 25 + b, 12, 19); R(s, tint(top2, .75), cx + 2, 25 + b, 4, 19)
        poly(s, top, [(cx - 9, 25 + b), (cx - 4, 25 + b), (cx - 4, 52), (cx - 9 + sw, 52)]); poly(s, top, [(cx + 5, 25 + b), (cx + 10, 25 + b), (cx + 10 + sw, 52), (cx + 5, 52)])
        R(s, (240, 240, 240), cx - 8, 32 + b, 2, 4); R(s, (110, 64, 150), cx - 6, 38 + b, 12, 3); wide = 1
    else:                                                                         # grunt
        R(s, top2, cx - 7, 25 + b, 14, 19); R(s, top, cx - 6, 25 + b, 12, 17); R(s, tint(top, .7), cx, 25 + b, 1, 17)
        R(s, tint(top, .7), cx - 5, 33 + b, 4, 4); R(s, tint(top, .7), cx + 1, 33 + b, 4, 4); R(s, (40, 34, 34), cx - 7, 41 + b, 14, 2); sleeve, slsh = top2, t2sh
        if sp.get('brute'):
            for sd in (-1, 1): x = cx - 12 if sd < 0 else cx + 6; R(s, top, x, 24 + b, 6, 6); R(s, tint(top, 1.4), x, 24 + b, 6, 1); R(s, tsh, x, 29 + b, 6, 1)
    hl = arm(s, (cx - 7, 28 + b), -1, p['L'][0], p['L'][1], sleeve, slsh, skin, wide=wide, fore=fore)
    hr = arm(s, (cx + 7, 28 + b), 1, p['R'][0], p['R'][1], sleeve, slsh, skin, wide=wide, fore=fore)
    if sp.get('shield'): R(s, (80, 86, 100), cx - 17, 26 + b, 10, 18); R(s, (180, 186, 200), cx - 16, 27 + b, 8, 16); R(s, (220, 70, 60), cx - 14, 32 + b, 4, 4)
    if sp.get('tags'):
        for yy in (29, 34, 39): R(s, (246, 240, 220), cx - 4 + yy % 3, yy + b, 3, 4); R(s, (200, 40, 30), cx - 3 + yy % 3, yy + 1 + b, 1, 2)
    F = dict(skin=skin, sh=ssh, sclera=(240, 236, 232), iris=sp['eye'], lash=(32, 20, 26), brow=sp.get('brow', tint(hair, .6) if sum(hair) > 200 else tint(hair, 1.2)),
             thick=sp.get('thick', 0), angry=sp.get('angry', 0), mouth=tint(skin, .62), shine=1, shadow=sp.get('shadow'), slit=sp.get('slit'))
    head(s, cx, ty, F, p)
    if sp.get('whisk'):
        for yy in (9, 10, 11): R(s, tint(skin, .6), x0, ty + yy, 2, 1); R(s, tint(skin, .6), x0 + 12, ty + yy, 2, 1)
    if sp.get('gills'):
        for yy in (9, 10, 11): R(s, (30, 40, 76), x0, ty + yy, 3, 1); R(s, (30, 40, 76), x0 + 11, ty + yy, 3, 1)
    if sp.get('marks'):
        for xx in (x0 + 1, x0 + 11): R(s, (28, 10, 34), xx, ty + 9, 1, 4); R(s, (28, 10, 34), xx + (1 if xx < cx else -1), ty + 12, 1, 1)
    if sp.get('tears'): R(s, tint(skin, .7), x0 + 3, ty + 9, 1, 3); R(s, tint(skin, .7), x0 + 10, ty + 9, 1, 3)
    if sp.get('rings'): R(s, (60, 44, 70), x0 + 2, ty + 9, 4, 1); R(s, (60, 44, 70), x0 + 8, ty + 9, 4, 1); R(s, (60, 44, 70), x0 + 2, ty + 6, 4, 1); R(s, (60, 44, 70), x0 + 8, ty + 6, 4, 1)
    if sp.get('lines'): R(s, (190, 40, 40), x0 + 3, ty + 9, 1, 4); R(s, (190, 40, 40), x0 + 10, ty + 9, 1, 4)
    if sp.get('scar'): R(s, (150, 80, 70), x0 + 9, ty + 6, 1, 5)
    if sp.get('pierce'):
        for px_, py_ in ((1, 8), (12, 8), (3, 11), (10, 11), (6, 5), (7, 5)): R(s, (200, 200, 212), x0 + px_, ty + py_, 1, 1)
    hair_front(s, x0, ty, cx, hair, st)
    if sp.get('band'):
        R(s, sp['band'], x0 - 1, ty + 2, 16, 3); R(s, (196, 206, 222), cx - 4, ty + 2, 8, 3); R(s, (84, 96, 130), cx - 1, ty + 3, 2, 1)
        if sp.get('tears'): line(s, (30, 30, 40), (cx - 4, ty + 4), (cx + 3, ty + 2), 1)
    if sp.get('cover'): R(s, sp['band'], x0 + 1, ty + 5, 6, 5); R(s, (196, 206, 222), x0 + 2, ty + 6, 3, 3)
    if sp.get('mask'): R(s, sp['mask'], x0, ty + 9, 14, 5); R(s, tint(sp['mask'], 1.4), x0 + 3, ty + 9, 8, 1); R(s, tint(sp['mask'], .8), x0 + 3, ty + 13, 8, 1)
    if sp.get('anbu'):
        R(s, (238, 238, 240), x0, ty + 1, 14, 12); R(s, (30, 30, 46), x0 + 3, ty + 6, 3, 2); R(s, (30, 30, 46), x0 + 8, ty + 6, 3, 2)
        R(s, (196, 40, 40), x0 + 6, ty + 1, 2, 11); R(s, (196, 40, 40), x0 + 1, ty + 10, 3, 1); R(s, (196, 40, 40), x0 + 10, ty + 10, 3, 1)
    if sp.get('love'): R(s, (204, 32, 36), x0 + 4, ty + 1, 3, 3); R(s, skin, x0 + 5, ty + 2, 1, 1)
    if sp.get('diamond'): R(s, (130, 60, 190), cx - 1, ty + 3, 2, 2)
    return outline(s), hl, hr


def build_all_sprites():
    global COFFIN, DUMMY, DUMMY_FLASH
    poses = make_poses()
    for name, fn in (('oro', build_oro), ('hash', build_hash), ('tobi', build_tobi), ('hiru', build_hiru), ('mina', build_mina)):
        SHEETS[name] = make_sheet(fn, poses)
    for name, sp in SPECS.items():
        SHEETS[name] = make_sheet(lambda p, sp=sp: build_ninja(p, sp), poses)
    COFFIN = build_coffin(); DUMMY = build_dummy()
    DUMMY_FLASH = DUMMY.copy(); DUMMY_FLASH.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGB_ADD)
    for key, pal, big in (('manda', ((130, 72, 178), (84, 44, 124), (186, 128, 224), (244, 204, 44), (214, 156, 84)), 1.5),
                          ('yama', ((74, 68, 112), (46, 42, 78), (130, 120, 176), (255, 70, 70), (150, 140, 190)), .62),
                          ('mouth', ((236, 230, 214), (150, 130, 170), (255, 255, 255), (250, 200, 50), (210, 190, 230)), 2.0)):
        HEADS[key] = serpent_head(*pal, scar=(key == 'manda'), scale=big)
        HEADS[key + '_open'] = serpent_head(*pal, scar=(key == 'manda'), scale=big, open_=True)
    for st in ('wood', 'water', 'fire', 'sand'):
        HEADS[st] = dragon_head(st); HEADS[st + '_big'] = dragon_head(st, True)
    dissolve_masks(); build_kurama_sprites(); load_custom_sprites()


CUSTOM_SLOTS = ('lee',)    # hueco que solo aparece en el plantel si aportas tu propio arte

def load_custom_sprites(folder='sprites_custom'):
    """Si existe sprites_custom/<nombre>.png (mismo formato que --exportar: celdas de 48x64, una fila por animación),
    esa hoja sustituye a la generada. El hueco 'lee' no trae arte propio: solo entra en el plantel si pones sprites_custom/lee.png."""
    if not os.path.isdir(folder): return 0
    poses = make_poses(); n = 0
    for fn in sorted(os.listdir(folder)):
        name, ext = os.path.splitext(fn)
        if ext.lower() != '.png' or (name not in SHEETS and name not in CUSTOM_SLOTS): continue
        try: img = pygame.image.load(os.path.join(folder, fn)).convert_alpha()
        except Exception as e: print('No se pudo cargar', fn, e); continue
        if name not in SHEETS: SHEETS[name] = {an: {'r': [None] * len(pl), 'l': [None] * len(pl)} for an, pl in poses.items()}
        sh = SHEETS[name]
        for r, an in enumerate(sh.keys()):
            for c in range(len(sh[an]['r'])):
                cell = Surface((48, 64), pygame.SRCALPHA)
                if (c + 1) * 48 <= img.get_width() and (r + 1) * 64 <= img.get_height(): cell.blit(img, (0, 0), (c * 48, r * 64, 48, 64))
                cell = cell.convert_alpha(); o_r = sh[an]['r'][c] or (None, (40, 38), (8, 38)); o_l = sh[an]['l'][c] or (None, (7, 38), (39, 38))
                sh[an]['r'][c] = (cell, o_r[1], o_r[2]); sh[an]['l'][c] = (pygame.transform.flip(cell, True, False), o_l[1], o_l[2])
        n += 1
    if 'lee' in SHEETS and 'lee' not in HEROES: HEROES.append('lee')
    if n: print('Sprites personalizados cargados:', n)
    return n


def export_sprites(folder='sprites_export'):
    """Guarda cada hoja de sprites como PNG (filas = animaciones, columnas = fotogramas) para retocarla en Aseprite, etc."""
    os.makedirs(folder, exist_ok=True)
    for name, sh in SHEETS.items():
        anims = list(sh.keys()); cols = max(len(sh[a]['r']) for a in anims)
        img = Surface((cols * 48, len(anims) * 64), pygame.SRCALPHA)
        for r, a in enumerate(anims):
            for c, fr in enumerate(sh[a]['r']): img.blit(fr[0], (c * 48, r * 64))
        pygame.image.save(img, os.path.join(folder, name + '.png'))
    with open(os.path.join(folder, 'LEEME.txt'), 'w', encoding='utf-8') as f:
        f.write('Celdas de 48x64 px. Filas, de arriba abajo: ' + ', '.join(next(iter(SHEETS.values())).keys()) + '\n')
    return len(SHEETS)


# ───────────────────────── efectos (técnicas) ─────────────────────────
class Fx:
    layer = 1
    def __init__(self): self.t = 0.; self.dead = False
    def update(self, dt): self.t += dt
    def draw(self, w): pass


def ring_glow(w, x, y, rx, ry, col, a, n=18, r=3):
    for k in range(n):
        an = k / n * math.tau
        glow(w, x + math.cos(an) * rx, y + math.sin(an) * ry, r, col, a)

def bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        u = i / n; a = (1 - u) ** 3; b = 3 * u * (1 - u) ** 2; c = 3 * u * u * (1 - u); d = u ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out

def sample_trail(trail, spacing, length):
    """Puntos del rastro cada 'spacing' px desde la cabeza hacia atrás, hasta 'length'."""
    out = [trail[-1]]; acc = 0.; need = spacing
    for i in range(len(trail) - 1, 0, -1):
        ax, ay = trail[i]; bx, by = trail[i - 1]; seg = math.hypot(ax - bx, ay - by)
        if seg <= 0: continue
        while need <= acc + seg:
            t = (need - acc) / seg; out.append((ax + (bx - ax) * t, ay + (by - ay) * t)); need += spacing
            if need > length: return out
        acc += seg
    return out

def draw_body(w, pts, r0, r1, c1, c2, hi):
    """Cuerpo de serpiente/dragón: pts va de la cola a la cabeza."""
    n = len(pts)
    rad = [lerp(r0, r1, k / max(1, n - 1)) for k in range(n)]
    for k, p in enumerate(pts): disc(w, tint(c1, .4), p, rad[k] + 1)
    for k, p in enumerate(pts):
        disc(w, c1 if (k // 2) % 2 == 0 else c2, p, rad[k])
    for k in range(0, n, 2): w.fill(hi, (int(pts[k][0] - rad[k] * .4), int(pts[k][1] - rad[k] * .5), 2, 1))

def snake_head(w, x, y, ang, r=4.5, col=(238, 232, 208), eye=(250, 214, 40)):
    c, s_ = math.cos(ang), math.sin(ang)
    disc(w, tint(col, .4), (x, y), r + 1); disc(w, tint(col, .4), (x + c * r * .9, y + s_ * r * .9), r * .7 + 1)
    disc(w, col, (x, y), r); disc(w, col, (x + c * r * .9, y + s_ * r * .9), r * .7)
    for sg in (-1, 1):
        w.fill(eye, (int(x + c * r * .3 - s_ * sg * r * .55), int(y + s_ * r * .3 + c * sg * r * .55), 2, 1))
    if int(G.time * 10) % 2 == 0:
        line(w, (214, 50, 74), (x + c * r * 1.4, y + s_ * r * 1.4), (x + c * r * 2.2, y + s_ * r * 2.2), 1)


class Boom(Fx):
    def __init__(self, x, y, r=26, col=(255, 190, 80), life=.5, shake=0, debris=14):
        super().__init__(); self.x, self.y, self.r, self.col, self.life = x, y, r, col, life
        if shake: G.shake = max(G.shake, shake)
        emit(x, y, debris, col, spd=r * 3.2, life=.55, size=2, grav=120, glw=True)
        emit(x, y + 4, debris // 2, (150, 130, 110), spd=r * 1.6, life=.6, size=2, grav=-10, drag=1.5)
    def update(self, dt):
        self.t += dt; self.dead = self.t > self.life
    def draw(self, w):
        u = clamp(self.t / self.life, 0, 1); e = ease_out(u); rr = self.r * e; a = 1 - u
        glow(w, self.x, self.y, rr * 1.7 + 4, self.col, a)
        if u < .4: disc(w, mixc(self.col, (255, 255, 255), .75), (self.x, self.y), rr * .55 * (1 - u / .4) + 1)
        ring_glow(w, self.x, self.y + 2, rr, rr * .38, mixc(self.col, (255, 255, 255), .4), a * .9, 22, 3)


class SealFx(Fx):
    layer = 0
    def __init__(self, x, y, col, life=1.6, rad=34):
        super().__init__(); self.x, self.y, self.col, self.life, self.rad = x, y, col, life, rad
    def update(self, dt):
        self.t += dt; self.dead = self.t > self.life
    def draw(self, w):
        u = self.t / self.life; a = min(1, u * 5) * min(1, (1 - u) * 4)
        r = self.rad * (.6 + .4 * ease_out(u * 3))
        ring_glow(w, self.x, self.y, r, r * .36, self.col, a * .8, 26, 2)
        ring_glow(w, self.x, self.y, r * .62, r * .22, self.col, a * .6, 16, 2)
        for k in range(8):
            an = self.t * 2.2 + k * math.pi / 4
            glow(w, self.x + math.cos(an) * r * .82, self.y + math.sin(an) * r * .3, 3, (255, 255, 255), a * .7)
        glow(w, self.x, self.y, r * 1.1, self.col, a * .35)


class ZapFx(Fx):
    """Destello lineal (Hiraishin)."""
    def __init__(self, a, b, life=.2, col=(255, 236, 120), width=4):
        super().__init__(); self.a, self.b, self.life, self.col, self.wd = a, b, life, col, width
    def update(self, dt):
        self.t += dt; self.dead = self.t > self.life
    def draw(self, w):
        u = self.t / self.life; k = 1 - u
        line(w, mixc((0, 0, 0), self.col, k), self.a, self.b, max(1, int(self.wd * k)))
        line(w, (255, 255, 255), self.a, self.b, 1)
        n = 8
        for i in range(n + 1):
            glow(w, lerp(self.a[0], self.b[0], i / n), lerp(self.a[1], self.b[1], i / n), 6, self.col, k * .8)


class SnakeFx(Fx):
    """Serpiente que sale de la manga (mordisco básico y Hebi Ráfaga)."""
    def __init__(self, x, y, tx, ty, delay=0., reach=135, dmg=12, kb=0., col=None):
        super().__init__(); self.x0, self.y0 = x, y
        d = math.hypot(tx - x, ty - y) or 1
        self.ux, self.uy = (tx - x) / d, (ty - y) / d
        self.len = max(50, min(d, reach)); self.t = -delay; self.dmg = dmg; self.kb = kb
        self.seen = set(); self.ph = rnd.uniform(0, 6.28); self.ext = 0.; self.started = False
    def head(self): return self.x0 + self.ux * self.len * self.ext, self.y0 + self.uy * self.len * self.ext
    def update(self, dt):
        self.t += dt
        if self.t < 0: return
        if not self.started: self.started = True; AU.play('snake', .45)
        o, h, b = .2, .12, .26
        if self.t < o: self.ext = ease_out(self.t / o)
        elif self.t < o + h: self.ext = 1.
        elif self.t < o + h + b: self.ext = 1 - ((self.t - o - h) / b) ** 2
        else: self.dead = True; return
        hx, hy = self.head()
        if self.ext > .55 and G.hit(hx, hy, 8, self.dmg, (self.x0, self.y0), self.kb, self.seen):
            AU.play('hit', .55); emit(hx, hy, 8, (230, 220, 200), spd=60, life=.3)
    def draw(self, w):
        if self.t < 0 or self.dead: return
        hx, hy = self.head(); n = 16; px, py = -self.uy, self.ux; pts = []
        for k in range(n + 1):
            u = k / n; off = math.sin(u * 7 - self.t * 22 + self.ph) * 5 * min(1, u * 2.5)
            pts.append((self.x0 + (hx - self.x0) * u + px * off, self.y0 + (hy - self.y0) * u + py * off))
        for k, p in enumerate(pts): disc(w, (30, 20, 40), p, 2.9 + 1.6 * k / n)
        for k, p in enumerate(pts): disc(w, (238, 232, 208) if (k // 2) % 2 == 0 else (110, 78, 118), p, 1.9 + 1.6 * k / n)
        snake_head(w, pts[-1][0], pts[-1][1], math.atan2(pts[-1][1] - pts[-3][1], pts[-1][0] - pts[-3][0]), 4.6)


class ArmFx(SnakeFx):
    """Brazo estirado de Orochimaru, con serpientes enroscadas."""
    def __init__(self, x, y, tx, ty):
        super().__init__(x, y, tx, ty, reach=175, dmg=26, kb=-80.)
    def draw(self, w):
        if self.dead: return
        hx, hy = self.head(); px, py = -self.uy, self.ux
        sx, sy = self.x0 + self.ux * 26 * min(1, self.ext * 3), self.y0 + self.uy * 26 * min(1, self.ext * 3)
        line(w, (30, 20, 40), (self.x0, self.y0), (hx, hy), 7)
        line(w, (236, 230, 222), (sx, sy), (hx, hy), 5); line(w, (190, 180, 188), (sx + px * 2, sy + py * 2), (hx + px * 2, hy + py * 2), 1)
        line(w, (222, 218, 214), (self.x0, self.y0), (sx, sy), 8); line(w, (126, 68, 158), (sx, sy), (sx + px * 3, sy + py * 3), 2)
        prev = None
        for k in range(24):
            u = k / 23; off = math.sin(u * 20 - self.t * 14) * 3
            p = (sx + (hx - sx) * u + px * off, sy + (hy - sy) * u + py * off)
            if prev: line(w, (130, 80, 170), prev, p, 1)
            prev = p
        closed = self.t > .32
        if closed: disc(w, (236, 230, 222), (hx, hy), 4); disc(w, (190, 180, 188), (hx + 1, hy + 1), 2)
        else:
            for a in (-.8, -.3, .2, .7):
                an = math.atan2(self.uy, self.ux) + a; line(w, (236, 230, 222), (hx, hy), (hx + math.cos(an) * 7, hy + math.sin(an) * 7), 2)
        glow(w, hx, hy, 12, (170, 90, 220), .7)


class StaffFx(SnakeFx):
    """Enma transformado en vara extensible."""
    def __init__(self, x, y, tx, ty):
        super().__init__(x, y, tx, ty, reach=118, dmg=26, kb=70.)
    def draw(self, w):
        if self.dead: return
        hx, hy = self.head()
        line(w, (40, 24, 12), (self.x0, self.y0), (hx, hy), 5); line(w, (130, 80, 36), (self.x0, self.y0), (hx, hy), 3)
        for i in range(1, 9):
            u = i / 9; line(w, (236, 196, 72), (lerp(self.x0, hx, u) - self.uy * 2, lerp(self.y0, hy, u) + self.ux * 2),
                            (lerp(self.x0, hx, u) + self.uy * 2, lerp(self.y0, hy, u) - self.ux * 2), 1)
        disc(w, (40, 24, 12), (hx, hy), 5); disc(w, (246, 206, 80), (hx, hy), 4); disc(w, (255, 244, 170), (hx - 1, hy - 1), 2)
        glow(w, hx, hy, 14, (255, 170, 60), .8)


class SlashFx(Fx):
    """Tajo de la espada Kusanagi."""
    def __init__(self, x, y, ang, r=46, dmg=32, col=(130, 190, 255), delay=0.):
        super().__init__(); self.x, self.y, self.ang, self.r, self.dmg = x, y, ang, r, dmg; self.seen = set(); self.life = .3; self.col = col; self.t = -delay; self.snd = False
    def update(self, dt):
        self.t += dt; self.dead = self.t > self.life
        if self.t >= 0 and not self.snd: self.snd = True; AU.play('slash', .8)
        if .05 < self.t < .2:
            for rr in (self.r * .42, self.r * .72, self.r):
                if G.hit(self.x + math.cos(self.ang) * rr, self.y + math.sin(self.ang) * rr, 19, self.dmg, (self.x, self.y), 90, self.seen):
                    AU.play('hit', .7); G.shake = max(G.shake, 2)
    def draw(self, w):
        if self.t < 0: return
        u = self.t / self.life; p = ease_out(min(1, u * 1.7)); fade = 1 - u
        a0 = self.ang - 1.2; a1 = a0 + 2.4 * p
        steps = 14
        for k in range(steps + 1):
            an = lerp(a0, a1, k / steps); tail = k / steps
            px, py = self.x + math.cos(an) * self.r, self.y + math.sin(an) * self.r * .8
            glow(w, px, py, 7, self.col, fade * tail)
            if k > 0 and tail > .3:
                pan = lerp(a0, a1, (k - 1) / steps)
                line(w, mixc(tint(self.col, .45), (255, 255, 255), tail), (self.x + math.cos(pan) * self.r, self.y + math.sin(pan) * self.r * .8), (px, py), 2 if tail > .6 else 1)


class Dragon(Fx):
    """Dragón de madera / agua / fuego que serpentea hasta el objetivo."""
    COL = {'wood': ((118, 80, 46), (86, 58, 34), (160, 120, 70), (120, 255, 140), 'wood'),
           'water': ((70, 150, 240), (46, 112, 212), (196, 238, 255), (130, 210, 255), 'water'),
           'fire': ((240, 90, 34), (255, 150, 46), (255, 238, 156), (255, 150, 50), 'boom'),
           'sand': ((210, 172, 102), (172, 134, 76), (240, 222, 164), (236, 200, 120), 'puff')}
    def __init__(self, x, y, tx, ty, style, speed=190., dmg=28, r=7, length=74, amp=9, big=False, aoe=26):
        super().__init__(); self.x0, self.y0 = x, y
        self.dist = max(40., math.hypot(tx - x, ty - y)); self.ux, self.uy = (tx - x) / self.dist, (ty - y) / self.dist
        self.px, self.py = -self.uy, self.ux; self.style, self.speed, self.dmg, self.r = style, speed * SPD, dmg, r
        self.length, self.amp, self.big, self.aoe = length, amp, big, aoe
        self.trav = 0.; self.trail = [(x, y)]; self.done = None
    def pos(self, trav):
        u = trav / self.dist
        off = self.amp * math.sin(trav * .085) * min(1, trav / 28) * (1 - clamp((u - .82) / .18, 0, 1))
        return self.x0 + self.ux * trav + self.px * off, self.y0 + self.uy * trav + self.py * off
    def update(self, dt):
        self.t += dt
        if self.done is None:
            self.trav = min(self.dist, self.trav + self.speed * dt)
            self.trail.append(self.pos(self.trav))
            if len(self.trail) > 420: del self.trail[:60]
            x, y = self.trail[-1]; c = self.COL[self.style][3]
            emit(x, y, 1, c, spd=22, life=.4, glw=self.style != 'wood', grav=-14 if self.style == 'fire' else 20, size=2 if self.big else 1)
            if self.trav >= self.dist:
                self.done = 0.
                G.fx.append(Boom(x, y, self.aoe + (16 if self.big else 0), c, .6, shake=9 if self.big else 4, debris=22 if self.big else 12))
                G.hit(x, y, self.aoe, self.dmg, (self.x0, self.y0), 70)
                AU.play(self.COL[self.style][4], .85)
                if self.big: G.flash = max(G.flash, .35)
        else:
            self.done += dt; self.dead = self.done > .45
    def draw(self, w):
        k = 1 - (self.done or 0) / .45
        pts = sample_trail(self.trail, 3.4, self.length * k)
        if len(pts) < 2: return
        c1, c2, hi, gl, _ = self.COL[self.style]
        rr = self.r * (1.35 if self.big else 1.0)
        draw_body(w, pts[::-1], 1.5, rr * .85, c1, c2, hi)
        if self.style == 'wood':
            for i in range(3, len(pts), 5): disc(w, (84, 184, 84), (pts[i][0], pts[i][1] - rr * .7), 2)
        else:
            for i in range(0, len(pts), 4): glow(w, pts[i][0], pts[i][1], rr + 3, gl, .45)
        hx, hy = pts[0]; ref = pts[min(2, len(pts) - 1)]
        ang = math.atan2(hy - ref[1], hx - ref[0]) if (hx, hy) != ref else math.atan2(self.uy, self.ux)
        spr = rotated_head(self.style + ('_big' if self.big else ''), HEADS[self.style + ('_big' if self.big else '')], ang)
        w.blit(spr, (int(hx - spr.get_width() / 2), int(hy - spr.get_height() / 2)))
        if self.style != 'wood': glow(w, hx, hy, rr * 2.4, gl, .8)


class WoodSpikes(Fx):
    """Puños/pinchos de madera de Hashirama que brotan del suelo."""
    def __init__(self, x, y, tx, ty, n=6, pts=None):
        super().__init__(); self.seen = set(); self.fired = set()
        if pts is None:
            ux, uy = norm(tx - x, ty - y)
            pts = [(x + ux * (26 + k * 22) + rnd.uniform(-3, 3), clamp(y + uy * (26 + k * 22), YMIN - 12, YMAX + 2)) for k in range(n)]
        self.sp = [(px, py, k * .07) for k, (px, py) in enumerate(pts)]; self.life = len(pts) * .07 + .75
    def update(self, dt):
        self.t += dt
        for k, (sx, sy, dl) in enumerate(self.sp):
            u = self.t - dl
            if u >= 0 and k not in self.fired:
                self.fired.add(k); emit(sx, sy, 8, (130, 100, 70), spd=50, life=.4, grav=80, size=2); emit(sx, sy - 6, 4, (110, 220, 110), spd=40, life=.5, grav=30, glw=True)
            if 0 <= u < .12: G.hit(sx, sy - 12, 13, 11, (sx, sy + 20), 40, self.seen)
        self.dead = self.t > self.life
    def draw(self, w):
        for sx, sy, dl in self.sp:
            u = self.t - dl
            if u < 0: continue
            h = 36 * (ease_out(u / .13) if u < .45 else max(0., 1 - (u - .45) / .22))
            if h < 2: continue
            glow(w, sx, sy - h * .5, 14, (60, 200, 90), .35)
            poly(w, (30, 20, 14), [(sx - 5, sy + 1), (sx + 5, sy + 1), (sx + 3, sy - h * .6), (sx, sy - h - 1), (sx - 3, sy - h * .6)])
            poly(w, (126, 88, 52), [(sx - 4, sy), (sx + 4, sy), (sx + 2, sy - h * .6), (sx, sy - h), (sx - 2, sy - h * .6)])
            poly(w, (86, 58, 36), [(sx, sy - h), (sx + 2, sy - h * .6), (sx + 4, sy), (sx, sy)])
            if h > 14:
                line(w, (86, 58, 36), (sx - 1, sy - h * .3), (sx - 6, sy - h * .45), 1); line(w, (86, 58, 36), (sx + 1, sy - h * .5), (sx + 6, sy - h * .65), 1)
                disc(w, (84, 184, 84), (sx - 6, sy - h * .45), 2); disc(w, (110, 214, 110), (sx + 6, sy - h * .65), 2)


class BuddhaHand(Fx):
    """Shinsusenju: la mano gigante del Buda de mil manos aplasta el campo."""
    def __init__(self, tx, ty, pal=None, col=(110, 255, 130)):
        super().__init__(); self.tx, self.ty = tx, ty; self.hit_done = False; AU.play('wood', .8)
        self.pal = pal or ((130, 92, 56), (88, 58, 36), (176, 134, 84), (36, 22, 16)); self.col = col
    def tip_y(self):
        t = self.t
        if t < .6: return lerp(-100, self.ty + 2, ease_in(t / .6))
        if t < 1.15: return self.ty + 2
        return lerp(self.ty + 2, -110, ease_in((t - 1.15) / .5))
    def update(self, dt):
        self.t += dt
        if not self.hit_done and self.t >= .6:
            self.hit_done = True; x, y = self.tx, self.ty
            G.fx.append(Boom(x, y - 6, 62, self.col, .8, shake=12, debris=30)); G.flash = max(G.flash, .4)
            G.hit(x, y - 12, 64, 85, (x, y + 30), 100); AU.play('boom', 1.0)
            G.fx.append(WoodSpikes(0, 0, 0, 0, pts=[(x + math.cos(a) * 46, y + math.sin(a) * 18) for a in [k * math.tau / 8 for k in range(8)]]))
        self.dead = self.t > 1.7
    def draw(self, w):
        x = self.tx; y = self.tip_y(); by = y - 34
        wood, shade, hi, dark = self.pal
        parts = [(x - 11, -6, 22, by - 24 + 6), (x - 22, by - 30, 44, 30)]
        for dx, ln in ((-19, 26), (-8, 33), (3, 35), (14, 30)): parts.append((x + dx, by, 8, ln))
        glow(w, x, y - 20, 50, self.col, .3 + .25 * (self.t > .6))
        for rx, ry, rw, rh in parts: R(w, dark, rx - 1, ry - 1, rw + 2, rh + 2)
        poly(w, dark, [(x + 21, by - 22), (x + 36, by - 6), (x + 31, by + 8), (x + 19, by - 4)])
        for rx, ry, rw, rh in parts:
            R(w, wood, rx, ry, rw, rh); R(w, shade, rx + rw - 2, ry, 2, rh); R(w, hi, rx + 1, ry, 1, rh)
        poly(w, wood, [(x + 22, by - 21), (x + 35, by - 6), (x + 30, by + 7), (x + 20, by - 4)])
        for dx in (-19, -8, 3, 14): R(w, shade, x + dx, by + 12, 8, 1); R(w, shade, x + dx, by + 22, 8, 1)
        for mx, my in ((x - 18, by - 22), (x + 8, by - 10), (x - 6, by - 28), (x + 2, -2)): R(w, (70, 140, 62), mx, my, 6, 2)


class Wave(Fx):
    """Daibakusui Shoha: una ola gigante barre el campo."""
    def __init__(self, x, d):
        super().__init__(); self.d = d; self.x = x; self.sp = 310. * SPD; self.life = (LW + 130) / self.sp + .3; self.seen = set()
        AU.play('water', 1.0); G.shake = max(G.shake, 5)
    def update(self, dt):
        self.t += dt; self.x += self.d * self.sp * dt
        for yy in range(YMIN - 20, YMAX + 12, 22): G.hit(self.x, yy, 26, 70, (self.x - self.d * 60, yy), 110, self.seen)
        if -20 < self.x < LW + 20:
            for _ in range(2): emit(self.x + self.d * 4, rnd.uniform(YMIN - 10, YMAX), 1, (220, 244, 255), spd=70, life=.4, grav=90, ang=-math.pi / 2, spread=1.5, size=2)
        self.dead = self.t > self.life
    def draw(self, w):
        d = self.d
        lanes = [int(YMIN - 4 + k * (YMAX - YMIN + 16) / 4) for k in range(5)]
        for ly in lanes:
            x = self.x - d * (ly - lanes[0]) * .12
            def hh(u): return 8 + 42 * math.exp(-u / 17) + 3 * math.sin(u * .4 + self.t * 12 + ly)
            top = [(x - d * u, ly - hh(u)) for u in range(0, 96, 4)]
            body = [(x + d * 7, ly - hh(0) * .5)] + top + [(x - d * 96, ly), (x + d * 3, ly)]
            poly(w, (24, 70, 150), [(px, py + 1) for px, py in body]); poly(w, (50, 118, 220), body)
            pygame.draw.lines(w, (214, 246, 255), False, [(int(px), int(py)) for px, py in top], 2)
            for u in (14, 34, 58): line(w, (96, 168, 250), (x - d * u, ly - hh(u) * .55), (x - d * (u + 14), ly - hh(u + 14) * .5), 1)
            glow(w, x, ly - 20, 26, (80, 160, 255), .45)


def rasengan(w, x, y, r, t):
    glow(w, x, y, r * 2.6, (70, 150, 255), .9)
    disc(w, (70, 160, 255), (x, y), r); disc(w, (170, 224, 255), (x, y), max(1, r * .74))
    for j in range(16):
        a = t * 13 + j * .62; rr = r * (j / 16) * .95
        w.fill((255, 255, 255), (int(x + math.cos(a) * rr), int(y + math.sin(a) * rr), 1, 1))
    for k in range(3):
        a = t * 9 + k * 2.1; w.fill((230, 246, 255), (int(x + math.cos(a) * r * 1.05), int(y + math.sin(a) * r * 1.05), 2, 2))


class RasenSlam(Fx):
    """Rasengan gigante: Minato salta al objetivo y lo estampa."""
    def __init__(self, h, tx, ty, dmg=90, rad=50):
        super().__init__(); self.h = h; h.lock = True; self.home = (h.x, h.y); self.tx, self.ty = tx, ty; self.dmg, self.rad = dmg, rad
        self.dest = (tx - h.face * 24, clamp(ty + 1, YMIN, YMAX)); self.step = 0
        G.fx.append(ZapFx((h.x, h.y - 24), (self.dest[0], self.dest[1] - 24))); h.vis = False; AU.play('zap', .8)
    def update(self, dt):
        self.t += dt; h = self.h
        if self.step == 0 and self.t >= .08:
            self.step = 1; h.x, h.y = self.dest; h.vis = True; h.play('attack', .5); h.face = 1 if self.tx >= h.x else -1
        if self.step == 1 and self.t >= .34:
            self.step = 2; x, y = self.tx, self.ty - 14
            G.fx.append(Boom(x, y, self.rad + 4, (150, 214, 255), .8, shake=11, debris=34)); G.flash = max(G.flash, .45)
            G.hit(x, y, self.rad, self.dmg, self.dest, 130); AU.play('boom', 1.0)
        if self.step == 2 and self.t >= .95:
            self.step = 3; G.fx.append(ZapFx((h.x, h.y - 24), (self.home[0], self.home[1] - 24))); h.vis = False; AU.play('zap', .6)
        if self.step == 3 and self.t >= 1.05:
            h.x, h.y = self.home; h.vis = True; h.lock = False; self.dead = True
    def draw(self, w):
        if 1 <= self.step <= 1:
            r = 11 + 9 * ease_out((self.t - .08) / .26)
            rasengan(w, self.h.x + self.h.face * 14, self.h.y - 30, r, self.t)
        if self.step == 2:
            u = clamp((self.t - .34) / .6, 0, 1); x, y = self.tx, self.ty - 14
            for k in range(3):
                rr = (14 + 44 * u) * (1 - k * .2); a = (1 - u)
                for j in range(14):
                    an = self.t * 10 + j / 14 * math.tau + k
                    glow(w, x + math.cos(an) * rr, y + math.sin(an) * rr * .5, 3, (200, 236, 255), a)
            rasengan(w, x, y, max(1, 20 * (1 - u)), self.t)


class MandaFx(Fx):
    """Kuchiyose: Manda emerge del suelo, ruge y muerde a los enemigos."""
    layer = 0
    def __init__(self, bx, by, d):
        super().__init__(); self.bx, self.by, self.d = bx, by, d; self.life = 10.5
        self.hx, self.hy = bx, by; self.cool = 2.0; self.mode = 'idle'; self.lt = 0.; self.tx = self.ty = 0.; self.open = False; self.ang = 0.
        G.fx.append(SealFx(bx, by, (180, 100, 230), 1.8, 44)); AU.play('summon'); G.shake = max(G.shake, 6)
        emit(bx, by - 6, 30, (190, 180, 200), spd=90, life=.9, size=3, drag=1.5, grav=-20)
    def rest(self): return self.bx + self.d * 20 + 12 * math.sin(self.t * 1.1), self.by - 92 + 6 * math.sin(self.t * 1.7)
    def update(self, dt):
        self.t += dt
        if self.t > self.life: self.dead = True; return
        rx, ry = self.rest()
        if self.mode == 'idle':
            k = min(1, 5 * dt); self.hx += (rx - self.hx) * k; self.hy += (ry - self.hy) * k
            self.ang = math.atan2(.35, self.d); self.open = False
            self.cool -= dt
            if self.cool <= 0 and self.t > 1.5 and self.t < self.life - 1.5:
                tg = G.nearest_dummy(self.hx, self.hy)
                if tg:
                    self.mode = 'lunge'; self.lt = 0.; self.tx, self.ty = tg.x, tg.y - 14; self.bit = False; AU.play('roar', .8)
                else: self.cool = .5
        else:
            self.lt += dt; t = self.lt; wx, wy = rx - sgn(self.tx - rx) * 12, ry - 14
            self.ang = math.atan2(self.ty - self.hy, self.tx - self.hx)
            if t < .35: u = ease_out(t / .35); self.hx, self.hy = lerp(rx, wx, u), lerp(ry, wy, u)
            elif t < .5: u = ease_in((t - .35) / .15); self.hx, self.hy = lerp(wx, self.tx, u), lerp(wy, self.ty, u); self.open = True
            elif t < .8:
                self.hx, self.hy = self.tx, self.ty
                if not self.bit:
                    self.bit = True; G.hit(self.tx, self.ty, 34, 50, (self.bx, self.by), 110)
                    G.fx.append(Boom(self.tx, self.ty + 4, 34, (200, 170, 130), .6, shake=7)); AU.play('boom', .8)
                if t > .62: self.open = False
            elif t < 1.1: u = ease_out((t - .8) / .3); self.hx, self.hy = lerp(self.tx, rx, u), lerp(self.ty, ry, u)
            else: self.mode = 'idle'; self.cool = rnd.uniform(1.2, 2.0)
    def draw(self, w):
        amt = ease_out(min(1, self.t / 1.4)) * (1 if self.t < self.life - .9 else max(0., (self.life - self.t) / .9))
        hx = lerp(self.bx, self.hx, amt); hy = lerp(self.by + 6, self.hy, amt); d = self.d
        pts = bezier((self.bx, self.by + 6), (self.bx + d * 62, self.by - 24), (hx - d * 34, hy + 62), (hx, hy), 36)
        ring(w, (20, 10, 30), (self.bx, self.by + 3), 26, 7, 0)
        draw_body(w, pts[:-3], 15, 12, (132, 74, 180), (104, 56, 150), (190, 134, 226))
        key = 'manda_open' if self.open else 'manda'
        spr = rotated_head('m' + key, HEADS[key], self.ang)
        w.blit(spr, (int(hx - spr.get_width() / 2), int(hy - spr.get_height() / 2)))
        glow(w, self.bx, self.by, 30, (150, 60, 200), .3 * amt)


class YamataFx(Fx):
    """Yamata no Orochi: ocho cabezas que atacan sin parar."""
    layer = 0
    def __init__(self, bx, by):
        super().__init__(); self.bx, self.by = bx, by - 4; self.life = 8.8
        self.h = [dict(x=bx, y=by, mode='idle', lt=0., cool=.9 + i * .22, tx=0., ty=0., bit=False, open=False, ang=0.) for i in range(8)]
        G.fx.append(SealFx(bx, by, (140, 90, 220), 1.6, 40)); AU.play('summon'); AU.play('roar', .6); G.shake = max(G.shake, 6)
    def rest(self, i): return self.bx + (i - 3.5) * 25, self.by - 84 + abs(i - 3.5) * 5 - 8 * math.sin(self.t * 1.9 + i * .9)
    def update(self, dt):
        self.t += dt
        if self.t > self.life: self.dead = True; return
        for i, hd in enumerate(self.h):
            rx, ry = self.rest(i)
            if hd['mode'] == 'idle':
                k = min(1, 6 * dt); hd['x'] += (rx - hd['x']) * k; hd['y'] += (ry - hd['y']) * k; hd['open'] = False
                hd['ang'] = math.atan2(-.5, (i - 3.5) * .3 + .01)
                hd['cool'] -= dt
                if hd['cool'] <= 0 and self.t > 1.1 + i * .1 and self.t < self.life - 1.2:
                    tg = G.random_dummy()
                    if tg: hd['mode'] = 'lunge'; hd['lt'] = 0.; hd['tx'], hd['ty'] = tg.x + rnd.uniform(-8, 8), tg.y - 14; hd['bit'] = False
                    else: hd['cool'] = .5
            else:
                hd['lt'] += dt; t = hd['lt']
                hd['ang'] = math.atan2(hd['ty'] - hd['y'], hd['tx'] - hd['x'])
                if t < .14: u = ease_out(t / .14); hd['x'], hd['y'] = lerp(rx, rx, u), lerp(ry, ry - 10, u)
                elif t < .26: u = ease_in((t - .14) / .12); hd['x'], hd['y'] = lerp(rx, hd['tx'], u), lerp(ry - 10, hd['ty'], u); hd['open'] = True
                elif t < .42:
                    hd['x'], hd['y'] = hd['tx'], hd['ty']
                    if not hd['bit']:
                        hd['bit'] = True; G.hit(hd['tx'], hd['ty'], 16, 22, (self.bx, self.by), 60); AU.play('hit', .5)
                        emit(hd['tx'], hd['ty'], 8, (160, 150, 200), spd=70, life=.3, glw=True)
                elif t < .7: u = ease_out((t - .42) / .28); hd['x'], hd['y'] = lerp(hd['tx'], rx, u), lerp(hd['ty'], ry, u); hd['open'] = False
                else: hd['mode'] = 'idle'; hd['cool'] = rnd.uniform(.5, 1.5)
    def draw(self, w):
        glow(w, self.bx, self.by, 36, (110, 70, 190), .4)
        ring(w, (20, 10, 30), (self.bx, self.by + 2), 26, 7, 0)
        order = sorted(range(8), key=lambda i: -abs(i - 3.5))
        for i in order:
            hd = self.h[i]; amt = ease_out(clamp((self.t - i * .12) / .8, 0, 1)) * (1 if self.t < self.life - .8 else max(0., (self.life - self.t) / .8))
            if amt <= 0: continue
            hx = lerp(self.bx, hd['x'], amt); hy = lerp(self.by, hd['y'], amt); sx = self.bx + (i - 3.5) * 4
            pts = bezier((sx, self.by + 2), (sx + (i - 3.5) * 6, self.by - 40), (hx - (i - 3.5) * 3, hy + 40), (hx, hy), 22)
            draw_body(w, pts[:-2], 5.2, 3.6, (76, 70, 116), (56, 52, 92), (136, 126, 184))
            key = 'yama_open' if hd['open'] else 'yama'
            spr = rotated_head('y' + key, HEADS[key], hd['ang'])
            w.blit(spr, (int(hx - spr.get_width() / 2), int(hy - spr.get_height() / 2)))
            glow(w, hx, hy, 8, (255, 60, 60), .35)


# ───────────────────────── escenarios ─────────────────────────
THEMES = [
    dict(name='Konoha · atardecer', sky=[(0, (14, 12, 40)), (46, (48, 28, 86)), (86, (122, 60, 114)), (116, (228, 130, 104)), (140, (246, 172, 112))],
         stars=70, moon=((252, 246, 224), (120, 100, 150)), r1=(92, 56, 112), r2=(64, 40, 88), mon='hokage', village=True,
         gtop=(82, 92, 66), gbot=(30, 38, 38), arena=(96, 80, 66), tree=((24, 36, 54), (30, 46, 64), (22, 32, 48)), cloud=((176, 100, 140), (232, 148, 128)), rain=False, fog=None, fire=16),
    dict(name='Bosque de la Muerte', sky=[(0, (6, 14, 20)), (60, (14, 34, 40)), (110, (30, 66, 64)), (140, (60, 98, 84))],
         stars=40, moon=((214, 240, 226), (70, 130, 110)), r1=(20, 50, 50), r2=(14, 36, 38), mon='trees', village=False,
         gtop=(40, 58, 44), gbot=(14, 24, 22), arena=(58, 50, 42), tree=((10, 26, 26), (14, 34, 32), (8, 20, 22)), cloud=((40, 80, 80), (90, 140, 120)), rain=False, fog=(120, 170, 150), fire=30),
    dict(name='Valle del Fin · tormenta', sky=[(0, (40, 46, 64)), (60, (70, 80, 104)), (110, (112, 124, 146)), (140, (150, 160, 176))],
         stars=0, moon=None, r1=(86, 98, 122), r2=(62, 72, 96), mon='valley', village=False,
         gtop=(96, 104, 112), gbot=(50, 56, 70), arena=(112, 118, 128), tree=((40, 56, 66), (48, 66, 76), (34, 48, 58)), cloud=((90, 98, 120), (140, 150, 172)), rain=True, fog=(170, 184, 200), fire=0),
]


def build_background(ti=0):
    th = THEMES[ti % len(THEMES)]; r = random.Random(11 + ti); S = SC
    def Ps(sf, c, pts): poly(sf, c, [(x * S, y * S) for x, y in pts])
    def Rs(sf, c, x, y, w, h): R(sf, c, x * S, y * S, max(1, w * S), max(1, h * S))
    def Ds(sf, c, p, rad): disc(sf, c, (p[0] * S, p[1] * S), rad * S)
    def Gs(sf, c, p, rx, ry, w=1): ring(sf, c, (p[0] * S, p[1] * S), rx * S, ry * S, w)
    sky = Surface((LW, LH)); stops = [(a * S, b) for a, b in th['sky']]
    for y in range(LH):
        yy = y // 4 * 4; col = stops[-1][1]
        for k in range(len(stops) - 1):
            if yy <= stops[k + 1][0]:
                a, b = stops[k], stops[k + 1]; col = mixc(a[1], b[1], clamp((yy - a[0]) / (b[0] - a[0]), 0, 1)); break
        sky.fill(col, (0, y, LW, 1))
    for _ in range(int(th['stars'] * S * S)):
        x, y = r.randrange(LW), r.randrange(0, int(84 * S)); v = r.choice((150, 200, 255)); sky.fill((v, v, min(255, v + 20)), (x, y, 1, 1))
    if th['moon']:
        mc, gc = th['moon']; glow(sky, 318 * S * .96, 38 * S, int(34 * S), gc, .8); Ds(sky, mc, (318 * .96, 38), 14)
        Ds(sky, tint(mc, .88), (313 * .96, 34), 3); Ds(sky, tint(mc, .88), (323 * .96, 43), 4); Ds(sky, tint(mc, .92), (321 * .96, 31), 2)
    land = Surface((LW, LH), pygame.SRCALPHA)
    def ridge(base, amp, step, col, seed):
        rr = random.Random(seed); pts = [(0, LH)]
        for x in range(0, LW + int(step * S), max(2, int(step * S))): pts.append((x, (base - rr.randint(0, amp)) * S))
        pts += [(LW + 40, LH)]; poly(land, col, pts)
    ridge(112, 30, 14, th['r1'], 1 + ti); ridge(122, 22, 10, th['r2'], 2 + ti)
    if th['mon'] == 'hokage':
        Ps(land, (74, 56, 94), [(30, 132), (40, 94), (52, 72), (80, 62), (130, 58), (176, 62), (208, 76), (228, 102), (240, 132)])
        Ps(land, (96, 76, 112), [(52, 72), (80, 62), (130, 58), (176, 62), (208, 76), (200, 78), (130, 66), (80, 70)])
        for i in range(4):
            fx, fy = 60 + i * 35, 72
            Rs(land, (106, 88, 122), fx, fy, 26, 38); Rs(land, (86, 68, 104), fx + 20, fy, 6, 38); hair = (58, 44, 70)
            if i == 0: Rs(land, hair, fx - 3, fy - 3, 32, 8); Rs(land, hair, fx - 3, fy, 5, 30); Rs(land, hair, fx + 24, fy, 5, 30)
            if i == 1:
                for k in range(5): Ps(land, (190, 190, 210), [(fx + k * 6, fy + 2), (fx + k * 6 + 3, fy - 8), (fx + k * 6 + 6, fy + 2)])
            if i == 2: Ps(land, (120, 96, 128), [(fx - 5, fy + 3), (fx + 6, fy - 9), (fx + 20, fy - 9), (fx + 31, fy + 3)])
            if i == 3:
                for k in range(5): Ps(land, (214, 180, 70), [(fx + k * 6 - 2, fy + 3), (fx + k * 6 + 2, fy - 10), (fx + k * 6 + 6, fy + 3)])
            Rs(land, (62, 46, 74), fx + 4, fy + 12, 6, 3); Rs(land, (62, 46, 74), fx + 16, fy + 12, 6, 3)
            Rs(land, (70, 54, 84), fx + 12, fy + 17, 3, 8); Rs(land, (70, 54, 84), fx + 8, fy + 30, 10, 2)
    elif th['mon'] == 'valley':
        for sd in (0, 1):
            bx = 30 if sd == 0 else 290
            Ps(land, (70, 80, 102), [(bx - 24, 132), (bx - 10, 92), (bx + 50, 92), (bx + 70, 132)])
            Rs(land, (96, 108, 128), bx + 4, 52, 34, 44); Ds(land, (110, 122, 142), (bx + 21, 44), 12)
            Rs(land, (80, 92, 112), bx + 28, 52, 10, 44); line(land, (96, 108, 128), ((bx + (36 if sd == 0 else 6)) * S, 60 * S), ((bx + (56 if sd == 0 else -14)) * S, 40 * S), int(6 * S))
        Rs(land, (210, 224, 240), 168, 80, 48, 52)
        for k in range(14): Rs(land, (150, 176, 204), 170 + k * 3, 80, 1, 52)
        glow(land, 192 * S, 130 * S, int(30 * S), (180, 200, 230), .6)
    elif th['mon'] == 'trees':
        for x in range(0, 384, 34):
            tw = r.randint(9, 14); Rs(land, (26, 40, 38), x, 30, tw, 100); Rs(land, (16, 28, 28), x + tw - 3, 30, 3, 100)
            for yy in range(40, 120, 18): Rs(land, (50, 82, 56), x + r.randint(0, tw - 2), yy, 2, 4)
            Ds(land, (14, 32, 32), (x + tw // 2, 28), r.randint(18, 26))
    if th['village']:
        for x0_, x1_ in ((0, 40), (232, 384)):
            x = x0_
            while x < x1_:
                w_ = r.randint(10, 18); h_ = r.randint(7, 16); Rs(land, (44, 28, 64), x, 126 - h_, w_, h_)
                Ps(land, (30, 20, 52), [(x - 2, 126 - h_), (x + w_ / 2, 126 - h_ - 6), (x + w_ + 2, 126 - h_)])
                for wx in range(x + 2, x + w_ - 2, 5):
                    if r.random() < .6: Rs(land, (255, 206, 110), wx, 126 - h_ + 3 + r.randint(0, 3), 2, 2)
                x += w_ + r.randint(0, 3)
    for x in range(-6, 392, 8):
        h_ = r.randint(14, 28); c = r.choice(th['tree']); Ds(land, c, (x, 126 - h_ // 2), 7 + r.randint(0, 3)); Rs(land, c, x - 2, 120, 4, 10)
    gt, gb = th['gtop'], th['gbot']; H0 = int(128 * S)
    for y in range(H0, LH): land.fill(mixc(gt, gb, ((y - H0) / (LH - H0)) ** .8), (0, y, LW, 1))
    for _ in range(int(1400 * S * S)):
        x, y = r.randrange(LW), r.randrange(H0 + 3, LH); base = mixc(gt, gb, ((y - H0) / (LH - H0)) ** .8); land.fill(tint(base, r.choice((.8, .9, 1.15, 1.25))), (x, y, 1, 1))
    ac = th['arena']; acy = (YMIN + YMAX) // 2 + 8; ring(land, ac, (LW // 2, acy), 176 * S, 40 * S, 0)
    for _ in range(int(1300 * S * S)):
        a = r.random() * math.tau; d = math.sqrt(r.random()); x = LW // 2 + math.cos(a) * 172 * S * d; y = acy + math.sin(a) * 38 * S * d
        land.fill(tint(ac, r.choice((.85, .95, 1.1, 1.2))), (int(x), int(y), 1, 1))
    for k in range(50):
        a = k / 50 * math.tau; x = LW // 2 + math.cos(a) * 176 * S; y = acy + math.sin(a) * 40 * S; R(land, (110, 108, 120), x - 3, y - 2, 6, 4); R(land, (74, 72, 86), x - 3, y + 1, 6, 1)
    for _ in range(int((90 if ti != 2 else 20) * S)):
        x, y = r.randrange(LW), r.randrange(H0 + 8, LH)
        for dx in (-1, 0, 1): R(land, (62, 110, 60), x + dx, y - 2 + abs(dx), 1, 3 - abs(dx))
    for side in (0, 1):
        bx = 0 if side == 0 else LW; sg = 1 if side == 0 else -1
        poly(land, (12, 18, 28), [(bx, 0), (bx + sg * 30 * S, 0), (bx + sg * 22 * S, 90 * S), (bx + sg * 26 * S, 135 * S), (bx, 135 * S)])
        for cx_, cy_, rr in ((30, 18, 26), (22, 44, 22), (36, 62, 18), (14, 84, 20)):
            disc(land, (14, 24, 34), (bx + sg * cx_ * S, cy_ * S), rr * S); disc(land, (20, 34, 44), (bx + sg * (cx_ - 5) * S, (cy_ - 5) * S), rr * S * .6)
    if th['fog']:
        for k in range(int(26 * S)):
            fx_, fy_ = r.randrange(LW), r.randrange(int(112 * S), int(150 * S)); fog = Surface((int(90 * S), int(16 * S)), pygame.SRCALPHA)
            pygame.draw.ellipse(fog, th['fog'] + (34,), Rect(0, 0, int(90 * S), int(16 * S))); land.blit(fog, (fx_ - int(45 * S), fy_))
    clouds = []
    for k in range(3):
        c = Surface((int(70 * S), int(22 * S)), pygame.SRCALPHA)
        for j in range(5):
            ex, ey = (10 + j * 11 + r.randint(-3, 3)) * S, (11 + r.randint(-3, 3)) * S
            pygame.draw.ellipse(c, th['cloud'][0], Rect(int(ex - 12 * S), int(ey - 5 * S), int(26 * S), int(11 * S))); pygame.draw.ellipse(c, th['cloud'][1], Rect(int(ex - 10 * S), int(ey - 6 * S), int(20 * S), int(6 * S)))
        clouds.append(c.convert_alpha())
    vig = Surface((LW, LH), pygame.SRCALPHA); nv = int(26 * S)
    for i in range(nv): pygame.draw.rect(vig, (8, 4, 18, int(120 * (1 - i / nv) ** 2)), Rect(i, i, LW - 2 * i, LH - 2 * i), 1)
    return sky.convert(), land.convert_alpha(), clouds, vig.convert_alpha()


# ───────────────────────── efectos nuevos ─────────────────────────
def bolt(w, a, b, col=(190, 220, 255), wd=2, n=9, amp=7):
    """Rayo en zigzag (se redibuja cada fotograma, por eso parpadea)."""
    dx, dy = b[0] - a[0], b[1] - a[1]; d = math.hypot(dx, dy) or 1; px, py = -dy / d, dx / d; pts = [a]
    for i in range(1, n):
        u = i / n; o = rnd.uniform(-amp, amp) * (1 - abs(u - .5) * .6); pts.append((a[0] + dx * u + px * o, a[1] + dy * u + py * o))
    pts.append(b); ip = [(int(x), int(y)) for x, y in pts]
    pygame.draw.lines(w, tint(col, .45), False, ip, wd + 2); pygame.draw.lines(w, col, False, ip, wd); pygame.draw.lines(w, (255, 255, 255), False, ip, 1)
    return pts


class Lightning(Fx):
    def __init__(self, a, b, life=.22, col=(190, 220, 255), wd=2):
        super().__init__(); self.a, self.b, self.life, self.col, self.wd = a, b, life, col, wd; AU.play('zap', .5)
    def update(self, dt): self.t += dt; self.dead = self.t > self.life
    def draw(self, w):
        bolt(w, self.a, self.b, self.col, self.wd); glow(w, self.b[0], self.b[1], 12, self.col, 1 - self.t / self.life)


class Proj(Fx):
    """Proyectil: fuego, agua, kunai, agujas, cuervos, rocas, arena y Rasenshuriken."""
    SND = {'fire': 'fire', 'water': 'water', 'kunai': 'whoosh', 'needle': 'whoosh', 'shuriken': 'charge', 'crow': 'whoosh', 'rock': 'whoosh', 'sand': 'puff', 'rod': 'whoosh', 'bijuu': 'charge', 'iarrow': 'charge'}
    def __init__(self, x, y, tx, ty, style, speed=210., dmg=10, delay=0., r=6, aoe=20):
        super().__init__(); self.x0, self.y0, self.x, self.y = x, y, x, y
        d = math.hypot(tx - x, ty - y) or 1; self.ux, self.uy = (tx - x) / d, (ty - y) / d
        self.dist = d; self.trav = 0.; self.t = -delay; self.speed, self.dmg, self.r, self.aoe, self.style = speed * SPD, dmg, r, aoe, style
        self.trail = []; self.stuck = None; self.started = False
    def update(self, dt):
        self.t += dt
        if self.t < 0: return
        if self.stuck is not None:
            self.stuck += dt; self.dead = self.stuck > 1.1; return
        st = self.style
        if not self.started: self.started = True; AU.play(self.SND[st], .5)
        self.trav += self.speed * dt; m = min(self.trav, self.dist)
        self.x = self.x0 + self.ux * m; self.y = self.y0 + self.uy * m
        self.trail.append((self.x, self.y)); del self.trail[:-9]
        if st == 'fire': emit(self.x, self.y, 2, (255, 150, 40), spd=24, life=.35, glw=True, grav=-20)
        elif st == 'water': emit(self.x, self.y, 1, (150, 210, 255), spd=16, life=.3)
        elif st == 'shuriken': emit(self.x, self.y, 2, (170, 225, 255), spd=40, life=.35, glw=True)
        elif st == 'sand': emit(self.x, self.y, 1, (214, 180, 110), spd=18, life=.3)
        elif st in ('bijuu', 'iarrow'): emit(self.x, self.y, 2, (200, 150, 255), spd=40, life=.35, glw=True)
        if self.trav < self.dist: return
        src = (self.x0, self.y0); x, y = self.x, self.y
        if st == 'fire':
            G.fx.append(Boom(x, y, self.aoe + 8, (255, 150, 50), .5, shake=3)); G.hit(x, y, self.aoe, self.dmg, src, 70); AU.play('boom', .35); self.dead = True
        elif st == 'shuriken':
            G.fx.append(Boom(x, y, self.aoe + 14, (170, 225, 255), .8, shake=10, debris=30)); G.hit(x, y, self.aoe, self.dmg, src, 110)
            AU.play('boom', .8); G.flash = max(G.flash, .3); self.dead = True
        elif st in ('bijuu', 'iarrow'):
            G.fx.append(Boom(x, y, self.aoe + 10, (190, 120, 255) if st == 'bijuu' else (220, 190, 255), .9, shake=13, debris=34)); G.hit(x, y, self.aoe, self.dmg, src, 120)
            AU.play('boom', 1.0); G.flash = max(G.flash, .4); self.dead = True
        elif st == 'rock':
            G.fx.append(Boom(x, y, self.aoe, (180, 160, 130), .5, shake=5)); G.hit(x, y, self.aoe, self.dmg, src, 80); AU.play('boom', .4); self.dead = True
        elif st in ('water', 'sand', 'crow'):
            G.fx.append(Boom(x, y, 14, {'water': (130, 200, 255), 'sand': (220, 190, 120), 'crow': (120, 80, 170)}[st], .3, debris=8))
            G.hit(x, y, 12, self.dmg, src, 40); AU.play('hit', .4); self.dead = True
        else:
            G.hit(x, y, 9, self.dmg, src, 30); AU.play('hit', .4); emit(x, y, 6, (255, 236, 130), spd=50, life=.25, glw=True); self.stuck = 0.
    def draw(self, w):
        if self.t < 0 or self.dead: return
        x, y, r, st = self.x, self.y, self.r, self.style; ux, uy = self.ux, self.uy; px, py = -uy, ux
        if st in ('kunai', 'needle'):
            if self.stuck is None and len(self.trail) > 1: line(w, (255, 236, 130) if st == 'kunai' else (220, 230, 240), self.trail[0], (x, y), 1)
            if st == 'needle': line(w, (200, 212, 226), (x - ux * 6, y - uy * 6), (x + ux * 4, y + uy * 4), 1); return
            poly(w, (30, 30, 44), [(x + ux * 6, y + uy * 6), (x + px * 2, y + py * 2), (x - ux * 4, y - uy * 4), (x - px * 2, y - py * 2)])
            line(w, (210, 220, 236), (x + ux * 5, y + uy * 5), (x - ux * 2, y - uy * 2), 1); disc(w, (150, 150, 164), (x - ux * 6, y - uy * 6), 2)
            glow(w, x, y, 6, (255, 220, 90), .5 if self.stuck is None else .5 * max(0, 1 - self.stuck)); return
        if st == 'shuriken':
            k_ = r / 6.; glow(w, x, y, int(24 * k_), (90, 170, 255), .9)
            for k in range(4):
                a = self.t * 22 + k * math.pi / 2
                poly(w, (150, 210, 255), [(x + math.cos(a) * 12 * k_, y + math.sin(a) * 12 * k_), (x + math.cos(a + .5) * 5 * k_, y + math.sin(a + .5) * 5 * k_), (x + math.cos(a + 1.1) * 3 * k_, y + math.sin(a + 1.1) * 3 * k_)])
            disc(w, (230, 246, 255), (x, y), 5 * k_); disc(w, (255, 255, 255), (x, y), 2 * k_); return
        if st == 'rod':
            line(w, (10, 8, 16), (x - ux * 7, y - uy * 7), (x + ux * 7, y + uy * 7), 3); line(w, (80, 70, 100), (x - ux * 7, y - uy * 7), (x + ux * 7, y + uy * 7), 1)
            glow(w, x + ux * 7, y + uy * 7, 6, (170, 90, 230), .7); return
        if st == 'bijuu':
            glow(w, x, y, 30, (200, 140, 60), .8); glow(w, x, y, 20, (150, 70, 220), .8); rr = r + 4 + int(2 * math.sin(self.t * 30))
            disc(w, (8, 4, 14), (x, y), r + 2); ring(w, (255, 190, 60), (x, y), rr, rr, 1); disc(w, (40, 16, 60), (x, y), r); return
        if st == 'iarrow':
            tip = (x + ux * 16, y + uy * 16); tail = (x - ux * 22, y - uy * 22); glow(w, x, y, 26, (190, 140, 255), .9)
            line(w, (60, 30, 110), tail, tip, 5); line(w, (230, 200, 255), tail, tip, 3); line(w, (255, 255, 255), tail, tip, 1)
            poly(w, (230, 200, 255), [(tip[0] + ux * 8, tip[1] + uy * 8), (tip[0] + px * 6, tip[1] + py * 6), (tip[0] - ux * 2, tip[1] - uy * 2), (tip[0] - px * 6, tip[1] - py * 6)]); return
        if st == 'crow':
            f = math.sin(self.t * 34) * 4; disc(w, (24, 18, 34), (x, y), 2.5)
            line(w, (24, 18, 34), (x, y), (x - px * 6, y - py * 6 - f), 2); line(w, (24, 18, 34), (x, y), (x + px * 6, y + py * 6 - f), 2)
            w.fill((200, 40, 60), (int(x + ux * 2), int(y + uy * 2), 1, 1)); glow(w, x, y, 8, (130, 60, 200), .4); return
        if st == 'rock':
            a = self.t * 9; pts = [(x + math.cos(a + k * 1.26) * (r + 3 + (k % 2) * 2), y + math.sin(a + k * 1.26) * (r + 3 + (k % 2) * 2)) for k in range(5)]
            poly(w, (40, 36, 36), [(px_ , py_ + 1) for px_, py_ in pts]); poly(w, (136, 128, 120), pts); disc(w, (176, 168, 158), (x - 1, y - 1), 2); return
        n = len(self.trail); fire = st == 'fire'
        col_glow = {'fire': (255, 110, 30), 'water': (60, 140, 255), 'sand': (230, 200, 120)}[st]; glow(w, x, y, r * 3.2, col_glow, .8)
        for i, (tx_, ty_) in enumerate(self.trail):
            rr = r * (.3 + .6 * i / max(1, n)); early = i < n * .55
            disc(w, {'fire': ((210, 60, 24), (250, 130, 32)), 'water': ((50, 120, 220), (110, 180, 250)), 'sand': ((176, 140, 80), (220, 190, 120))}[st][0 if early else 1], (tx_, ty_), rr)
        jx, jy = (rnd.randint(-1, 1), rnd.randint(-1, 1)) if fire else (0, 0)
        disc(w, {'fire': (255, 176, 56), 'water': (70, 140, 236), 'sand': (226, 196, 128)}[st], (x + jx, y + jy), r)
        disc(w, {'fire': (255, 244, 176), 'water': (200, 232, 255), 'sand': (246, 232, 190)}[st], (x + jx, y + jy), max(1, r * .5))


class EProj(Fx):
    """Proyectil enemigo (kunai / varilla negra) dirigido a Orochimaru o a su señuelo."""
    def __init__(self, x, y, tx, ty, dmg=7, speed=170., style='kunai', delay=0.):
        super().__init__(); self.x, self.y = x, y; d = math.hypot(tx - x, ty - y) or 1; self.vx, self.vy = (tx - x) / d * speed * 1.2, (ty - y) / d * speed * 1.2
        self.dmg, self.style = dmg, style; self.t = -delay; self.src = (x, y); self.started = False
    def update(self, dt):
        self.t += dt
        if self.t < 0: return
        if not self.started: self.started = True; AU.play('whoosh', .4)
        self.x += self.vx * dt; self.y += self.vy * dt
        dc = G.decoy
        if dc and math.hypot(dc['x'] - self.x, dc['y'] - 24 - self.y) < 12: G.break_decoy(); self.dead = True; return
        for o in G.targets():
            if math.hypot(o.x - self.x, o.y - getattr(o, 'cy', 26) - self.y) < getattr(o, 'cr', 11):
                G.hurt_target(o, self.dmg, self.src); self.dead = True; emit(self.x, self.y, 5, (255, 220, 160), spd=40, life=.25, glw=True); return
        if not (-30 < self.x < LW + 30 and -30 < self.y < LH + 30): self.dead = True
    def draw(self, w):
        if self.t < 0: return
        ux, uy = norm(self.vx, self.vy); x, y = self.x, self.y
        if self.style == 'rod':
            line(w, (10, 8, 16), (x - ux * 8, y - uy * 8), (x + ux * 8, y + uy * 8), 3); line(w, (70, 60, 90), (x - ux * 8, y - uy * 8), (x + ux * 8, y + uy * 8), 1)
            glow(w, x + ux * 8, y + uy * 8, 7, (170, 90, 230), .8)
        else:
            poly(w, (200, 70, 70), [(x + ux * 6, y + uy * 6), (x - uy * 2, y + ux * 2), (x - ux * 4, y - uy * 4), (x + uy * 2, y - ux * 2)]); glow(w, x, y, 6, (255, 90, 80), .5)


class DashStrike(Fx):
    """Salto relámpago (Hiraishin) o carrera (Lee) con varios golpes en el objetivo."""
    COLS = {'zap': (255, 236, 120), 'chidori': (150, 200, 255), 'lotus': (120, 255, 160), 'smoke': (255, 170, 70), 'sage': (255, 160, 60)}
    def __init__(self, h, tx, ty, hits=3, dmg=10, style='zap', smooth=False, finale=0):
        super().__init__(); self.h = h; h.lock = True; self.home = (h.x, h.y); self.tx, self.ty = tx, ty
        self.dest = (tx - h.face * 20, clamp(ty + 2, YMIN, YMAX)); self.hits, self.dmg, self.style, self.smooth, self.finale = hits, dmg, style, smooth, finale
        self.step = 0; self.nh = 0; self.ghosts = []; self.gt = 0.; self.tin = .14 if smooth else .08
        self.gap = max(.07, .36 / max(1, hits)); self.tout = self.tin + .08 + hits * self.gap + .1; self.col = self.COLS[style]
        if not smooth: G.fx.append(ZapFx((h.x, h.y - 24), (self.dest[0], self.dest[1] - 24), .2, self.col)); h.vis = False
        AU.play('zap', .7)
    def finish(self):
        h = self.h; h.x, h.y = self.home; h.vis = True; h.lock = False; self.dead = True
    def update(self, dt):
        self.t += dt; h = self.h; t = self.t
        if self.step == 0:
            if self.smooth:
                u = clamp(t / self.tin, 0, 1); h.x = lerp(self.home[0], self.dest[0], u); h.y = lerp(self.home[1], self.dest[1], u)
            if self.smooth and (t >= self.tin) or (not self.smooth and t >= self.tin):
                self.step = 1; h.x, h.y = self.dest; h.vis = True; h.play('attack', .5); h.face = 1 if self.tx >= h.x else -1
                emit(h.x, h.y - 24, 10, self.col, spd=70, life=.3, glw=True)
        if self.step == 1:
            while self.nh < self.hits and t >= self.tin + .06 + self.nh * self.gap:
                self.nh += 1; a = rnd.uniform(-1.2, 1.2) + (1.6 if self.nh % 2 else 0); cx, cy = self.tx, self.ty - 16; L = 26
                pa, pb = (cx - math.cos(a) * L, cy - math.sin(a) * L), (cx + math.cos(a) * L, cy + math.sin(a) * L)
                G.fx.append(Lightning(pa, pb, .18, self.col, 2) if self.style == 'chidori' else ZapFx(pa, pb, .18, (255, 255, 210), 3))
                G.hit(cx, cy, 18, self.dmg, self.dest, 30, None); AU.play('slash', .5); h.play('attack', .3)
            if self.nh >= self.hits and t >= self.tout:
                if self.finale: G.fx.append(Boom(self.tx, self.ty - 14, 46, self.col, .7, shake=9, debris=26)); G.hit(self.tx, self.ty - 14, 44, self.finale, self.dest, 120); AU.play('boom', .8)
                self.step = 2
                if not self.smooth: G.fx.append(ZapFx((h.x, h.y - 24), (self.home[0], self.home[1] - 24), .2, self.col)); h.vis = False; AU.play('zap', .6)
        if self.step == 2:
            if self.smooth:
                u = clamp((t - self.tout) / self.tin, 0, 1); h.x = lerp(self.dest[0], self.home[0], u); h.y = lerp(self.dest[1], self.home[1], u)
                if u >= 1: self.finish()
            elif t >= self.tout + .1: self.finish()
        if self.smooth and self.step != 1:
            self.gt -= dt
            if self.gt <= 0: self.gt = .025; self.ghosts.append([h.x, h.y, h.frame()[0], 0.])
        for g in self.ghosts: g[3] += dt
        self.ghosts = [g for g in self.ghosts if g[3] < .35]
    def draw(self, w):
        for gx, gy, surf, age in self.ghosts: w.blit(dissolved(surf, 2 + int(age / .35 * 6)), (int(gx) - 24, int(gy) - 60))
        if self.style == 'chidori' and self.step < 2 and self.h.vis:
            hx, hy = self.h.x + self.h.face * 12, self.h.y - 34
            for _ in range(3): bolt(w, (hx, hy), (hx + rnd.uniform(-11, 11), hy + rnd.uniform(-11, 11)), self.col, 1, 4, 3)
            glow(w, hx, hy, 14, self.col, .9)
        if self.style == 'lotus' and self.step == 1: glow(w, self.h.x, self.h.y - 30, 26, self.col, .5)


class KirinStrike(Fx):
    """Kirin: tormenta concentrada y un rayo gigantesco del cielo."""
    def __init__(self, tx, ty):
        super().__init__(); self.tx, self.ty = tx, ty; self.done = False; AU.play('thunder', .6)
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .9:
            self.done = True; G.fx.append(Boom(self.tx, self.ty - 8, 54, (190, 220, 255), .8, shake=13, debris=30)); G.flash = max(G.flash, .7)
            G.hit(self.tx, self.ty - 14, 50, 95, (self.tx, 0), 100); AU.play('thunder', 1.0)
        self.dead = self.t > 1.6
    def draw(self, w):
        u = min(1, self.t / .5); cx = self.tx
        for k in range(8):
            disc(w, (30, 30, 52), (cx + (k - 3.5) * 12, 8 + (k % 2) * 5), 14 * u)
            disc(w, (52, 52, 84), (cx + (k - 3.5) * 12 - 2, 5 + (k % 2) * 5), 8 * u)
        if self.t < .9:
            for _ in range(2): bolt(w, (cx + rnd.uniform(-40, 40), 8), (cx + rnd.uniform(-40, 40), 22), (190, 220, 255), 1, 4, 5)
            glow(w, cx, 14, 50, (120, 150, 255), .3 + .3 * math.sin(self.t * 30))
        elif self.t < 1.3:
            a = bolt(w, (cx + rnd.uniform(-6, 6), 0), (self.tx, self.ty - 8), (210, 230, 255), 4, 12, 12)
            for _ in range(3):
                p = a[rnd.randint(2, 9)]; bolt(w, p, (p[0] + rnd.uniform(-26, 26), p[1] + rnd.uniform(6, 30)), (190, 220, 255), 1, 4, 6)
            glow(w, self.tx, self.ty - 8, 40, (190, 220, 255), 1)


class SandCrush(Fx):
    """Sabaku Soso: la arena se cierra sobre el objetivo."""
    def __init__(self, tx, ty):
        super().__init__(); self.tx, self.ty = tx, ty; self.done = False; AU.play('puff', .8)
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .85:
            self.done = True; G.hit(self.tx, self.ty - 14, 46, 70, (self.tx, self.ty + 20), 20); G.stun_area(self.tx, self.ty, 50, 3.0)
            G.fx.append(Boom(self.tx, self.ty - 10, 36, (220, 190, 120), .5, shake=6, debris=24)); AU.play('boom', .6)
        self.dead = self.t > 1.4
    def draw(self, w):
        if self.t > .85: return
        u = ease_out(self.t / .8)
        for k in range(14):
            a = k / 14 * math.tau; bx, by = self.tx + math.cos(a) * 44, self.ty + math.sin(a) * 14
            tx_, ty_ = lerp(bx, self.tx + math.sin(k) * 4, u), lerp(by, self.ty - 54, u); mx_, my_ = lerp(bx, tx_, .5) + math.cos(a) * 10 * (1 - u), lerp(by, ty_, .5)
            pts = [(bx, by), (mx_, my_), (tx_, ty_)]
            pygame.draw.lines(w, (150, 116, 64), False, [(int(a_), int(b_)) for a_, b_ in pts], 6); pygame.draw.lines(w, (216, 180, 108), False, [(int(a_), int(b_)) for a_, b_ in pts], 4)
            w.fill((246, 230, 180), (int(tx_), int(ty_), 2, 2))
        ring_glow(w, self.tx, self.ty, 44 * (1 - u * .3), 14, (230, 200, 130), .5, 18, 2)


class BlackFlame(Fx):
    """Amaterasu: llamas negras que arden varios segundos."""
    def __init__(self, tx, ty, life=3.0):
        super().__init__(); self.tx, self.ty, self.life = tx, ty, life; self.tick = 0.; AU.play('fire', .7)
        self.spots = [(tx + rnd.uniform(-22, 22), ty + rnd.uniform(-6, 6), rnd.uniform(0, 6)) for _ in range(9)]
    def update(self, dt):
        self.t += dt; self.tick += dt
        if self.tick >= .3:
            self.tick = 0.; G.hit(self.tx, self.ty - 12, 26, 7, (self.tx, self.ty), 0); emit(self.tx + rnd.uniform(-20, 20), self.ty - 10, 3, (150, 60, 200), spd=26, life=.5, glw=True, ang=-math.pi / 2, spread=.6)
        self.dead = self.t > self.life
    def draw(self, w):
        a = min(1, self.t * 4) * min(1, (self.life - self.t) * 3)
        for x, y, ph in self.spots:
            h = (14 + 7 * math.sin(self.t * 13 + ph)) * a; glow(w, x, y - h * .4, 12, (130, 40, 170), .5 * a)
            poly(w, (6, 4, 12), [(x - 5, y), (x + 5, y), (x + 3, y - h * .6), (x + 1, y - h), (x - 1, y - h * .5), (x - 3, y - h * .8)])
            poly(w, (92, 30, 120), [(x - 2, y), (x + 2, y), (x, y - h * .6)])


class Vortex(Fx):
    """Kamui: un vórtice espacio-temporal que arrastra y destroza."""
    def __init__(self, tx, ty):
        super().__init__(); self.tx, self.ty = tx, ty; self.done = False; AU.play('charge', .6)
    def update(self, dt):
        self.t += dt
        for d in G.dummies:
            if d.dead_t is None and math.hypot(d.x - self.tx, d.y - self.ty) < 90: d.vx += sgn(self.tx - d.x) * 260 * dt
        if not self.done and self.t >= 1.2:
            self.done = True; G.hit(self.tx, self.ty - 14, 42, 85, (self.tx, self.ty), 0); G.stun_area(self.tx, self.ty, 60, 2.0)
            G.fx.append(Boom(self.tx, self.ty - 14, 40, (200, 150, 255), .6, shake=8)); AU.play('boom', .8)
        self.dead = self.t > 1.7
    def draw(self, w):
        u = clamp(self.t / 1.7, 0, 1); cx, cy = self.tx, self.ty - 16; sz = (1 - u * .35) * min(1, self.t * 4)
        glow(w, cx, cy, 40 * sz, (140, 70, 220), .7)
        for k in range(4):
            for rr in range(2, 34, 3):
                a = self.t * 9 + k * math.pi / 2 + rr * .16
                w.fill((210, 190, 255) if rr % 6 else (80, 40, 140), (int(cx + math.cos(a) * rr * sz), int(cy + math.sin(a) * rr * sz * .62), 2, 2))
        disc(w, (8, 4, 16), (cx, cy), 7 * sz)


class Tsukuyomi(Fx):
    """Tsukuyomi: el mundo se tiñe de rojo; los enemigos quedan paralizados."""
    def __init__(self):
        super().__init__(); self.done = False; AU.play('summon', .9)
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .5:
            self.done = True; G.hit_all(45); G.stun_all(3.0); AU.play('boom', .6)
        self.dead = self.t > 1.8
    def draw(self, w):
        a = math.sin(math.pi * clamp(self.t / 1.8, 0, 1)); w.fill((int(130 * a), 0, int(24 * a)), special_flags=pygame.BLEND_RGB_ADD)
        mx_ = LW - 90; glow(w, mx_, 60, 60, (255, 40, 60), a); disc(w, (40, 0, 8), (mx_, 60), 16 * a + 1); disc(w, (220, 20, 40), (mx_, 60), 12 * a + 1)


class Crack(Fx):
    """Golpe de Tsunade: el suelo se resquebraja hacia el objetivo."""
    def __init__(self, x, y, tx, ty, n=9):
        super().__init__(); ux, uy = norm(tx - x, ty - y); self.seen = set(); self.fired = set()
        self.pts = [(x + ux * (16 + k * 15), clamp(y + uy * (16 + k * 15), YMIN - 10, YMAX + 2), k * .045) for k in range(n)]; AU.play('boom', .5); G.shake = max(G.shake, 4)
    def update(self, dt):
        self.t += dt
        for k, (px, py, dl) in enumerate(self.pts):
            if self.t >= dl and k not in self.fired:
                self.fired.add(k); G.hit(px, py - 8, 16, 20, (px - 30, py), 100, self.seen); emit(px, py, 6, (140, 120, 100), spd=80, life=.5, grav=240, size=2, ang=-math.pi / 2, spread=1.4)
        self.dead = self.t > .9
    def draw(self, w):
        a = clamp(1 - (self.t - .3) / .6, 0, 1); live = [(int(px), int(py)) for px, py, dl in self.pts if self.t >= dl]
        if len(live) > 1:
            pygame.draw.lines(w, (24, 18, 16), False, live, 4); pygame.draw.lines(w, (255, int(200 * a), int(100 * a)), False, live, 1)
        for px, py, dl in self.pts:
            if self.t >= dl: glow(w, px, py, 9, (255, 180, 90), a * .6)


class HebiMouth(Fx):
    """Kuchiyose: Hebi no Kuchi — una boca de serpiente gigante cae y muerde."""
    def __init__(self, tx, ty):
        super().__init__(); self.tx, self.ty = tx, ty; self.done = False; AU.play('roar', .7)
    def pos(self):
        t = self.t
        if t < .5: return lerp(-50, self.ty - 34, ease_in(t / .5))
        if t < .8: return self.ty - 34
        return lerp(self.ty - 34, -60, ease_in((t - .8) / .5))
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .5:
            self.done = True; G.hit(self.tx, self.ty - 14, 38, 60, (self.tx, 0), 30); G.stun_area(self.tx, self.ty, 44, 2.0)
            G.fx.append(Boom(self.tx, self.ty, 34, (200, 180, 230), .5, shake=8)); AU.play('boom', .7)
        self.dead = self.t > 1.35
    def draw(self, w):
        hy = self.pos(); hx = self.tx + math.sin(self.t * 6) * 3
        pts = [(hx + math.sin(k * .5 + self.t * 5) * 3, lerp(-10, hy, k / 18)) for k in range(19)]
        draw_body(w, pts, 10, 11, (236, 230, 214), (190, 176, 210), (255, 255, 255))
        key = 'mouth_open' if self.t < .55 else 'mouth'; spr = rotated_head('hm' + key, HEADS[key], math.pi / 2)
        w.blit(spr, (int(hx - spr.get_width() / 2), int(hy - spr.get_height() / 2 + 8)))


class Tsuchigumo(Fx):
    """Doton: Tsuchigumo — una araña de piedra inmoviliza a los enemigos."""
    def __init__(self, tx, ty):
        super().__init__(); self.tx, self.ty = tx, ty; self.done = False; AU.play('summon', .7)
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .3:
            self.done = True; G.hit(self.tx, self.ty - 14, 58, 30, (self.tx, self.ty), 0); G.stun_area(self.tx, self.ty, 62, 3.0)
            G.fx.append(Boom(self.tx, self.ty, 40, (170, 160, 150), .5, shake=7, debris=20)); AU.play('boom', .6)
        self.dead = self.t > 3.0
    def draw(self, w):
        a = clamp(1 - (self.t - 2.3) / .7, 0, 1) if self.t > 2.3 else 1.
        if self.t > .3:
            for k in range(8):
                an = k / 8 * math.tau; line(w, mixc((0, 0, 0), (210, 210, 224), a), (self.tx, self.ty), (self.tx + math.cos(an) * 60, self.ty + math.sin(an) * 20), 1)
            for rr in (20, 38, 56): ring(w, mixc((0, 0, 0), (210, 210, 224), a), (self.tx, self.ty), rr, rr * .33, 1)
        y = self.ty - 16 - max(0, (.3 - self.t)) * 160
        for k in range(8):
            an = k / 8 * math.tau + .4; kx, ky = self.tx + math.cos(an) * 16, y + math.sin(an) * 5 - 8
            fx_, fy_ = self.tx + math.cos(an) * 30, self.ty + math.sin(an) * 9
            line(w, (30, 28, 34), (self.tx, y), (kx, ky), 3); line(w, (30, 28, 34), (kx, ky), (fx_, fy_), 3)
            line(w, (120, 112, 106), (self.tx, y), (kx, ky), 1); line(w, (120, 112, 106), (kx, ky), (fx_, fy_), 1)
        disc(w, (30, 28, 34), (self.tx, y - 3), 10); disc(w, (110, 104, 100), (self.tx, y - 3), 9); disc(w, (150, 142, 134), (self.tx - 3, y - 6), 4)
        for sx in (-3, 3): R(w, (255, 90, 60), self.tx + sx - 1, y - 6, 2, 2)


class KawarimiFx(Fx):
    """Kawarimi: un tronco ocupa el lugar de Orochimaru."""
    def __init__(self, x, y):
        super().__init__(); self.x, self.y = x, y; AU.play('puff', .9)
        emit(x, y - 20, 22, (220, 216, 226), spd=80, life=.7, size=3, drag=1.5, grav=-20)
    def update(self, dt):
        self.t += dt; self.dead = self.t > 1.8 or not (G.decoy and G.decoy['fx'] is self)
    def draw(self, w):
        x, y = self.x, self.y; a = clamp((1.8 - self.t) / .4, 0, 1)
        if a < 1 and int(self.t * 20) % 2: return
        R(w, (20, 12, 8), x - 6, y - 38, 12, 40); R(w, (110, 76, 46), x - 5, y - 37, 10, 38); R(w, (72, 48, 30), x + 1, y - 37, 4, 38)
        for yy in (-30, -20, -10): R(w, (60, 40, 26), x - 5, y + yy, 10, 1)
        R(w, (232, 222, 190), x - 4, y - 28, 8, 4)


class HuskFx(Fx):
    """Cambio de cuerpo: el cuerpo viejo se desintegra."""
    def __init__(self, x, y, surf):
        super().__init__(); self.x, self.y, self.surf = x, y, surf; AU.play('summon', .6); G.fx.append(SealFx(x, y, (170, 90, 230), 1.2, 30))
    def update(self, dt): self.t += dt; self.dead = self.t > 1.0
    def draw(self, w):
        k = int(clamp(self.t / .9, 0, 1) * 8); w.blit(dissolved(self.surf, k), (int(self.x) - 24, int(self.y) - 60 + int(self.t * 10)))
        if self.t < .9: emit(self.x + rnd.uniform(-8, 8), self.y - rnd.uniform(0, 50), 1, (170, 90, 230), spd=30, life=.6, glw=True, grav=-30)


class HealFx(Fx):
    """Curación: halo verde sobre Orochimaru (Tsunade, Cambio de cuerpo)."""
    def __init__(self, hp, ch):
        super().__init__(); self.hp, self.ch, self.done = hp, ch, False; AU.play('heal', .9)
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .3: self.done = True; G.heal(self.hp, self.ch)
        self.dead = self.t > 1.2
    def draw(self, w):
        o = G.oro; a = math.sin(math.pi * clamp(self.t / 1.2, 0, 1)); glow(w, o.x, o.y - 30, 30, (90, 240, 150), a * .8)
        for k in range(6):
            ang = self.t * 5 + k * 1.05; yy = o.y - 8 - ((self.t * 40 + k * 9) % 50)
            R(w, (200, 255, 220), o.x + math.cos(ang) * 14 - 1, yy, 3, 1); R(w, (200, 255, 220), o.x + math.cos(ang) * 14, yy - 1, 1, 3)


class ShockRing(Fx):
    """Onda expansiva del jefe (Shinra Tensei)."""
    def __init__(self, x, y, maxr=120, dmg=14):
        super().__init__(); self.x, self.y, self.maxr, self.dmg = x, y, maxr, dmg; self.hit = set(); AU.play('boom', .9); G.shake = max(G.shake, 8)
    def update(self, dt):
        self.t += dt; r = self.maxr * ease_out(self.t / .55)
        for o in G.targets():
            if o not in self.hit and abs(math.hypot(o.x - self.x, (o.y - self.y) * 2.2) - r) < 16:
                self.hit.add(o); G.hurt_target(o, self.dmg, (self.x, self.y))
                if isinstance(o, Oro): dx, dy = norm(o.x - self.x, o.y - self.y); o.tx = clamp(o.x + dx * 70, XMIN, XMAX); o.ty = clamp(o.y + dy * 30, YMIN, YMAX)
        self.dead = self.t > .65
    def draw(self, w):
        u = self.t / .65; r = self.maxr * ease_out(self.t / .55); a = 1 - u
        ring_glow(w, self.x, self.y, r, r * .45, (190, 220, 255), a, 30, 4); ring_glow(w, self.x, self.y, r * .85, r * .38, (255, 255, 255), a * .6, 24, 3)


# ───────────────────────── técnicas especiales nuevas ─────────────────────────
class HairFx(Fx):
    """Ninpo: Hari Jigoku — la melena de Jiraiya se alarga en decenas de agujas que clavan el campo."""
    def __init__(self, h, tx, ty):
        super().__init__(); self.ox, self.oy = h.x + h.face * 2, h.y - 46; AU.play('slash', .6); AU.play('whoosh', .8)
        self.st = []
        for k in range(26):
            ex = tx + rnd.uniform(-46, 46); ey = clamp(ty + rnd.uniform(-16, 12), YMIN - 8, YMAX + 4)
            self.st.append(dict(ex=ex, ey=ey, dl=k * .012, seen=set(), fired=False, sag=rnd.uniform(-34, 12)))
        G.shake = max(G.shake, 5)
    def prog(self, s):
        u = self.t - s['dl']
        if u < 0: return 0.
        if u < .32: return ease_out(u / .32)
        if u < .62: return 1.
        return max(0., 1 - ease_in((u - .62) / .3))
    def update(self, dt):
        self.t += dt
        for s in self.st:
            if not s['fired'] and self.t - s['dl'] >= .3:
                s['fired'] = True; G.hit(s['ex'], s['ey'] - 8, 12, 5.5, (self.ox, self.oy + 40), 25, s['seen']); emit(s['ex'], s['ey'], 3, (240, 240, 250), spd=40, life=.3, size=2, grav=100)
        self.dead = self.t > 1.5
    def draw(self, w):
        for s in self.st:
            p = self.prog(s)
            if p <= 0: continue
            ex, ey = s['ex'], s['ey']; pts = bezier((self.ox, self.oy), (lerp(self.ox, ex, .35), self.oy + s['sag'] - 26), (lerp(self.ox, ex, .75), lerp(self.oy, ey, .5) + s['sag']), (ex, ey), 12)
            pts = pts[:max(2, int(len(pts) * p))]; ip = [(int(a), int(b)) for a, b in pts]
            pygame.draw.lines(w, (110, 110, 140), False, ip, 4); pygame.draw.lines(w, (244, 244, 250), False, ip, 2)
            hx, hy = pts[-1]; disc(w, (255, 255, 255), (hx, hy), 2)
        glow(w, self.ox, self.oy, 18, (230, 230, 255), .35)


class LotusFx(Fx):
    """Flor giratoria: ata al rival con vendas, salta con él y lo estampa contra el suelo."""
    def __init__(self, h, tx, ty):
        super().__init__(); self.h = h; h.lock = True; self.home = (h.x, h.y); self.tx, self.ty = tx, ty
        self.d = G.nearest_dummy(tx, ty); self.dest = (tx - h.face * 22, clamp(ty + 1, YMIN, YMAX)); self.step = 0; self.ghosts = []; self.gt = 0.; self.hit_done = False
        AU.play('zap', .8)
    def lift_set(self, v):
        self.h.lift = v
        if self.d and self.d.dead_t is None: self.d.lift = v
    def finish(self):
        h = self.h; h.x, h.y = self.home; h.lift = 0.; h.lock = False; self.dead = True
        if self.d: self.d.lift = 0.
    def update(self, dt):
        self.t += dt; h = self.h; t = self.t
        if t < .18:
            u = t / .18; h.x = lerp(self.home[0], self.dest[0], u); h.y = lerp(self.home[1], self.dest[1], u)
            self.gt -= dt
            if self.gt <= 0: self.gt = .03; self.ghosts.append([h.x, h.y, h.frame()[0], 0.])
        elif t < .5:
            if self.step == 0:
                self.step = 1; h.face = 1 if self.tx >= h.x else -1; h.play('cast', .5)
                if self.d and self.d.dead_t is None: self.d.stun = max(self.d.stun, 3.0)
                AU.play('whoosh', .8)
        elif t < 1.0: self.lift_set(78 * ease_out((t - .5) / .5)); self.step = 2
        elif t < 1.14: self.lift_set(78 * (1 - ease_in((t - 1.0) / .14)))
        elif not self.hit_done:
            self.hit_done = True; self.lift_set(0.)
            G.fx.append(Boom(self.tx, self.ty - 6, 62, (255, 230, 150), .8, shake=15, debris=36)); G.fx.append(SealFx(self.tx, self.ty, (230, 190, 110), .9, 46))
            G.hit(self.tx, self.ty - 14, 46, 140, (self.tx, self.ty + 30), 130); G.flash = max(G.flash, .35); AU.play('boom', 1.0)
        if self.hit_done and t >= 1.5:
            u = clamp((t - 1.5) / .16, 0, 1); h.x = lerp(self.dest[0], self.home[0], u); h.y = lerp(self.dest[1], self.home[1], u)
            if u >= 1: self.finish()
        for g in self.ghosts: g[3] += dt
        self.ghosts = [g for g in self.ghosts if g[3] < .3]
    def draw(self, w):
        h = self.h
        for gx, gy, surf, age in self.ghosts: w.blit(dissolved(surf, 2 + int(age / .3 * 6)), (int(gx) - 24, int(gy) - 60))
        if .18 <= self.t < 1.14:
            lift = h.lift; hx, hy = h.x + h.face * 8, h.y - lift - 34; tx, ty = self.tx, self.ty - lift - 22
            prev = None
            for k in range(14):
                u = k / 13; p = (lerp(hx, tx, u), lerp(hy, ty, u) + math.sin(u * 9 + self.t * 14) * 4)
                if prev: line(w, (176, 168, 140), (prev[0], prev[1] + 1), (p[0], p[1] + 1), 2); line(w, (240, 234, 212), prev, p, 2)
                prev = p
            wrap = clamp((self.t - .18) / .25, 0, 1)
            for k in range(int(4 * wrap) + 1): ring(w, (240, 234, 212), (tx, ty + 12 - k * 8), 10, 3, 2)
        if .5 <= self.t < 1.14:
            ang = self.t * 22
            for k in range(6): a = ang + k * 1.05; glow(w, self.tx + math.cos(a) * 16, self.ty - h.lift - 20 + math.sin(a) * 6, 5, (180, 255, 190), .6)


class CloneRasengan(Fx):
    """Rasen Tarengan: tres clones golpean el mismo punto con Rasengan, uno tras otro."""
    def __init__(self, h, tx, ty):
        super().__init__(); self.tx, self.ty = tx, ty; self.dmg = 38; AU.play('charge', .5); h.play('cast', .6); self.img = h.frame()[0]; self.cl = []
        for k in range(3):
            a = k * 2.1 + rnd.uniform(0, 1); self.cl.append([tx + math.cos(a) * 34, clamp(ty + math.sin(a) * 14, YMIN, YMAX), .2 + k * .28, False])
    def update(self, dt):
        self.t += dt
        for c in self.cl:
            if self.t >= c[2] and not c[3]:
                c[3] = True; G.fx.append(Boom(self.tx, self.ty - 14, 30, (150, 214, 255), .5, shake=5)); G.hit(self.tx, self.ty - 14, 32, self.dmg, (c[0], c[1]), 60); AU.play('hit', .6)
        self.dead = self.t > 1.4
    def draw(self, w):
        for c in self.cl:
            d = abs(self.t - c[2])
            if d < .3:
                k = int(clamp(d / .3, 0, 1) * 7); w.blit(dissolved(self.img, k), (int(c[0]) - 24, int(c[1]) - 60))
                if self.t < c[2] + .05: rasengan(w, c[0] + (14 if self.tx > c[0] else -14), c[1] - 30, 8, self.t)


# ───────────────────────── Kurama ─────────────────────────
KURAMA = []

def build_kurama_sprites():
    """Zorro de nueve colas sentado (112x108 px, mucho más grande que un personaje); dos fotogramas: boca cerrada / abierta."""
    if KURAMA: return
    for open_ in (False, True):
        s = Surface((112, 108), pygame.SRCALPHA); fur, dk, white = (236, 112, 28), (176, 68, 14), (255, 236, 200); lt = (255, 170, 64)
        poly(s, fur, [(22, 104), (90, 104), (94, 70), (82, 52), (30, 52), (18, 70)]); poly(s, dk, [(66, 52), (82, 52), (94, 70), (90, 104), (70, 104)])
        poly(s, white, [(40, 58), (72, 58), (68, 100), (44, 100)]); R(s, lt, 26, 56, 3, 14)
        R(s, fur, 24, 74, 18, 30); R(s, fur, 70, 74, 18, 30); R(s, dk, 36, 74, 6, 30); R(s, dk, 82, 74, 6, 30)
        for x in (26, 31, 36, 72, 77, 82): poly(s, (250, 244, 230), [(x, 104), (x + 4, 104), (x + 2, 108)])
        poly(s, fur, [(26, 40), (32, 16), (80, 16), (86, 40), (78, 60), (34, 60)]); poly(s, dk, [(70, 16), (80, 16), (86, 40), (78, 60), (70, 60)]); R(s, lt, 36, 18, 26, 2)
        poly(s, fur, [(30, 20), (22, 0), (46, 14)]); poly(s, fur, [(82, 20), (90, 0), (66, 14)]); poly(s, (60, 16, 10), [(31, 17), (26, 5), (42, 14)]); poly(s, (60, 16, 10), [(81, 17), (86, 5), (70, 14)])
        poly(s, white, [(40, 42), (72, 42), (68, 62), (44, 62)]); R(s, (20, 10, 10), 52, 44, 8, 4)
        for ex in (38, 64):
            poly(s, (20, 6, 6), [(ex - 2, 30), (ex + 12, 34), (ex + 10, 40), (ex, 38)]); poly(s, (240, 30, 30), [(ex, 32), (ex + 10, 35), (ex + 9, 38), (ex + 1, 37)]); R(s, (10, 0, 0), ex + 4, 33, 2, 5)
        line(s, (20, 6, 6), (34, 26), (50, 30), 3); line(s, (20, 6, 6), (78, 26), (62, 30), 3)
        for dy in (0, 4): line(s, (30, 10, 10), (28, 44 + dy), (42, 46 + dy), 1); line(s, (30, 10, 10), (84, 44 + dy), (70, 46 + dy), 1)
        if open_:
            poly(s, (90, 10, 20), [(46, 60), (66, 60), (72, 84), (40, 84)]); poly(s, white, [(40, 84), (72, 84), (66, 92), (46, 92)]); R(s, (220, 70, 90), 50, 74, 12, 6)
            for x in (46, 52, 60, 64): poly(s, (250, 244, 230), [(x, 60), (x + 4, 60), (x + 2, 69)])
        else:
            line(s, (60, 16, 10), (46, 62), (66, 62), 2)
            for x in (48, 60): poly(s, (250, 244, 230), [(x, 62), (x + 4, 62), (x + 2, 68)])
        KURAMA.append(outline(s).convert_alpha())


class KuramaFx(Fx):
    """Kuchiyose: Kurama — al fondo del escenario, quieto moviendo las nueve colas; ataca con la IA o con J / K / L."""
    layer = 0
    NAMES = ('Zarpazo de Kurama', 'Latigazo de colas', 'Bijuu Dama')
    COST = (6, 12, 30)
    CDN = (2.5, 4.5, 12.0)
    def __init__(self, x, y):
        super().__init__(); self.x, self.y = x, y; self.ch = self.chmax = 60.; self.cd = [0., 0., 0.]; self.mode = None; self.mt = 0.; self.go = None
        self.tgt = (x, y); self.open = False; self.ai_t = 1.8; self.fired = False; self.hp = self.maxhp = 500.; self.flash = 0.; self.cy = 56; self.cr = 34
        G.add(SealFx(x, y, (255, 50, 30), 1.8, 64)); AU.play('roar', 1.0); AU.play('boom', .8); G.shake = max(G.shake, 8)
        emit(x, y - 6, 40, (210, 190, 180), spd=110, life=1.0, size=3, drag=1.5, grav=-20)
    def rise(self): return ease_out(min(1, self.t / 1.4)) * (1 if self.go is None else max(0., 1 - self.go / 1.0))
    def ready(self): return self.go is None and self.t > 1.5 and self.mode is None
    def mouth(self): return self.x, self.y - 108 + 66
    def act(self, lvl, tgt=None):
        if not self.ready() or self.cd[lvl] > 0: return False
        if self.ch < self.COST[lvl]:
            if G.time - G.last_warn > .8: G.last_warn = G.time; G.caption('Kurama sin chakra', 1.2); AU.play('no')
            return False
        d = G.nearest_dummy(*(tgt or (self.x, self.y)))
        if not d and not tgt: return False
        self.tgt = (d.x, d.y) if d else tgt
        self.ch -= self.COST[lvl]; self.cd[lvl] = self.CDN[lvl]; self.mode = ('claw', 'tails', 'bijuu')[lvl]; self.mt = 0.; self.fired = False
        G.shouts.append([self.x, self.y - 118, self.NAMES[lvl], (255, 90, 60), 0.]); AU.play('roar', .8); return True
    def hurt(self, dmg, src=None):
        if self.go is not None or self.t < 1.2: return
        self.hp -= dmg; self.flash = .1; G.pop(self.x + rnd.uniform(-20, 20), self.y - 100, '-%d' % dmg, (255, 130, 100)); AU.play('hit', .5)
        if self.hp <= 0: self.hp = 0; self.go = 0.; self.mode = None; G.caption('Kurama ha sido derrotado', 2.5); G.shake = max(G.shake, 8)
    def update(self, dt):
        self.t += dt; self.flash -= dt
        if self.go is not None:
            self.go += dt
            if self.go >= 1.0: self.dead = True; return
        for j in range(3): self.cd[j] = max(0., self.cd[j] - dt)
        self.ch = min(self.chmax, self.ch + 3.5 * dt)
        if self.rise() > .5 and rnd.random() < .5: emit(self.x + rnd.uniform(-34, 34), self.y - rnd.uniform(0, 90), 1, (255, 70, 30), spd=26, life=.8, glw=True, ang=-math.pi / 2, spread=.6)
        if self.mode:
            self.mt += dt; tx, ty = self.tgt; m = self.mode
            if m == 'claw':
                self.open = .1 < self.mt < .6
                if not self.fired and self.mt >= .4: self.fired = True; c_ = KuramaClaw(tx, ty); c_.elem = 'fuego'; G.add(c_)
                if self.mt >= .95: self.mode = None
            elif m == 'tails':
                if not self.fired and self.mt >= .3: self.fired = True; c_ = TailLash(self, tx, ty); c_.elem = 'fuego'; G.add(c_)
                if self.mt >= .9: self.mode = None
            else:
                self.open = self.mt < 2.0
                if self.mt < 1.6 and rnd.random() < .7:
                    mx, my = self.mouth(); a = rnd.uniform(0, math.tau); emit(mx + math.cos(a) * 40, my + math.sin(a) * 28, 1, (190, 70, 255), spd=-70, life=.5, ang=a, spread=0, glw=True)
                if not self.fired and self.mt >= 1.6:
                    self.fired = True; mx, my = self.mouth(); c_ = Proj(mx, my + 6, tx, ty - 14, 'bijuu', 210, 180, 0., 14, 70); c_.elem = 'fuego'; G.add(c_); G.shake = max(G.shake, 8); AU.play('boom', 1.0)
                if self.mt >= 2.2: self.mode = None
        elif G.ai and self.ready():
            self.ai_t -= dt
            if self.ai_t <= 0:
                self.ai_t = rnd.uniform(1.0, 2.0)
                if G.nearest_dummy(self.x, self.y):
                    if self.cd[2] <= 0 and self.ch >= self.COST[2] and rnd.random() < .5: self.act(2)
                    elif self.cd[1] <= 0 and rnd.random() < .6: self.act(1)
                    elif self.cd[0] <= 0: self.act(0)
        if not self.mode: self.open = False
    def draw(self, w):
        rise = self.rise()
        if rise <= 0: return
        x, y = self.x, self.y; t = self.t
        glow(w, x, y - 60, 76, (255, 50, 20), .3 * rise + .08 * math.sin(t * 3)); ring(w, (14, 8, 18), (x, y + 1), 44, 9, 0)
        base = (x, y - 108 + 84)
        for i in range(9):                                                        # las nueve colas, siempre en movimiento
            a = -2.65 + i * .33; sw = math.sin(t * 2.2 + i * .75) * .2; ln = (58 + (i % 3) * 12) * rise
            p1 = (base[0] + math.cos(a) * ln * .35, base[1] + math.sin(a) * ln * .2 + 8); p2 = (base[0] + math.cos(a + sw) * ln * .8, base[1] + math.sin(a + sw) * ln * .8 - 6)
            tip = (base[0] + math.cos(a + sw * 1.4) * ln, base[1] + math.sin(a + sw * 1.4) * ln - 16 * rise)
            draw_body(w, bezier(base, p1, p2, tip, 14)[::-1], 2, 7, (232, 104, 26), (204, 82, 20), (255, 176, 74)); glow(w, tip[0], tip[1], 9, (255, 120, 40), .4 * rise)
        spr = KURAMA[1 if self.open else 0]
        if self.flash > 0: spr = flashed(spr)
        vh = max(1, int(108 * rise)); w.blit(spr, (int(x) - 56, int(y) - vh), (0, 0, 112, vh))
        if rise > .9:
            for ex in (43, 69): glow(w, x - 56 + ex + 2, y - 108 + 36, 7, (255, 40, 30), .8)
            if self.mode == 'bijuu' and self.mt < 1.6:
                u = self.mt / 1.6; mx, my = self.mouth(); r = 2 + 12 * u
                glow(w, mx, my + 10, int(30 + 24 * u), (170, 60, 255), .9); disc(w, (10, 4, 20), (mx, my + 10), r + 2); ring(w, (255, 190, 60), (mx, my + 10), r + 3, r + 3, 1); disc(w, (60, 20, 90), (mx, my + 10), r)
            G.labels.append(('Kurama', x, y - 118, (255, 110, 80)))
            R(w, (10, 8, 20), int(x) - 25, int(y) - 112, 50, 5); R(w, (90, 30, 40), int(x) - 24, int(y) - 111, 48, 3); R(w, (120, 220, 90) if self.hp > self.maxhp * .35 else (230, 70, 60), int(x) - 24, int(y) - 111, int(48 * self.hp / self.maxhp), 3)
            R(w, (10, 8, 20), int(x) - 21, int(y) + 4, 42, 5); R(w, (50, 30, 90), int(x) - 20, int(y) + 5, 40, 3); R(w, (190, 90, 255), int(x) - 20, int(y) + 5, int(40 * self.ch / self.chmax), 3)
            for j in range(3): R(w, (255, 214, 80) if self.cd[j] <= 0 else (90, 80, 120), int(x) - 8 + j * 6, int(y) + 10, 5, 2)


class KuramaClaw(Fx):
    """Zarpazo de Kurama: tres cortes gigantes."""
    def __init__(self, tx, ty): super().__init__(); self.tx, self.ty = tx, ty; self.done = False; AU.play('slash', .9)
    def update(self, dt):
        self.t += dt
        if not self.done and self.t >= .14:
            self.done = True; G.hit(self.tx, self.ty - 16, 40, 70, (self.tx - 60, self.ty), 90); G.fx.append(Boom(self.tx, self.ty - 10, 34, (255, 120, 40), .5, shake=9, debris=22)); AU.play('boom', .7)
        self.dead = self.t > .6
    def draw(self, w):
        p = ease_out(self.t / .2); f = clamp(1 - (self.t - .2) / .4, 0, 1)
        for k in (-1, 0, 1):
            a = (self.tx - 44 + k * 16, self.ty - 78); b = (a[0] + 74 * p, a[1] + 84 * p)
            line(w, mixc((0, 0, 0), (255, 110, 30), f), a, b, 6); line(w, mixc((0, 0, 0), (255, 230, 170), f), a, b, 2); glow(w, b[0], b[1], 12, (255, 120, 40), f)


class TailLash(Fx):
    """Latigazo de colas: tres colas golpean el campo una tras otra."""
    def __init__(self, k, tx, ty):
        super().__init__(); self.k = k; self.base = (k.x, k.y - 108 + 84)
        self.st = [dict(x=clamp(tx + rnd.uniform(-30, 30), 20, LW - 20), y=clamp(ty + rnd.uniform(-8, 8), YMIN, YMAX), dl=i * .18, fired=False) for i in range(3)]
    def update(self, dt):
        self.t += dt
        for s in self.st:
            if not s['fired'] and self.t - s['dl'] >= .22:
                s['fired'] = True; G.hit(s['x'], s['y'] - 12, 24, 34, self.base, 80); G.fx.append(Boom(s['x'], s['y'], 22, (255, 150, 60), .4, shake=5, debris=10)); AU.play('hit', .6)
        self.dead = self.t > 1.5
    def draw(self, w):
        for s in self.st:
            u = self.t - s['dl']
            if u < 0: continue
            e = ease_out(u / .22) if u < .5 else max(0., 1 - ease_in((u - .5) / .3))
            if e <= 0: continue
            tip = (lerp(self.base[0], s['x'], e), lerp(self.base[1], s['y'], e) - math.sin(e * math.pi) * 40)
            pts = bezier(self.base, (self.base[0], self.base[1] - 60), (lerp(self.base[0], s['x'], .7), tip[1] - 40), tip, 12)
            draw_body(w, pts[::-1], 4, 8, (232, 104, 26), (204, 82, 20), (255, 176, 74)); glow(w, tip[0], tip[1], 12, (255, 120, 40), .6)


class DodgeFx(Fx):
    """Esquiva: imágenes residuales y polvo."""
    def __init__(self, body, actor):
        super().__init__(); self.body, self.actor = body, actor; self.gt = 0.; self.gh = []
        emit(body.x, body.y - 4, 8, (200, 190, 170), spd=60, life=.4, size=2, drag=2); AU.play('whoosh', .6)
    def update(self, dt):
        self.t += dt; self.gt -= dt
        if self.t < .3 and self.gt <= 0:
            self.gt = .035; self.gh.append([self.body.x, self.body.y, self.actor.frame()[0], 0.]); emit(self.body.x, self.body.y - 2, 1, (200, 190, 170), spd=30, life=.3, size=2)
        for g in self.gh: g[3] += dt
        self.gh = [g for g in self.gh if g[3] < .32]; self.dead = self.t > .6 and not self.gh
    def draw(self, w):
        for x, y, surf, age in self.gh: w.blit(dissolved(surf, 2 + int(age / .32 * 6)), (int(x) - 24, int(y) - 60))


# ───── ataques de Kisame ─────
class EDragon(Fx):
    """Suiryudan enemigo: un dragón de agua que atraviesa el campo y daña a lo primero que toca."""
    def __init__(self, x, y, tx, ty, dmg=16, speed=240.):
        super().__init__(); d = math.hypot(tx - x, ty - y) or 1; self.ux, self.uy = (tx - x) / d, (ty - y) / d; self.x, self.y = x, y
        self.trail = [(x, y)]; self.dmg, self.speed = dmg, speed; self.seen = set(); self.dist = d + 90; self.trav = 0.; AU.play('water', .8)
    def update(self, dt):
        self.t += dt; self.trav += self.speed * dt; self.x += self.ux * self.speed * dt; self.y += self.uy * self.speed * dt + math.sin(self.t * 9) * 1.2
        self.trail.append((self.x, self.y)); emit(self.x, self.y, 1, (150, 210, 255), spd=20, life=.3)
        if len(self.trail) > 300: del self.trail[:60]
        for o in G.targets():
            if o not in self.seen and math.hypot(o.x - self.x, o.y - getattr(o, 'cy', 26) - self.y) < getattr(o, 'cr', 11) + 10:
                self.seen.add(o); G.hurt_target(o, self.dmg, (self.x - self.ux * 40, self.y)); G.add(Boom(self.x, self.y, 16, (130, 200, 255), .3, debris=8))
        self.dead = self.trav > self.dist
    def draw(self, w):
        pts = sample_trail(self.trail, 3.4, 70)
        if len(pts) < 2: return
        draw_body(w, pts[::-1], 1.5, 6, (70, 150, 240), (46, 112, 212), (196, 238, 255))
        hx, hy = pts[0]; ang = math.atan2(self.uy, self.ux); spr = rotated_head('water', HEADS['water'], ang)
        w.blit(spr, (int(hx - spr.get_width() / 2), int(hy - spr.get_height() / 2))); glow(w, hx, hy, 18, (80, 160, 255), .7)


class ESlash(SlashFx):
    """Tajo enemigo (Samehada): daña a lo que esté cerca del jefe."""
    def __init__(self, x, y, ang, r=72, dmg=20):
        super().__init__(x, y, ang, r, dmg, (120, 200, 255)); self.hit_done = False
    def update(self, dt):
        self.t += dt; self.dead = self.t > self.life
        if self.t >= 0 and not self.snd: self.snd = True; AU.play('slash', .8)
        if not self.hit_done and self.t > .05:
            self.hit_done = True
            for o in G.targets():
                if math.hypot(o.x - self.x, o.y - self.y) < self.r + 14: G.hurt_target(o, self.dmg, (self.x, self.y)); emit(o.x, o.y - 26, 6, (180, 220, 255), spd=70, life=.3, glw=True)


class EWave(Wave):
    """Daibakusui enemigo: una ola que cruza el campo; esquívala con Shift."""
    def __init__(self, x, d, dmg=18): super().__init__(x, d); self.dmg = dmg; self.seen = set()
    def update(self, dt):
        self.t += dt; self.x += self.d * self.sp * dt
        for o in G.targets():
            if o not in self.seen and abs(o.x - self.x) < 28 and YMIN - 30 < o.y < YMAX + 30: self.seen.add(o); G.hurt_target(o, self.dmg, (self.x - self.d * 60, o.y))
        if -20 < self.x < LW + 20: emit(self.x + self.d * 4, rnd.uniform(YMIN - 10, YMAX), 1, (220, 244, 255), spd=70, life=.4, grav=90, ang=-math.pi / 2, spread=1.5, size=2)
        self.dead = self.t > self.life


# ───────────────────────── personajes ─────────────────────────
SHADOW = None
SLOT_OFF = ((-52, -4), (52, -4), (-98, 3), (98, 3), (-144, -8), (144, -8), (-190, 6), (190, 6))   # formación de aliados
_FL = {}

def flashed(surf):
    """Versión blanqueada de un sprite (parpadeo al recibir daño)."""
    o = _FL.get(id(surf))
    if o is None:
        if len(_FL) > 600: _FL.clear()
        o = surf.copy(); o.fill((120, 120, 120, 0), special_flags=pygame.BLEND_RGB_ADD); _FL[id(surf)] = o
    return o


class Actor:
    def init_anim(self):
        self.face = 1; self.ov = None; self.ov_t = 0.; self.ov_d = .4; self.at = 0.; self.moving = False
    def play(self, name, dur=.4): self.ov, self.ov_t, self.ov_d = name, 0., dur
    def anim_tick(self, dt):
        self.at += dt
        if self.ov:
            self.ov_t += dt
            if self.ov_t >= self.ov_d and self.ov not in ('down', 'win'): self.ov = None
    def frame(self):
        sh = self.sheet
        if self.ov:
            fr = sh[self.ov]; n = len(fr['r'])
            k = int(self.at * 3) % n if self.ov in ('down', 'win') else min(n - 1, int(self.ov_t / self.ov_d * n))
        elif self.moving:
            fr = sh['walk']; k = int(self.at * 11) % len(fr['r'])
        else:
            fr = sh['idle']; k = int(self.at * 6) % len(fr['r'])
        return fr['r' if self.face > 0 else 'l'][k]
    def shadow(self, w):
        w.blit(SHADOW, (int(self.x) - 12, int(self.y) - 4))


class Oro(Actor):
    def __init__(self):
        self.x, self.y = LW / 2., 296.; self.tx, self.ty = self.x, self.y; self.sheet = SHEETS['oro']; self.init_anim()
        self.cd = 0.; self.cdmax = .3; self.slash_t = 9.; self.slash_ang = 0.; self.drag = None; self.inv = 0.
        self.dodge_t = 0.; self.dodge_cd = 0.; self.dv = (0., 0.)
    def update(self, dt):
        self.cd -= dt; self.slash_t += dt; self.inv -= dt; self.dodge_cd -= dt
        if self.dodge_t > 0:                                      # esquiva: carrera corta con invulnerabilidad
            self.dodge_t -= dt; self.x = clamp(self.x + self.dv[0] * dt, XMIN, XMAX); self.y = clamp(self.y + self.dv[1] * dt, YMIN, YMAX)
            self.tx, self.ty = self.x, self.y; self.moving = True; self.anim_tick(dt); return
        dx, dy = self.tx - self.x, self.ty - self.y; k = min(1, 14 * dt)
        self.x += dx * k; self.y += dy * k
        self.moving = math.hypot(dx, dy) > 2.5
        if self.ov in ('down', 'win'): self.moving = False
        if self.moving and (self.drag or abs(dx) > 3) and self.slash_t > .4 and not self.ov: self.face = 1 if dx > 0 else -1
        elif not self.moving and self.ov not in ('down',): self.face = 1 if G.mx >= self.x else -1
        self.anim_tick(dt)
    def hand_xy(self):
        fr = self.frame(); return self.x - 24 + fr[1][0], self.y - 60 + fr[1][1]
    def draw(self, w):
        if G.arm > 0 or G.sword: glow(w, self.x, self.y - 30, 24, (150, 70, 210), .22 + .1 * math.sin(G.time * 6))
        if self.inv > 0 and int(G.time * 24) % 2 and not G.dead: return
        w.blit(self.frame()[0], (int(round(self.x)) - 24, int(round(self.y)) - 60))
        if G.sword and not G.dead: self.draw_sword(w)
    def draw_sword(self, w):
        hx, hy = self.hand_xy()
        if self.slash_t < .26: ang = self.slash_ang - 1.2 + 2.4 * ease_out(self.slash_t / .26)
        else: ang = -1.1 if self.face > 0 else math.pi + 1.1
        c, s_ = math.cos(ang), math.sin(ang); ex, ey = hx + c * 28, hy + s_ * 28; gx, gy = hx + c * 4, hy + s_ * 4
        line(w, (60, 30, 80), (hx - c * 3, hy - s_ * 3), (gx, gy), 3); line(w, (126, 68, 158), (hx - c * 3, hy - s_ * 3), (gx, gy), 1)
        line(w, (240, 196, 80), (gx - s_ * 3, gy + c * 3), (gx + s_ * 3, gy - c * 3), 2)
        line(w, (24, 30, 60), (gx, gy), (ex, ey), 4); line(w, (206, 224, 244), (gx, gy), (ex, ey), 2); line(w, (255, 255, 255), (gx, gy), (ex, ey), 1)
        glow(w, (gx + ex) / 2, (gy + ey) / 2, 14, (120, 160, 255), .5)


class Ally(Actor):
    """Héroe invocado (Hokages por Edo Tensei, o cualquiera de los 8 héroes)."""
    def __init__(self, key, x, y, slot, edo=False, delay=0., player=False):
        self.player = player; self.key = key; self.H = HERO[key]; self.form = 0; self.lift = 0.; self.ch = self.chmax = 40.; self.hp = self.maxhp = 150.; self.flash = 0.; self.sheet = SHEETS[self.H['sheet']]; self.init_anim(); self.slot = slot; self.edo = edo
        self.x = clamp(x, XMIN, XMAX); self.y = clamp(y, YMIN, YMAX); self.face = 1 if self.x < LW / 2 else -1
        self.lt = -delay if edo else (2.6 if player else 1.9); self.burst = not edo; self.go = None; self.dead = False
        self.ct = 9.; self.combo = 0; self.a_on = False; self.a_t = 0.; self.vis = True; self.lock = False
        self.cd = [0., 0., 0.]; self.ai_t = rnd.uniform(.5, 1.2)
        if not edo:
            AU.play('puff', .8); emit(self.x, self.y - 24, 22, (230, 226, 236), spd=80, life=.7, size=3, drag=1.5, grav=-20); G.fx.append(SealFx(self.x, self.y, self.F['col'], 1.2, 24))
    @property
    def F(self): return self.H['forms'][self.form]
    @property
    def boosted(self): return self.key == 'naruto' and self.go is None and G.kurama is not None and not G.kurama.dead and G.kurama.go is None
    def set_form(self, i):
        self.form = i; self.sheet = SHEETS[self.F['sheet']]; self.a_on = False; self.cd = [0., 0., 0.]
    def ready(self): return self.lt >= 2.6 and self.go is None
    def home(self):
        ax, ay = G.anchor(); ox, oy = SLOT_OFF[self.slot]; return clamp(ax + ox, XMIN, XMAX), clamp(ay + oy, YMIN, YMAX)
    def frame(self):
        if self.a_on:
            fr = self.sheet['charge']; return fr['r' if self.face > 0 else 'l'][int(self.at * 4) % 2]
        return Actor.frame(self)
    def update(self, dt):
        prev = self.lt; self.lt += dt; self.ct += dt
        for j in range(3): self.cd[j] = max(0., self.cd[j] - dt)
        if not self.player: self.ch = min(self.chmax, self.ch + 3.0 * dt)
        self.flash -= dt
        if self.edo and self.go is None and self.hp < self.maxhp: self.hp = min(self.maxhp, self.hp + 2.0 * dt)
        if self.player: self.player_update(dt); return
        if self.go is not None:
            self.go += dt
            if self.go > 1.4: self.dead = True
        if prev < 0 <= self.lt:
            G.fx.append(SealFx(self.x, self.y, (160, 100, 230), 2.2, 28))
            if self.slot == 0 or True: AU.play('summon', .5)
        if not self.burst and self.lt >= 1.9:
            self.burst = True; AU.play('boom', .35); G.shake = max(G.shake, 4); G.flash = max(G.flash, .25)
            emit(self.x, self.y - 24, 26, (236, 232, 240), spd=100, life=.8, size=2, grav=50, drag=1.2)
            emit(self.x, self.y - 14, 14, (90, 60, 44), spd=110, life=.7, size=2, grav=220)
            G.fx.append(Boom(self.x, self.y - 22, 30, (220, 190, 255), .5, debris=6))
        if self.lt >= 2.0 and not self.lock and self.go is None:
            hx, hy = self.home(); dx, dy = hx - self.x, hy - self.y; k = min(1, 5 * dt)
            self.x += dx * k; self.y += dy * k; self.moving = math.hypot(dx, dy) > 4
        else: self.moving = False
        self.anim_tick(dt)
        if self.lt >= 2.0 and not self.ov and not self.a_on and not self.lock:
            tg = G.nearest_dummy(self.x, self.y)
            if tg and abs(tg.x - self.x) > 6: self.face = 1 if tg.x > self.x else -1
        if self.a_on:
            self.a_t += dt
            if rnd.random() < .6: emit(self.x + rnd.uniform(-9, 9), self.y - rnd.uniform(0, 40), 1, self.F['col'], spd=26, life=.5, glw=True, ang=-math.pi / 2, spread=.8)
            if self.a_t >= SPECIAL_CHARGE: self.a_on = False; self.fire(2)
        if G.ai and self.ready() and not self.a_on and not self.lock and not self.ov:     # modo IA
            self.ai_t -= dt
            if self.ai_t <= 0:
                self.ai_t = rnd.uniform(.5, 1.2)
                if G.nearest_dummy(self.x, self.y) and self.ch > self.chmax * .2:
                    if self.cd[2] <= 0 and self.ch > self.chmax * .5 and rnd.random() < .35: self.act(2)
                    elif self.cd[1] <= 0 and rnd.random() < .6: self.act(1)
                    elif self.cd[0] <= 0: self.act(0)
    def player_update(self, dt):
        """Héroe controlado por un jugador (1: ratón/WASD, 2: flechas) que sigue a su cuerpo."""
        b = G.body2 if self.player == 2 else G.oro
        if not self.lock: self.x, self.y = b.x, b.y
        else: b.inv = max(b.inv, .3)
        if not self.lock and not self.ov:
            if self.player == 1: self.face = 1 if G.mx >= self.x else -1
            else:
                d = G.nearest_dummy(self.x, self.y)
                if d and abs(d.x - self.x) > 4: self.face = 1 if d.x > self.x else -1
                elif b.moving and abs(b.tx - b.x) > 2: self.face = 1 if b.tx > b.x else -1
        self.moving = b.moving and not self.ov and not self.a_on and not G.dead
        self.anim_tick(dt)
        if self.a_on:
            self.a_t += dt
            if rnd.random() < .6: emit(self.x + rnd.uniform(-9, 9), self.y - rnd.uniform(0, 40), 1, self.F['col'], spd=26, life=.5, glw=True, ang=-math.pi / 2, spread=.8)
            if self.a_t >= SPECIAL_CHARGE: self.a_on = False; self.fire(2)
    def hurt(self, dmg, src=None):
        """Los aliados invocados también reciben daño (en los modos de combate)."""
        if self.player or self.go is not None or self.lt < 2.6: return
        self.hp -= dmg; self.flash = .12; G.pop(self.x + rnd.uniform(-6, 6), self.y - 76, '-%d' % dmg, (255, 120, 120)); AU.play('hit', .5)
        emit(self.x, self.y - 30, 5, (230, 210, 190), spd=60, life=.35, size=2, grav=120)
        if not self.ov and not self.a_on: self.play('hurt', .25)
        if self.hp <= 0: self.hp = 0; self.go = 0.; self.a_on = False; G.caption('%s ha caído' % self.H['name'], 2.0)
    # ── acciones ──
    def click(self):
        if not self.ready() or self.a_on: return
        if self.ct > 2.4: self.combo = 0
        lvl = self.combo; self.combo = (self.combo + 1) % 3; self.ct = 0.
        self.act(lvl)
    def act(self, lvl):
        if not self.ready() or self.a_on or self.lock or self.cd[lvl] > 0: return False
        bo = self.boosted; cost = self.F['cost'][lvl] * (.7 if bo else 1.)
        if self.player:
            if not G.spend_amt(cost): return False
        else:                                                    # las invocaciones gastan SU chakra, no el del protagonista
            c = cost * G.up['cost']
            if self.ch < c:
                if G.time - G.last_warn > .8: G.last_warn = G.time; G.caption('%s sin chakra' % self.H['name'], 1.0)
                return False
            self.ch -= c
        self.cd[lvl] = self.F['cdn'][lvl] * (.7 if bo else 1.)
        if self.player == 1: G.tflag('hero')
        if lvl == 2:
            self.a_on = True; self.a_t = 0.; AU.play('charge', .6); G.caption('%s: %s (carga 2 s)' % (self.H['name'], self.F['atk'][2]), 1.8)
        else: self.fire(lvl)
        return True
    def fire(self, lvl):
        tx, ty = G.target_for(self); self.face = 1 if tx >= self.x else -1
        ox, oy = self.x + self.face * 12, self.y - 34; self.play('attack' if lvl == 0 else 'cast', .38 if lvl == 0 else .55)
        G.shout(self, self.F['sh'][lvl]); f = FIRE[self.key]
        if isinstance(f, (list, tuple)): f = f[self.form]
        n0 = len(G.fx); el = hero_elem(self.key, self.form, lvl); G.cur_elem = el; f(self, lvl, tx, ty, ox, oy, (tx, ty - 14)); G.cur_elem = None
        if el:
            for fx in G.fx[n0:]: fx.elem = el
        if self.boosted:                                         # boost de Kurama: +35% de daño
            for fx in G.fx[n0:]:
                for at in ('dmg', 'finale'):
                    v = getattr(fx, at, 0)
                    if isinstance(v, (int, float)) and v: setattr(fx, at, v * 1.35)
        if lvl == 2: G.dramatic(tx, ty - 24, 1.3, 1.1, .45)
    # ── dibujo ──
    def draw_coffin(self, w):
        lt = self.lt; vh = int(50 * ease_out(lt / 1.0)); sx = rnd.randint(-1, 1) if lt > 1.2 else 0
        if vh > 0: w.blit(COFFIN, (int(self.x) - 13 + sx, int(self.y) + 2 - vh), (0, 0, 26, vh))
        if lt < 1.0 and rnd.random() < .5: emit(self.x + rnd.uniform(-10, 10), self.y, 1, (120, 100, 80), spd=30, life=.4, grav=60, ang=-math.pi / 2, spread=1.2)
        if lt > 1.2:
            u = clamp((lt - 1.2) / .7, 0, 1); cx, cy = self.x, self.y - 24
            for k in range(6):
                a = k * 1.1 + .4; line(w, (255, 240, 190), (cx, cy), (cx + math.cos(a) * u * 15, cy + math.sin(a) * u * 22), 1)
            glow(w, cx, cy, 8 + u * 22, (255, 240, 200), u * .9)
    def charge_fx(self, w, back):
        if not self.a_on: return
        u = self.a_t / SPECIAL_CHARGE; x, y = self.x, self.y; col = self.F['col']; t = G.time; k = self.key
        if back:
            glow(w, x, y - 30, 16 + u * 26, col, .3 + .4 * u)
            if k == 'jiraiya':
                for j in range(10 + int(u * 22)):
                    an = j * 2.399; ln = 8 + 22 * u + (j % 3) * 4; line(w, (244, 244, 250), (x, y - 40), (x + math.cos(an) * ln, y - 40 + math.sin(an) * ln * .8), 2)
            if k == 'hash':
                n = 3 + int(u * 11)
                for j in range(n):
                    a = -math.pi / 2 + (j - (n - 1) / 2) * .27; ln = 22 + 16 * u; sx, sy = x, y - 36; ex, ey = sx + math.cos(a) * ln, sy + math.sin(a) * ln
                    line(w, (96, 64, 38), (sx, sy), (ex, ey), 3); line(w, (160, 118, 72), (sx, sy), (ex, ey), 1); disc(w, (176, 134, 84), (ex, ey), 2)
            return
        if k == 'hash':
            for j in range(8): a = t * 3 + j * .78; rr = 16 + 8 * u; w.fill((96, 210, 96), (int(x + math.cos(a) * rr), int(y - 30 + math.sin(a) * rr * .6), 2, 2))
        elif k == 'tobi':
            for j in range(10): a = -t * 4 + j * .63; rr = 18 + 4 * math.sin(t * 5 + j); disc(w, (120, 196, 255), (x + math.cos(a) * rr, y - 24 + math.sin(a) * rr * .55 - j), 1.5)
        elif k == 'hiru': ring_glow(w, x, y - 2, 18 + 8 * u, 6 + 3 * u, (255, 140, 40), .8, 16, 3)
        elif k in ('mina', 'naruto'): rasengan(w, x + self.face * 11, y - 30, 2 + 9 * u, t)
        elif k in ('sasuke', 'kakashi'):
            for _ in range(3): bolt(w, (x + self.face * 11, y - 30), (x + self.face * 11 + rnd.uniform(-14, 14), y - 30 + rnd.uniform(-14, 14)), col, 1, 4, 3)
        else:
            for j in range(8): a = t * 3 + j * .78; rr = 15 + 8 * u; w.fill(col, (int(x + math.cos(a) * rr), int(y - 28 + math.sin(a) * rr * .6), 2, 2))
        bw = 24; bx = int(x) - 12; by = int(y) - 74
        R(w, (10, 8, 20), bx - 1, by - 1, bw + 2, 5); R(w, (70, 56, 30), bx, by, bw, 3); R(w, (255, 210, 63), bx, by, int(bw * u), 3)
    def draw(self, w):
        if self.lt < 0 or (not self.player and not G.vis(self)) or not self.vis: return
        if self.player and (G.body2 if self.player == 2 else G.oro).inv > 0 and int(G.time * 24) % 2 and not G.dead: return
        if self.lt < 1.9: self.draw_coffin(w); return
        k = 0
        if self.lt < 2.6: k = int(8 * (1 - (self.lt - 1.9) / .7))
        if self.go is not None:
            k = int(clamp(self.go / 1.2, 0, 1) * 8)
            if k < 8 and rnd.random() < .8: emit(self.x + rnd.uniform(-8, 8), self.y - 60 + k * 7 + rnd.uniform(0, 8), 2, (214, 208, 224), spd=30, life=.9, grav=-30, size=2, drag=1)
        bo = self.boosted; au = (200, 10, 20) if bo else self.F.get('aura')
        if bo and self.go is None:                               # aura roja ensangrentada
            ring_glow(w, self.x, self.y - 2, 17, 5, (220, 20, 30), .6, 14, 2); glow(w, self.x, self.y - 30 - self.lift, 38, (150, 0, 10), .55)
            if rnd.random() < .7: emit(self.x + rnd.uniform(-9, 9), self.y - self.lift - rnd.uniform(8, 52), 1, (140, 0, 8), spd=8, life=.9, grav=110, size=2)
        if au and self.go is None:
            glow(w, self.x, self.y - 30 - self.lift, int(24 + 3 * math.sin(G.time * 8)), au, .75 if bo else .5)
            if rnd.random() < .5: emit(self.x + rnd.uniform(-8, 8), self.y - self.lift - rnd.uniform(0, 44), 1, au, spd=24, life=.5, glw=True, ang=-math.pi / 2, spread=.6)
        self.charge_fx(w, True)
        sf = dissolved(self.frame()[0], k)
        if self.flash > 0 and k == 0: sf = flashed(sf)
        w.blit(sf, (int(round(self.x)) - 24, int(round(self.y - self.lift)) - 60))
        self.charge_fx(w, False)
        if self.ready():
            for j in range(3):
                nxt = (j == self.combo) if self.ct <= 2.4 else (j == 0); frac = 1 - clamp(self.cd[j] / self.F['cdn'][j], 0, 1); bx = int(self.x) - 8 + j * 6
                R(w, (40, 34, 64), bx, int(self.y) + 5, 5, 2); R(w, (255, 214, 80) if frac >= 1 else (120, 110, 150), bx, int(self.y) + 5, int(5 * frac), 2)
                if nxt: R(w, (255, 255, 255), bx + 2, int(self.y) + 8, 1, 1)
            if not self.player: R(w, (10, 8, 20), int(self.x) - 11, int(self.y) + 9, 22, 4); R(w, (40, 60, 110), int(self.x) - 10, int(self.y) + 10, 20, 2); R(w, (90, 170, 255), int(self.x) - 10, int(self.y) + 10, int(20 * self.ch / self.chmax), 2)
            if G.combat() and not self.player and self.hp < self.maxhp:
                f_ = clamp(self.hp / self.maxhp, 0, 1); bx_, by_ = int(self.x) - 11, int(self.y - self.lift) - 68
                R(w, (10, 8, 20), bx_ - 1, by_ - 1, 24, 5); R(w, (90, 30, 40), bx_, by_, 22, 3); R(w, (230, 70, 60) if f_ < .35 else (120, 220, 90), bx_, by_, int(22 * f_), 3)
            tag = ('J%d · ' % self.player) if (G.coop and self.player) else ''
            G.labels.append((tag + self.H['name'] + ((' · ' + self.F['name']) if self.form else ''), self.x, self.y - 70 - self.lift, (255, 214, 80) if G.selected is self else (214, 206, 224)))


class Dummy:
    lift = 0.
    def __init__(self, x, y):
        self.x, self.y = x, y; self.max = 130.; self.hp = self.max; self.w = 0.; self.wv = 0.; self.vx = 0.
        self.flash = 0.; self.dead_t = None; self._rc = {}; self.stun = 0.
    def hurt(self, dmg, src, kb):
        if self.dead_t is not None: return
        self.hp -= dmg; self.flash = .12; s_ = sgn(self.x - src[0]) if src else rnd.choice((-1, 1))
        self.wv += s_ * min(220, dmg * 3); self.vx += s_ * kb
        G.pop(self.x + rnd.uniform(-6, 6), self.y - 52, str(int(dmg)), (255, 236, 150) if dmg < 40 else (255, 150, 90))
        emit(self.x, self.y - 22, 6, (176, 136, 84), spd=70, life=.5, grav=160, size=2)
        if self.hp <= 0:
            self.dead_t = 0.; AU.play('wood', .7); G.kills += 1
            emit(self.x, self.y - 22, 28, (150, 110, 70), spd=120, life=.9, grav=220, size=2); emit(self.x, self.y - 22, 10, (214, 184, 100), spd=80, life=.8, grav=60, size=2)
    def update(self, dt):
        if self.dead_t is not None:
            self.dead_t += dt
            if self.dead_t > 2.6: self.respawn()
            return
        self.flash -= dt; self.wv += (-110 * self.w - 7 * self.wv) * dt; self.w = clamp(self.w + self.wv * dt, -26, 26)
        self.x = clamp(self.x + self.vx * dt, 20, LW - 20); self.vx *= max(0., 1 - 6 * dt); self.stun = max(0., self.stun - dt)
    def respawn(self):
        for _ in range(30):
            x, y = rnd.uniform(60, LW - 60), rnd.uniform(YMIN - 4, YMIN + (YMAX - YMIN) * .6)
            if all(abs(d.x - x) > 34 or abs(d.y - y) > 14 for d in G.dummies if d is not self and d.dead_t is None): break
        self.x, self.y = x, y; self.hp = self.max; self.dead_t = None; self.w = self.wv = self.vx = 0.
        emit(x, y - 10, 14, (190, 180, 170), spd=50, life=.5, size=2, drag=2); AU.play('puff', .4)
    def draw(self, w):
        if self.dead_t is not None: return
        yy = self.y - self.lift
        spr = DUMMY_FLASH if self.flash > 0 else DUMMY; a = int(clamp(self.w, -22, 22))
        if self.stun > 0: glow(w, self.x, yy - 24, 18, (200, 200, 255), .4)
        if a == 0: w.blit(spr, (int(self.x) - 15, int(yy) - 46))
        else:
            key = (self.flash > 0, a); r = self._rc.get(key)
            if r is None: r = pygame.transform.rotate(spr, -a); self._rc[key] = r
            th = math.radians(-a); d = 22; cx, cy = self.x - d * math.sin(th), yy - 24 - (d - 2) * math.cos(th) + (d - 2)
            w.blit(r, (int(cx - r.get_width() / 2), int(cy - r.get_height() / 2)))
        if self.hp < self.max:
            bx, by = int(self.x) - 11, int(yy) - 54; f = clamp(self.hp / self.max, 0, 1)
            R(w, (10, 8, 20), bx - 1, by - 1, 24, 5); R(w, (90, 30, 40), bx, by, 22, 3); R(w, (230, 70, 60) if f < .35 else (120, 220, 90), bx, by, int(22 * f), 3)
    def shadow(self, w): w.blit(SHADOW, (int(self.x) - 12, int(self.y) - 4))


# ───────────────────────── héroes y sus técnicas ─────────────────────────
HERO = {
    'hash': dict(name='Hashirama', sheet='hash', col=(90, 220, 110), atk=('Puños de madera', 'Dragón de madera', 'Shinsusenju'), sh=('¡Mokuton!', '¡Dragón de madera!', '¡Shinsusenju!'), f0=120),
    'tobi': dict(name='Tobirama', sheet='tobi', col=(80, 170, 255), atk=('Balas de agua', 'Dragón de agua', 'Daibakusui Shoha'), sh=('¡Suiton!', '¡Dragón de agua!', '¡Daibakusui!'), f0=135),
    'hiru': dict(name='Hiruzen', sheet='hiru', col=(255, 140, 50), atk=('Bola de fuego', 'Vara de Enma', 'Dragón de fuego'), sh=('¡Katon!', '¡Enma!', '¡Karyu Endan!'), f0=105),
    'mina': dict(name='Minato', sheet='mina', col=(255, 226, 80), atk=('Kunai Hiraishin', 'Hiraishin', 'Rasengan gigante'), sh=('¡Kunai!', '¡Hiraishin!', '¡Rasengan!'), f0=150),
    'naruto': dict(name='Naruto', sheet='naruto', col=(255, 150, 40), atk=('Uzumaki Rendan', 'Rasengan', 'Rasenshuriken'), sh=('¡Dattebayo!', '¡Rasengan!', '¡Rasenshuriken!'), f0=170, forms=[dict(name='', sheet='naruto', col=(255, 150, 40), atk=('Uzumaki Rendan', 'Rasengan', 'Rasenshuriken'), sh=('¡Dattebayo!', '¡Rasengan!', '¡Rasenshuriken!'), cost=(2, 5, 12), cdn=(.5, 1.6, 5.0)),
        dict(name='Modo Sabio', sheet='naruto_sabio', col=(255, 150, 60), aura=(255, 130, 40), atk=('Kaeru Kumite', 'Odama Rasengan', 'Rasen Tarengan'), sh=('¡Kaeru Kumite!', '¡Odama Rasengan!', '¡Rasen Tarengan!'), cost=(3, 8, 18), cdn=(.45, 1.4, 5.0)),
        dict(name='Kurama + Sabio', sheet='naruto_kcm', col=(255, 210, 70), aura=(255, 200, 40), atk=('Puños de chakra', 'Bijuu Dama', 'Chodai Rasenshuriken'), sh=('¡Dattebayo!', '¡Bijuu Dama!', '¡Chodai Rasenshuriken!'), cost=(4, 12, 26), cdn=(.4, 1.8, 6.0))]),
    'sasuke': dict(name='Sasuke', sheet='sasuke', col=(150, 170, 255), atk=('Katon: Goukakyu', 'Chidori', 'Kirin'), sh=('¡Katon!', '¡Chidori!', '¡Kirin!'), f0=140, forms=[dict(name='', sheet='sasuke', col=(150, 170, 255), atk=('Katon: Goukakyu', 'Chidori', 'Kirin'), sh=('¡Katon!', '¡Chidori!', '¡Kirin!'), cost=(2, 5, 12), cdn=(.5, 1.6, 5.0)),
        dict(name='Sello Maldito', sheet='sasuke_cs', col=(160, 70, 210), aura=(120, 40, 170), atk=('Kusanagi: Tajo', 'Hebi: Serpientes', 'Chidori Eiso'), sh=('¡Kusanagi!', '¡Hebi!', '¡Chidori Eiso!'), cost=(3, 8, 18), cdn=(.45, 1.5, 5.0)),
        dict(name='Seis Caminos', sheet='sasuke_6p', col=(190, 150, 255), aura=(170, 120, 255), atk=('Barras del Sabio', 'Susanoo: Espada', 'Flecha de Indra'), sh=('¡Rinnegan!', '¡Susanoo!', '¡Flecha de Indra!'), cost=(4, 12, 26), cdn=(.4, 1.8, 6.0))]),
    'jiraiya': dict(name='Jiraiya', sheet='jiraiya', col=(230, 80, 80), atk=('Hari Jizo', 'Aceite ardiente', 'Ninpo: Hari Jigoku'), sh=('¡Hari Jizo!', '¡Aceite ardiente!', '¡Hari Jigoku!'), f0=100),
    'kakashi': dict(name='Kakashi', sheet='kakashi', col=(120, 190, 255), atk=('Kunai', 'Raikiri', 'Kamui'), sh=('¡Kunai!', '¡Raikiri!', '¡Kamui!'), f0=125),
    'itachi': dict(name='Itachi', sheet='itachi', col=(210, 50, 70), atk=('Cuervos', 'Amaterasu', 'Tsukuyomi'), sh=('Cuervos...', '¡Amaterasu!', '¡Tsukuyomi!'), f0=110),
    'gaara': dict(name='Gaara', sheet='gaara', col=(230, 200, 120), atk=('Balas de arena', 'Tentáculo de arena', 'Sabaku Soso'), sh=('¡Arena!', '¡Tentáculo!', '¡Sabaku Soso!'), f0=115),
    'lee': dict(name='Luchador', sheet='lee', col=(90, 200, 255), atk=('Torbellino', 'Gran torbellino', 'Flor giratoria'), sh=('¡Hyaa!', '¡Torbellino!', '¡Flor giratoria!'), f0=160, cdn=(.4, 1.4, 5.0)),
    'tsunade': dict(name='Tsunade', sheet='tsunade', col=(110, 230, 150), atk=('Puñetazo sísmico', 'Lluvia de rocas', 'Katsuyu: curación'), sh=('¡Hyaa!', '¡Rocas!', '¡Katsuyu!'), f0=145),
}
for _h in HERO.values():
    _h.setdefault('cost', (2, 5, 12)); _h.setdefault('cdn', (.5, 1.6, 5.0))
    _h.setdefault('forms', [dict(name='', sheet=_h['sheet'], col=_h['col'], atk=_h['atk'], sh=_h['sh'], cost=_h['cost'], cdn=_h['cdn'])])
HOKAGES = ('hash', 'tobi', 'hiru', 'mina')
HEROES = ['naruto', 'sasuke', 'jiraiya', 'kakashi', 'itachi', 'gaara', 'tsunade']   # 'lee' se añade solo si hay arte propio (ver load_custom_sprites)

def _hash(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(WoodSpikes(h.x, h.y, tx, ty)); AU.play('wood', .8)
    elif l == 1: G.add(Dragon(ox, oy, tg[0], tg[1], 'wood', 190, 30, 6, 72, 8)); AU.play('wood', .8)
    else: G.add(BuddhaHand(tx, ty))

def _tobi(h, l, tx, ty, ox, oy, tg):
    if l == 0:
        for k in range(3): G.add(Proj(ox, oy, tg[0] + rnd.uniform(-6, 6), tg[1] + rnd.uniform(-6, 6), 'water', 250, 9, k * .11, 5))
    elif l == 1: G.add(Dragon(ox, oy, tg[0], tg[1], 'water', 200, 32, 7, 80, 10)); AU.play('water', .8)
    else:
        far = sum(d.x for d in G.dummies) / max(1, len(G.dummies)); G.add(Wave(h.x, 1 if far >= h.x else -1))

def _hiru(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(Proj(ox, oy, tg[0], tg[1], 'fire', 200, 20, 0., 6, 22))
    elif l == 1: G.add(StaffFx(ox, oy, tg[0], tg[1])); AU.play('whoosh', .7)
    else: G.add(Dragon(ox, oy, tg[0], tg[1], 'fire', 175, 80, 8, 96, 11, True, 44)); AU.play('fire', .9)

def _mina(h, l, tx, ty, ox, oy, tg):
    if l == 0:
        for k in range(3):
            a = (k - 1) * .16; dx, dy = tg[0] - ox, tg[1] - oy; c, s_ = math.cos(a), math.sin(a)
            G.add(Proj(ox, oy, ox + dx * c - dy * s_, oy + dx * s_ + dy * c, 'kunai', 330, 9, k * .06, 3))
    elif l == 1: G.add(DashStrike(h, tx, ty, 3, 10, 'zap'))
    else: G.add(RasenSlam(h, tx, ty))

def _naruto0(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(DashStrike(h, tx, ty, 4, 8, 'smoke', True))
    elif l == 1: G.add(RasenSlam(h, tx, ty, 60, 36))
    else: G.add(Proj(ox, oy, tg[0], tg[1], 'shuriken', 170, 90, 0., 6, 46))

def _sasuke0(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(Proj(ox, oy, tg[0], tg[1], 'fire', 210, 16, 0., 5, 18))
    elif l == 1: G.add(DashStrike(h, tx, ty, 2, 22, 'chidori'))
    else: G.add(KirinStrike(tx, ty))

def _jiraiya(h, l, tx, ty, ox, oy, tg):
    if l == 0:
        for k in range(5):
            a = (k - 2) * .1; dx, dy = tg[0] - ox, tg[1] - oy; c, s_ = math.cos(a), math.sin(a)
            G.add(Proj(ox, oy, ox + dx * c - dy * s_, oy + dx * s_ + dy * c, 'needle', 320, 6, k * .03, 3))
    elif l == 1: G.add(Dragon(ox, oy, tg[0], tg[1], 'fire', 190, 30, 6, 60, 9, False, 24)); AU.play('fire', .8)
    else: G.add(HairFx(h, tx, ty))

def _kakashi(h, l, tx, ty, ox, oy, tg):
    if l == 0:
        for k in range(3):
            a = (k - 1) * .14; dx, dy = tg[0] - ox, tg[1] - oy; c, s_ = math.cos(a), math.sin(a)
            G.add(Proj(ox, oy, ox + dx * c - dy * s_, oy + dx * s_ + dy * c, 'kunai', 330, 8, k * .06, 3))
    elif l == 1: G.add(DashStrike(h, tx, ty, 1, 45, 'chidori'))
    else: G.add(Vortex(tx, ty))

def _itachi(h, l, tx, ty, ox, oy, tg):
    if l == 0:
        for k in range(4): G.add(Proj(ox, oy, tg[0] + rnd.uniform(-8, 8), tg[1] + rnd.uniform(-8, 8), 'crow', 200, 7, k * .07, 4))
    elif l == 1: G.add(BlackFlame(tx, ty))
    else: G.add(Tsukuyomi())

def _gaara(h, l, tx, ty, ox, oy, tg):
    if l == 0:
        for k in range(3): G.add(Proj(ox, oy, tg[0] + rnd.uniform(-5, 5), tg[1] + rnd.uniform(-5, 5), 'sand', 220, 9, k * .1, 5))
    elif l == 1: G.add(Dragon(ox, oy, tg[0], tg[1], 'sand', 190, 32, 7, 78, 9)); AU.play('puff', .8)
    else: G.add(SandCrush(tx, ty))

def _lee(h, l, tx, ty, ox, oy, tg):
    if l == 2: G.add(LotusFx(h, tx, ty))
    else: G.add(DashStrike(h, tx, ty, (2, 4)[l], 12, 'lotus', True))

def _tsunade(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(Crack(h.x, h.y, tx, ty))
    elif l == 1: G.add(Proj(ox, oy, tg[0], tg[1], 'rock', 190, 32, 0., 5, 26))
    else: G.add(HealFx(40, 25))

def _naruto1(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(DashStrike(h, tx, ty, 3, 14, 'sage', True))
    elif l == 1: G.add(RasenSlam(h, tx, ty, 85, 46))
    else: G.add(CloneRasengan(h, tx, ty))

def _naruto2(h, l, tx, ty, ox, oy, tg):
    if l == 0: G.add(DashStrike(h, tx, ty, 5, 16, 'smoke', True))
    elif l == 1: G.add(Proj(ox, oy, tg[0], tg[1], 'bijuu', 150, 115, 0., 8, 40))
    else: G.add(Proj(ox, oy, tg[0], tg[1], 'shuriken', 150, 160, 0., 12, 70))

def _sasuke1(h, l, tx, ty, ox, oy, tg):
    ang = math.atan2(tg[1] - oy, tg[0] - ox)
    if l == 0:
        for k in range(2): G.add(SlashFx(ox, oy, ang + (k - .5) * .5, 52, 26, (190, 120, 255), k * .18))
    elif l == 1:
        for k in range(5): G.add(SnakeFx(ox, oy, tg[0] + rnd.uniform(-20, 20), tg[1] + rnd.uniform(-10, 10), k * .07, 170, 14))
    else:
        for k in range(3): G.add(Lightning((ox, oy), (tg[0] + rnd.uniform(-8, 8), tg[1] + rnd.uniform(-8, 8)), .35, (170, 200, 255), 3))
        G.add(Boom(tg[0], tg[1], 44, (170, 200, 255), .7, shake=10, debris=28)); G.hit(tg[0], tg[1], 40, 100, (ox, oy), 90); G.flash = max(G.flash, .4); AU.play('thunder', .8)

def _sasuke2(h, l, tx, ty, ox, oy, tg):
    ang = math.atan2(tg[1] - oy, tg[0] - ox)
    if l == 0:
        for k in range(3): G.add(Proj(ox, oy, tg[0] + rnd.uniform(-10, 10), tg[1] + rnd.uniform(-12, 12), 'rod', 300, 12, k * .07, 3))
    elif l == 1: G.add(SlashFx(ox, oy - 6, ang, 80, 60, (210, 160, 255)))
    else: G.add(Proj(ox, oy, tg[0], tg[1], 'iarrow', 340, 170, 0., 7, 60))

ELEMS = {   # elemento de cada ataque (básico, secundario, especial) por héroe y forma
    'hash': [(None, 'tierra', 'tierra')], 'tobi': [('agua', 'agua', 'agua')], 'hiru': [('fuego', None, 'fuego')], 'mina': [(None, 'rayo', 'viento')],
    'naruto': [(None, 'viento', 'viento'), (None, 'viento', 'viento'), (None, 'fuego', 'viento')],
    'sasuke': [('fuego', 'rayo', 'rayo'), ('rayo', None, 'rayo'), (None, 'fuego', 'rayo')],
    'jiraiya': [(None, 'fuego', None)], 'kakashi': [(None, 'rayo', None)], 'itachi': [(None, 'fuego', None)], 'gaara': [('tierra', 'tierra', 'tierra')],
    'lee': [(None, None, None)], 'tsunade': [('tierra', 'tierra', None)]}

def hero_elem(key, form, lvl):
    lst = ELEMS.get(key)
    return lst[min(form, len(lst) - 1)][lvl] if lst else None

FIRE = dict(hash=_hash, tobi=_tobi, hiru=_hiru, mina=_mina, naruto=[_naruto0, _naruto1, _naruto2], sasuke=[_sasuke0, _sasuke1, _sasuke2], jiraiya=_jiraiya, kakashi=_kakashi,
            itachi=_itachi, gaara=_gaara, lee=_lee, tsunade=_tsunade)


# ───────────────────────── enemigos ─────────────────────────
class Enemy(Actor):
    KINDS = {'genin': dict(hp=48, sp=44, dmg=8, rng=20, cd=1.5, ranged=False, pts=10, el='tierra'),
             'lanzador': dict(hp=40, sp=30, dmg=7, rng=140, cd=2.1, ranged=True, pts=15, el='rayo'),
             'bruto': dict(hp=130, sp=24, dmg=16, rng=24, cd=2.3, ranged=False, pts=30, el='fuego'),
             'escudo': dict(hp=95, sp=22, dmg=12, rng=24, cd=2.0, ranged=False, pts=25, el='agua', defn=.5),
             'veloz': dict(hp=30, sp=105, dmg=6, rng=20, cd=.9, ranged=False, pts=18, el='viento'),
             'invocador': dict(hp=60, sp=24, dmg=0, rng=140, cd=9.0, ranged=True, pts=40, el='tierra', summon=True),
             'bomba': dict(hp=25, sp=80, dmg=26, rng=18, cd=1.0, ranged=False, pts=15, el='fuego', bomb=True)}
    boss = False
    lift = 0.
    def __init__(self, kind, x, y, hpm=1., spm=1.):
        self.kind = kind; self.K = self.KINDS[kind]; self.sheet = SHEETS['e_' + kind]; self.init_anim()
        self.x, self.y = x, y; self.max = self.K['hp'] * hpm; self.hp = self.max; self.vx = 0.; self.flash = 0.; self.stun = 0.
        self.dead_t = None; self.atk_t = rnd.uniform(.5, 1.6); self.wind = 0.; self.spm = spm; self.w = 0.
        self.el = self.K.get('el'); self.eff = False; self.slow_t = 0.
    def hurt(self, dmg, src, kb):
        if self.dead_t is not None: return
        self.hp -= dmg; self.flash = .12
        if src: self.vx += sgn(self.x - src[0]) * kb * (.4 if self.boss else 1)
        G.pop(self.x + rnd.uniform(-6, 6), self.y - 66, str(int(dmg)), (255, 236, 150) if dmg < 40 else (255, 150, 90))
        emit(self.x, self.y - 30, 5, (230, 210, 190), spd=60, life=.35, size=2, grav=120)
        if not self.boss and not self.ov: self.play('hurt', .25)
        if self.hp <= 0:
            self.dead_t = 0.; self.play('down', 99); AU.play('hit', .8); G.on_kill(self)
            emit(self.x, self.y - 30, 18, (230, 226, 236), spd=90, life=.8, size=2, grav=-10, drag=1.2)
    def update(self, dt):
        self.anim_tick(dt)
        if self.dead_t is not None: self.dead_t += dt; return
        self.flash -= dt; self.slow_t = max(0., self.slow_t - dt); self.x = clamp(self.x + self.vx * dt, 8, LW - 8); self.vx *= max(0., 1 - 6 * dt)
        if self.stun > 0: self.stun -= dt; self.moving = False; return
        tb = G.enemy_target(self); self.tbody = tb; tx, ty = tb.x, tb.y; dx, dy = tx - self.x, ty - self.y; d = math.hypot(dx, dy) or 1; K = self.K
        self.face = 1 if dx >= 0 else -1; self.atk_t -= dt
        if self.wind > 0:
            self.wind -= dt; self.moving = False
            if self.wind <= 0: self.strike(tx, ty)
            return
        mv = 0
        if K['ranged']: mv = -1 if d < 110 else 1 if d > 190 else 0
        elif d > K['rng'] - 4: mv = 1
        if mv:
            sp = K['sp'] * self.spm * 1.45 * (.5 if self.slow_t > 0 else 1.); self.x = clamp(self.x + dx / d * sp * mv * dt, 8, LW - 8); self.y = clamp(self.y + dy / d * sp * mv * dt * .8, YMIN, YMAX)
        self.moving = mv != 0
        inr = (110 <= d <= 270) if K['ranged'] else d <= K['rng'] + 8
        if inr and self.atk_t <= 0: self.wind = .5; self.atk_t = K['cd'] * rnd.uniform(.9, 1.25); self.play('attack', .5)
    def strike(self, tx, ty):
        K = self.K
        if K.get('bomb'): G.bomb(self)
        elif K.get('summon'):
            for sd in (-1, 1): G.spawn_enemy('genin', self.x + sd * 22, self.y)
            G.add(Boom(self.x, self.y - 20, 22, (160, 220, 160), .4, debris=8))
        elif K['ranged']: G.add(EProj(self.x + self.face * 10, self.y - 30, tx, ty - 24, K['dmg']))
        elif math.hypot(tx - self.x, ty - self.y) <= K['rng'] + 14:
            G.enemy_hit(K['dmg'], (self.x, self.y), getattr(self, 'tbody', None)); emit(tx, ty - 24, 5, (255, 220, 160), spd=50, life=.25, glw=True)
    def shadow(self, w):
        if self.dead_t is None or self.dead_t < .8: w.blit(SHADOW, (int(self.x) - 12, int(self.y) - 4))
    def draw(self, w):
        surf = self.frame()[0]
        if self.dead_t is not None: surf = dissolved(surf, int(clamp(self.dead_t / .9, 0, 1) * 8))
        elif self.flash > 0 or (self.K.get('bomb') and self.wind > 0 and int(G.time * 14) % 2): surf = flashed(surf)
        if self.boss and self.dead_t is None:
            glow(w, self.x, self.y - 30, 34, (150, 90, 220), .35 + .15 * math.sin(G.time * 4)); ring_glow(w, self.x, self.y - 2, 22, 7, (176, 124, 214), .5, 16, 2)
        if self.stun > 0 and self.dead_t is None: glow(w, self.x, self.y - 30, 20, (200, 200, 255), .4)
        w.blit(surf, (int(round(self.x)) - 24, int(round(self.y - self.lift)) - 60))
        if self.dead_t is not None: return
        if self.el: R(w, (10, 8, 20), int(self.x) - 17, int(self.y - self.lift) - 70, 6, 6); R(w, EL_COL[self.el], int(self.x) - 16, int(self.y - self.lift) - 69, 4, 4)
        if self.wind > 0:
            R(w, (255, 60, 60), int(self.x) - 1, int(self.y) - 74, 2, 6); R(w, (255, 60, 60), int(self.x) - 1, int(self.y) - 66, 2, 2)
        if self.hp < self.max and not self.boss:
            bx, by = int(self.x) - 11, int(self.y) - 66; f = clamp(self.hp / self.max, 0, 1)
            R(w, (10, 8, 20), bx - 1, by - 1, 24, 5); R(w, (90, 30, 40), bx, by, 22, 3); R(w, (230, 70, 60) if f < .35 else (120, 220, 90), bx, by, int(22 * f), 3)


class Boss(Enemy):
    """Jefes: Pain (Shinra Tensei, varillas negras, Bansho Tenin) y Kisame (Suiryudan, Samehada, Daibakusui)."""
    boss = True
    def __init__(self, x, y, bk='pain', hpm=1.):
        self.bk = bk; self.kind = 'boss'; self.sheet = SHEETS[bk]; self.init_anim()
        self.max = (1100. if bk == 'pain' else 1400.) * hpm; self.hp = self.max; self.K = dict(hp=self.max, pts=500, ranged=False, rng=0, sp=26, dmg=14, cd=0)
        self.el = None if bk == 'pain' else 'agua'; self.name = 'PAIN' if bk == 'pain' else 'KISAME'
        self.x, self.y = x, y; self.vx = 0.; self.flash = 0.; self.stun = 0.; self.slow_t = 0.; self.dead_t = None; self.atk_t = 0.; self.wind = 0.; self.spm = 1.; self.w = 0.
        self.pat = None; self.pt = 0.; self.cool = 2.2; self.sum_t = 9.; self.eff = False; self.dashed = False
    def phase(self): return 1 if self.hp > self.max * .66 else 2 if self.hp > self.max * .33 else 3
    def update(self, dt):
        self.anim_tick(dt)
        if self.dead_t is not None: self.dead_t += dt; return
        self.flash -= dt; self.stun = 0.; self.x = clamp(self.x + self.vx * dt, 20, LW - 20); self.vx *= max(0., 1 - 6 * dt)
        o = G.nearest_body(self.x, self.y); dx, dy = o.x - self.x, o.y - self.y; d = math.hypot(dx, dy) or 1; self.face = 1 if dx >= 0 else -1; ph = self.phase()
        if self.pat is None:
            mv = -1 if d < 130 else 1 if d > 210 else 0; self.moving = mv != 0
            if mv: self.x = clamp(self.x + dx / d * 45 * mv * dt, 20, LW - 20); self.y = clamp(self.y + dy / d * 34 * mv * dt, YMIN, YMAX)
            self.cool -= dt
            if ph == 3: self.sum_t -= dt
            if self.sum_t <= 0:
                self.sum_t = 12.; G.caption('%s invoca refuerzos' % self.name.capitalize(), 1.5)
                for _ in range(2): G.spawn_enemy('genin', self.x + rnd.uniform(-40, 40), self.y)
            if self.cool <= 0:
                self.pat = rnd.choice(('shinra', 'rods', 'pull') if self.bk == 'pain' else ('dragon', 'slash', 'wave')); self.pt = 0.; self.moving = False; self.dashed = False; p = self.pat
                if p == 'shinra': G.add(SealFx(self.x, self.y, (255, 90, 70), 1.0, 74)); G.shout(self, '¡Shinra Tensei!'); self.play('cast', .9)
                elif p == 'rods': G.shout(self, '¡Barras negras!'); self.play('attack', .6)
                elif p == 'pull': G.shout(self, '¡Bansho Tenin!'); self.play('cast', .7); G.add(ZapFx((self.x, self.y - 30), (o.x, o.y - 30), .5, (190, 110, 240), 2))
                elif p == 'dragon': G.add(SealFx(self.x, self.y, (80, 160, 255), .8, 54)); G.shout(self, '¡Suiryudan!'); self.play('cast', .8)
                elif p == 'slash': G.shout(self, '¡Samehada!'); self.play('attack', .7); G.add(ZapFx((self.x, self.y - 30), (o.x, o.y - 30), .4, (120, 200, 255), 2))
                else: G.add(SealFx(self.x, self.y, (80, 160, 255), 1.0, 70)); G.shout(self, '¡Daibakusui!'); self.play('cast', 1.0)
        else:
            self.pt += dt; p = self.pat
            if p == 'shinra' and self.pt >= 1.0: G.add(ShockRing(self.x, self.y, 130, 14)); self.pat = None
            elif p == 'rods' and self.pt >= .5:
                for k in range(4): G.add(EProj(self.x + self.face * 10, self.y - 34, o.x, o.y - 24 + (k - 1.5) * 14, 10, 190, 'rod', k * .12))
                self.pat = None
            elif p == 'pull' and self.pt >= .6:
                o.tx = clamp(self.x + self.face * 30, XMIN, XMAX); o.ty = clamp(self.y, YMIN, YMAX); G.hurt_oro(15, (self.x, self.y), o); AU.play('hit', .7); self.pat = None
            elif p == 'dragon' and self.pt >= .8:
                for k in range(1 if ph < 3 else 2): G.add(EDragon(self.x + self.face * 10, self.y - 34, o.x, o.y - 26 + (k * 2 - 1) * 24 * (ph == 3), 16))
                self.pat = None
            elif p == 'slash':
                if self.pt >= .45 and not self.dashed:
                    self.dashed = True; emit(self.x, self.y - 20, 8, (180, 220, 255), spd=80, life=.3, glw=True); self.x = clamp(o.x - self.face * 34, 20, LW - 20); self.y = clamp(o.y, YMIN, YMAX)
                if self.pt >= .7: G.add(ESlash(self.x, self.y - 30, 0 if self.face > 0 else math.pi, 72, 20)); self.pat = None
            elif p == 'wave' and self.pt >= 1.0:
                G.add(EWave(self.x, 1 if self.x < LW / 2 else -1, 18))
                if ph == 3: G.add(EWave(self.x, -1 if self.x < LW / 2 else 1, 18))
                self.pat = None
            if self.pat is None: self.cool = (2.4, 1.7, 1.2)[ph - 1] * rnd.uniform(.8, 1.2)


# ───────────────────────── configuración y guardado ─────────────────────────
import colorsys
import datetime

CFG_PATH = os.path.join(os.environ.get('ANDROID_PRIVATE') or os.path.expanduser('~'), '.orochimaru_pygame.json')
ACTIONS = (('dodge', 'J1: esquivar'), ('dodge2', 'J2: esquivar'), ('ai', 'IA de los aliados (alterna IA/manual)'), ('swap', 'J1: cambiar de personaje'), ('form', 'J1: transformarse'), ('z', 'J1: ataque 1 (o aliados)'), ('x', 'J1: ataque 2 (o aliados)'),
           ('c', 'J1: ataque 3 (o aliados)'), ('kur1', 'Kurama: Zarpazo'), ('kur2', 'Kurama: Latigazo de colas'), ('kur3', 'Kurama: Bijuu Dama'), ('swap2', 'J2: cambiar de personaje'), ('form2', 'J2: transformarse'), ('p2a', 'J2: ataque 1'), ('p2b', 'J2: ataque 2'), ('p2c', 'J2: ataque 3'),
           ('solo', 'Solo el aliado seleccionado'), ('chakra', 'Restaurar chakra (práctica)'), ('help', 'Ayuda'), ('int', 'Escalado entero'), ('full', 'Pantalla completa'))

def default_keys():
    return dict(dodge=pygame.K_LSHIFT, dodge2=pygame.K_RSHIFT, ai=pygame.K_t, swap=pygame.K_f, form=pygame.K_e, z=pygame.K_z, x=pygame.K_x, c=pygame.K_c, swap2=pygame.K_F2, form2=pygame.K_RETURN, kur1=pygame.K_j, kur2=pygame.K_k, kur3=pygame.K_l,
                p2a=pygame.K_b, p2b=pygame.K_n, p2c=pygame.K_m, solo=pygame.K_p, chakra=pygame.K_r, help=pygame.K_h, int=pygame.K_i, full=pygame.K_F11)

def load_cfg():
    cfg = dict(vol=.8, mute=False, theme=0, int=True, coop=False, keys=default_keys(), best=dict(score=0, wave=0, boss=0), run=None)
    try:
        with open(CFG_PATH, encoding='utf-8') as f: d = json.load(f)
        for k, v in d.items():
            if k == 'keys': cfg['keys'].update({a: int(b) for a, b in v.items() if a in cfg['keys']})
            elif k == 'best': cfg['best'].update(v)
            else: cfg[k] = v
    except Exception: pass
    return cfg

def save_cfg(cfg):
    try:
        with open(CFG_PATH, 'w', encoding='utf-8') as f: json.dump(cfg, f)
    except Exception: pass

MODS = (('Enemigos veloces', 'spd'), ('Enemigos duros', 'hp'), ('Chakra lento', 'regen'), ('Vida frágil', 'frail'), ('Refuerzos', 'extra'))

def today_seed():
    d = datetime.date.today(); return int(d.strftime('%Y%m%d')), d.isoformat()


TUT = (('move', 'Muévete con WASD'), ('atk', 'Ataca con el clic izquierdo'), ('dodge', 'Esquiva con Shift'), ('jutsu', 'Lanza un jutsu de Orochimaru (1, 2 o 3)'),
       ('swap', 'Cambia de personaje con F'), ('hero', 'Usa un ataque de héroe (clic izq., clic der. o Espacio)'))
TUT_T = (('move', 'Muévete con el joystick (izquierda)'), ('atk', 'Ataca con el botón ATK'), ('dodge', 'Esquiva con el botón ESQ'), ('jutsu', 'Toca un jutsu de la barra de abajo (1, 2 o 3)'),
         ('swap', 'Cambia de personaje con el botón F'), ('hero', 'Usa un ataque de héroe (barra de abajo o Z X C)'))
hypot_ = math.hypot


UPS = (('dmg', 'Poder +15%', 'Tu daño y el de tus aliados', lambda g: g.up.__setitem__('dmg', g.up['dmg'] * 1.15)),
       ('cost', 'Eficiencia -15%', 'Todo cuesta menos chakra', lambda g: g.up.__setitem__('cost', g.up['cost'] * .85)),
       ('regen', 'Flujo de chakra +30%', 'Recuperas chakra más rápido', lambda g: g.up.__setitem__('regen', g.up['regen'] * 1.3)),
       ('hp', 'Vitalidad +25 PV', 'Vida máxima y curación total', lambda g: (setattr(g, 'maxhp', g.maxhp + 25), setattr(g, 'hp', g.maxhp))),
       ('ch', 'Reserva +10 chakra', 'Chakra máximo y recarga completa', lambda g: (setattr(g, 'chmax', g.chmax + 10), setattr(g, 'ch', g.chmax))),
       ('heal', 'Recuperación', 'Restaura el 60% de tu vida', lambda g: setattr(g, 'hp', min(g.maxhp, g.hp + g.maxhp * .6))))


class _Pos:
    def __init__(self, x, y): self.x, self.y = x, y; self.is_decoy = True


# ───────────────────────── controles táctiles ─────────────────────────
IS_ANDROID = 'ANDROID_ARGUMENT' in os.environ or 'ANDROID_PRIVATE' in os.environ or sys.platform == 'android'


class Touch:
    """Controles táctiles superpuestos. Joystick flotante (mitad izquierda), botones a la derecha,
    la barra de jutsus de abajo es tocable y tocar el mundo ataca / selecciona un aliado. Multitáctil."""
    def __init__(self, g, on=False):
        self.g = g; self.on = on; self._c = {}; self.reset()

    def reset(self):
        self.fid = {}; self.joy_id = None; self.joy_o = (0., 0.); self.vec = (0., 0.); self.raw = (0., 0.); self.rep = 0.

    # geometría (píxeles de pantalla); k = unidad de tamaño de los botones
    def geo(self, W, H):
        uh = max(.75, min(W / 1152, H / 648)); return uh, H - int(76 * uh), min(W / 640., H / 360.)

    def buttons(self, W, H):
        g = self.g; uh, py, k = self.geo(W, H); ax, ay = W - 42 * k, py - 40 * k
        B = [('atk', ax, ay, 30 * k, 'ATK', (230, 80, 90))]
        for name, ang, rad, r, lab, col in (('dodge', 192, 68, 21, 'ESQ', (70, 200, 170)), ('a0', 152, 64, 19, 'Z', (150, 120, 230)),
                                            ('a1', 116, 64, 19, 'X', (150, 120, 230)), ('a2', 80, 64, 19, 'C', (150, 120, 230))):
            a = math.radians(ang); B.append((name, ax + rad * k * math.cos(a), ay - rad * k * math.sin(a), r * k, lab, col))
        ux, uy = W - 22 * k, ay - 105 * k
        util = [('swap', 'F')]
        if g.pc and len(g.pc.H['forms']) > 1: util.append(('form', 'E'))
        if g.team: util.append(('ai', 'T'))
        for i, (name, lab) in enumerate(util): B.append((name, ux, uy - i * 38 * k, 17 * k, lab, (210, 184, 90)))
        B.append(('pause', W - 96 * k, 18 * k, 15 * k, 'II', (160, 160, 185)))
        if g.kurama and not g.kurama.dead:
            for i in range(3): B.append(('k%d' % i, W / 2 + (i - 1) * 40 * k, py - 20 * k, 17 * k, 'K%d' % (i + 1), (255, 120, 60)))
        return B

    def slot_at(self, x, W, uh):
        g = self.g; pad = int(14 * uh)
        if g.pc: n = 3; step = (W - 2 * pad - 2 * int(10 * uh)) / 3 + int(10 * uh)
        else: n = 11; step = (W - 2 * pad - 10 * int(5 * uh)) / 11 + int(5 * uh)
        return int(clamp((x - pad) // step, 0, n - 1))

    def aim_slot(self, i):
        g = self.g; g.touch_aim()
        if g.pc: g.p1_attack(i)
        else: g.cast_i(i)

    def press(self, name):
        g = self.g
        if name == 'pause': g.menu_scene('pause'); return
        if name == 'swap': g.swap_char(); return
        if name == 'form':
            if g.pc: g.transform(g.pc)
            return
        if name == 'ai': g.toggle_ai(); return
        g.touch_aim()
        if name == 'atk': self.rep = .12; g.atk()
        elif name == 'dodge': g.dodge(1)
        elif name in ('a0', 'a1', 'a2'): g.p1_attack(int(name[1]))
        elif name in ('k0', 'k1', 'k2'): g.kurama_act(int(name[1]))

    def world(self, x, y):
        g = self.g; g.mouse_update((x, y)); mx, my = g.mx, g.my
        for a in sorted(g.team, key=lambda q: -q.y):
            if g.vis(a) and a.ready() and abs(mx - a.x) < 14 and a.y - 60 < my < a.y + 3: g.selected = a; a.click(); return
        g.atk()

    def event(self, e):
        g = self.g; W, H = g.screen.get_size(); x, y = e.x * W, e.y * H; fid = e.finger_id; uh, py, k = self.geo(W, H)
        if e.type == pygame.FINGERDOWN:
            for name, bx, by, r, lab, col in self.buttons(W, H):
                if math.hypot(x - bx, y - by) <= r * 1.15: self.fid[fid] = ('btn', name); self.press(name); return
            if y >= py + 28 * uh: i = self.slot_at(x, W, uh); self.fid[fid] = ('slot', i); self.aim_slot(i); return
            if y >= py: self.fid[fid] = ('none', 0); return
            if x < W * .45 and self.joy_id is None: self.joy_id = fid; self.joy_o = (x, y); self.vec = self.raw = (0., 0.); self.fid[fid] = ('joy', 0); return
            self.fid[fid] = ('world', 0); self.world(x, y)
        elif e.type == pygame.FINGERMOTION:
            if fid == self.joy_id:
                R = 40 * k; dx, dy = x - self.joy_o[0], y - self.joy_o[1]; d = math.hypot(dx, dy)
                if d > R: self.joy_o = (self.joy_o[0] + dx / d * (d - R), self.joy_o[1] + dy / d * (d - R)); dx, dy = dx / d * R, dy / d * R
                self.raw = (dx / R, dy / R); self.vec = self.raw if math.hypot(*self.raw) > .18 else (0., 0.)
        else:
            self.fid.pop(fid, None)
            if fid == self.joy_id: self.joy_id = None; self.vec = self.raw = (0., 0.)

    def update(self, dt):
        if any(v == ('btn', 'atk') for v in self.fid.values()):
            self.rep -= dt
            if self.rep <= 0: self.rep = .12; self.g.touch_aim(); self.g.atk()

    def spr(self, r, down, col):
        key = (int(r), bool(down), col); s = self._c.get(key)
        if s is None:
            r = int(r); s = self._c[key] = Surface((2 * r + 2, 2 * r + 2), pygame.SRCALPHA)
            pygame.draw.circle(s, col + ((170 if down else 85),), (r + 1, r + 1), r)
            pygame.draw.circle(s, (235, 226, 255, 210 if down else 150), (r + 1, r + 1), r, max(2, r // 12))
        return s

    def draw(self, scr):
        g = self.g; W, H = scr.get_size(); uh, py, k = self.geo(W, H); held = set(v[1] for v in self.fid.values() if v[0] == 'btn')
        R = int(40 * k)
        if self.joy_id is not None: ox, oy = self.joy_o; tx, ty = ox + self.raw[0] * R, oy + self.raw[1] * R; on = True
        else: ox, oy = W * .13, py - 52 * k; tx, ty = ox, oy; on = False
        scr.blit(self.spr(R, on, (120, 90, 200)), (int(ox - R - 1), int(oy - R - 1)))
        rt = int(R * .45); scr.blit(self.spr(rt, on, (190, 160, 255)), (int(tx - rt - 1), int(ty - rt - 1)))
        for name, bx, by, r, lab, col in self.buttons(W, H):
            scr.blit(self.spr(r, name in held, col), (int(bx - r - 1), int(by - r - 1)))
            size = max(12, int(r * (.62 if len(lab) > 2 else .85))); tc = (255, 255, 255)
            if name == 'dodge' and g.oro.dodge_cd > 0: tc = (150, 144, 170)
            g.txt(scr, lab, size, bx, by - size * .42, tc, 'c')


class Game:
    def __init__(self, args, screen, cfg):
        global G
        G = self
        self.cfg = cfg; self.keys = cfg['keys']; self.screen = screen; self.full = False; self.win = screen.get_size(); self.quit = False
        self.int_scale = cfg['int'] and '--entero=0' not in args; self.fps = FPS
        for a in args:
            if a.startswith('--fps='):
                try: self.fps = clamp(int(a.split('=')[1]), 20, 240)
                except ValueError: pass
        global SHADOW
        SHADOW = Surface((24, 8), pygame.SRCALPHA); pygame.draw.ellipse(SHADOW, (0, 0, 0, 90), Rect(0, 0, 24, 8)); pygame.draw.ellipse(SHADOW, (0, 0, 0, 70), Rect(3, 1, 18, 6))
        self.fonts = {}; self.panel = None; self.portraits = {}; self.dim = None; self.redv = None; self.roster_rects = []; self.card_rects = []
        self.theme = cfg['theme'] % len(THEMES); self.load_theme()
        self.JK = {getattr(pygame, 'K_%d' % (i + 1)): i for i in range(9)}; self.JK[pygame.K_0] = 9; self.JK[pygame.K_v] = 10
        self.joy = None; self.jsel = 0; self.pad_cur = [LW / 2, LH / 2]; self.touch = Touch(self, IS_ANDROID or '--tactil' in args)
        try:
            pygame.joystick.init()
            if pygame.joystick.get_count(): self.joy = pygame.joystick.Joystick(0); self.joy.init()
        except Exception: self.joy = None
        self.mx, self.my = LW / 2, LH / 2; self.help = False; self.fpsv = 60.; self.vp = (0, 0, 1.); self.cam_off = (0, 0, 1.)
        self.scene = 'menu'; self.prev = 'menu'; self.sel = 0; self.items = []; self.rects = []; self.listen = None; self.cards = []
        self.reset_play('practica'); self.menu_scene('menu')

    # ───────── estado ─────────
    def load_theme(self):
        self.sky, self.land, self.clouds, self.vig = build_background(self.theme); th = THEMES[self.theme]
        self.cl = [[rnd.uniform(0, LW), int((18 + 24 * k) * SC), 4 + 3 * k, k] for k in range(3)]
        self.ff = [dict(x=rnd.uniform(10, LW - 10), y=rnd.uniform(HOR + 4, YMAX), ph=rnd.uniform(0, 6.3), sp=rnd.uniform(.4, 1.0)) for _ in range(th['fire'])]
        self.rain = [[rnd.uniform(0, LW), rnd.uniform(0, LH), rnd.uniform(200, 280)] for _ in range(80)] if th['rain'] else []; self.thunder_t = rnd.uniform(5, 10)

    def reset_play(self, mode):
        self.mode = mode; self.time = 0.; self.shake = 0.; self.flash = 0.; self.hurtf = 0.
        self.up = dict(dmg=1., cost=1., regen=1.); self.maxhp = 100.; self.hp = 100.; self.chmax = CHMAX; self.ch = CHMAX
        self.sword = False; self.arm = 0.; self.manda = None; self.yam = None; self.decoy = None
        self.cur_elem = None; self.hitstop = 0.; self.kurama_cd = 0.; self.tut = None
        dm = {'facil': (.8, .9, .7), 'normal': (1., 1., 1.), 'dificil': (1.3, 1.15, 1.3)}[self.cfg.get('diff', 'normal') if mode != 'diario' else 'normal']; self.d_hp, self.d_spd, self.d_dmg = dm
        self.rng = rnd; self.m_spd = self.m_hp = self.m_extra = 1.; self.mods = []; self.daily_date = None
        self.kurama = None; self.pc = None; self.pc2 = None; self.body2 = None; self.team = []; self.solo = False; self.selected = None; self.ai = False
        self.fx = []; PART.clear(); self.pops = []; self.shouts = []; self.labels = []
        self.cap = ''; self.capt = 0.; self.score = 0; self.kills = 0; self.combo = 0; self.combo_t = 0.; self.best_combo = 0
        self.dead = False; self.over_t = 0.; self.cam = None; self.slow = (0., 1.); self.bars = None
        self.p2 = [LW * .72, 296.]; self.wave = 0; self.wstate = None; self.wt = 0.; self.queue = []; self.spawn_t = 0.; self.boss = None; self.last_warn = -9.
        self.coop = self.cfg['coop']; self.oro = Oro(); self.dummies = []
        if mode in ('practica', 'menu'):
            self.dummies = [Dummy(x, y) for x, y in ((110, 266), (230, 290), (390, 262), (510, 292), (580, 258))]
        if self.coop and mode != 'menu':
            self.oro.x = self.oro.tx = LW * .32; self.body2 = Oro(); self.body2.x = self.body2.tx = LW * .68; self.pc2 = Ally('naruto', LW * .68, 296., 0, player=2)

    def start_mode(self, mode, cont=False):
        run = self.cfg.get('run') if cont else None
        self.reset_play(mode); self.scene = 'play'; self.help = False
        if mode == 'oleadas':
            if run:
                self.up.update(run['up']); self.maxhp = run['maxhp']; self.hp = self.maxhp; self.chmax = run['chmax']; self.ch = self.chmax; self.score = run['score']; self.start_wave(run['wave'])
            else: self.start_wave(1)
        elif mode == 'diario':                                    # reto diario: mismas olas y reglas para todos ese día
            seed, iso = today_seed(); self.rng = random.Random(seed); self.daily_date = iso; self.mods = self.rng.sample(MODS, 2)
            for _n, key in self.mods:
                if key == 'spd': self.m_spd = 1.35
                elif key == 'hp': self.m_hp = 1.5
                elif key == 'regen': self.up['regen'] = .6
                elif key == 'frail': self.maxhp = self.hp = 70.
                elif key == 'extra': self.m_extra = 1.3
            self.theme = seed % len(THEMES); self.load_theme(); self.start_wave(1); self.caption('Reto diario %s: %s' % (iso, ' + '.join(n for n, _ in self.mods)), 5.0)
        elif mode in ('jefe', 'jefe2'):
            self.boss = Boss(LW * .78, YMIN + 24, 'pain' if mode == 'jefe' else 'kisame', self.d_hp); self.dummies = [self.boss]; self.bars = [0., 2.4, self.boss.name]
            self.caption('Jefe: %s - esquiva con Shift y usa el elemento fuerte' % self.boss.name, 3.5)
        elif mode == 'tutorial':
            self.tut = dict(done=set(), fin=False, p0=(self.oro.x, self.oro.y)); self.dummies = [Dummy(x, y) for x, y in ((230, 290), (420, 270), (540, 296))]; self.caption('Tutorial: completa los pasos de la lista', 4.0)
        else: self.caption('Práctica: clic izq. ataca · 1-0 y V jutsus · F cambia de personaje · H ayuda', 4.0)

    def anchor(self): return (self.oro.x, self.oro.y)
    def bodies(self): return [self.oro] + ([self.body2] if self.body2 else [])
    def nearest_body(self, x, y): return min(self.bodies(), key=lambda b: (b.x - x) ** 2 + (b.y - y) ** 2)
    def combat(self): return self.mode in ('oleadas', 'jefe', 'jefe2', 'diario')
    def mult(self): return 1 + (self.combo // 5) * .25
    def add(self, fx): self.fx.append(fx)
    def caption(self, text, dur=2.4): self.cap = text; self.capt = dur
    def pop(self, x, y, text, col): self.pops.append([x, y, text, col, 0.])
    def shout(self, a, text):
        self.shouts.append([a.x, a.y - 76, text, a.F['col'] if hasattr(a, 'H') else (255, 214, 90), 0.]); AU.shout(a.H['f0'] if hasattr(a, 'H') else 90)
    def dramatic(self, x, y, zoom=1.3, dur=1.0, slow=.45):
        self.cam = dict(t=0., dur=dur, z=zoom, x=x, y=y); self.slow = (dur * .55, slow)
    def vis(self, a): return (not self.solo) or self.selected is None or a is self.selected

    # ───────── combate ─────────
    def tag(self, d, text, col):
        if self.time - getattr(d, 'tag_t', -9.) > .6: d.tag_t = self.time; self.pop(d.x, d.y - 92, text, col)
    def splash(self, d, r, dmg):
        for t in self.dummies:
            if t is not d and t.dead_t is None and math.hypot(t.x - d.x, t.y - d.y) < r: t.hurt(dmg * self.up['dmg'], (d.x, d.y), 40)
    def react(self, d, e):
        """Reacciones elementales: dos elementos distintos sobre el mismo enemigo en menos de 1,6 s."""
        le = getattr(d, 'last_el', None)
        if le and le != e and self.time - getattr(d, 'last_el_t', -9.) < 1.6:
            pair = {le, e}; name = None
            if pair == {'agua', 'rayo'}: name, col = 'ELECTROCUTADO', (200, 230, 255); d.stun = max(d.stun, 1.2); d.hurt(15 * self.up['dmg'], None, 0)
            elif pair == {'fuego', 'viento'}: name, col = 'LLAMARADA', (255, 150, 60); self.add(Boom(d.x, d.y - 16, 30, col, .5, shake=4)); self.splash(d, 55, 25)
            elif pair == {'tierra', 'agua'}: name, col = 'FANGO', (180, 140, 90); d.slow_t = 3.0
            elif pair == {'fuego', 'agua'}: name, col = 'VAPOR', (230, 240, 250); d.stun = max(d.stun, .8)
            if name: self.pop(d.x, d.y - 104, name, col); AU.play('boom', .3); d.last_el = None; return
        d.last_el = e; d.last_el_t = self.time
    def bomb(self, e):
        self.add(Boom(e.x, e.y - 16, 40, (255, 150, 60), .6, shake=8, debris=22)); AU.play('boom', .7)
        for t in self.targets():
            if math.hypot(t.x - e.x, t.y - e.y) < 54: self.hurt_target(t, e.K['dmg'], (e.x, e.y))
        e.hurt(e.hp + 1, None, 0)
    def hit(self, x, y, r, dmg, src=None, kb=0., seen=None):
        dmg *= self.up['dmg']; n = 0; e = self.cur_elem; big = 0.
        for d in self.dummies:
            if d.dead_t is not None or (seen is not None and d in seen): continue
            if math.hypot(d.x - x, (d.y - 18) - y) <= r + 11:
                dd = dmg; de = getattr(d, 'el', None); d.eff = False
                if e and de:
                    if BEATS[e] == de: dd *= 1.4; d.eff = True; self.tag(d, '¡EFICAZ!', (255, 210, 70))
                    elif BEATS[de] == e: dd *= .75; self.tag(d, 'resiste', (170, 170, 190))
                K_ = getattr(d, 'K', None)
                if K_ and K_.get('defn') and not d.eff: dd *= K_['defn']; self.tag(d, 'BLOQUEA', (190, 190, 215))
                d.hurt(dd, src, kb); n += 1; big = max(big, dd); self.combo += 1; self.combo_t = 2.5; self.best_combo = max(self.best_combo, self.combo); self.score += int(dd * self.mult() * .5)
                if self.combo in (10, 25, 50, 100): self.shouts.append([self.oro.x, self.oro.y - 90, '¡COMBO x%d!' % self.combo, (255, 214, 90), 0.]); AU.play('ui', .6)
                if e: self.react(d, e)
                if seen is not None: seen.add(d)
        if big >= 45: self.hitstop = max(self.hitstop, .04 if big < 100 else .07)
        return n
    def nearest_dummy(self, x, y):
        best, bd = None, 1e9
        for d in self.dummies:
            if d.dead_t is None:
                dd = math.hypot(d.x - x, d.y - y)
                if dd < bd: best, bd = d, dd
        return best
    def random_dummy(self):
        live = [d for d in self.dummies if d.dead_t is None]; return rnd.choice(live) if live else None
    def target_for(self, h):
        if getattr(h, 'player', 0) == 1:
            best, bd = None, 36
            for d in self.dummies:
                if d.dead_t is None and math.hypot(d.x - self.mx, d.y - 18 - self.my) < bd: best, bd = d, math.hypot(d.x - self.mx, d.y - 18 - self.my)
            return (best.x, best.y) if best else (self.mx, clamp(self.my + 14, YMIN, YMAX))
        d = self.nearest_dummy(h.x, h.y)
        return (d.x, d.y) if d else (clamp(h.x + 120 * h.face, 30, LW - 30), h.y)
    def stun_area(self, x, y, r, t):
        for d in self.dummies:
            if d.dead_t is None and math.hypot(d.x - x, (d.y - y) * 1.6) <= r + 12: d.stun = max(d.stun, t)
    def stun_all(self, t):
        for d in self.dummies:
            if d.dead_t is None: d.stun = max(d.stun, t)
    def hit_all(self, dmg):
        for d in list(self.dummies):
            if d.dead_t is None: d.hurt(dmg * self.up['dmg'], None, 0)
    def targets(self):
        """Todo lo que los enemigos pueden atacar: cuerpos de los jugadores, aliados invocados y Kurama."""
        t = list(self.bodies()) + [a for a in self.team if a.ready() and not a.player and self.vis(a)]
        k = self.kurama
        if k and not k.dead and k.go is None and k.t > 1.2: t.append(k)
        return t
    def hurt_target(self, t, dmg, src=None):
        if isinstance(t, (Ally, KuramaFx)):
            if self.combat(): t.hurt(round(dmg * self.d_dmg), src)
        else: self.hurt_oro(dmg, src, t)
    def enemy_target(self, e=None):
        if self.decoy: return _Pos(self.decoy['x'], self.decoy['y'])
        return min(self.targets(), key=lambda b: (b.x - e.x) ** 2 + (b.y - e.y) ** 2) if e else self.oro
    def enemy_hit(self, dmg, src, body=None):
        if getattr(body, 'is_decoy', False): self.break_decoy()
        else: self.hurt_target(body or self.oro, dmg, src)
    def break_decoy(self):
        if self.decoy:
            emit(self.decoy['x'], self.decoy['y'] - 20, 18, (220, 210, 190), spd=90, life=.5, size=2, grav=100); self.decoy['fx'].dead = True; self.decoy = None; AU.play('puff', .6)
    def hurt_oro(self, dmg, src=None, body=None):
        o = body or self.oro
        if not self.combat() or self.dead or o.inv > 0: return
        dmg = round(dmg * self.d_dmg); self.hp -= dmg; o.inv = .7; self.combo = 0; self.shake = max(self.shake, 4); self.hurtf = .35
        pc = self.pc2 if o is self.body2 and self.body2 else (self.pc or self.oro); pc.play('hurt', .3)
        self.pop(o.x, o.y - 64, '-%d' % dmg, (255, 90, 90)); AU.play('hit', .8)
        if self.hp <= 0:
            self.hp = 0; self.dead = True; self.slow = (1.3, .3); self.over_t = 0.
            for p in (self.pc or self.oro, self.pc2): p and p.play('down', 99)
    def heal(self, hp, ch):
        o = self.oro; self.hp = min(self.maxhp, self.hp + hp); self.ch = min(self.chmax, self.ch + ch)
        if self.combat(): self.pop(o.x, o.y - 70, '+%d' % hp, (120, 255, 160))
    def on_kill(self, e):
        self.kills += 1; self.score += int(e.K['pts'] * self.mult()); self.pop(e.x, e.y - 76, '+%d' % int(e.K['pts'] * self.mult()), (120, 220, 255))
        if e.boss: AU.play('boom', 1.0); self.shake = 12; self.slow = (1.5, .3)
    def spend_amt(self, c):
        c *= self.up['cost']
        if self.ch >= c: self.ch -= c; return True
        if self.time - self.last_warn > .8: self.last_warn = self.time; self.caption('Chakra insuficiente', 1.2); AU.play('no')
        return False
    def spend(self, i): return self.spend_amt(COST[i])

    # ───────── oleadas / jefe ─────────
    def start_wave(self, n):
        self.wave = n; self.wstate = 'banner'; self.wt = 2.2; self.spawn_t = 0.
        q = ['genin'] * (2 + n) + ['lanzador'] * ((n + 1) // 2) + ['bruto'] * max(0, (n - 1) // 3)
        if n >= 2: q += ['veloz'] * (n // 2)
        if n >= 3: q += ['escudo'] * ((n - 1) // 2)
        if n >= 4: q += ['bomba'] * (n - 2)
        if n >= 5: q += ['invocador'] * ((n - 3) // 2)
        self.rng.shuffle(q)
        if self.m_extra != 1: q = q + q[:int(len(q) * (self.m_extra - 1))]
        self.queue = q; self.caption('OLEADA %d' % n, 2.2)
    def spawn_enemy(self, kind, x=None, y=None):
        n = max(1, self.wave)
        if x is None: x = self.rng.choice((10, LW - 10)); y = self.rng.uniform(YMIN, YMAX)
        if len([d for d in self.dummies if isinstance(d, Enemy) and d.dead_t is None]) > 14: return
        self.dummies.append(Enemy(kind, clamp(x, 10, LW - 10), clamp(y, YMIN, YMAX), (1 + .12 * (n - 1)) * self.m_hp * self.d_hp, (1 + .03 * (n - 1)) * self.m_spd * self.d_spd)); AU.play('puff', .3)
    def alive_enemies(self): return [d for d in self.dummies if isinstance(d, Enemy) and d.dead_t is None]
    def update_waves(self, dt):
        if self.mode in ('oleadas', 'diario'):
            if self.wstate == 'banner':
                self.wt -= dt
                if self.wt <= 0: self.wstate = 'fight'
            elif self.wstate == 'fight':
                self.spawn_t -= dt
                if self.queue and self.spawn_t <= 0 and len(self.alive_enemies()) < 9: self.spawn_enemy(self.queue.pop()); self.spawn_t = .9
                elif not self.queue and not self.alive_enemies(): self.score += 50 * self.wave; self.wstate = 'cleared'; self.wt = 1.6; self.caption('¡Oleada superada! +%d' % (50 * self.wave), 2.0)
            elif self.wstate == 'cleared':
                self.wt -= dt
                if self.wt <= 0: self.open_upgrades()
        elif self.mode in ('jefe', 'jefe2') and self.boss and self.boss.dead_t is not None and self.boss.dead_t > 1.6 and self.scene == 'play': self.win_game()
        self.dummies = [d for d in self.dummies if not (isinstance(d, Enemy) and not d.boss and d.dead_t is not None and d.dead_t > 1.0)]
    def open_upgrades(self):
        self.cards = self.rng.sample(UPS, 3); self.scene = 'upgrade'; self.card_rects = []
    def choose_upgrade(self, i):
        self.cards[i][3](self); self.hp = min(self.maxhp, self.hp + self.maxhp * .25); AU.play('heal', .6)
        if self.mode == 'oleadas': self.cfg['run'] = dict(wave=self.wave + 1, up=dict(self.up), maxhp=self.maxhp, chmax=self.chmax, score=self.score); save_cfg(self.cfg)
        self.scene = 'play'; self.start_wave(self.wave + 1)
    def game_over(self):
        if self.mode == 'oleadas': self.cfg['run'] = None
        if self.mode == 'diario':
            d = self.cfg.get('daily') or {}; best = d.get('best', 0) if d.get('date') == self.daily_date else 0
            self.cfg['daily'] = dict(date=self.daily_date, best=max(best, self.score))
        save_cfg(self.cfg); self.menu_scene('over')
    def win_game(self):
        save_cfg(self.cfg); (self.pc or self.oro).play('win', 99); self.menu_scene('win')

    # ───────── jutsus de Orochimaru ─────────
    def cast_i(self, i):
        o = self.oro; self.help = False
        if self.dead: return
        if i == 3 and self.naruto_active(): self.toggle_kurama(); return
        if self.pc: self.caption('Esos jutsus son de Orochimaru: pulsa %s para volver a él' % pygame.key.name(self.keys['swap']).upper(), 2.0); AU.play('no'); return
        if i == 5:
            if any(a.edo and a.go is None for a in self.team):
                for a in self.team:
                    if a.edo: a.go = 0.; a.a_on = False
                self.caption('Edo Tensei liberado: los Hokages regresan al más allá'); AU.play('puff'); return
            used = {a.slot for a in self.team}; free = [s for s in range(8) if s not in used]
            if len(free) < 4: self.caption('Faltan huecos para los 4 Hokages (máx. 8 aliados)', 1.8); AU.play('no'); return
            if not self.spend(5): return
            for k, key in enumerate(HOKAGES):
                ox_, oy_ = SLOT_OFF[free[k]]; ax, ay = self.anchor(); self.team.append(Ally(key, ax + ox_, ay + oy_, free[k], True, k * .25))
            o.play('cast', .9); self.bars = [0., 2.2, 'Edo Tensei']; self.caption('Edo Tensei: reencarnación impura', 3.0); return
        if i == 2:
            if self.sword: self.sword = False; self.caption('Kusanagi guardada'); AU.play('whoosh', .6); return
            if not self.spend(2): return
            self.sword = True; self.arm = 0.; o.play('cast', .5); self.caption('Kusanagi no Tsurugi · clic izq.: cortar'); AU.play('slash'); return
        if i == 3 and self.manda and not self.manda.dead: self.caption('Manda ya está invocado', 1.5); AU.play('no'); return
        if i == 4 and self.yam and not self.yam.dead: self.caption('Yamata no Orochi ya está invocado', 1.5); AU.play('no'); return
        if not self.spend(i): return
        o.play('cast', .6); mx, my = self.mx, clamp(self.my, YMIN, YMAX); self.tflag('jutsu')
        if i == 0:
            o.face = 1 if self.mx >= o.x else -1; ox, oy = o.x + o.face * 13, o.y - 34; base = math.atan2(self.my - oy, self.mx - ox)
            for k in range(5):
                a = base + (k - 2) * .24; self.add(SnakeFx(ox, oy, ox + math.cos(a) * 140, oy + math.sin(a) * 140, k * .05, 140, 11))
            self.caption('Hebi Ráfaga')
        elif i == 1: self.arm = 10.; self.sword = False; self.caption('Brazo Serpiente (10 s) · clic izq.: estirar el brazo'); AU.play('snake')
        elif i == 3:
            bx = clamp(o.x + (76 if o.x < LW / 2 else -76), 50, LW - 50); by = clamp(o.y, YMIN + 8, YMAX)
            self.manda = MandaFx(bx, by, 1 if bx < LW / 2 else -1); self.add(self.manda); self.caption('Kuchiyose no Jutsu: Manda', 3.0)
            self.bars = [0., 2.0, 'Kuchiyose: Manda']; self.dramatic(bx, by - 60, 1.25, 1.5, .5)
        elif i == 4:
            self.yam = YamataFx(o.x, o.y - 6); self.add(self.yam); self.caption('Yamata no Orochi', 3.0); self.bars = [0., 2.0, 'Yamata no Orochi']; self.dramatic(o.x, o.y - 60, 1.2, 1.5, .5)
        elif i == 6:
            self.break_decoy(); fx = KawarimiFx(o.x, o.y); self.decoy = dict(x=o.x, y=o.y, t=1.8, fx=fx); self.add(fx)
            tg = self.nearest_dummy(o.x, o.y); dx = -sgn(tg.x - o.x) if tg else rnd.choice((-1, 1))
            nx, ny = clamp(o.x + dx * 80, XMIN, XMAX), clamp(o.y + rnd.uniform(-20, 20), YMIN, YMAX)
            o.x = o.tx = nx; o.y = o.ty = ny; o.inv = 1.2; emit(nx, ny - 20, 16, (220, 216, 226), spd=70, life=.6, size=3, drag=1.5); self.caption('Kawarimi no Jutsu', 1.4)
        elif i == 7: self.add(HebiMouth(mx, my)); self.caption('Kuchiyose: Hebi no Kuchi')
        elif i == 8: self.add(WoodSpikes(o.x, o.y, mx, my, 9)); AU.play('wood', .8); self.caption('Mokuton: Ninpo')
        elif i == 9: self.add(Tsuchigumo(mx, my)); self.caption('Doton: Tsuchigumo')
        elif i == 10: self.add(HuskFx(o.x, o.y, o.frame()[0])); self.add(HealFx(self.maxhp * .6, 25)); o.inv = 1.5; self.caption('Cambio de cuerpo: un nuevo cuerpo, nuevas fuerzas')

    def touch_aim(self):
        """Con controles táctiles no hay cursor: apunta al enemigo más cercano o hacia delante."""
        o = self.oro; d = self.nearest_dummy(o.x, o.y)
        if d and math.hypot(d.x - o.x, d.y - o.y) < 420: self.mx, self.my = clamp(d.x, 0, LW - 1), clamp(d.y - 18, 0, LH - 1)
        else: self.mx, self.my = clamp(o.x + o.face * 120, 0, LW - 1), clamp(o.y - 20, 0, LH - 1)
    def atk(self):
        o = self.oro
        if self.dead: return
        self.tflag('atk')
        if self.pc: self.help = False; self.pc.act(0); return
        if o.cd > 0: return
        self.help = False; ax, ay = self.mx, self.my; o.face = 1 if ax >= o.x else -1; ox, oy = o.x + o.face * 13, o.y - 34
        if self.sword:
            if not self.spend_amt(2): return
            ang = math.atan2(ay - oy, ax - ox); self.add(SlashFx(ox, oy, ang)); o.slash_t = 0.; o.slash_ang = ang; o.cd = o.cdmax = .4; o.play('attack', .34)
        elif self.arm > 0:
            if not self.spend_amt(3): return
            self.add(ArmFx(ox, oy, ax, ay)); o.cd = o.cdmax = .55; o.play('attack', .35); AU.play('whoosh', .6)
        else:
            if not self.spend_amt(1): return
            self.add(SnakeFx(ox, oy, ax, ay)); o.cd = o.cdmax = .3; o.play('attack', .3)

    def swap_fx(self, b, col):
        emit(b.x, b.y - 24, 22, (230, 226, 236), spd=90, life=.7, size=3, drag=1.5, grav=-20); AU.play('puff', .8)
        self.add(SealFx(b.x, b.y, col, 1.0, 26)); self.flash = max(self.flash, .2)
    def swap_char(self):
        """F: alterna el protagonista del jugador 1 entre Orochimaru y los héroes (menos el del jugador 2)."""
        if self.dead: return
        order = [None] + [k for k in HEROES if not (self.pc2 and self.pc2.key == k)]; cur = self.pc.key if self.pc else None
        nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else None; o = self.oro
        self.sword = False; self.arm = 0.; o.drag = None
        if self.pc: self.pc.a_on = False
        self.tflag('swap'); self.swap_fx(o, HERO[nxt]['col'] if nxt else (170, 90, 230))
        if nxt:
            self.pc = Ally(nxt, o.x, o.y, 0, player=1); h = HERO[nxt]['forms'][0]
            self.caption('J1: %s · clic izq./Z %s · clic der./X %s · Espacio/C %s%s' % (HERO[nxt]['name'], h['atk'][0], h['atk'][1], h['atk'][2], ' · E transforma' if len(HERO[nxt]['forms']) > 1 else ''), 4.0)
        else: self.pc = None; self.caption('Vuelves a ser Orochimaru', 1.8)
    def swap_p2(self):
        """F2: el jugador 2 recorre los héroes (menos el del jugador 1)."""
        if not self.pc2 or self.dead: return
        order = [k for k in HEROES if not (self.pc and self.pc.key == k)]; cur = order.index(self.pc2.key) if self.pc2.key in order else -1
        nxt = order[(cur + 1) % len(order)]; b = self.body2; self.swap_fx(b, HERO[nxt]['col']); self.pc2.a_on = False
        self.pc2 = Ally(nxt, b.x, b.y, 0, player=2); h = HERO[nxt]['forms'][0]
        self.caption('J2: %s · B %s · N %s · M %s%s' % (HERO[nxt]['name'], h['atk'][0], h['atk'][1], h['atk'][2], ' · Intro transforma' if len(HERO[nxt]['forms']) > 1 else ''), 4.0)
    def transform(self, a, who=1):
        if not a or self.dead: return
        forms = a.H['forms']
        if len(forms) < 2: self.caption('%s no tiene transformaciones' % a.H['name'] if a else 'Orochimaru no tiene transformaciones', 1.6); AU.play('no'); return
        if self.time - getattr(a, 'ftime', -9.) < .6: return
        a.ftime = self.time; nxt = (a.form + 1) % len(forms)
        a.set_form(nxt); col = a.F['col']
        self.add(Boom(a.x, a.y - 26, 46, col, .6, shake=7, debris=28)); self.add(SealFx(a.x, a.y, col, 1.2, 34)); self.flash = max(self.flash, .35)
        AU.play('boom', .6); AU.shout(a.H['f0']); self.dramatic(a.x, a.y - 30, 1.25, 1.0, .5)
        self.caption('%s: %s' % (a.H['name'], a.F['name'] or 'forma base'), 2.5)
    def tflag(self, name):
        t = self.tut
        if not t or name in t['done']: return
        t['done'].add(name)
        if len(t['done']) >= len(TUT) and not t['fin']: t['fin'] = True; self.caption('¡Tutorial completado! Sigue practicando o pulsa Esc para volver al menú', 5.0); AU.play('heal', .7)
    def naruto_active(self): return any(a and a.key == 'naruto' for a in (self.pc, self.pc2))
    def toggle_kurama(self):
        """Tecla 4 con Naruto en juego: invoca (o despide) a Kurama al fondo del escenario."""
        k = self.kurama
        if k and not k.dead and k.go is None: k.go = 0.; self.caption('Kurama se despide'); AU.play('puff'); return
        if self.kurama_cd > 0: self.caption('Kurama se está recuperando (%d s)' % math.ceil(self.kurama_cd), 1.5); AU.play('no'); return
        if not self.spend(3): return
        self.kurama = KuramaFx(LW / 2, HOR + 26.); self.add(self.kurama); self.bars = [0., 2.2, 'Kuchiyose: Kurama']; self.dramatic(LW / 2, HOR - 40, 1.25, 1.6, .5)
        self.caption('Kurama vuelve con toda su fuerza · J Zarpazo · K Colas · L Bijuu Dama (o automático con T)', 4.5)
    def kurama_act(self, lvl):
        k = self.kurama
        if not k or k.dead: self.caption('Con Naruto en juego, pulsa 4 para invocar a Kurama', 1.8); return
        tg = (self.mx, self.my) if (self.pc and self.pc.key == 'naruto') else None
        k.act(lvl, tg)
    def dodge(self, who):
        """Esquiva: carrera corta (.24 s) con invulnerabilidad; hacia donde te mueves o, si no, lejos del enemigo más cercano."""
        b = self.oro if who == 1 else self.body2
        if not b or self.dead or b.dodge_cd > 0 or b.dodge_t > 0: return
        self.tflag('dodge')
        k = pygame.key.get_pressed()
        if who == 1 or not self.coop: vx = int(bool(k[pygame.K_d])) - int(bool(k[pygame.K_a])); vy = int(bool(k[pygame.K_s])) - int(bool(k[pygame.K_w]))
        else: vx = int(bool(k[pygame.K_RIGHT])) - int(bool(k[pygame.K_LEFT])); vy = int(bool(k[pygame.K_DOWN])) - int(bool(k[pygame.K_UP]))
        if who == 1 and not self.coop: vx += int(bool(k[pygame.K_RIGHT])) - int(bool(k[pygame.K_LEFT])); vy += int(bool(k[pygame.K_DOWN])) - int(bool(k[pygame.K_UP]))
        if not vx and not vy and who == 1 and self.touch.on and math.hypot(*self.touch.vec) > .2: vx, vy = self.touch.vec
        if not vx and not vy:
            e = self.nearest_dummy(b.x, b.y)
            if e and math.hypot(e.x - b.x, e.y - b.y) < 220: vx, vy = norm(b.x - e.x, b.y - e.y)
            else: vx, vy = -b.face, 0
        vx, vy = norm(vx, vy); b.dv = (vx * 330, vy * 200); b.dodge_t = .24; b.dodge_cd = 1.0; b.inv = max(b.inv, .45)
        actor = (self.pc or self.oro) if who == 1 else self.pc2
        if actor: self.add(DodgeFx(b, actor))
    def p1_attack(self, lvl):
        if self.dead: return
        if self.pc: self.pc.act(lvl)
        else: self.team_act(lvl)
    def team_act(self, lvl):
        for a in self.team:
            if self.vis(a): a.act(lvl)
    def right_down(self):
        mx, my, o = self.mx, self.my, self.oro
        if abs(mx - o.x) < 14 and o.y - 60 < my < o.y + 3 and not self.coop: o.drag = (o.x - mx, o.y - my); return
        for a in sorted(self.team, key=lambda q: -q.y):
            if self.vis(a) and a.ready() and abs(mx - a.x) < 14 and a.y - 60 < my < a.y + 3: self.selected = a; a.click(); return
        if abs(mx - o.x) < 14 and o.y - 60 < my < o.y + 3: o.drag = (o.x - mx, o.y - my)
        elif self.pc and not self.dead: self.pc.act(1)

    # ───────── menús ─────────
    def menu_scene(self, name):
        self.scene = name; self.sel = 0; self.listen = None; B = lambda t, a=None, adj=None: dict(t=t, a=a, adj=adj); cfg = self.cfg
        if name == 'menu':
            run = cfg.get('run'); it = [B('Práctica (dianas)', lambda: self.start_mode('practica')), B('Tutorial', lambda: self.start_mode('tutorial')), B('Combate: Oleadas', lambda: self.start_mode('oleadas')), B(lambda: 'Reto diario' + (' (hoy: %d pts)' % self.daily_best() if self.daily_best() else ''), lambda: self.start_mode('diario'))]
            if run: it.append(B('Continuar oleadas (ola %d)' % run['wave'], lambda: self.start_mode('oleadas', True)))
            it += [B('Combate: Jefe - Pain', lambda: self.start_mode('jefe')), B('Combate: Jefe - Kisame', lambda: self.start_mode('jefe2')),
                   B(lambda: 'Dos jugadores: ' + ('Sí' if cfg['coop'] else 'No'), self.tog_coop, lambda d: self.tog_coop()),
                   B(lambda: 'Escenario: ' + THEMES[self.theme]['name'], lambda: self.cycle_theme(1), self.cycle_theme),
                   B('Opciones', lambda: self.go_options('menu')), B('Salir', lambda: setattr(self, 'quit', True))]
        elif name == 'pause':
            it = [B('Continuar', lambda: setattr(self, 'scene', 'play')), B('Opciones', lambda: self.go_options('pause')), B('Menú principal', lambda: self.to_menu()), B('Salir', lambda: setattr(self, 'quit', True))]
        elif name == 'options':
            it = [B(lambda: 'Volumen: %d%%' % round(cfg['vol'] * 100), None, self.adj_vol), B(lambda: 'Sonido: ' + ('desactivado' if AU.mute else 'activado'), self.tog_mute, lambda d: self.tog_mute()), B(lambda: 'Dificultad: ' + {'facil': 'Fácil', 'normal': 'Normal', 'dificil': 'Difícil'}[cfg.get('diff', 'normal')], None, self.adj_diff), B(lambda: 'Escalado entero: ' + ('sí' if self.int_scale else 'no'), self.tog_int, lambda d: self.tog_int()),
                  B('Pantalla completa (F11)', self.toggle_full), B('Controles...', lambda: self.menu_scene('keys')), B('Exportar sprites a PNG', self.do_export), B('Volver', lambda: self.menu_scene(self.prev))]
        elif name == 'keys':
            it = [B((lambda k=k, n=n: '%s: [%s]' % (n, 'pulsa una tecla...' if self.listen == k else pygame.key.name(self.keys[k]).upper())), (lambda k=k: setattr(self, 'listen', k))) for k, n in ACTIONS]
            it.append(B('Restablecer teclas', self.reset_keys)); it.append(B('Volver', lambda: self.menu_scene('options')))
        elif name == 'over': it = [B('Reintentar', lambda: self.start_mode(self.mode)), B('Menú principal', self.to_menu)]
        else: it = [B('Jugar de nuevo', lambda: self.start_mode(self.mode)), B('Menú principal', self.to_menu)]
        self.items = it
    def daily_best(self):
        d = self.cfg.get('daily') or {}; return d.get('best', 0) if d.get('date') == today_seed()[1] else 0
    def to_menu(self):
        if self.theme != self.cfg['theme'] % len(THEMES): self.theme = self.cfg['theme'] % len(THEMES); self.load_theme()
        self.reset_play('menu'); self.menu_scene('menu')
    def go_options(self, prev): self.prev = prev; self.menu_scene('options')
    def tog_coop(self): self.cfg['coop'] = not self.cfg['coop']; self.coop = self.cfg['coop']; save_cfg(self.cfg)
    def adj_diff(self, d):
        o = ('facil', 'normal', 'dificil'); self.cfg['diff'] = o[(o.index(self.cfg.get('diff', 'normal')) + d) % 3]; AU.play('ui'); save_cfg(self.cfg)
    def tog_mute(self): AU.mute = not AU.mute; self.cfg['mute'] = AU.mute; save_cfg(self.cfg)
    def tog_int(self): self.int_scale = not self.int_scale; self.cfg['int'] = self.int_scale; save_cfg(self.cfg)
    def cycle_theme(self, d=1): self.theme = (self.theme + d) % len(THEMES); self.cfg['theme'] = self.theme; self.load_theme(); save_cfg(self.cfg)
    def adj_vol(self, d): self.cfg['vol'] = clamp(round(self.cfg['vol'] + .1 * d, 1), 0., 1.); AU.vol = self.cfg['vol']; AU.play('ui'); save_cfg(self.cfg)
    def reset_keys(self): self.keys.update(default_keys()); save_cfg(self.cfg)
    def do_export(self):
        try: n = export_sprites(); self.caption('Exportadas %d hojas a la carpeta sprites_export/' % n, 3.0)
        except Exception as e: self.caption('No se pudo exportar: %s' % e, 3.0)

    def activate(self, i):
        if 0 <= i < len(self.items):
            it = self.items[i]; AU.play('ui', .6)
            if it['a']: it['a']()
            elif it['adj']: it['adj'](1)

    def menu_event(self, e):
        n = len(self.items)
        if e.type == pygame.KEYDOWN:
            k = e.key
            if self.listen:
                if k != pygame.K_ESCAPE: self.keys[self.listen] = int(k); save_cfg(self.cfg)
                self.listen = None; return True
            if k == pygame.K_q and self.scene not in ('menu',): return False
            if self.scene == 'upgrade':
                if pygame.K_1 <= k <= pygame.K_3: self.choose_upgrade(k - pygame.K_1)
                return True
            if k in (pygame.K_UP, pygame.K_w): self.sel = (self.sel - 1) % n; AU.play('ui', .3)
            elif k in (pygame.K_DOWN, pygame.K_s): self.sel = (self.sel + 1) % n; AU.play('ui', .3)
            elif k in (pygame.K_LEFT, pygame.K_a) and self.items[self.sel]['adj']: self.items[self.sel]['adj'](-1)
            elif k in (pygame.K_RIGHT, pygame.K_d) and self.items[self.sel]['adj']: self.items[self.sel]['adj'](1)
            elif k in (pygame.K_RETURN, pygame.K_SPACE): self.activate(self.sel)
            elif k == pygame.K_ESCAPE:
                if self.scene == 'menu': return False
                if self.scene == 'pause': self.scene = 'play'
                elif self.scene == 'options': self.menu_scene(self.prev)
                elif self.scene == 'keys': self.menu_scene('options')
        elif e.type == pygame.MOUSEMOTION:
            for r, i in self.rects:
                if r.x <= e.pos[0] < r.x + r.w and r.y <= e.pos[1] < r.y + r.h: self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.scene == 'upgrade':
                for r, i in self.card_rects:
                    if r.x <= e.pos[0] < r.x + r.w and r.y <= e.pos[1] < r.y + r.h: self.choose_upgrade(i)
            else:
                for r, i in self.rects:
                    if r.x <= e.pos[0] < r.x + r.w and r.y <= e.pos[1] < r.y + r.h: self.sel = i; self.activate(i)
        elif e.type == pygame.JOYBUTTONDOWN:
            if e.button == 0: self.activate(self.sel)
        elif e.type == pygame.JOYHATMOTION:
            if e.value[1] == 1: self.sel = (self.sel - 1) % n
            elif e.value[1] == -1: self.sel = (self.sel + 1) % n
        return True

    # ───────── eventos de juego ─────────
    def pad_button(self, b):
        if b == 0: self.atk()
        elif b == 1: self.team_act(0)
        elif b == 3: self.pc.act(1) if self.pc else self.team_act(1)
        elif b == 2: self.pc.act(2) if self.pc else self.cast_i(self.jsel)
        elif b == 8: self.swap_char()
        elif b == 4: self.jsel = (self.jsel - 1) % 11; self.caption('Jutsu: %s' % JN[self.jsel], 1.2)
        elif b == 5: self.jsel = (self.jsel + 1) % 11; self.caption('Jutsu: %s' % JN[self.jsel], 1.2)
        elif b == 6: self.toggle_ai()
        elif b == 7: self.scene = 'pause'; self.menu_scene('pause')
    def toggle_ai(self): self.ai = not self.ai; self.caption('Aliados: ' + ('IA automática' if self.ai else 'control manual'), 1.6); AU.play('ui')

    def events(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT: return False
            if e.type == pygame.VIDEORESIZE and not self.full: self.win = (e.w, e.h)
            if e.type == getattr(pygame, 'APP_WILLENTERBACKGROUND', -1):          # Android: app en segundo plano
                save_cfg(self.cfg)
                while True:
                    ev = pygame.event.wait()
                    if ev.type == pygame.QUIT: return False
                    if ev.type == getattr(pygame, 'APP_DIDENTERFOREGROUND', -2): break
                if self.scene == 'play': self.menu_scene('pause')
                continue
            if e.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
                self.touch.on = True
                if not self.touch_event(e): return False
                continue
            if self.touch.on and e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION) and getattr(e, 'touch', False): continue
            if e.type == pygame.KEYDOWN and e.key == getattr(pygame, 'K_AC_BACK', -999): e = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode='', scancode=0)
            if self.scene != 'play':
                if not self.menu_event(e): return False
                continue
            K = self.keys
            if e.type == pygame.KEYDOWN:
                k = e.key
                if k == pygame.K_q: return False
                elif k == pygame.K_ESCAPE: self.menu_scene('pause')
                elif k in self.JK: self.cast_i(self.JK[k])
                elif k == K['dodge']: self.dodge(1)
                elif k == K['dodge2'] and self.coop: self.dodge(2)
                elif k == K['ai']: self.toggle_ai()
                elif k == K['swap']: self.swap_char()
                elif k == K['form']: self.transform(self.pc) if self.pc else self.caption('Orochimaru no tiene transformaciones (F: elegir héroe)', 1.8)
                elif k == K['swap2']: self.swap_p2()
                elif k == K['form2']: self.transform(self.pc2, 2)
                elif k == K['z']: self.p1_attack(0)
                elif k == K['x']: self.p1_attack(1)
                elif k == K['c']: self.p1_attack(2)
                elif k == K['kur1']: self.kurama_act(0)
                elif k == K['kur2']: self.kurama_act(1)
                elif k == K['kur3']: self.kurama_act(2)
                elif k == K['p2a'] and self.pc2 and not self.dead: self.pc2.act(0)
                elif k == K['p2b'] and self.pc2 and not self.dead: self.pc2.act(1)
                elif k == K['p2c'] and self.pc2 and not self.dead: self.pc2.act(2)
                elif k == pygame.K_SPACE and self.pc and not self.dead: self.pc.act(2)
                elif k == K['solo'] and self.team:
                    self.solo = not self.solo
                    self.caption(('Solo: ' + self.selected.H['name']) if self.solo and self.selected else ('Selecciona un aliado con clic derecho' if self.solo else 'Todos los aliados visibles'))
                elif k == K['chakra'] and not self.combat(): self.ch = self.chmax; self.caption('Chakra restaurado', 1.2)
                elif k == K['help']: self.help = not self.help
                elif k == K['int']: self.tog_int(); self.caption('Escalado entero: ' + ('sí' if self.int_scale else 'no'), 1.2)
                elif k == K['full']: self.toggle_full()
            elif e.type == pygame.MOUSEBUTTONDOWN:
                self.mouse_update(e.pos)
                if e.button == 1: self.atk()
                elif e.button == 3: self.right_down()
            elif e.type == pygame.MOUSEBUTTONUP:
                if e.button == 3: self.oro.drag = None
            elif e.type == pygame.MOUSEMOTION: self.mouse_update(e.pos)
            elif e.type == pygame.JOYBUTTONDOWN: self.pad_button(e.button)
        return True

    def touch_event(self, e):
        if self.scene != 'play':          # menús: el dedo hace de ratón
            self.touch.reset()
            if e.type == pygame.FINGERDOWN:
                W, H = self.screen.get_size(); pos = (int(e.x * W), int(e.y * H))
                for ev in (pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)), pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1)):
                    if not self.menu_event(ev): return False
            return True
        self.touch.event(e); return True

    def toggle_full(self):
        self.full = not self.full
        if self.full: self.win = self.screen.get_size(); self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else: self.screen = pygame.display.set_mode(self.win, pygame.RESIZABLE)

    def mouse_update(self, pos):
        ox, oy, sc = self.vp; cx0, cy0, z = self.cam_off
        self.mx = clamp(cx0 + (pos[0] - ox) / (sc * z), 0, LW - 1); self.my = clamp(cy0 + (pos[1] - oy) / (sc * z), 0, LH - 1)
        o = self.oro
        if o.drag and pygame.mouse.get_pressed()[2]: o.tx = clamp(self.mx + o.drag[0], XMIN, XMAX); o.ty = clamp(self.my + o.drag[1], YMIN, YMAX)

    # ───────── actualización ─────────
    def update_bg(self, dt, audio=True):
        self.time += dt
        for c in self.cl:
            c[0] += c[2] * dt
            if c[0] > LW + 10: c[0] = -80
        for d in self.rain:
            d[1] += d[2] * dt; d[0] -= 22 * dt
            if d[1] > LH: d[1] = -5; d[0] = rnd.uniform(0, LW + 30)
        if self.rain:
            self.thunder_t -= dt
            if self.thunder_t <= 0: self.thunder_t = rnd.uniform(6, 12); self.flash = max(self.flash, .5); AU.play('thunder', .5)
        self.flash = max(0., self.flash - dt * 1.6); self.shake = max(0., self.shake - dt * 14); update_particles(dt)
        for p in self.pops: p[4] += dt; p[1] -= 22 * dt
        self.pops = [p for p in self.pops if p[4] < 1.0]
        if self.scene != 'play': self.oro.anim_tick(dt)
        if audio: AU.tick(dt, 0)

    def update(self, dt):
        raw = dt
        if self.hitstop > 0: self.hitstop -= raw; return
        if self.slow[0] > 0: self.slow = (self.slow[0] - raw, self.slow[1]); dt *= self.slow[1]
        o = self.oro; keys = pygame.key.get_pressed(); vx = vy = 0
        if keys[pygame.K_a]: vx -= 1
        if keys[pygame.K_d]: vx += 1
        if keys[pygame.K_w]: vy -= 1
        if keys[pygame.K_s]: vy += 1
        if self.coop and self.body2:
            px = (1 if keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_LEFT] else 0); py = (1 if keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_UP] else 0)
            if (px or py) and not self.dead: self.body2.tx = clamp(self.body2.tx + px * 150 * dt, XMIN, XMAX); self.body2.ty = clamp(self.body2.ty + py * 92 * dt, YMIN, YMAX)
        else:
            vx += (1 if keys[pygame.K_RIGHT] else 0) - (1 if keys[pygame.K_LEFT] else 0); vy += (1 if keys[pygame.K_DOWN] else 0) - (1 if keys[pygame.K_UP] else 0)
        if self.joy:
            try:
                ax0, ax1 = self.joy.get_axis(0), self.joy.get_axis(1)
                if abs(ax0) > .2: vx += ax0
                if abs(ax1) > .2: vy += ax1
                rx, ry = self.joy.get_axis(2), self.joy.get_axis(3)
                if abs(rx) > .2 or abs(ry) > .2:
                    self.pad_cur[0] = clamp(self.pad_cur[0] + rx * 180 * raw, 0, LW - 1); self.pad_cur[1] = clamp(self.pad_cur[1] + ry * 130 * raw, 0, LH - 1); self.mx, self.my = self.pad_cur
            except Exception: pass
        if self.touch.on: vx += self.touch.vec[0]; vy += self.touch.vec[1]; self.touch.update(raw)
        if (vx or vy) and not self.dead: o.tx = clamp(o.tx + vx * 150 * dt, XMIN, XMAX); o.ty = clamp(o.ty + vy * 92 * dt, YMIN, YMAX)
        self.update_bg(dt, False); self.kurama_cd = max(0., self.kurama_cd - dt)
        if self.tut and hypot_(o.x - self.tut['p0'][0], o.y - self.tut['p0'][1]) > 50: self.tflag('move')
        self.ch = min(self.chmax, self.ch + 3.4 * self.up['regen'] * dt)
        self.combo_t -= dt
        if self.combo_t <= 0: self.combo = 0
        self.hurtf = max(0., self.hurtf - dt)
        if self.decoy:
            self.decoy['t'] -= dt
            if self.decoy['t'] <= 0: self.decoy = None
        o.update(dt)
        if self.pc: self.pc.update(dt)
        if self.body2: self.body2.update(dt)
        if self.pc2: self.pc2.update(dt)
        if self.kurama and self.kurama.dead is False and self.kurama.go is not None and self.kurama.go >= 1.0: self.kurama.dead = True
        if self.kurama:
            if not self.naruto_active() and self.kurama.go is None: self.kurama.go = 0.; self.caption('Sin Naruto, Kurama se retira', 2.0)
            if self.kurama.dead: self.kurama = None; self.kurama_cd = 6.0
        if self.arm > 0:
            self.arm -= dt
            if self.arm <= 0: self.caption('El brazo vuelve a la normalidad', 1.2)
        for a in self.team: a.update(dt)
        self.team = [a for a in self.team if not a.dead]
        if self.selected and self.selected not in self.team: self.selected = None; self.solo = False
        for d in self.dummies: d.update(dt)
        for fx in list(self.fx):
            self.cur_elem = getattr(fx, 'elem', None); n0 = len(self.fx); fx.update(dt)
            if self.cur_elem:
                for nf in self.fx[n0:]:
                    if not hasattr(nf, 'elem'): nf.elem = self.cur_elem
        self.cur_elem = None
        self.fx = [f for f in self.fx if not f.dead]
        self.update_waves(dt)
        for s in self.shouts: s[4] += dt; s[1] -= 14 * dt
        self.shouts = [s for s in self.shouts if s[4] < 1.3]
        self.capt = max(0., self.capt - dt)
        if self.cam:
            self.cam['t'] += raw
            if self.cam['t'] >= self.cam['dur']: self.cam = None
        if self.bars:
            self.bars[0] += raw
            if self.bars[0] >= self.bars[1]: self.bars = None
        inten = 2 if (self.boss and self.boss.dead_t is None) else 1 if (self.alive_enemies() if self.combat() else False) else 0
        AU.tick(raw, inten)
        if self.dead:
            self.over_t += raw
            if self.over_t > 1.8 and self.scene == 'play': self.game_over()

    # ───────── dibujo del mundo ─────────
    def draw_world(self, w):
        w.blit(self.sky, (0, 0))
        for x, y, _, k in self.cl: w.blit(self.clouds[k], (int(x), int(y)))
        w.blit(self.land, (0, 0)); self.labels = []
        for fx in self.fx:
            if fx.layer == 0: fx.draw(w)
        ents = [self.pc or self.oro] + ([self.pc2] if self.pc2 else []) + [d for d in self.dummies if d.dead_t is None or (isinstance(d, Enemy) and d.dead_t < 1.0)] + [a for a in self.team if self.vis(a) and a.vis and a.lt >= 1.9]
        ents.sort(key=lambda e: e.y)
        for e in ents: e.shadow(w)
        for c in [a for a in self.team if 0 <= a.lt < 1.9 and self.vis(a)]: c.draw(w)
        for e in ents: e.draw(w)
        for fx in self.fx:
            if fx.layer == 1: fx.draw(w)
        draw_particles(w)
        for f in self.ff:
            f['ph'] += .03; x = f['x'] + math.sin(f['ph'] * f['sp']) * 14; y = f['y'] + math.cos(f['ph'] * .7) * 6
            b = .5 + .5 * math.sin(f['ph'] * 3); glow(w, x, y, 5, (200, 230, 90), b * .8); w.fill((250, 255, 190), (int(x), int(y), 1, 1))
        for x, y, _ in self.rain: line(w, (150, 176, 214), (x, y), (x - 1, y + 5), 1)
        w.blit(self.vig, (0, 0))
        if self.flash > 0:
            v = int(255 * min(1, self.flash)); w.fill((v, v, v), special_flags=pygame.BLEND_RGB_ADD)
        if self.scene == 'play' and not self.dead:
            mx, my = int(self.mx), int(self.my); c1 = (255, 244, 200) if not self.sword else (170, 210, 255)
            for dx, dy, ww, hh in ((-4, 0, 3, 1), (2, 0, 3, 1), (0, -4, 1, 3), (0, 2, 1, 3)):
                R(w, (16, 10, 26), mx + dx - 1, my + dy, ww + 2, hh + (1 if ww == 1 else 0)); R(w, c1, mx + dx, my + dy, ww, hh)
            cdf = (self.pc.cd[0] / self.pc.F['cdn'][0]) if self.pc else (self.oro.cd / max(.01, self.oro.cdmax) if self.oro.cd > 0 else 0)
            if cdf > 0: R(w, (16, 10, 26), mx - 7, my + 7, 15, 4); R(w, (255, 214, 80), mx - 6, my + 8, int(13 * (1 - cdf)), 2)

    # ───────── HUD a resolución nativa ─────────
    def font(self, size):
        size = max(8, int(size)); f = self.fonts.get(size)
        if f is None: f = self.fonts[size] = pygame.font.Font(None, size)
        return f
    def txt(self, scr, s, size, x, y, col, al='l', shadow=True):
        f = self.font(size); img = f.render(s, True, col); wd, _ = img.get_size(); x = int(x - (wd // 2 if al == 'c' else wd if al == 'r' else 0)); y = int(y)
        if shadow: scr.blit(f.render(s, True, (10, 6, 22)), (x + 1, y + 1))
        scr.blit(img, (x, y))
    def l2s(self, lx, ly):
        ox, oy, sc = self.vp; cx0, cy0, z = self.cam_off; return ox + (lx - cx0) * sc * z, oy + (ly - cy0) * sc * z
    def portrait(self, key, size):
        k = (key, size); p = self.portraits.get(k)
        if p is None:
            fr = SHEETS[HERO[key]['sheet']]['idle']['r'][0][0]; c = Surface((24, 24), pygame.SRCALPHA); c.blit(fr, (0, 0), (12, 6, 24, 24))
            p = self.portraits[k] = pygame.transform.scale(c, (size, size))
        return p
    def bar(self, scr, x, y, w_, h_, f, col, bg=(30, 24, 56)):
        R(scr, (10, 8, 22), x - 2, y - 2, w_ + 4, h_ + 4); R(scr, bg, x, y, w_, h_); R(scr, col, x, y, w_ * clamp(f, 0, 1), h_)

    def draw_hud(self, scr):
        W, H = scr.get_size(); u = max(.75, min(W / 1152, H / 648)); T = self.txt; play = self.scene in ('play', 'pause', 'upgrade', 'over', 'win')
        if not play: self.draw_menu(scr, u); return
        T(scr, 'OROCHIMARU · EDO TENSEI', 20 * u, 12 * u, 8 * u, (206, 196, 255)); T(scr, ('Toca II para pausar' if self.touch.on else 'Esc pausa · H ayuda'), 15 * u, 12 * u, 28 * u, (140, 132, 184))
        T(scr, 'fps %d' % round(self.fpsv), 16 * u, W - 12 * u, 8 * u, (140, 132, 184), 'r'); T(scr, 'sonido ' + ('off' if (not AU.ok or AU.mute) else 'on'), 15 * u, W - 12 * u, 26 * u, (140, 132, 184), 'r')
        T(scr, '%s: %d' % ('Puntos' if self.combat() else 'Dianas', self.score if self.combat() else self.kills), 16 * u, W - 12 * u, 44 * u, (200, 190, 240), 'r')
        if self.pc2:
            pa2 = self.pc2; yy = 92 * u; T(scr, 'J2: %s%s  [%s cambiar]' % (pa2.H['name'], (' · ' + pa2.F['name']) if pa2.form else '', pygame.key.name(self.keys['swap2']).upper()), 16 * u, W - 12 * u, yy, (120, 255, 230), 'r'); yy += 20 * u
            for i, kk in enumerate(('p2a', 'p2b', 'p2c')):
                cost = pa2.F['cost'][i] * self.up['cost']; ready = self.ch >= cost and pa2.cd[i] <= 0
                T(scr, '%s  %s (%d)' % (pygame.key.name(self.keys[kk]).upper(), pa2.F['atk'][i], round(cost)), 14 * u, W - 12 * u, yy, (230, 224, 255) if ready else (120, 114, 160), 'r'); yy += 17 * u
            T(scr, 'Esquiva [%s]: %s' % (pygame.key.name(self.keys['dodge2']).upper(), 'lista' if self.body2.dodge_cd <= 0 else '%.1f s' % self.body2.dodge_cd), 13 * u, W - 12 * u, yy, (150, 255, 200) if self.body2.dodge_cd <= 0 else (150, 140, 190), 'r'); yy += 17 * u
            if len(pa2.H['forms']) > 1: T(scr, '%s transformar' % pygame.key.name(self.keys['form2']).upper(), 13 * u, W - 12 * u, yy, (170, 160, 220), 'r')
        if self.combo >= 2: T(scr, 'COMBO x%d  (puntos x%.2f)' % (self.combo, self.mult()), 22 * u, W - 12 * u, 66 * u if not self.pc2 else 190 * u, (255, 214, 90), 'r')
        y0 = 50 * u
        if self.combat():
            self.bar(scr, 12 * u, y0, 230 * u, 14 * u, self.hp / self.maxhp, (230, 70, 80) if self.hp > self.maxhp * .3 else (255, 40, 40), (50, 20, 30)); T(scr, 'PV %d/%d' % (self.hp, self.maxhp), 14 * u, 250 * u, y0, (255, 200, 200)); y0 += 22 * u
        T(scr, 'Esquiva [%s]: %s' % (pygame.key.name(self.keys['dodge']).upper(), 'lista' if self.oro.dodge_cd <= 0 else '%.1f s' % self.oro.dodge_cd), 15 * u, 12 * u, y0, (150, 255, 200) if self.oro.dodge_cd <= 0 else (150, 140, 190)); y0 += 20 * u
        if self.pc: T(scr, 'J1: %s%s  [%s cambiar%s]' % (self.pc.H['name'], (' · ' + self.pc.F['name']) if self.pc.form else '', pygame.key.name(self.keys['swap']).upper(), (' · %s transformar' % pygame.key.name(self.keys['form']).upper()) if len(self.pc.H['forms']) > 1 else ''), 16 * u, 12 * u, y0, mixc(self.pc.F['col'], (255, 255, 255), .3)); y0 += 20 * u
        if self.team: T(scr, 'Aliados: %s [%s]' % ('IA' if self.ai else 'manual', pygame.key.name(self.keys['ai']).upper()), 16 * u, 12 * u, y0, (150, 255, 200) if self.ai else (200, 196, 230)); y0 += 20 * u
        if self.kurama and not self.kurama.dead: T(scr, 'Kurama: chakra %d/%d · [%s] Zarpazo · [%s] Colas · [%s] Bijuu Dama' % (self.kurama.ch, self.kurama.chmax, *(pygame.key.name(self.keys[q]).upper() for q in ('kur1', 'kur2', 'kur3'))), 15 * u, 12 * u, y0, (255, 120, 90)); y0 += 20 * u
        if self.tut:
            T(scr, 'TUTORIAL', 18 * u, 12 * u, y0 + 6 * u, (255, 214, 90)); yy = y0 + 28 * u
            for k_, txt_ in (TUT_T if self.touch.on else TUT): T(scr, ('[x] ' if k_ in self.tut['done'] else '[  ] ') + txt_, 15 * u, 12 * u, yy, (150, 255, 200) if k_ in self.tut['done'] else (214, 208, 244)); yy += 19 * u
        if self.capt > 0: T(scr, self.cap, 24 * u, W / 2, 10 * u, mixc((60, 50, 90), (255, 214, 90), clamp(self.capt / .6, 0, 1)), 'c')
        if self.mode == 'diario': T(scr, 'Reto diario: ' + ' + '.join(n for n, _ in self.mods), 15 * u, 12 * u, y0, (255, 200, 120)); y0 += 20 * u
        if self.mode in ('oleadas', 'diario') and self.wstate in ('fight', 'banner'): T(scr, 'Oleada %d · enemigos: %d' % (self.wave, len(self.alive_enemies()) + len(self.queue)), 17 * u, W / 2, 40 * u, (214, 206, 244), 'c')
        if self.boss and self.boss.dead_t is None:
            bw = 420 * u; self.bar(scr, (W - bw) / 2, 44 * u, bw, 14 * u, self.boss.hp / self.boss.max, (190, 90, 230), (40, 20, 60)); T(scr, '%s · fase %d' % (self.boss.name, self.boss.phase()), 15 * u, W / 2, 62 * u, (230, 200, 250), 'c')
        for text, lx, ly, col in self.labels: sx, sy = self.l2s(lx, ly); T(scr, text, 17 * u, sx, sy, col, 'c')
        for x, y, text, col, t in self.pops: sx, sy = self.l2s(x, y); T(scr, text, (20 + 6 * (1 - t)) * u, sx, sy, mixc(col, (40, 20, 30), clamp(t - .5, 0, 1) * 2), 'c')
        for x, y, text, col, t in self.shouts: sx, sy = self.l2s(x, y); T(scr, text, 24 * u, sx, sy, mixc(col, (255, 255, 255), .35), 'c')
        ph = int(76 * u); py = H - ph
        if self.panel is None or self.panel.get_size() != (W, ph): self.panel = Surface((W, ph), pygame.SRCALPHA); self.panel.fill((10, 8, 24, 215)); R(self.panel, (96, 76, 160), 0, 0, W, 2)
        scr.blit(self.panel, (0, py)); pad = int(14 * u); T(scr, 'CHAKRA', 16 * u, pad, py + 10 * u, (190, 180, 240))
        bx = pad + int(78 * u); bw = W - bx - pad - int(118 * u); bh = int(14 * u); gap = int(3 * u); n6 = max(1, int(self.chmax // 10)); sw = (bw - (n6 - 1) * gap) / n6
        for k in range(n6):
            x = bx + k * (sw + gap); R(scr, (30, 24, 56), x, py + 10 * u, sw, bh); fr = clamp(self.ch / 10 - k, 0, 1)
            if fr > 0: R(scr, tuple(int(v * 255) for v in colorsys.hls_to_rgb(((255 + k * 18) % 360) / 360, .6, .9)), x, py + 10 * u, sw * fr, bh)
        T(scr, 'Lv%d  %d/%d' % (int(self.ch // 10), int(self.ch), int(self.chmax)), 16 * u, W - pad, py + 10 * u, (220, 214, 255), 'r')
        g = int(5 * u); sw2 = (W - 2 * pad - 10 * g) / 11; sy = py + int(36 * u); sh = int(34 * u)
        if self.pc:
            pa = self.pc; g3 = int(10 * u); sw3 = (W - 2 * pad - 2 * g3) / 3
            for i, lab in enumerate(('Clic izq. · Z', 'Clic der. · X', 'Espacio · C')):
                cost = pa.F['cost'][i] * self.up['cost']; ok = self.ch >= cost; x = pad + i * (sw3 + g3); cdf = clamp(pa.cd[i] / pa.F['cdn'][i], 0, 1)
                R(scr, pa.F['col'] if ok else (64, 56, 108), x - 2, sy - 2, sw3 + 4, sh + 4); R(scr, (20, 17, 42), x, sy, sw3, sh); R(scr, (70, 52, 120), x, sy, sw3 * cdf, sh)
                T(scr, lab, 15 * u, x + 8 * u, sy + 3 * u, (255, 214, 90)); T(scr, pa.F['atk'][i], 17 * u, x + 8 * u, sy + 17 * u, (230, 224, 255) if ok else (110, 104, 150)); T(scr, '%d chakra' % round(cost), 13 * u, x + sw3 - 8 * u, sy + 4 * u, (170, 160, 220), 'r')
                el_ = hero_elem(pa.key, pa.form, i)
                if el_: R(scr, (10, 8, 20), x + sw3 - 22 * u, sy + 19 * u, 14 * u, 14 * u); R(scr, EL_COL[el_], x + sw3 - 20 * u, sy + 21 * u, 10 * u, 10 * u)
        for i in (() if self.pc else range(11)):
            ok = self.ch >= COST[i] * self.up['cost'] or (i == 2 and self.sword) or (i == 5 and any(a.edo for a in self.team))
            on = (i == 2 and self.sword) or (i == 1 and self.arm > 0) or (i == 3 and self.manda and not self.manda.dead) or (i == 4 and self.yam and not self.yam.dead) or (i == 5 and any(a.edo and a.go is None for a in self.team))
            x = pad + i * (sw2 + g)
            pygame.draw.rect(scr, (42, 26, 85) if on else (20, 17, 42), Rect(int(x), int(sy), int(sw2), sh), 0, 5); pygame.draw.rect(scr, (170, 130, 250) if on else (64, 56, 108), Rect(int(x), int(sy), int(sw2), sh), 2, 5)
            fg = (224, 218, 255) if ok else (100, 94, 140)
            T(scr, JKEY[i], 20 * u, x + 6 * u, sy + 7 * u, (255, 214, 90) if ok else fg); T(scr, JN[i].split(' ')[0], 13 * u, x + 22 * u, sy + 4 * u, fg)
            T(scr, ('activo' if on else '%d' % round(COST[i] * self.up['cost'])) if not (i == 5 and on) else 'despedir', 12 * u, x + 22 * u, sy + 18 * u, (170, 160, 220) if ok else (90, 84, 124))
        if self.hurtf > 0:
            if self.redv is None or self.redv.get_size() != (W, H):
                self.redv = Surface((W, H), pygame.SRCALPHA)
                for i in range(int(40 * u)): pygame.draw.rect(self.redv, (220, 20, 30, int(150 * (1 - i / (40 * u)) ** 2)), Rect(i, i, W - 2 * i, H - 2 * i), 1)
            self.redv.set_alpha(int(255 * self.hurtf / .35)); scr.blit(self.redv, (0, 0))
        if self.bars:
            el, du, title = self.bars; a = clamp(min(el / .3, (du - el) / .3), 0, 1); bh2 = int(64 * u * a)
            R(scr, (0, 0, 0), 0, 0, W, bh2); R(scr, (0, 0, 0), 0, H - bh2, W, bh2)
            if a > .6: T(scr, title, 40 * u, W / 2, H - bh2 + 14 * u, (255, 224, 140), 'c')
        if self.help:
            lines = ['CONTROLES', '', 'Clic izq.: atacar · Shift: ESQUIVAR (invulnerable un instante) · WASD: mover · 1-9, 0, V: jutsus de Orochimaru (6 = Edo Tensei)',
                     'J1  F: cambiar de personaje · E: transformarse (gratis; Naruto y Sasuke) · con Naruto en juego, 4 invoca a Kurama (J K L sus ataques) · clic izq./Z, clic der./X, Espacio/C: ataques del héroe',
                     'J2 (modo 2 jugadores)  flechas: mover · F2: cambiar de héroe · Intro: transformarse · B N M: ataques',
                     'Elementos: fuego > viento > rayo > tierra > agua > fuego (x1,4 / x0,75) · dos elementos seguidos provocan reacciones (agua+rayo, fuego+viento, tierra+agua, fuego+agua)', 'T: IA de aliados · P: solo el seleccionado · Esc: pausa · el sonido se cambia en Opciones', 'Mando: stick izq. mueve, stick der. apunta, A ataca, X lanza, LB/RB elige jutsu', '', 'Pulsa H para ocultar']
            hw, hh = int(900 * u), int((len(lines) * 24 + 24) * u); hx = (W - hw) // 2; hy = int(90 * u); pn = Surface((hw, hh), pygame.SRCALPHA); pn.fill((10, 8, 24, 225)); scr.blit(pn, (hx, hy)); pygame.draw.rect(scr, (120, 96, 200), Rect(hx, hy, hw, hh), 2, 6)
            for j, ln in enumerate(lines): T(scr, ln, (20 if j == 0 else 16) * u, hx + 18 * u, hy + (12 + j * 24) * u, (255, 214, 90) if j == 0 else (214, 208, 244))
        if self.scene != 'play': self.draw_menu(scr, u)

    def draw_menu(self, scr, u):
        W, H = scr.get_size(); T = self.txt
        if self.dim is None or self.dim.get_size() != (W, H): self.dim = Surface((W, H), pygame.SRCALPHA); self.dim.fill((8, 6, 20, 170))
        scr.blit(self.dim, (0, 0)); sc_ = self.scene; self.rects = []; self.card_rects = []
        title = {'menu': 'OROCHIMARU', 'pause': 'PAUSA', 'options': 'OPCIONES', 'keys': 'CONTROLES', 'over': 'HAS CAÍDO', 'win': '¡VICTORIA!', 'upgrade': 'ELIGE UNA MEJORA'}[sc_]
        T(scr, title, 78 * u, W / 2, 50 * u, (236, 224, 255) if sc_ != 'over' else (255, 120, 120), 'c')
        if sc_ == 'menu': T(scr, 'EDO TENSEI', 30 * u, W / 2, 128 * u, (200, 160, 255), 'c')
        if sc_ in ('over', 'win'): T(scr, 'Puntos: %d   ·   Mejor combo: %d' % (self.score, self.best_combo) + (('   ·   Mejor hoy: %d' % self.daily_best()) if self.mode == 'diario' else ''), 24 * u, W / 2, 140 * u, (230, 226, 250), 'c')
        if sc_ == 'upgrade':
            cw, ch_ = 260 * u, 190 * u; gap = 24 * u; x0 = (W - (3 * cw + 2 * gap)) / 2; y = 190 * u
            for i, (k, t, d, f) in enumerate(self.cards):
                x = x0 + i * (cw + gap); R(scr, (120, 96, 200), x - 3, y - 3, cw + 6, ch_ + 6); R(scr, (22, 16, 46), x, y, cw, ch_)
                T(scr, str(i + 1), 40 * u, x + 14 * u, y + 10 * u, (255, 214, 90)); T(scr, t, 26 * u, x + cw / 2, y + 74 * u, (236, 230, 255), 'c'); T(scr, d, 16 * u, x + cw / 2, y + 112 * u, (180, 172, 220), 'c')
                self.card_rects.append((Rect(int(x), int(y), int(cw), int(ch_)), i))
            T(scr, 'Pulsa 1, 2 o 3 · recuperas el 25% de tu vida', 18 * u, W / 2, y + ch_ + 30 * u, (180, 172, 220), 'c'); return
        y = (170 if sc_ == 'menu' else 160) * u; rh = (38 if len(self.items) > 9 else 44) * u
        for i, it in enumerate(self.items):
            lab = it['t']() if callable(it['t']) else it['t']; x, w_ = W / 2 - 250 * u, 500 * u; on = i == self.sel
            R(scr, (150, 110, 230) if on else (60, 50, 110), x - 2, y - 2, w_ + 4, rh - 6 * u + 4); R(scr, (52, 34, 104) if on else (22, 18, 46), x, y, w_, rh - 6 * u)
            T(scr, lab, 26 * u, W / 2, y + 7 * u, (255, 236, 160) if on else (214, 208, 240), 'c'); self.rects.append((Rect(int(x), int(y), int(w_), int(rh - 6 * u)), i)); y += rh
        T(scr, 'Flechas: elegir · Intro: aceptar · Izq/Der: ajustar · Esc: volver', 16 * u, W / 2, H - 20 * u, (130, 124, 176), 'c')

    # ───────── bucle principal ─────────
    def run(self):
        clock = pygame.time.Clock(); world = Surface((LW, LH)).convert(); scaled = None; sz = None
        while not self.quit:
            dt = min(.05, clock.tick(self.fps) / 1000.); self.fpsv = self.fpsv * .92 + (1 / max(dt, 1e-3)) * .08
            self.screen = pygame.display.get_surface() or self.screen; W, H = self.screen.get_size()
            sc = min(W / LW, H / LH)
            if self.int_scale and sc >= 1: sc = int(sc)
            vw, vh = max(1, int(LW * sc)), max(1, int(LH * sc)); ox, oy = (W - vw) // 2, (H - vh) // 2; self.vp = (ox, oy, vw / LW)
            if not self.events(): break
            if not self.touch.on: self.mouse_update(pygame.mouse.get_pos())
            if self.scene == 'play': self.update(dt)
            else: self.update_bg(dt)
            self.draw_world(world)
            z, cx0, cy0, src = 1.0, 0, 0, world
            if self.cam:
                u = self.cam['t'] / self.cam['dur']; z = 1 + (self.cam['z'] - 1) * math.sin(math.pi * clamp(u, 0, 1))
                if z > 1.01:
                    cw, chh = int(LW / z), int(LH / z); cx0 = int(clamp(self.cam['x'] - cw / 2, 0, LW - cw)); cy0 = int(clamp(self.cam['y'] - chh / 2, 0, LH - chh))
                    src = world.subsurface(Rect(cx0, cy0, cw, chh)); z = LW / cw
                else: z = 1.0
            self.cam_off = (cx0, cy0, z)
            if sz != (vw, vh): scaled = Surface((vw, vh)).convert(); sz = (vw, vh)
            pygame.transform.scale(src, (vw, vh), scaled); self.screen.fill((8, 6, 16))
            s_ = int(self.shake); shx, shy = (rnd.randint(-s_, s_), rnd.randint(-s_, s_)) if s_ else (0, 0)
            self.screen.blit(scaled, (ox + int(shx * vw / LW), oy + int(shy * vw / LW)))
            self.draw_hud(self.screen)
            if self.touch.on and self.scene == 'play': self.touch.draw(self.screen)
            pygame.display.flip()
        save_cfg(self.cfg)


def main():
    global G, AU
    args = sys.argv[1:]
    if '-h' in args or '--help' in args: print(__doc__); return
    if IS_ANDROID or '--tactil' in args: os.environ.setdefault('SDL_TOUCH_MOUSE_EVENTS', '0')     # los dedos llegan como FINGER*, no como ratón
    pygame.init(); pygame.font.init(); cfg = load_cfg()
    info = pygame.display.Info(); size = (LW * 2, LH * 2); k = int(min(info.current_w * .92 / LW, info.current_h * .88 / LH))
    if k >= 1: size = (LW * min(k, 5), LH * min(k, 5))
    for a in args:
        if a.startswith('--ventana='):
            try: size = tuple(int(v) for v in a.split('=')[1].lower().split('x'))
            except ValueError: pass
    screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if IS_ANDROID else pygame.display.set_mode(size, pygame.RESIZABLE)
    size = screen.get_size(); pygame.display.set_caption('Orochimaru · Edo Tensei'); pygame.mouse.set_visible(False)
    screen.fill((14, 10, 26)); f = pygame.font.Font(None, 32); img = f.render('Dibujando sprites y sintetizando sonido...', True, (200, 190, 255))
    screen.blit(img, ((size[0] - img.get_width()) // 2, size[1] // 2)); pygame.display.flip()
    AU = Audio('--mudo' not in args and '--exportar' not in args and not cfg.get('mute'), cfg['vol']); build_all_sprites()
    if '--exportar' in args: print('Hojas exportadas:', export_sprites()); pygame.quit(); return
    G = Game(args, screen, cfg)
    try: G.run()
    finally: AU.close(); pygame.quit()


if __name__ == '__main__':
    main()
