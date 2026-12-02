"""
iso_parche.py - Sustituye ficheros dentro de una ISO de PSP (ISO 9660) sin reconstruirla.

Si el fichero nuevo cabe en los sectores del original, se escribe en su sitio.
Si es mas grande, se anade al FINAL de la ISO y se reapunta su registro de directorio
(LBA + tamano, ambos en little y big endian) y el tamano del volumen en el PVD.
El juego accede a los ficheros por el sistema de archivos, asi que no nota el cambio.

Uso:
    python iso_parche.py --iso original.iso --salida traducido.iso \\
        --poner PSP_GAME/USRDIR/START.DAT salida/START.DAT \\
        --poner PSP_GAME/USRDIR/DATA01.DAT salida/DATA01.DAT \\
        --poner PSP_GAME/SYSDIR/EBOOT.BIN salida/EBOOT.BIN
    (la ISO original no se modifica: se copia a --salida y se parchea la copia)

Como modulo:
    parchear('juego.iso', {'PSP_GAME/USRDIR/START.DAT': bytes_nuevos, ...})
"""
import argparse
import os
import shutil
import struct

SECTOR = 2048


def _registros(f, lba, tam):
    f.seek(lba * SECTOR)
    d = f.read(tam)
    p = 0
    while p < len(d):
        n = d[p]
        if n == 0:                      # relleno hasta el siguiente sector
            p = (p // SECTOR + 1) * SECTOR
            continue
        lon = d[p + 32]
        nombre = d[p + 33:p + 33 + lon]
        yield (lba * SECTOR + p, struct.unpack_from('<I', d, p + 2)[0],
               struct.unpack_from('<I', d, p + 10)[0], d[p + 25], nombre)
        p += n


def buscar(f, ruta):
    """-> (posicion_del_registro_en_la_iso, lba, tamano)"""
    f.seek(16 * SECTOR)
    pvd = f.read(SECTOR)
    if pvd[1:6] != b'CD001':
        raise ValueError('no es ISO 9660')
    raiz = pvd[156:190]
    lba, tam = struct.unpack_from('<I', raiz, 2)[0], struct.unpack_from('<I', raiz, 10)[0]
    partes = ruta.strip('/').split('/')
    for k, parte in enumerate(partes):
        for pos, l, t, flags, nombre in _registros(f, lba, tam):
            n = nombre.split(b';')[0].decode('ascii', 'replace')
            if n.upper() == parte.upper():
                if k == len(partes) - 1:
                    return pos, l, t
                lba, tam = l, t
                break
        else:
            raise FileNotFoundError(ruta)


def parchear(iso, cambios):
    with open(iso, 'r+b') as f:
        f.seek(0, 2)
        fin = f.seek(0, 2)
        if fin % SECTOR:
            raise ValueError('tamano de ISO no multiplo de 2048')
        for ruta, datos in cambios.items():
            pos, lba, tam = buscar(f, ruta)
            hueco = -(-tam // SECTOR) * SECTOR
            if len(datos) <= hueco:
                nuevo_lba = lba
                f.seek(lba * SECTOR)
                f.write(datos + b'\x00' * (hueco - len(datos)))
                donde = 'en su sitio'
            else:
                nuevo_lba = fin // SECTOR
                relleno = -len(datos) % SECTOR
                f.seek(fin)
                f.write(datos + b'\x00' * relleno)
                fin += len(datos) + relleno
                donde = 'al final (LBA %d -> %d)' % (lba, nuevo_lba)
            f.seek(pos + 2)
            f.write(struct.pack('<I', nuevo_lba) + struct.pack('>I', nuevo_lba) +
                    struct.pack('<I', len(datos)) + struct.pack('>I', len(datos)))
            print('  %s: %d -> %d bytes, %s' % (ruta, tam, len(datos), donde))
        # tamano del volumen en el PVD (offset 80, both-endian)
        sectores = fin // SECTOR
        f.seek(16 * SECTOR + 80)
        f.write(struct.pack('<I', sectores) + struct.pack('>I', sectores))


def main():
    ap = argparse.ArgumentParser(description='Sustituye ficheros en una COPIA de la ISO.')
    ap.add_argument('--iso', required=True, help='ISO original (no se modifica)')
    ap.add_argument('--salida', required=True, help='ISO nueva')
    ap.add_argument('--poner', nargs=2, action='append', required=True, metavar=('RUTA_EN_ISO', 'FICHERO'),
                    help='p.ej. PSP_GAME/USRDIR/START.DAT salida/START.DAT (se puede repetir)')
    a = ap.parse_args()
    if os.path.abspath(a.iso) == os.path.abspath(a.salida):
        raise SystemExit('--salida tiene que ser distinta de --iso')
    cambios = {}
    for ruta, fichero in a.poner:
        with open(fichero, 'rb') as f:
            cambios[ruta] = f.read()
    print('Copiando %s -> %s' % (a.iso, a.salida))
    shutil.copyfile(a.iso, a.salida)
    parchear(a.salida, cambios)
    print('Listo.')


if __name__ == '__main__':
    main()
