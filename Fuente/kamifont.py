"""
kamifont.py - Formatos de Kamigami no Asobi (PSP) necesarios para la fuente.

  * NISPACK  (START.DAT, DATA01.DAT...)  -> leer / escribir conservando el orden original
  * TXP 4bpp (FontA*.txp)                -> imagen de alfa (numpy) y vuelta
  * fontA.fnt / fontA.ftd                -> tablas por codigo Shift-JIS

Formato de fontA.fnt / fontA.ftd (ver Fuente/README.md):
  cabecera u32 = 11615, luego 11614 entradas de 2 bytes, UNA POR CODIGO:
    ASCII b (0x21-0x7E)      -> entrada b - 0x21
    Shift-JIS s1 s2          -> 94 + L*192 + (s2 - 0x40),  L = s1-0x81 (s1<0xA0) / s1-0xE0+31
  .fnt: u16 numero de glifo (0 = sin glifo). Glifo g -> pagina g>>8, celda g&255 (16x16 de 18 px)
  .ftd: u8 margen izquierdo, u8 margen derecho dentro de la celda de 18 px (avance = 18-izq-der)
  Tres grupos con numeracion propia de glifos:
    grupo 0  s1 0x81-0x87 + ASCII  -> FontA000..002
    grupo 1  0x889F-0x9872 (kanji nivel 1)   -> FontA100..111
    grupo 2  0x989F-   (kanji nivel 2, solo 544)  -> FontA200..202
"""
import struct
import numpy as np

CELDA = 18
N_ENTRADAS = 11614
PAGINAS = {0: ['FontA000', 'FontA001', 'FontA002'],
           1: ['FontA%d' % n for n in range(100, 112)],
           2: ['FontA200', 'FontA201', 'FontA202']}


# ---------------------------------------------------------------- NISPACK
def nispack_leer(ruta):
    """Devuelve lista de (nombre, campo3, datos) en el orden del contenedor."""
    d = open(ruta, 'rb').read()
    if d[:8] != b'NISPACK\x00':
        raise ValueError('no es NISPACK: %s' % ruta)
    n = struct.unpack_from('<I', d, 12)[0]
    out = []
    for i in range(n):
        p = 16 + 44 * i
        nombre = d[p:p + 32].split(b'\x00')[0].decode('shift_jis')
        off, tam, c3 = struct.unpack_from('<III', d, p + 32)
        out.append((nombre, c3, d[off:off + tam]))
    return out


def nispack_escribir(entradas, alin=0x800):
    """entradas: lista de (nombre, campo3, datos). Conserva orden y campo3 originales."""
    def al(v):
        return (v + alin - 1) & ~(alin - 1)
    cab = bytearray(b'NISPACK\x00' + struct.pack('<II', 0, len(entradas)))
    pos = al(16 + 44 * len(entradas))
    offs = []
    for nombre, c3, datos in entradas:
        offs.append(pos)
        cab += nombre.encode('shift_jis').ljust(32, b'\x00') + struct.pack('<III', pos, len(datos), c3)
        fin = pos + len(datos)          # el original NO rellena tras el ultimo fichero
        pos = al(fin)
    out = bytearray(fin)
    out[:len(cab)] = cab
    for (nombre, c3, datos), o in zip(entradas, offs):
        out[o:o + len(datos)] = datos
    return bytes(out)


def nispack_reemplazar(entradas, cambios):
    """cambios: dict nombre -> datos nuevos."""
    falta = set(cambios) - {e[0] for e in entradas}
    if falta:
        raise KeyError('no estan en el contenedor: %s' % falta)
    return [(n, c3, cambios.get(n, d)) for n, c3, d in entradas]


