#!/usr/bin/env python3
"""
ftd_ajustar_ancho.py - Ajusta a mano el ancho (avance) de caracteres concretos en fontA.ftd.

Para la fuente completa no hace falta: Fuente/anadir_caracteres.py ya alinea y ajusta todos los
glifos latinos. Esto sirve para retocar letras sueltas que queden muy juntas o muy separadas.

Formato de fontA.ftd (ver Fuente/README.md):
  * 4 bytes de cabecera (5F 2D 00 00) y luego 2 bytes (margen_izq, margen_der) POR CÓDIGO
    Shift-JIS, en el mismo orden que fontA.fnt. NO por celda de la imagen: la versión anterior
    de este script usaba "celda - 1" y modificaba entradas que el juego no usa.
  * Con el parche del EBOOT (Fuente/parche_eboot.py) el diálogo avanza
        (18 - izq - der) * 16/18 px por letra
    y dibuja el glifo desde el borde izquierdo de su celda, así que los glifos latinos deben
    tener la tinta pegada a la izquierda (columna 1): este script los mueve si hace falta.

Uso (desde la raíz del repo), sobre el START.DAT generado por Fuente/anadir_caracteres.py:
  python Start/ftd_ajustar_ancho.py --caracteres "ｉｌ！" --separacion 3
  -> reescribe Fuente/salida/START.DAT (o el que indiques con --start / --salida)
"""
import argparse
import os
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, '..', 'Fuente'))
from kamifont import (Fuente, alinear_latinos, codificar, indice, nispack_escribir,  # noqa: E402
                      nispack_leer, nispack_reemplazar, tabla_caracteres_leer)

START = os.path.join(RAIZ, '..', 'Fuente', 'salida', 'START.DAT')
TABLA = os.path.join(RAIZ, '..', 'Fuente', 'tabla_caracteres.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', default=START, help='START.DAT a modificar')
    ap.add_argument('--salida', help='START.DAT resultante (por defecto, el mismo --start)')
    ap.add_argument('--caracteres', required=True,
                    help='caracteres a ajustar; ASCII se toma como su versión de ancho completo')
    ap.add_argument('--separacion', type=int, default=2, help='px entre esta letra y la siguiente')
    a = ap.parse_args()

    tabla = tabla_caracteres_leer(TABLA) if os.path.exists(TABLA) else {}
    entradas = nispack_leer(a.start)
    F = Fuente({n: d for n, c3, d in entradas})

    indices = set()
    for c in dict.fromkeys(a.caracteres):
        cod, malos = codificar(c, tabla)
        if malos or not F.fnt[indice(cod)]:
            sys.exit("'%s' no está en la fuente" % c)
        indices.add(indice(cod))

    antes = {i: (F.ftd[4 + 2 * i], F.ftd[5 + 2 * i]) for i in indices}
    alinear_latinos(F, a.separacion, solo=indices)
    for i in sorted(indices):
        izq, der = F.ftd[4 + 2 * i], F.ftd[5 + 2 * i]
        print('entrada %5d: %s -> %s  (avance %d px de celda)' % (i, antes[i], (izq, der), 18 - izq - der))

    salida = a.salida or a.start
    with open(salida, 'wb') as f:
        f.write(nispack_escribir(nispack_reemplazar(entradas, F.ficheros())))
    print('Escrito', salida)


if __name__ == '__main__':
    main()
