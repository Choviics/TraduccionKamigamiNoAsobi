#!/usr/bin/env python3
"""
guion.py - Exportar e importar el texto de los 12 guiones del juego (01_Story.dat ... 12_Story.dat).

Cada capítulo NN está en PSP_GAME/USRDIR/DATANN.DAT (un NISPACK) como NN_Story.dat. Los 12 tienen
el mismo formato (ver Dialogos/README.md), así que valen las mismas reglas que con el 01.

Los TXT que se traducen están en Dialogos/Guion/NN_Story_esp.txt:
  * una línea por cada línea del juego:  "Offset 0x...: texto"  (no cambies el Offset);
  * una línea en blanco entre cajas de diálogo (solo para leerlo mejor: se ignoran).

Uso (desde la raíz del repo; NN = 01..12, sin NN = todos):

  python Dialogos/guion.py exportar [NN ...]
      Crea los TXT que falten, en japonés, listos para traducir. Un TXT que ya existe NO se toca.
  python Dialogos/guion.py exportar --fusionar [NN ...]
      Rehace los TXT que ya existen: conserva lo traducido y añade en japonés las líneas que
      falten. Guarda antes una copia NN_Story_esp.txt.bak.

  python Dialogos/guion.py estado [NN ...]
      Cuántas líneas y cajas hay traducidas en cada capítulo.

  python Dialogos/guion.py importar [NN ...] [--solo-informe]
      Mete cada TXT traducido en su NN_Story.dat (modo reconstruir: las líneas pueden medir lo que
      haga falta y el texto de cada caja se reparte solo en líneas de 368 px) y vuelve a empaquetar
      salida/DATANN.DAT. Sin NN, todos los capítulos que tengan alguna línea traducida.
      Avisa de cajas de más de 3 líneas, cajas a medio traducir y letras que la fuente no tiene.
      Hace falta salida/START.DAT y Start/tabla_caracteres.json (Start/anadir_caracteres.py).

  python Dialogos/guion.py iso --iso "Kamigami no Asobi (Japan) (v1.01).iso" --salida "Kamigami ES.iso"
      Copia la ISO y le pone salida/START.DAT, salida/EBOOT.BIN y todos los salida/DATANN.DAT.

Las opciones de txt_a_dat_v2.py (--modo sitio, --sin-tabla, --sin-ajustar, --ancho, --prueba...)
también valen en importar.
"""
import argparse
import os
import re
import shutil
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(RAIZ, '..'))
sys.path.insert(0, REPO)
from kamigami import (ANCHO_CAJA, Fuente, cajas, medidor, nispack_escribir, nispack_leer,  # noqa: E402
                      nispack_reemplazar, story_leer, story_traducir, story_txt_escribir,
                      story_txt_leer, tabla_caracteres_leer)

JUEGO = os.path.join(REPO, 'NoLabel', 'PSP_GAME', 'USRDIR')     # ficheros ORIGINALES del juego
TXT = os.path.join(RAIZ, 'Guion')
SALIDA = os.path.join(REPO, 'salida')
TABLA = os.path.join(REPO, 'Start', 'tabla_caracteres.json')
CAPITULOS = ['%02d' % n for n in range(1, 13)]


def rel(ruta):
    """Ruta relativa al repo para mostrarla (absoluta si está en otra unidad)."""
    try:
        return os.path.relpath(ruta, REPO)
    except ValueError:
        return ruta


def ruta_txt(cap):
    return os.path.join(TXT, '%s_Story_esp.txt' % cap)


def leer_capitulo(cap, juego):
    """-> (entradas del DATANN.DAT, nombre del guion, bytes del guion)"""
    entradas = nispack_leer(os.path.join(juego, 'DATA%s.DAT' % cap))
    nombre = '%s_Story.dat' % cap
    for n, _, d in entradas:
        if n == nombre:
            return entradas, nombre, d
    raise SystemExit('DATA%s.DAT no tiene %s' % (cap, nombre))


def capitulos(lista):
    malos = [c for c in lista if c.zfill(2) not in CAPITULOS]
    if malos:
        raise SystemExit('capítulos no válidos: %s (van del 01 al 12)' % ' '.join(malos))
    return [c.zfill(2) for c in lista] or CAPITULOS


