#!/usr/bin/env python3
"""
dat_a_txt.py - Saca el texto de 01_Story.dat a un TXT  "Offset 0x...: texto"  (una línea por registro).

Lee el guion registro a registro (ver kamigami.py / Dialogos/README.md) en vez de buscar texto con
una expresión regular. La versión anterior:
  * perdía 384 líneas: las que empiezan por la sangría 87 6e (㌻) no se podían decodificar con
    "shift_jis" y el error se ignoraba en silencio, y las de menos de 4 bytes se descartaban;
  * a veces empezaba la línea 2 bytes antes, dentro de la cabecera del registro (0x1322e).
Los offsets de las demás líneas no cambian, así que las traducciones hechas siguen valiendo.

La sangría 87 6e sale como ㌻: hay que dejarla al principio de la línea traducida.

Para los 12 capítulos, mejor Dialogos/guion.py exportar (mismo formato).

Uso (desde la raíz del repo):
  python Dialogos/Ficheros_DATA01_Story/dat_a_txt.py
  python Dialogos/Ficheros_DATA01_Story/dat_a_txt.py --fusionar Dialogos/Guion/01_Story_esp.txt
      -> TXT completo: las líneas ya traducidas se copian del TXT indicado y las que faltaban
         salen en japonés para traducirlas. No sobrescribe el TXT indicado.
"""
import argparse
import os
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, '..', '..'))
from kamigami import story_leer, story_txt_leer  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dat', default=os.path.join(RAIZ, '01_Story.dat'))
    ap.add_argument('--out', default=os.path.join(RAIZ, '01_Story_prueba.txt'))
    ap.add_argument('--fusionar', help='TXT ya traducido: sus líneas sustituyen a las japonesas')
    a = ap.parse_args()

    etiquetas, regs = story_leer(open(a.dat, 'rb').read())
    con_texto = [r for r in regs if r.tiene_texto()]
    previas = story_txt_leer(a.fusionar, regs) if a.fusionar else {}

    with open(a.out, 'w', encoding='utf-8', newline='\n') as out:
        for r in con_texto:
            out.write('Offset 0x%x: %s\n' % (r.inicio_texto, previas.get(r.inicio_texto, r.texto.decode('cp932'))))

    print('Líneas: %d (registros con texto)' % len(con_texto))
    if a.fusionar:
        print('  %d copiadas de %s, %d nuevas en japonés' % (
            sum(r.inicio_texto in previas for r in con_texto), a.fusionar,
            sum(r.inicio_texto not in previas for r in con_texto)))
    print('Texto extraído guardado en:', a.out)


if __name__ == '__main__':
    main()
