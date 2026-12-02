#!/usr/bin/env python3
"""
anadir_caracteres.py - Anade caracteres a la fuente del juego SIN reemplazar ninguno.

Parte SIEMPRE del START.DAT original y genera uno nuevo con:
  1. Los caracteres pedidos (por defecto  á é í ó ú Á É Í Ó Ú ñ Ñ ü Ü ¿ ¡  y un espacio estrecho)
     dibujados a partir de los glifos originales del juego (ａ + ´, ？ girado, etc.).
  2. Cada uno con un codigo Shift-JIS que el juego no usa (fila 0x85, vacia en JIS X 0208),
     en fontA.fnt, y en celdas libres de las paginas del grupo 0. Si no hay celdas libres se
     amplia la ultima pagina (FontA002) lo justo; el motor admite como mucho 16 filas por pagina.
  3. Los glifos latinos que estaban en la columna 0 de una pagina se copian a otra celda
     (si no, se ven con una rayita delante).
  4. Todos los glifos latinos alineados a la izquierda de su celda y fontA.ftd recalculado
     para el espaciado proporcional (necesita el parche de parche_eboot.py).
  5. tabla_caracteres.json: caracter -> codigo. La leen los scripts de insercion de texto
     (Dialogos/Ficheros_DATA01_Story/txt_a_dat_v2.py). Si ya existe, los codigos que tenga se
     respetan y solo se asignan codigos a los caracteres nuevos: los textos ya insertados siguen
     valiendo.

Uso (desde la raiz del repo o desde Fuente/):
  python Fuente/anadir_caracteres.py
  python Fuente/anadir_caracteres.py --caracteres "áéíóúÁÉÍÓÚñÑüÜ¿¡«»" --separacion 2 --vista
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kamifont import (CELDA, PAGINAS, Fuente, alinear_latinos, indice, nispack_escribir, nispack_leer,
                      nispack_reemplazar, sacar_de_columna_0, tabla_caracteres_escribir,
                      tabla_caracteres_leer)

RAIZ = os.path.dirname(os.path.abspath(__file__))
START_ORIGINAL = os.path.join(RAIZ, '..', 'Start', 'Original', 'START.DAT')
TABLA = os.path.join(RAIZ, 'tabla_caracteres.json')
SALIDA = os.path.join(RAIZ, 'salida', 'START.DAT')
POR_DEFECTO = 'áéíóúÁÉÍÓÚñÑüÜ¿¡'
ESPACIO = ' '        # en la tabla, el espacio normal apunta al espacio estrecho nuevo


# ---------------------------------------------------------------- dibujo de los glifos
def _recorte(c):
    ys, xs = np.where(c > 40)
    return c[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _escalar(m, alto, ancho):
    im = Image.fromarray(np.clip(m, 0, 255).astype(np.uint8)).resize((ancho, alto), Image.LANCZOS)
    return np.asarray(im).astype(float)


def _centro_tinta(c):
    xs = np.where(c.max(axis=0) > 40)[0]
    return (xs.min() + xs.max() + 1) / 2


def _pegar(celda, marca, fila, centro_x):
    h, w = marca.shape
    x = max(0, min(CELDA - w, int(round(centro_x - w / 2))))
    celda[fila:fila + h, x:x + w] = np.maximum(celda[fila:fila + h, x:x + w], marca)


# caracter -> (letra base de ancho completo, diacritico)
MINUSCULAS = {'á': ('ａ', 'agudo'), 'é': ('ｅ', 'agudo'), 'í': ('ｉ', 'agudo'), 'ó': ('ｏ', 'agudo'),
              'ú': ('ｕ', 'agudo'), 'ñ': ('ｎ', 'tilde'), 'ü': ('ｕ', 'dieresis')}
MAYUSCULAS = {'Á': ('Ａ', 'agudo'), 'É': ('Ｅ', 'agudo'), 'Í': ('Ｉ', 'agudo'), 'Ó': ('Ｏ', 'agudo'),
              'Ú': ('Ｕ', 'agudo'), 'Ñ': ('Ｎ', 'tilde'), 'Ü': ('Ｕ', 'dieresis')}
GIRADOS = {'¿': '？', '¡': '！'}


def dibujar(F, c):
    """Glifo 18x18 (float) para el caracter c, hecho con piezas de la fuente original."""
    marcas = {'agudo': _recorte(F.celda('´')), 'dieresis': _recorte(F.celda('¨')),
              'tilde': _escalar(_recorte(F.celda('～')), 3, 8)}
    if c == ESPACIO:
        return np.zeros((CELDA, CELDA))
    if c in GIRADOS:
        return F.celda(GIRADOS[c])[::-1, ::-1].copy()
    if c in MINUSCULAS:
        base, m = MINUSCULAS[c]
        b = F.celda(base).copy()
        if base == 'ｉ':
            b[:6] = 0                                   # quitar el punto
        _pegar(b, marcas[m], 1 if m == 'agudo' else 2, _centro_tinta(b))
        return b
    if c in MAYUSCULAS:
        # la letra se reduce a 12 filas (base en la 16, como la original) para dejar sitio a la marca
        base, m = MAYUSCULAS[c]
        orig = F.celda(base)
        letra = _recorte(orig)
        nh, nw = 12, max(1, int(round(letra.shape[1] * 0.85)))
        b = np.zeros((CELDA, CELDA))
        cx = _centro_tinta(orig)
        x = int(round(cx - nw / 2))
        b[17 - nh:17, x:x + nw] = _escalar(letra, nh, nw)
        _pegar(b, _escalar(marcas[m], 2, 8 if m == 'tilde' else marcas[m].shape[1]), 1, cx)
        return b
    raise ValueError("no se como dibujar '%s' con piezas de la fuente original" % c)


# ---------------------------------------------------------------- principal
def asignar_codigos(F, caracteres, tabla):
    """Respeta los codigos que ya tenga la tabla; a los demas les da el primer codigo libre."""
    ocupados = set(tabla.values())
    libres = [c for c in F.codigos_libres() if c not in ocupados]
    nueva = {}
    for c in caracteres:
        if c in tabla:
            nueva[c] = tabla[c]
        else:
            if not libres:
                sys.exit('no quedan codigos libres')
            nueva[c] = libres.pop(0)
    return nueva


def main():
    ap = argparse.ArgumentParser(description='Anade caracteres a fontA sin reemplazar ninguno.')
    ap.add_argument('--start', default=START_ORIGINAL, help='START.DAT ORIGINAL del juego')
    ap.add_argument('--salida', default=SALIDA, help='START.DAT nuevo (por defecto Fuente/salida/)')
    ap.add_argument('--tabla', default=TABLA, help='tabla caracter -> codigo (se lee y se actualiza)')
    ap.add_argument('--caracteres', default=POR_DEFECTO, help='caracteres a anadir')
    ap.add_argument('--espacio', type=int, default=6,
                    help='ancho en px del espacio estrecho (0 = usar el espacio japones de 16 px)')
    ap.add_argument('--separacion', type=int, default=2, help='px entre letras')
    ap.add_argument('--vista', action='store_true', help='guarda PNG ampliados de las paginas en salida/')
    a = ap.parse_args()

    entradas = nispack_leer(a.start)
    F = Fuente({n: d for n, c3, d in entradas})
    if any(F.fnt[indice(c)] for c in [bytes([0x85, s2]) for s2 in range(0x40, 0x50)]):
        sys.exit('%s ya tiene caracteres anadidos: usa el START.DAT ORIGINAL' % a.start)

    caracteres = list(dict.fromkeys(a.caracteres.replace(' ', '')))
    if a.espacio:
        caracteres.append(ESPACIO)
    tabla = asignar_codigos(F, caracteres,
                            tabla_caracteres_leer(a.tabla) if os.path.exists(a.tabla) else {})

    glifos = {c: dibujar(F, c) for c in caracteres}          # antes de tocar nada
    for c, g in zip(caracteres, F.reservar_celdas(len(caracteres))):
        F.poner(g, glifos[c])
        F.fnt[indice(tabla[c])] = g
        print('  %s -> %s  glifo %d' % (repr(c) if c == ESPACIO else c, tabla[c].hex(' '), g))

    movidos = sacar_de_columna_0(F)
    print('  %d glifos latinos sacados de la columna 0' % len(movidos))
    n = alinear_latinos(F, a.separacion, a.espacio or 16)
    print('  %d glifos latinos alineados (separacion %d px)' % (n, a.separacion))

    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    with open(a.salida, 'wb') as f:
        f.write(nispack_escribir(nispack_reemplazar(entradas, F.ficheros())))
    tabla_caracteres_escribir(a.tabla, tabla)
    print('Escrito %s\nTabla   %s' % (a.salida, a.tabla))

    if a.vista:
        for nombre in PAGINAS[0]:
            alfa = F.pag[nombre][2]
            ruta = os.path.join(os.path.dirname(os.path.abspath(a.salida)), nombre + '.png')
            Image.fromarray(alfa).resize((alfa.shape[1] * 3, alfa.shape[0] * 3), Image.NEAREST).save(ruta)
            print('Vista  ', ruta)


if __name__ == '__main__':
    main()