def traducidas(regs, lineas):
    """inicio_texto de las líneas del TXT que ya no son el japonés original."""
    orig = {r.inicio_texto: r.texto for r in regs if r.tiene_texto()}
    out = set()
    for off, t in lineas.items():
        if off in orig:
            try:
                if t.encode('cp932') == orig[off]:
                    continue
            except UnicodeEncodeError:
                pass
            out.add(off)
    return out


# ---------------------------------------------------------------- exportar
def exportar(a):
    os.makedirs(TXT, exist_ok=True)
    for cap in capitulos(a.capitulos):
        _, nombre, datos = leer_capitulo(cap, a.juego)
        _, regs = story_leer(datos)
        ruta = ruta_txt(cap)
        n = sum(r.tiene_texto() for r in regs)
        if not os.path.exists(ruta):
            story_txt_escribir(ruta, regs)
            print('%s: %d líneas en japonés -> %s' % (cap, n, rel(ruta)))
            continue
        if not a.fusionar:
            print('%s: %s ya existe, no se toca (usa --fusionar para completarlo)'
                  % (cap, rel(ruta)))
            continue
        previas = story_txt_leer(ruta, regs)
        hechas = traducidas(regs, previas)
        shutil.copyfile(ruta, ruta + '.bak')
        story_txt_escribir(ruta, regs, {o: previas[o] for o in hechas})
        print('%s: %d líneas, %d traducidas conservadas -> %s (copia en .bak)'
              % (cap, n, len(hechas), rel(ruta)))


# ---------------------------------------------------------------- estado
def estado(a):
    tl = tt = cl = ct = 0
    print('cap   líneas traducidas          cajas completas')
    for cap in capitulos(a.capitulos):
        _, _, datos = leer_capitulo(cap, a.juego)
        _, regs = story_leer(datos)
        n = sum(r.tiene_texto() for r in regs)
        cj = cajas(regs)
        hechas = traducidas(regs, story_txt_leer(ruta_txt(cap), regs)) if os.path.exists(ruta_txt(cap)) else set()
        completas = sum(all(regs[k].inicio_texto in hechas for k in c) for c in cj)
        print('%s  %6d / %6d  %5.1f %%   %5d / %5d%s' % (
            cap, len(hechas), n, 100 * len(hechas) / n, completas, len(cj),
            '' if os.path.exists(ruta_txt(cap)) else '   (sin TXT: python Dialogos/guion.py exportar)'))
        tl, tt, cl, ct = tl + len(hechas), tt + n, cl + completas, ct + len(cj)
    print('total %6d / %6d  %5.1f %%   %5d / %5d' % (tl, tt, 100 * tl / tt, cl, ct))


# ---------------------------------------------------------------- importar
def importar(a):
    tabla = {}
    if not a.sin_tabla:
        if not os.path.exists(a.tabla):
            raise SystemExit('No encuentro %s. Genera la fuente con Start/anadir_caracteres.py '
                             'o usa --sin-tabla.' % a.tabla)
        tabla = tabla_caracteres_leer(a.tabla)
    medir = None
    if a.modo == 'reconstruir' and not a.sin_ajustar:
        if not os.path.exists(a.start):
            raise SystemExit('No encuentro %s (hace falta para medir las letras). Genera la fuente con '
                             'Start/anadir_caracteres.py, indica otro con --start o usa --sin-ajustar.'
                             % a.start)
        medir = medidor(Fuente({n: d for n, c3, d in nispack_leer(a.start)}))

    explicitos = bool(a.capitulos)
    hechos, avisos = [], 0
    for cap in capitulos(a.capitulos):
        if not os.path.exists(ruta_txt(cap)):
            if explicitos:
                print('%s: no hay %s (python Dialogos/guion.py exportar %s)'
                      % (cap, rel(ruta_txt(cap)), cap))
            continue
        entradas, nombre, datos = leer_capitulo(cap, a.juego)
        _, regs = story_leer(datos)
        lineas = story_txt_leer(ruta_txt(cap), regs)
        if not explicitos and not traducidas(regs, lineas):
            continue                        # todo en japonés: el DATA original ya vale
        print('\n===== %s (%s) =====' % (nombre, rel(ruta_txt(cap))))
        nuevo, inf = story_traducir(datos, lineas, tabla, a.modo, medir, a.ancho, a.prueba)
        inf.imprimir(a.ancho, ejemplos=a.ejemplos)
        avisos += inf.avisos()
        if a.solo_informe:
            continue
        os.makedirs(a.salida, exist_ok=True)
        dat = os.path.join(a.salida, 'DATA%s.DAT' % cap)
        with open(dat, 'wb') as f:
            f.write(nispack_escribir(nispack_reemplazar(entradas, {nombre: nuevo})))
        print('Escrito: %s (%s: %d bytes, original %d)'
              % (rel(dat), nombre, len(nuevo), len(datos)))
        hechos.append(cap)

    print()
    if not hechos and not a.solo_informe:
        print('No se ha generado nada (ningún capítulo con líneas traducidas).')
    elif hechos:
        print('Generados: %s. Siguiente paso: python Dialogos/guion.py iso --iso ... --salida ...'
              % ' '.join('DATA%s.DAT' % c for c in hechos))
    if avisos:
        print('Hay avisos (arriba): revísalos antes de probar en el juego.')