# ---------------------------------------------------------------- TXP 4bpp
def _swz_indices(ancho, alto):
    """Para cada byte lineal (fila*pitch + x), su posicion en el buffer swizzleado de PSP."""
    pitch = ancho // 2
    y, xb = np.mgrid[0:alto, 0:pitch]
    bloque = (xb // 16) + (y // 8) * (pitch // 16)
    return (bloque * 128 + (xb % 16) + (y % 8) * 16).ravel()


def txp_leer(datos):
    """-> (cabecera16, paleta[16x4], alfa[alto,ancho] uint8, indices[alto,ancho])"""
    ancho, alto = struct.unpack_from('<HH', datos, 0)
    ncol = struct.unpack_from('<H', datos, 8)[0]
    if ncol != 16:
        raise ValueError('solo TXP de 16 colores (4bpp)')
    pal = np.frombuffer(datos, np.uint8, 64, 16).reshape(16, 4)
    n = ancho * alto // 2
    swz = np.frombuffer(datos, np.uint8, n, 0x50)
    lineal = swz[_swz_indices(ancho, alto)].reshape(alto, ancho // 2)
    idx = np.empty((alto, ancho), np.uint8)
    idx[:, 0::2] = lineal & 0x0F
    idx[:, 1::2] = lineal >> 4
    return bytes(datos[:16]), pal.copy(), pal[idx, 3], idx


def txp_escribir(cab16, pal, alfa):
    """Cuantiza la imagen de alfa a la paleta (por ALFA, la paleta es toda blanca) y la swizzlea."""
    alto, ancho = alfa.shape
    niveles = pal[:, 3].astype(int)
    if not (pal[:, :3] == 255).all():
        raise ValueError('paleta inesperada: se esperaba blanco con 16 niveles de alfa')
    idx = np.abs(alfa.astype(int)[..., None] - niveles[None, None, :]).argmin(axis=2).astype(np.uint8)
    lineal = (idx[:, 0::2] | (idx[:, 1::2] << 4)).ravel()
    swz = np.empty_like(lineal)
    swz[_swz_indices(ancho, alto)] = lineal
    cab = bytearray(cab16)
    struct.pack_into('<HH', cab, 0, ancho, alto)
    return bytes(cab) + pal.astype(np.uint8).tobytes() + swz.tobytes()


# ---------------------------------------------------------------- fnt / ftd
def indice(codigo):
    """codigo: bytes Shift-JIS (1 o 2 bytes) -> entrada de la tabla."""
    if len(codigo) == 1:
        return codigo[0] - 0x21
    s1, s2 = codigo
    L = s1 - 0x81 if s1 < 0xA0 else s1 - 0xE0 + 31
    return 94 + L * 192 + (s2 - 0x40)


def codigo(i):
    if i < 94:
        return bytes([0x21 + i])
    L, t = divmod(i - 94, 192)
    return bytes([0x81 + L if L < 31 else 0xE0 + L - 31, 0x40 + t])


def grupo(i):
    if i < 94:
        return 0
    s1 = codigo(i)[0]
    if s1 < 0x88:
        return 0
    return 1 if i < indice(b'\x98\x9f') else 2


def tabla_leer(datos):
    return list(struct.unpack_from('<%dH' % N_ENTRADAS, datos, 4))


def tabla_escribir(cab4, valores):
    return bytes(cab4) + struct.pack('<%dH' % N_ENTRADAS, *valores)


def margenes(celda_alfa, umbral=40):
    """(izq, der) como los calcula el juego original (coincide +-1 px en el 100%)."""
    cols = np.where(celda_alfa.max(axis=0) > umbral)[0]
    if len(cols) == 0:
        return None
    return int(cols.min()), CELDA - 1 - int(cols.max())


# ---------------------------------------------------------------- fuente del grupo 0 (latinos y signos)
FILAS_MAX = 16             # una pagina tiene como mucho 16x16 celdas (glifo & 255)
CELDA_VACIA = 0            # glifo 0 = "sin glifo"
ESPACIO_JAPONES = b'\x81\x40'      # el juego le da 16 px fijos, no mira fontA.ftd


class Fuente:
    """fontA.fnt + fontA.ftd + paginas del grupo 0, cargados desde el contenido de START.DAT
    (dict nombre -> bytes). Solo trabaja con el grupo 0, que es el de los caracteres latinos."""

    def __init__(self, start):
        self.fnt_cab = start['fontA.fnt'][:4]
        self.fnt = tabla_leer(start['fontA.fnt'])
        self.ftd = bytearray(start['fontA.ftd'])
        self.pag = {}
        for n in PAGINAS[0]:
            cab, pal, alfa, _ = txp_leer(start[n + '.txp'])
            self.pag[n] = [cab, pal, alfa.copy()]

    # celdas
    def _vista(self, g):
        a = self.pag[PAGINAS[0][g >> 8]][2]
        r, k = divmod(g & 255, 16)
        return a[r * CELDA:(r + 1) * CELDA, k * CELDA:(k + 1) * CELDA]

    def glifo(self, g):
        return self._vista(g).astype(float)

    def celda(self, caracter):
        """Imagen (float) del glifo que el juego usa para ese caracter."""
        return self.glifo(self.fnt[indice(caracter.encode('cp932'))])

    def poner(self, g, celda):
        self._vista(g)[:] = np.clip(celda, 0, 255).astype(np.uint8)

    # margenes (.ftd)
    def poner_margen(self, i, izq, der):
        self.ftd[4 + 2 * i], self.ftd[5 + 2 * i] = izq, der

    # huecos
    def glifos_usados(self):
        return {g for i, g in enumerate(self.fnt) if g and grupo(i) == 0}

    def celdas_libres(self):
        """Glifos sin usar, con la celda vacia y fuera de la columna 0 (ver README: la rayita)."""
        usados = self.glifos_usados()
        libres = []
        for p, n in enumerate(PAGINAS[0]):
            filas = self.pag[n][2].shape[0] // CELDA
            for g in range(p * 256, p * 256 + filas * 16):
                if g != CELDA_VACIA and g % 16 and g not in usados and not self._vista(g).any():
                    libres.append(g)
        return libres

    def reservar_celdas(self, n):
        """n celdas libres; si no las hay, amplia la ultima pagina del grupo 0 (como mucho 16 filas).
        No se pueden anadir paginas: el EBOOT tiene fijo cuantas carga de cada grupo (3, 12, 3)."""
        libres = self.celdas_libres()
        if len(libres) < n:
            nombre = PAGINAS[0][-1]
            alfa = self.pag[nombre][2]
            filas = alfa.shape[0] // CELDA
            faltan = -(-(n - len(libres)) // 15)          # 15 celdas utiles por fila (sin la columna 0)
            while (filas + faltan) * CELDA % 8:            # el swizzle de la PSP va en bloques de 8 filas
                faltan += 1                                # -> se crece de 4 en 4 filas de celdas
            if filas + faltan > FILAS_MAX:
                raise ValueError('no caben %d glifos nuevos: %s necesitaria %d filas (maximo %d)'
                                 % (n, nombre, filas + faltan, FILAS_MAX))
            self.pag[nombre][2] = np.vstack([alfa, np.zeros((faltan * CELDA, alfa.shape[1]), np.uint8)])
            print('  %s ampliada de %d a %d px de alto' % (nombre, alfa.shape[0], (filas + faltan) * CELDA))
            libres = self.celdas_libres()
        return libres[:n]

    def codigos_libres(self, filas=(0x85, 0x86)):
        """Codigos Shift-JIS de 2 bytes sin glifo, en filas que JIS X 0208 deja vacias."""
        return [bytes([s1, s2]) for s1 in filas for s2 in range(0x40, 0xFD)
                if s2 != 0x7F and self.fnt[indice(bytes([s1, s2]))] == 0]

    # guardar
    def ficheros(self):
        """dict nombre -> bytes con lo que hay que meter en START.DAT."""
        out = {'fontA.fnt': tabla_escribir(self.fnt_cab, self.fnt), 'fontA.ftd': bytes(self.ftd)}
        for n, (cab, pal, alfa) in self.pag.items():
            out[n + '.txp'] = txp_escribir(cab, pal, alfa)
        return out


def es_latino(cod):
    """Signos (fila 0x81), digitos y letras de ancho completo (0x824F-0x829A) y los nuevos (0x85-0x86)."""
    if len(cod) != 2:
        return False
    s1, s2 = cod
    return s1 == 0x81 or (s1 == 0x82 and s2 < 0x9F) or s1 in (0x85, 0x86)


def alinear_latinos(F, separacion=2, ancho_vacio=6, solo=None):
    """Con el parche del EBOOT el dialogo dibuja cada glifo desde el borde izquierdo de su celda
    y avanza (18 - izq - der) * 16/18 px. Para que no se solapen ni queden huecos, la tinta de cada
    glifo latino se mueve a la columna 1 y el .ftd queda izq = 1, der = lo que sobre tras
    ancho + separacion. Glifo vacio (espacio) -> avance de ancho_vacio px.
    solo: indices de la tabla a tocar (None = todos los latinos). Devuelve cuantos se tocaron."""
    movidos = set()
    n = 0
    for i, g in enumerate(F.fnt):
        if not g or grupo(i) != 0 or not es_latino(codigo(i)) or codigo(i) == ESPACIO_JAPONES:
            continue
        if solo is not None and i not in solo:
            continue
        celda = F._vista(g)
        m = margenes(celda)
        if m is None:
            F.poner_margen(i, 1, CELDA - 1 - ancho_vacio)
            continue
        izq, der = m
        w = CELDA - izq - der
        if g not in movidos:                   # dos codigos pueden compartir glifo: moverlo una vez
            nueva = np.zeros_like(celda)
            nueva[:, 1:1 + w] = celda[:, izq:izq + w]
            celda[:] = nueva
            movidos.add(g)
        F.poner_margen(i, 1, max(0, CELDA - 1 - w - separacion))
        n += 1
    return n


def sacar_de_columna_0(F):
    """Los glifos latinos de la columna 0 de una pagina se ven con una rayita delante (el filtrado
    de la PSP lee fuera de la textura). Se copian a una celda libre y fontA.fnt apunta a la copia;
    la celda original no se toca. Devuelve {codigo: glifo nuevo}."""
    afectados = [i for i, g in enumerate(F.fnt)
                 if g and g % 16 == 0 and grupo(i) == 0 and es_latino(codigo(i))]
    origen = list(dict.fromkeys(F.fnt[i] for i in afectados))
    destino = dict(zip(origen, F.reservar_celdas(len(origen))))
    for g, nuevo in destino.items():
        F.poner(nuevo, F.glifo(g))
    for i in afectados:
        F.fnt[i] = destino[F.fnt[i]]
    return {codigo(i): F.fnt[i] for i in afectados}


# ---------------------------------------------------------------- tabla de caracteres nuevos
def tabla_caracteres_leer(ruta):
    """JSON {"á": "85 40", ...} que genera anadir_caracteres.py -> {"á": b'\\x85\\x40'}"""
    import json
    with open(ruta, encoding='utf-8') as f:
        return {c: bytes.fromhex(h) for c, h in json.load(f).items()}


def tabla_caracteres_escribir(ruta, tabla):
    import json
    with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({c: b.hex(' ') for c, b in tabla.items()}, f, ensure_ascii=False, indent=2)
        f.write('\n')


def codificar(texto, tabla=None):
    """Texto -> bytes para el juego, TODO en codigos de 2 bytes (el motor lee de 2 en 2 y el
    ASCII de 1 byte no se ve): los caracteres de la tabla usan su codigo nuevo, el ASCII pasa a
    ancho completo y el resto va en Shift-JIS (cp932).
    Devuelve (bytes, lista de caracteres que no se pudieron codificar y salen como ？)."""
    tabla = tabla or {}
    out, malos = bytearray(), []
    for c in texto:
        if c in tabla:
            out += tabla[c]
            continue
        if c == ' ':
            c = '　'
        elif 0x21 <= ord(c) <= 0x7E:
            c = chr(ord(c) + 0xFEE0)
        try:
            b = c.encode('cp932')
        except UnicodeEncodeError:
            b = b''
        if len(b) != 2:
            malos.append(c)
            b = '？'.encode('cp932')
        out += b
    return bytes(out), malos
