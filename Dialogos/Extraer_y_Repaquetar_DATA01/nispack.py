import struct
import os

# Nombre del DAT que quieres extraer
dat_file = "Dialogos\Extraer_y_Repaquetar_DATA01\Archivos_originales_DAT01\DATA01.DAT"

# Carpeta donde se guardarán los archivos extraídos
output_dir = "Dialogos\Extraer_y_Repaquetar_DATA01\Archivos_originales_DAT01"
os.makedirs(output_dir, exist_ok=True)

with open(dat_file, "rb") as f:
    # Leer header
    magic = f.read(8)
    if magic != b"NISPACK\x00":
        raise ValueError("No es un archivo NISPACK válido")
    
    dummy = struct.unpack("<I", f.read(4))[0]
    file_count = struct.unpack("<I", f.read(4))[0]
    
    print(f"Archivos encontrados: {file_count}\n")
    
    entries = []

    # Leer tabla de archivos
    for i in range(file_count):
        name_bytes = f.read(32)
        name = name_bytes.split(b'\x00')[0].decode("shift-jis")
        offset = struct.unpack("<I", f.read(4))[0]
        size = struct.unpack("<I", f.read(4))[0]
        crc = struct.unpack("<I", f.read(4))[0]

        entries.append((name, offset, size, crc))

        print(f"{i+1}: {name} | Offset: {offset} | Size: {size} | Campo3: {hex(crc)}")

    # Extraer archivos
    for name, offset, size, crc in entries:
        f.seek(offset)
        data = f.read(size)

        # El tercer campo de la tabla NO es un CRC32 de los datos (no coincide en
        # ningun fichero, tampoco en los originales). repack.py lo copia del original.

        # Guardar archivo
        out_path = os.path.join(output_dir, name)
        with open(out_path, "wb") as out_file:
            out_file.write(data)

print("\nExtracción completada ✔")
