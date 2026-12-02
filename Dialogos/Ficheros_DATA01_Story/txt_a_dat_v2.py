#!/usr/bin/env python3
"""
txt_a_dat_v2.py - Inserta el TXT traducido en 01_Story.dat (sobrescribiendo en el sitio).

Uso:
  python txt_a_dat_v2.py                    # inserta todo
  python txt_a_dat_v2.py --prueba 5         # solo parchea las 5 primeras líneas (test rápido)
  python txt_a_dat_v2.py --solo-informe     # no escribe nada, solo cuenta desbordes

Caracteres españoles:
  * Lee Fuente/tabla_caracteres.json (la genera Fuente/anadir_caracteres.py) y escribe
    á é í ó ú ñ ¿ ¡ ... con los códigos nuevos de la fuente. El espacio usa el espacio estrecho.
    Hace falta el START.DAT y el EBOOT.BIN generados en Fuente/ (ver Fuente/README.md).
  * Sin esa tabla (--sin-tabla) se comporta como antes: quita tildes, ñ -> n, etc.
  * Tus marcas manuales  a' e' i' o' u' n'  se convierten en á é í ó ú ñ.

Todo se escribe en códigos de 2 bytes: el motor lee el texto de 2 en 2 bytes, así que el ASCII
de 1 byte (el antiguo modo "half") no se ve en el juego.

Cambios respecto a la versión anterior:
  * El hueco que sobra se rellena con 0x00 EN EL FICHERO. Antes se rellenaba con 0xFF, que el
    juego toma como el inicio del siguiente registro: salía basura (諱 !」) y se perdían líneas.
  * Informe de líneas que NO caben (en vez de truncarlas en silencio). Las que no caben se dejan
    con el texto ORIGINAL japonés: cortar a mitad puede partir un carácter de 2 bytes.
"""
import argparse
import os
import re
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, '..', '..', 'Fuente'))
from kamifont import codificar, tabla_caracteres_leer  # noqa: E402

TABLA = os.path.join(RAIZ, '..', '..', 'Fuente', 'tabla_caracteres.json')

MARCAS = {"a'": 'á', "e'": 'é', "i'": 'í', "o'": 'ó', "u'": 'ú', "n'": 'ñ',
          "A'": 'Á', "E'": 'É', "I'": 'Í', "O'": 'Ó', "U'": 'Ú', "N'": 'Ñ'}
SIN_TILDES = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'Á': 'A', 'É': 'E', 'Í': 'I',
              'Ó': 'O', 'Ú': 'U', 'ñ': 'n', 'Ñ': 'N', 'ü': 'u', 'Ü': 'U', '¿': '', '¡': ''}


def preparar(texto, tabla):
    texto = re.sub(r"[aeiouAEIOUnN]'", lambda m: MARCAS[m.group(0)], texto)
    if not tabla:
        for k, v in SIN_TILDES.items():
            texto = texto.replace(k, v)
    return texto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dat', default='01_Story.dat')
    ap.add_argument('--txt', default='01_Story_esp.txt')
    ap.add_argument('--out', default='01_Story_new.dat')
    ap.add_argument('--tabla', default=TABLA, help='tabla de caracteres nuevos (Fuente/tabla_caracteres.json)')
    ap.add_argument('--sin-tabla', action='store_true', help='fuente original: quita tildes y ñ')
    ap.add_argument('--prueba', type=int, default=0, help='parchear solo las N primeras líneas')
    ap.add_argument('--solo-informe', action='store_true')
    a = ap.parse_args()

    tabla = {}
    if not a.sin_tabla:
        if not os.path.exists(a.tabla):
            sys.exit('No encuentro %s. Genera la fuente con Fuente/anadir_caracteres.py '
                     'o usa --sin-tabla.' % a.tabla)
        tabla = tabla_caracteres_leer(a.tabla)

    data = bytearray(open(a.dat, 'rb').read())
    lines = open(a.txt, encoding='utf-8').read().splitlines()

    total = cabe = nocabe = sin_traducir = 0
    peor, parcheadas, raros = [], [], {}
    for ln in lines:
        m = re.match(r"Offset 0x([0-9A-Fa-f]+): (.*)", ln)
        if not m:
            continue
        off = int(m.group(1), 16)
        # en el .dat cifrado (XOR 0xFF) el siguiente registro empieza en el primer 0xFF
        end = data.find(b'\xff', off)
        if end == -1:
            continue
        disponible = end - off
        nuevo, malos = codificar(preparar(m.group(2), tabla), tabla)
        actual = bytes(b ^ 0xFF for b in data[off:end])
        if nuevo == actual:
            sin_traducir += 1           # la línea sigue igual que el original (japonés)
            continue
        for c in malos:
            raros[c] = raros.get(c, 0) + 1
        total += 1
        if len(nuevo) <= disponible:
            cabe += 1
            if a.solo_informe or (a.prueba and len(parcheadas) >= a.prueba):
                continue
            # relleno: 0x00 en el fichero (0xFF descifrado), como hace el propio juego.
            # NUNCA 0xFF en el fichero: es el inicio de un registro.
            data[off:end] = bytes(b ^ 0xFF for b in nuevo) + b'\x00' * (disponible - len(nuevo))
            parcheadas.append((hex(off), m.group(2)))
        else:
            nocabe += 1
            peor.append((len(nuevo) - disponible, hex(off), m.group(2)[:50]))

    print(f"Tabla: {'sí' if tabla else 'no'} | sin traducir (japonés): {sin_traducir} | traducidas: {total}"
          f" | caben: {cabe} | NO caben: {nocabe}")
    if raros:
        print("Caracteres que la fuente no tiene (salen como ？):",
              ' '.join(f"{c!r}x{n}" for c, n in sorted(raros.items(), key=lambda x: -x[1])))
    for exceso, off, t in sorted(peor, reverse=True)[:10]:
        print(f"   +{exceso} bytes de más en {off}: {t}...")
    if parcheadas:
        print("Líneas parcheadas (búscalas en el juego):")
        for off, t in parcheadas[:15]:
            print("  ", off, t[:60])
    if not a.solo_informe:
        open(a.out, 'wb').write(data)
        print("Escrito:", a.out)


if __name__ == '__main__':
    main()