# ---------------------------------------------------------------- iso
def iso(a):
    from iso_parche import parchear
    cambios = {}
    for nombre, ruta_iso in (('START.DAT', 'PSP_GAME/USRDIR/START.DAT'),
                             ('EBOOT.BIN', 'PSP_GAME/SYSDIR/EBOOT.BIN')):
        p = os.path.join(a.carpeta, nombre)
        if os.path.exists(p):
            cambios[ruta_iso] = p
        else:
            print('⚠️ falta %s: se queda el de la ISO original' % rel(p))
    for f in sorted(os.listdir(a.carpeta)):
        if re.fullmatch(r'DATA(0[1-9]|1[0-2])\.DAT', f):
            cambios['PSP_GAME/USRDIR/' + f] = os.path.join(a.carpeta, f)
    if os.path.abspath(a.iso) == os.path.abspath(a.salida):
        raise SystemExit('--salida tiene que ser distinta de --iso')
    print('Copiando %s -> %s' % (a.iso, a.salida))
    shutil.copyfile(a.iso, a.salida)
    datos = {}
    for ruta_iso, p in cambios.items():
        with open(p, 'rb') as f:
            datos[ruta_iso] = f.read()
    parchear(a.salida, datos)
    print('Listo.')


def main():
    ap = argparse.ArgumentParser(description='Exportar / importar los guiones 01-12.',
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('--juego', default=JUEGO, help='carpeta con los DATANN.DAT ORIGINALES')
    sub = ap.add_subparsers(dest='orden', required=True)

    p = sub.add_parser('exportar', help='guiones -> TXT para traducir')
    p.add_argument('capitulos', nargs='*')
    p.add_argument('--fusionar', action='store_true', help='completar los TXT que ya existen')
    p.set_defaults(f=exportar)

    p = sub.add_parser('estado', help='progreso de la traducción')
    p.add_argument('capitulos', nargs='*')
    p.set_defaults(f=estado)

    p = sub.add_parser('importar', help='TXT traducidos -> salida/DATANN.DAT')
    p.add_argument('capitulos', nargs='*')
    p.add_argument('--modo', choices=['sitio', 'reconstruir'], default='reconstruir')
    p.add_argument('--solo-informe', action='store_true', help='no escribe nada, solo avisa')
    p.add_argument('--tabla', default=TABLA, help='tabla de caracteres nuevos (Start/tabla_caracteres.json)')
    p.add_argument('--sin-tabla', action='store_true', help='fuente original: quita tildes y ñ')
    p.add_argument('--start', default=os.path.join(SALIDA, 'START.DAT'),
                   help='START.DAT con la fuente nueva (para medir las letras)')
    p.add_argument('--ancho', type=int, default=ANCHO_CAJA, help='px máximos por línea')
    p.add_argument('--sin-ajustar', action='store_true', help='no repartir el texto de cada caja')
    p.add_argument('--prueba', type=int, default=0, help='solo las N primeras líneas traducidas')
    p.add_argument('--ejemplos', type=int, default=5, help='líneas insertadas que se muestran')
    p.add_argument('--salida', default=SALIDA, help='carpeta donde se escriben los DATANN.DAT')
    p.set_defaults(f=importar)

    p = sub.add_parser('iso', help='copia de la ISO con los ficheros de salida/')
    p.add_argument('--iso', required=True, help='ISO original (no se modifica)')
    p.add_argument('--salida', required=True, help='ISO nueva')
    p.add_argument('--carpeta', default=SALIDA, help='de dónde salen START.DAT, EBOOT.BIN y DATANN.DAT')
    p.set_defaults(f=iso)

    a = ap.parse_args()
    a.f(a)


if __name__ == '__main__':
    main()
