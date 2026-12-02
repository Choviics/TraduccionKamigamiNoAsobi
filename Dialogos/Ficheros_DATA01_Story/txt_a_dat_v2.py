#!/usr/bin/env python3
"""
txt_a_dat_v2.py - Inserta el TXT traducido en 01_Story.dat (o en otro guion con --dat/--txt).

Para los 12 capítulos a la vez, y para empaquetar DATANN.DAT, usa Dialogos/guion.py.
La lógica está en kamigami.story_traducir, compartida con guion.py.

Dos modos:
  --modo sitio        Escribe cada línea en el hueco de la original. Si no cabe, se queda en
                      japonés (cortarla podría partir un carácter de 2 bytes).
  --modo reconstruir  Reconstruye el fichero entero: cada línea ocupa lo que mide, así que
                      caben TODAS. Recalcula el campo "tamaño del anterior" de cada registro y
                      la tabla de etiquetas del principio (ver Dialogos/README.md).
                      Además reparte el texto de cada caja en líneas de como mucho 368 px
                      (--ancho), midiendo cada letra con la fuente nueva (--start): crea o quita
                      líneas 0xcc según haga falta. --sin-ajustar lo desactiva.

Uso (desde cualquier carpeta; por defecto lee Dialogos/Guion/01_Story_esp.txt y 01_Story.dat de esta carpeta):
  python txt_a_dat_v2.py --modo reconstruir
  python txt_a_dat_v2.py --modo reconstruir --solo-informe   # no escribe nada, solo avisa
  python txt_a_dat_v2.py --prueba 20                     # solo las 20 primeras líneas traducidas

Caracteres españoles:
  * Lee Start/tabla_caracteres.json (la genera Start/anadir_caracteres.py) y escribe
    á é í ó ú ñ ¿ ¡ ... con los códigos nuevos de la fuente. El espacio usa el espacio estrecho.
    Hace falta el START.DAT y el EBOOT.BIN parcheados (ver README.md de la raíz).
  * Sin esa tabla (--sin-tabla) se comporta como antes: quita tildes, ñ -> n, etc.
  * Tus marcas manuales  a' e' i' o' u' n'  se convierten en á é í ó ú ñ.
  * ㌻ al principio de una línea es la sangría de las líneas que siguen un 「diálogo」: se respeta.

Todo se escribe en códigos de 2 bytes: el motor lee el texto de 2 en 2 bytes, así que el ASCII
de 1 byte (el antiguo modo "half") no se ve en el juego.

Cambios respecto a la versión anterior:
  * El hueco que sobra se rellena con 0x00 EN EL FICHERO. Antes se rellenaba con 0xFF, que el
    juego toma como el inicio del siguiente registro: salía basura (諱 !」) y se perdían líneas.
  * Lee el guion registro a registro (kamigami.story_leer) y añade el modo reconstruir.
"""
import argparse
import os
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, '..', '..'))
from kamigami import (ANCHO_CAJA, Fuente, medidor, nispack_leer, story_leer,  # noqa: E402
                      story_traducir, story_txt_leer, tabla_caracteres_leer)

TABLA = os.path.join(RAIZ, '..', '..', 'Start', 'tabla_caracteres.json')
START = os.path.join(RAIZ, '..', '..', 'salida', 'START.DAT')
TXT = os.path.join(RAIZ, '..', 'Guion', '01_Story_esp.txt')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--modo', choices=['sitio', 'reconstruir'], default='sitio')
    ap.add_argument('--dat', default=os.path.join(RAIZ, '01_Story.dat'), help='01_Story.dat ORIGINAL')
    ap.add_argument('--txt', default=TXT)
    ap.add_argument('--out', default=os.path.join(RAIZ, '01_Story_new.dat'))
    ap.add_argument('--tabla', default=TABLA, help='tabla de caracteres nuevos (Start/tabla_caracteres.json)')
    ap.add_argument('--sin-tabla', action='store_true', help='fuente original: quita tildes y ñ')
    ap.add_argument('--prueba', type=int, default=0, help='solo las N primeras líneas traducidas')
    ap.add_argument('--start', default=START,
                    help='START.DAT con la fuente nueva (para medir las letras al ajustar líneas)')
    ap.add_argument('--ancho', type=int, default=ANCHO_CAJA, help='px máximos por línea al ajustar')
    ap.add_argument('--sin-ajustar', action='store_true',
                    help='modo reconstruir: no repartir el texto de cada caja en líneas que quepan')
    ap.add_argument('--solo-informe', action='store_true')
    a = ap.parse_args()

    tabla = {}
    if not a.sin_tabla:
        if not os.path.exists(a.tabla):
            sys.exit('No encuentro %s. Genera la fuente con Start/anadir_caracteres.py '
                     'o usa --sin-tabla.' % a.tabla)
        tabla = tabla_caracteres_leer(a.tabla)
    medir = None
    if a.modo == 'reconstruir' and not a.sin_ajustar:
        if not os.path.exists(a.start):
            sys.exit('No encuentro %s (hace falta para medir las letras). Genera la fuente con '
                     'Start/anadir_caracteres.py, indica otro con --start o usa --sin-ajustar.' % a.start)
        medir = medidor(Fuente({n: d for n, c3, d in nispack_leer(a.start)}))

    datos = open(a.dat, 'rb').read()
    _, regs = story_leer(datos)
    nuevo, inf = story_traducir(datos, story_txt_leer(a.txt, regs), tabla, a.modo, medir, a.ancho, a.prueba)
    inf.imprimir(a.ancho)
    if a.solo_informe:
        return
    open(a.out, 'wb').write(nuevo)
    print("Escrito: %s (%d bytes, original %d)" % (a.out, len(nuevo), len(datos)))


if __name__ == '__main__':
    main()
