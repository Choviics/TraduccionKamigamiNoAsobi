"""
kamigami.py - Libreria comun de la traduccion de Kamigami no Asobi (PSP).

  * NISPACK  (START.DAT, DATA01.DAT...)  -> leer / escribir conservando el orden original
  * TXP 4bpp (FontA*.txp)                -> imagen de alfa (numpy) y vuelta
  * fontA.fnt / fontA.ftd                -> tablas por codigo Shift-JIS
  * 01_Story.dat ... 12_Story.dat        -> registros del guion (leer / reconstruir / traducir)
  * codificar()                          -> texto -> bytes del juego (con los caracteres nuevos)

La usan Start/anadir_caracteres.py, Start/ftd_ajustar_ancho.py, Dialogos/guion.py y los scripts de
Dialogos/Ficheros_DATA01_Story/. Formatos explicados en Start/README.md y Dialogos/README.md.

Formato de fontA.fnt / fontA.ftd:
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
import bisect
import re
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
    """JSON {"á": "85 40", ...} que genera Start/anadir_caracteres.py -> {"á": b'\\x85\\x40'}"""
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


# ---------------------------------------------------------------- 01_Story.dat (guion)
# Cabecera:  u32 inicio_del_guion (= 8 + 8*n), u32 n, y n pares (u32 id_etiqueta, u32 posicion).
# Registros, uno tras otro desde inicio_del_guion, alineados a 4 bytes:
#   ff, u8 LL, u16 opcode, u16 tamano_del_registro_ANTERIOR (0 al empezar etiqueta), u16 LL, ...
#   La cabecera del registro ocupa LL redondeado a 4. Los registros de texto (0x7de primera linea
#   de la caja, 0xcc lineas siguientes, 0x38d con nombre, 0x7dd con palabra clave, ...) llevan
#   detras el texto en Shift-JIS con XOR 0xFF, rellenado con 0x00 (en el fichero) hasta 4 bytes.
# Los saltos del guion van por id de etiqueta, no por posicion: al cambiar el tamano de un texto
# solo hay que recalcular el campo "anterior" de cada registro y la tabla de etiquetas.
# 87 6e (se ve como ㌻) es la sangria de las lineas que siguen un 「dialogo」: el juego le da 8 px.

def _al4(v):
    return (v + 3) & ~3


class Registro:
    __slots__ = ('inicio', 'fin', 'cab', 'texto', 'prev')

    def __init__(self, inicio, fin, cab, texto, prev):
        self.inicio, self.fin, self.cab, self.texto, self.prev = inicio, fin, cab, texto, prev

    @property
    def opcode(self):
        return struct.unpack_from('<H', self.cab, 2)[0]

    @property
    def inicio_texto(self):
        return self.inicio + len(self.cab)

    def tiene_texto(self):
        return self.fin > self.inicio_texto


def story_leer(datos):
    """-> (etiquetas [(id, posicion)], registros [Registro]); texto ya descifrado y sin relleno."""
    inicio, n = struct.unpack_from('<II', datos, 0)
    if inicio != 8 + 8 * n:
        raise ValueError('cabecera de guion inesperada')
    etiquetas = [struct.unpack_from('<II', datos, 8 + 8 * i) for i in range(n)]
    regs = []
    p = inicio
    while p < len(datos):
        if datos[p] != 0xFF:
            raise ValueError('registro roto en 0x%x' % p)
        h = _al4(datos[p + 1])
        q = datos.find(b'\xff', p + h)              # dentro de la cabecera puede haber 0xFF
        q = len(datos) if q < 0 else q
        texto = bytes(b ^ 0xFF for b in datos[p + h:q]).rstrip(b'\xff')
        regs.append(Registro(p, q, bytes(datos[p:p + h]), texto, struct.unpack_from('<H', datos, p + 4)[0]))
        p = q
    return etiquetas, regs


def story_escribir(etiquetas, regs):
    """Reconstruye el fichero: cada texto ocupa lo que mide (no el hueco del original)."""
    cuerpo = bytearray()
    nueva_pos, anterior = {}, 0
    inicio = 8 + 8 * len(etiquetas)
    for r in regs:
        cifrado = bytes(b ^ 0xFF for b in r.texto)
        tam = _al4(len(r.cab) + len(cifrado))
        if tam > 0xFFFF:
            raise ValueError('registro de 0x%x demasiado largo' % r.inicio)
        cab = bytearray(r.cab)
        struct.pack_into('<H', cab, 4, 0 if r.prev == 0 else anterior)
        nueva_pos[r.inicio] = inicio + len(cuerpo)
        cuerpo += cab + cifrado + b'\x00' * (tam - len(cab) - len(cifrado))
        anterior = tam
    out = bytearray(struct.pack('<II', inicio, len(etiquetas)))
    for i, pos in etiquetas:
        out += struct.pack('<II', i, nueva_pos[pos])
    return bytes(out + cuerpo)


SANGRIA = b'\x87\x6e'                     # 8 px; el juego lo pone delante de las lineas que siguen un 「
AVANCE_FIJO = {b'\x81\x40': 16, b'\x87\x6e': 8, b'\x87\x6b': 8}   # casos especiales del motor (0x9d690)
TEXTO_CAJA = (0x7de, 0xcc, 0x38d)         # registros de texto normal de una caja de dialogo


def medidor(F):
    """-> funcion(bytes del juego) -> ancho en px, como lo calcula el dialogo con el parche del EBOOT:
    avance = (18 - izq - der) * 16/18, redondeado (tamano de letra 100)."""
    def ancho(t):
        px = 0
        for k in range(0, len(t), 2):
            c = t[k:k + 2]
            if c in AVANCE_FIJO:
                px += AVANCE_FIJO[c]
            else:
                i = indice(c)
                px += int((CELDA - F.ftd[4 + 2 * i] - F.ftd[5 + 2 * i]) * 16 / 18 + 0.5)
        return px
    return ancho


def cajas(regs):
    """Agrupa los registros de texto por caja: una caja termina en el registro 0xcc con 01 03
    (esperar al boton). -> lista de listas de indices en regs."""
    out, actual = [], []
    for k, r in enumerate(regs):
        if r.tiene_texto():
            actual.append(k)
        elif r.opcode == 0xcc and r.cab[8:10] == b'\x01\x03':
            if actual:
                out.append(actual)
            actual = []
    return out


def ajustar_caja(lineas, ancho, maximo, espacio):
    """lineas: bytes de cada linea de la caja. Junta el texto y lo reparte en lineas de como mucho
    `maximo` px, cortando por `espacio`. Si la caja empieza por 「, las lineas siguientes llevan la
    sangria 87 6e, como en el original. -> lista de bytes."""
    palabras = []
    for t in lineas:
        if t.startswith(SANGRIA):
            t = t[2:]
        trozo = b''
        for k in range(0, len(t), 2):
            c = t[k:k + 2]
            if c == espacio:
                if trozo:
                    palabras.append(trozo)
                trozo = b''
            else:
                trozo += c
        if trozo:
            palabras.append(trozo)
    sangria = SANGRIA if palabras and palabras[0].startswith('「'.encode('cp932')) else b''
    out, linea = [], b''
    for p in palabras:
        prueba = linea + espacio + p if linea else (sangria if out else b'') + p
        if linea and ancho(prueba) > maximo:
            out.append(linea)
            linea = sangria + p
        else:
            linea = prueba
    if linea:
        out.append(linea)
    return out


def story_txt_leer(ruta, regs):
    """TXT -> {inicio_texto del registro: texto}. Acepta offsets que caen dentro de la cabecera."""
    inicios = [r.inicio for r in regs]
    out = {}
    for ln in open(ruta, encoding='utf-8').read().splitlines():
        m = re.match(r"Offset 0x([0-9A-Fa-f]+): (.*)", ln)
        if not m:
            continue
        off = int(m.group(1), 16)
        r = regs[bisect.bisect_right(inicios, off) - 1]
        texto = m.group(2)
        if off < r.inicio_texto:                   # la línea empezaba en la cabecera: quitar esos caracteres
            texto = texto[(r.inicio_texto - off) // 2:]
        out[r.inicio_texto] = texto
    return out


def story_txt_escribir(ruta, regs, previas=None):
    """Guion -> TXT "Offset 0x...: texto", una linea por registro de texto y una linea en blanco
    entre cajas (story_txt_leer las ignora). previas: {inicio_texto: texto} ya traducido, que
    sustituye al japones."""
    previas = previas or {}
    pendiente = False
    with open(ruta, 'w', encoding='utf-8', newline='\n') as out:
        for r in regs:
            if r.tiene_texto():
                out.write('Offset 0x%x: %s\n' % (r.inicio_texto, previas.get(r.inicio_texto, r.texto.decode('cp932'))))
                pendiente = True
            elif pendiente and r.opcode == 0xcc and r.cab[8:10] == b'\x01\x03':
                out.write('\n')
                pendiente = False


# ---------------------------------------------------------------- insertar la traduccion en un guion
# Vale para los 12 guiones (01_Story.dat ... 12_Story.dat): tienen el mismo formato.
ANCHO_CAJA = 368       # px: la linea mas larga del guion original (23 caracteres japoneses)
LINEAS_CAJA = 3        # en el juego la 4.a linea ya se sale por abajo de la caja
# registro 0xcc de linea de texto normal (el campo "anterior" lo recalcula story_escribir)
CAB_LINEA = bytes.fromhex('ff0acc0001000a0000000000')

MARCAS = {"a'": 'á', "e'": 'é', "i'": 'í', "o'": 'ó', "u'": 'ú', "n'": 'ñ',
          "A'": 'Á', "E'": 'É', "I'": 'Í', "O'": 'Ó', "U'": 'Ú', "N'": 'Ñ'}
SIN_TILDES = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'Á': 'A', 'É': 'E', 'Í': 'I',
              'Ó': 'O', 'Ú': 'U', 'ñ': 'n', 'Ñ': 'N', 'ü': 'u', 'Ü': 'U', '¿': '', '¡': ''}


def preparar(texto, tabla):
    """Marcas a' e' ... -> á é ...; sin tabla de caracteres nuevos, quita tildes y ñ."""
    texto = re.sub(r"[aeiouAEIOUnN]'", lambda m: MARCAS[m.group(0)], texto)
    if not tabla:
        for k, v in SIN_TILDES.items():
            texto = texto.replace(k, v)
    return texto


class Informe:
    """Lo que ha pasado al insertar un TXT en un guion (story_traducir)."""

    def __init__(self, modo, tabla):
        self.modo, self.tabla = modo, bool(tabla)
        self.sin_traducir = 0
        self.insertadas = []        # (inicio_texto, texto)
        self.nocabe = []            # (bytes de mas, inicio_texto, texto)   solo modo sitio
        self.raros = {}             # caracter -> veces (salen como ？)
        self.ajustadas = None       # cajas repartidas en lineas (None = no se repartio)
        self.mezcladas = []         # cajas con lineas aun en japones
        self.especiales = []        # cajas con un tipo de texto que no se reparte
        self.largas = []            # (inicio_texto, lineas): cajas de mas de LINEAS_CAJA lineas
        self.anchas = []            # cajas con una linea mas ancha del maximo

    def avisos(self):
        return len(self.nocabe) + len(self.raros) + len(self.mezcladas) + len(self.largas) + len(self.anchas)

    def imprimir(self, maximo=ANCHO_CAJA, ejemplos=15):
        print(f"Modo: {self.modo} | tabla: {'sí' if self.tabla else 'no'} | sin traducir (japonés): "
              f"{self.sin_traducir} | insertadas: {len(self.insertadas)} | NO caben (siguen en japonés): "
              f"{len(self.nocabe)}")
        if self.raros:
            print("Caracteres que la fuente no tiene (salen como ？):",
                  ' '.join(f"{c!r}x{n}" for c, n in sorted(self.raros.items(), key=lambda x: -x[1])))
        for exceso, off, t in sorted(self.nocabe, reverse=True)[:10]:
            print(f"   +{exceso} bytes de más en 0x{off:x}: {t[:50]}...")
        if self.insertadas and ejemplos:
            print("Primeras líneas insertadas (búscalas en el juego):")
            for off, t in self.insertadas[:ejemplos]:
                print(f"   0x{off:x} {t[:60]}")
        if self.ajustadas is None:
            return
        print('Ajuste de líneas: %d cajas ajustadas' % self.ajustadas)
        for o in self.especiales:
            print('   caja de 0x%x sin ajustar (tipo de texto especial)' % o)
        if self.mezcladas:
            print('  %d cajas con líneas aún en japonés, sin ajustar (traduce la caja entera): %s'
                  % (len(self.mezcladas), ' '.join('0x%x' % o for o in self.mezcladas)))
        if self.largas:
            print('  %d cajas con más de %d líneas: la sobrante se sale de la caja, hay que acortarlas:'
                  % (len(self.largas), LINEAS_CAJA))
            for o, n in self.largas:
                print('     0x%x (%d líneas)' % (o, n))
        if self.anchas:
            print('  líneas más anchas de %d px (una palabra sola no se puede cortar): %s'
                  % (maximo, ' '.join('0x%x' % o for o in self.anchas)))


def _repartir(regs, hechas, medir, maximo, espacio, inf):
    """Reparte el texto de cada caja traducida en lineas de como mucho `maximo` px: crea registros
    0xcc nuevos si hacen falta mas lineas y quita los que sobran. Devuelve la lista nueva."""
    quitar, insertar = set(), {}
    inf.ajustadas = 0
    for caja in cajas(regs):
        traducidas = [regs[k].inicio_texto in hechas for k in caja]
        if not any(traducidas):
            continue
        if not all(traducidas):
            # con alguna linea aun en japones no se junta nada: cada linea se queda en su registro
            inf.mezcladas.append(regs[caja[0]].inicio_texto)
            continue
        if any(regs[k].opcode not in TEXTO_CAJA for k in caja):
            inf.especiales.append(regs[caja[0]].inicio_texto)
            continue
        lineas = ajustar_caja([regs[k].texto for k in caja], medir, maximo, espacio)
        inf.ajustadas += 1
        if len(lineas) > LINEAS_CAJA:
            inf.largas.append((regs[caja[0]].inicio_texto, len(lineas)))
        if any(medir(t) > maximo for t in lineas):
            inf.anchas.append(regs[caja[0]].inicio_texto)
        for j, k in enumerate(caja):
            if j < len(lineas):
                regs[k].texto = lineas[j]
            else:
                quitar.add(k)              # siempre un 0xcc: la primera linea nunca sobra
        if len(lineas) > len(caja):
            insertar[caja[-1]] = [Registro(-1, -1, CAB_LINEA, t, 1) for t in lineas[len(caja):]]
    nuevos = []
    for k, r in enumerate(regs):
        if k not in quitar:
            nuevos.append(r)
        nuevos.extend(insertar.get(k, []))
    return nuevos


def story_traducir(datos, lineas, tabla, modo='reconstruir', medir=None, maximo=ANCHO_CAJA, prueba=0):
    """Inserta una traduccion en un guion (cualquiera de 01_Story.dat ... 12_Story.dat).
      datos   bytes del xx_Story.dat ORIGINAL
      lineas  {inicio_texto: texto} (story_txt_leer)
      tabla   caracteres nuevos (tabla_caracteres_leer); {} = fuente original: quita tildes y ñ
      modo    'sitio': cada linea en el hueco de la original; si no cabe, se queda en japones
              (cortarla podria partir un caracter de 2 bytes).
              'reconstruir': el fichero se rehace y caben todas.
      medir   medidor(Fuente): en modo reconstruir reparte el texto de cada caja en lineas de como
              mucho `maximo` px. None = no repartir.
      prueba  si > 0, solo las N primeras lineas traducidas
    -> (bytes nuevos, Informe)"""
    etiquetas, regs = story_leer(datos)
    por_inicio = {r.inicio_texto: r for r in regs if r.tiene_texto()}
    inf = Informe(modo, tabla)
    for off in sorted(lineas):
        r = por_inicio.get(off)
        if r is None:
            continue
        nuevo, malos = codificar(preparar(lineas[off], tabla), tabla)
        if nuevo == r.texto:
            inf.sin_traducir += 1           # la linea sigue igual que el original (japones)
            continue
        if prueba and len(inf.insertadas) + len(inf.nocabe) >= prueba:
            continue
        for c in malos:
            inf.raros[c] = inf.raros.get(c, 0) + 1
        hueco = r.fin - r.inicio_texto
        if modo == 'sitio' and len(nuevo) > hueco:
            inf.nocabe.append((len(nuevo) - hueco, off, lineas[off]))
            continue
        r.texto = nuevo
        inf.insertadas.append((off, lineas[off]))
    hechas = {off for off, _ in inf.insertadas}

    if modo == 'reconstruir':
        if medir is not None:
            regs = _repartir(regs, hechas, medir, maximo, tabla.get(' ', '　'.encode('cp932')), inf)
        return story_escribir(etiquetas, regs), inf
    if modo != 'sitio':
        raise ValueError('modo desconocido: %s' % modo)
    out = bytearray(datos)
    for r in regs:
        if r.inicio_texto in hechas:
            hueco = r.fin - r.inicio_texto
            # relleno: 0x00 en el fichero (0xFF descifrado), como hace el propio juego.
            # NUNCA 0xFF en el fichero: es el inicio de un registro.
            out[r.inicio_texto:r.fin] = bytes(b ^ 0xFF for b in r.texto) + b'\x00' * (hueco - len(r.texto))
    return bytes(out), inf
