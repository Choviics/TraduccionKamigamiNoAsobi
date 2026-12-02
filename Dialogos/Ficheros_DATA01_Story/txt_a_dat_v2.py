#!/usr/bin/env python3
"""
txt_a_dat_v2.py - Inserta el TXT traducido en 01_Story.dat.

Dos modos:
  --modo sitio        Escribe cada línea en el hueco de la original. Si no cabe, se queda en
                      japonés (cortarla podría partir un carácter de 2 bytes).
  --modo reconstruir  Reconstruye el fichero entero: cada línea ocupa lo que mide, así que
                      caben TODAS. Recalcula el campo "tamaño del anterior" de cada registro y
                      la tabla de etiquetas del principio (ver Dialogos/README.md).
                      Además reparte el texto de cada caja en líneas de como mucho 368 px
                      (--ancho), midiendo cada letra con la fuente nueva (--start): crea o quita
                      líneas 0xcc según haga falta. --sin-ajustar lo desactiva.

Uso (desde cualquier carpeta; por defecto lee Esp/01_Story_esp.txt y 01_Story.dat de esta carpeta):
  python txt_a_dat_v2.py --modo reconstruir
  python txt_a_dat_v2.py --modo sitio --solo-informe     # no escribe nada, solo cuenta desbordes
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
import re
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, '..', '..'))
from kamigami import (TEXTO_CAJA, Fuente, Registro, ajustar_caja, cajas,  # noqa: E402
                      codificar, medidor, nispack_leer, story_escribir, story_leer, story_txt_leer,
                      tabla_caracteres_leer)

TABLA = os.path.join(RAIZ, '..', '..', 'Start', 'tabla_caracteres.json')
START = os.path.join(RAIZ, '..', '..', 'salida', 'START.DAT')
ANCHO_CAJA = 368       # px: la línea más larga del guion original (23 caracteres japoneses)
LINEAS_CAJA = 3        # en el juego la 4.a línea ya se sale por abajo de la caja
# registro 0xcc de línea de texto normal (el campo "anterior" lo recalcula story_escribir)
CAB_LINEA = bytes.fromhex('ff0acc0001000a0000000000')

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


def ajustar(regs, hechas, tabla, a):
    """Reparte el texto de cada caja traducida en líneas de como mucho a.ancho px: crea registros
    0xcc nuevos si hacen falta más líneas y quita los que sobran. Devuelve la lista nueva."""
    if not os.path.exists(a.start):
        sys.exit('No encuentro %s (hace falta para medir las letras). Genera la fuente con '
                 'Start/anadir_caracteres.py, indica otro con --start o usa --sin-ajustar.' % a.start)
    ancho = medidor(Fuente({n: d for n, c3, d in nispack_leer(a.start)}))
    espacio = tabla.get(' ', '　'.encode('cp932'))
    quitar, insertar = set(), {}
    hechas_cajas = 0
    largas, anchas, mezcladas = [], [], []
    for caja in cajas(regs):
        traducidas = [regs[k].inicio_texto in hechas for k in caja]
        if not any(traducidas):
            continue
        if not all(traducidas):
            # con alguna línea aún en japonés no se junta nada: cada línea se queda en su registro
            mezcladas.append(regs[caja[0]].inicio_texto)
            continue
        if any(regs[k].opcode not in TEXTO_CAJA for k in caja):
            print('   caja de 0x%x sin ajustar (tipo de texto especial)' % regs[caja[0]].inicio_texto)
            continue
        lineas = ajustar_caja([regs[k].texto for k in caja], ancho, a.ancho, espacio)
        hechas_cajas += 1
        if len(lineas) > LINEAS_CAJA:
            largas.append((regs[caja[0]].inicio_texto, len(lineas)))
        if any(ancho(t) > a.ancho for t in lineas):
            anchas.append(regs[caja[0]].inicio_texto)
        for j, k in enumerate(caja):
            if j < len(lineas):
                regs[k].texto = lineas[j]
            else:
                quitar.add(k)              # siempre un 0xcc: la primera línea nunca sobra
        if len(lineas) > len(caja):
            insertar[caja[-1]] = [Registro(-1, -1, CAB_LINEA, t, 1) for t in lineas[len(caja):]]
    nuevos = []
    for k, r in enumerate(regs):
        if k not in quitar:
            nuevos.append(r)
        nuevos.extend(insertar.get(k, []))
    print('Ajuste de líneas: %d cajas ajustadas' % hechas_cajas)
    if mezcladas:
        print('  %d cajas con líneas aún en japonés, sin ajustar (traduce la caja entera): %s'
              % (len(mezcladas), ' '.join('0x%x' % o for o in mezcladas)))
    if largas:
        print('  %d cajas con más de %d líneas: la sobrante se sale de la caja, hay que acortarlas:'
              % (len(largas), LINEAS_CAJA))
        for o, n in largas:
            print('     0x%x (%d líneas)' % (o, n))
    if anchas:
        print('  líneas más anchas de %d px (una palabra sola no se puede cortar): %s'
              % (a.ancho, ' '.join('0x%x' % o for o in anchas)))
    return nuevos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--modo', choices=['sitio', 'reconstruir'], default='sitio')
    ap.add_argument('--dat', default=os.path.join(RAIZ, '01_Story.dat'), help='01_Story.dat ORIGINAL')
    ap.add_argument('--txt', default=os.path.join(RAIZ, 'Esp', '01_Story_esp.txt'))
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

    etiquetas, regs = story_leer(open(a.dat, 'rb').read())
    por_inicio = {r.inicio_texto: r for r in regs if r.tiene_texto()}
    lineas = story_txt_leer(a.txt, regs)

    sin_traducir = cabe = 0
    nocabe, parcheadas, raros = [], [], {}
    for off in sorted(lineas):
        r = por_inicio.get(off)
        if r is None:
            continue
        nuevo, malos = codificar(preparar(lineas[off], tabla), tabla)
        if nuevo == r.texto:
            sin_traducir += 1               # la línea sigue igual que el original (japonés)
            continue
        if a.prueba and len(parcheadas) + len(nocabe) >= a.prueba:
            continue
        for c in malos:
            raros[c] = raros.get(c, 0) + 1
        hueco = r.fin - r.inicio_texto
        if a.modo == 'sitio' and len(nuevo) > hueco:
            nocabe.append((len(nuevo) - hueco, off, lineas[off][:50]))
            continue
        cabe += 1
        r.texto = nuevo
        parcheadas.append((off, lineas[off]))

    print(f"Modo: {a.modo} | tabla: {'sí' if tabla else 'no'} | sin traducir (japonés): {sin_traducir}"
          f" | insertadas: {cabe} | NO caben (siguen en japonés): {len(nocabe)}")
    if raros:
        print("Caracteres que la fuente no tiene (salen como ？):",
              ' '.join(f"{c!r}x{n}" for c, n in sorted(raros.items(), key=lambda x: -x[1])))
    for exceso, off, t in sorted(nocabe, reverse=True)[:10]:
        print(f"   +{exceso} bytes de más en 0x{off:x}: {t}...")
    if parcheadas:
        print("Primeras líneas insertadas (búscalas en el juego):")
        for off, t in parcheadas[:15]:
            print(f"   0x{off:x} {t[:60]}")
    if a.solo_informe:
        return

    if a.modo == 'reconstruir':
        if not a.sin_ajustar:
            regs = ajustar(regs, {off for off, _ in parcheadas}, tabla, a)
        datos = story_escribir(etiquetas, regs)
    else:
        datos = bytearray(open(a.dat, "rb").read())
        hechas = {off for off, _ in parcheadas}
        for r in regs:
            if r.inicio_texto in hechas:
                hueco = r.fin - r.inicio_texto
                # relleno: 0x00 en el fichero (0xFF descifrado), como hace el propio juego.
                # NUNCA 0xFF en el fichero: es el inicio de un registro.
                datos[r.inicio_texto:r.fin] = bytes(b ^ 0xFF for b in r.texto) + b'\x00' * (hueco - len(r.texto))
        datos = bytes(datos)
    open(a.out, 'wb').write(datos)
    print("Escrito: %s (%d bytes, original %d)" % (a.out, len(datos), os.path.getsize(a.dat)))


if __name__ == '__main__':
    main()
