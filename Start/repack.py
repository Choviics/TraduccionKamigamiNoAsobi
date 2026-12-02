import argparse
import struct
import os

# Reconstruye START.DAT (NISPACK) con los ficheros de una carpeta.
#
# El orden de los ficheros y el tercer campo de cada entrada se copian del START.DAT ORIGINAL:
#   * el orden NO es alfabetico (p.ej. FontA* va antes que fontA.*), y el juego lo espera asi;
#   * el tercer campo no es un CRC32 de los datos (se conserva tal cual, y el juego lo acepta).
# Con la carpeta sin cambios, el resultado es identico byte a byte al original.
#
# Uso (desde la raiz del repo):
#   python Start/repack.py
#   python Start/repack.py --carpeta Start/Archivos_repaquetar_start --salida START.DAT

parser = argparse.ArgumentParser()
parser.add_argument("--original", default=r"Start/Original/START.DAT", help="START.DAT original (orden y campo 3)")
parser.add_argument("--carpeta", default=r"Start/Start_extraido_original", help="carpeta con los ficheros")
parser.add_argument("--salida", default="START.DAT")
args = parser.parse_args()


def align(value, alignment=0x800):
    return (value + alignment - 1) & ~(alignment - 1)


# Orden y campo 3 del original
with open(args.original, "rb") as f:
    orig = f.read()
if orig[:8] != b"NISPACK\x00":
    raise ValueError("No es un archivo NISPACK válido: " + args.original)
count = struct.unpack_from("<I", orig, 12)[0]
tabla = []
for i in range(count):
    p = 16 + 44 * i
    name = orig[p:p + 32].split(b"\x00")[0].decode("shift-jis")
    campo3 = struct.unpack_from("<I", orig, p + 40)[0]
    tabla.append((name, campo3))

faltan = [n for n, _ in tabla if not os.path.isfile(os.path.join(args.carpeta, n))]
if faltan:
    raise FileNotFoundError("Faltan en %s: %s" % (args.carpeta, ", ".join(faltan)))
sobran = set(os.listdir(args.carpeta)) - {n for n, _ in tabla}
if sobran:
    print("⚠️ Se ignoran (no estaban en el original):", ", ".join(sorted(sobran)))

with open(args.salida, "wb") as out:

    out.write(b"NISPACK\x00")
    out.write(struct.pack("<I", 0))
    out.write(struct.pack("<I", len(tabla)))

    current_offset = align(16 + len(tabla) * 44, 0x800)

    entries = []

    # Preparar tabla
    for name, campo3 in tabla:
        filename = os.path.join(args.carpeta, name)
        size = os.path.getsize(filename)
        entries.append((filename, name, current_offset, size, campo3))
        current_offset = align(current_offset + size, 0x800)

    # Escribir tabla
    for filename, name, offset, size, campo3 in entries:
        out.write(name.encode("shift-jis").ljust(32, b"\x00"))
        out.write(struct.pack("<III", offset, size, campo3))

    # Escribir archivos, alineados a 0x800 (el original NO rellena tras el último)
    for filename, name, offset, size, campo3 in entries:
        out.write(b"\x00" * (offset - out.tell()))
        with open(filename, "rb") as f:
            out.write(f.read())

print("Repack terminado ✔ ->", args.salida)
