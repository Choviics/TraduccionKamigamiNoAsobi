#!/usr/bin/env python3
"""
parche_eboot.py - Espaciado proporcional en los dialogos (EBOOT.BIN DESCIFRADO).

El EBOOT.BIN de la ISO esta cifrado (~PSP). Hay que sacarlo descifrado con PPSSPP:
  Ajustes -> Herramientas -> Desarrollador -> "Volcar EBOOT.BIN descifrado al arrancar"
  -> Documents/PPSSPP/PSP/SYSTEM/DUMP/NPJH50809_EBOOT.BIN  (es un ELF/PRX normal)

Que cambia:
  El dialogo se maqueta letra a letra en 0x79cd8: guarda x = cursor y avanza el cursor con
  0x86998(tamano), que devuelve 16*tamano/100 SIN mirar la letra -> todas las letras miden 16 px.
  Se cambia esa llamada por 0x86910(codigo, tamano, 0), que con el modo 0 calcula el avance con
  fontA.ftd:  (18 - izq - der) * 16/18 * tamano/100.  Son 4 instrucciones:

      lb   $a0, 8($a0)   ->  lb   $a1, 8($a0)     tamano de letra de la entrada
      move $a1, $zero    ->  lhu  $a0, 4($a0)     codigo de la letra
      jal  0x86998       ->  jal  0x86910
      nop                ->  move $a2, $zero      (hueco de retardo: modo proporcional)

  No se usan direcciones fijas para escribir: se busca la secuencia original (debe salir UNA vez)
  y se comprueba que la funcion destino es la esperada. Si el EBOOT es de otra version, se para.
  El jal lleva reubicacion R_MIPS_26, que sigue siendo valida para el destino nuevo.

  Va junto con Start/anadir_caracteres.py, que alinea los glifos latinos y recalcula fontA.ftd: sin
  eso, las letras se solaparian (el juego dibuja cada glifo desde el borde de su celda).

  OJO: un EBOOT descifrado funciona en PPSSPP y en PSP con CFW, no en una PSP sin modificar.

Uso:
  python parche_eboot.py --eboot NPJH50809_EBOOT.BIN --salida salida/EBOOT.BIN
"""
import argparse
import struct
import sys


def jal(destino):
    return 0x0C000000 | (destino >> 2)


AVANCE_FIJO = 0x86998          # (tamano, 0)            -> 16 * tamano / 100
AVANCE_LETRA = 0x86910         # (codigo, tamano, modo) -> modo 0: segun fontA.ftd

ORIGINAL = [0xA4850000,        # sh   $a1, 0($a0)      entrada.x = cursor  (solo para localizar)
            0x80840008,        # lb   $a0, 8($a0)
            0x00002825,        # move $a1, $zero
            jal(AVANCE_FIJO),  # jal  0x86998
            0x00000000]        # nop
NUEVO = [0xA4850000,
         0x80850008,           # lb   $a1, 8($a0)
         0x94840004,           # lhu  $a0, 4($a0)
         jal(AVANCE_LETRA),    # jal  0x86910
         0x00003025]           # move $a2, $zero

# primeras instrucciones de 0x86910, para comprobar que el destino es el que creemos
FIRMA_AVANCE_LETRA = [0x27BDFFE0, 0xAFBF0018, 0xAFA40014, 0x8FA40014, 0xA7A40000,
                      0xAFA50004, 0xAFA60008, 0x8FA40004, 0x0C0216B1, 0x00000000]


def _bytes(palabras):
    return struct.pack('<%dI' % len(palabras), *palabras)


def direccion_a_offset(elf):
    """Para el primer segmento cargable: offset_en_fichero = direccion + delta."""
    if elf[:4] != b'\x7fELF':
        if elf[:4] == b'~PSP':
            sys.exit('Ese EBOOT esta CIFRADO (~PSP). Usa el volcado descifrado de PPSSPP.')
        sys.exit('No es un ELF')
    phoff, = struct.unpack_from('<I', elf, 0x1C)
    nph, = struct.unpack_from('<H', elf, 0x2C)
    for k in range(nph):
        tipo, off, vaddr = struct.unpack_from('<III', elf, phoff + 32 * k)
        if tipo == 1:
            return off - vaddr
    sys.exit('El ELF no tiene segmentos cargables')


def parchear(elf):
    d = bytearray(elf)
    delta = direccion_a_offset(d)

    p = delta + AVANCE_LETRA
    if bytes(d[p:p + 40]) != _bytes(FIRMA_AVANCE_LETRA):
        sys.exit('La funcion 0x%x no es la esperada: EBOOT de otra version?' % AVANCE_LETRA)

    orig, nuevo = _bytes(ORIGINAL), _bytes(NUEVO)
    if d.count(nuevo) == 1 and d.count(orig) == 0:
        print('  el EBOOT ya estaba parcheado, no se toca')
        return bytes(d)
    n = d.count(orig)
    if n != 1:
        sys.exit('La secuencia original aparece %d veces (se esperaba 1): EBOOT de otra version?' % n)
    p = d.find(orig)
    d[p:p + len(orig)] = nuevo
    print('  avance del dialogo parcheado en 0x%x' % (p - delta + 4))
    return bytes(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--eboot', required=True, help='EBOOT.BIN descifrado (volcado de PPSSPP)')
    ap.add_argument('--salida', required=True, help='EBOOT.BIN parcheado a escribir')
    a = ap.parse_args()
    with open(a.eboot, 'rb') as f:
        datos = parchear(f.read())
    with open(a.salida, 'wb') as f:
        f.write(datos)
    print('Escrito', a.salida)


if __name__ == '__main__':
    main()
