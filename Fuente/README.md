# 🔤 Carpeta Fuente – Caracteres españoles y espaciado proporcional

El juego no trae `á é í ó ú ñ ¿ ¡` y el diálogo da **16 px fijos a cada letra**, así que el texto
en español salía sin tildes y muy separado. Con estas herramientas:

- se **añaden** letras nuevas a la fuente **sin reemplazar ninguna** (se usan códigos Shift-JIS
  que el juego no usa y celdas vacías de la textura);
- el diálogo pasa a tener **espaciado proporcional** (`i` estrecha, `m` ancha), con un parche de
  4 instrucciones en el EBOOT.

✅ Probado en PPSSPP: tildes, `ñ`, `¿¡`, mayúsculas acentuadas y espaciado correctos en el diálogo.

---

## ⚙️ Flujo de trabajo

Desde la raíz del repo. Necesitas Python 3 con `numpy` y `pillow` (`pip install numpy pillow`).

```bash
# 1. Fuente: genera Fuente/salida/START.DAT y Fuente/tabla_caracteres.json
python Fuente/anadir_caracteres.py

# 2. Texto: inserta el TXT traducido usando la tabla (ya pone á é ñ ¿ ...)
cd Dialogos/Ficheros_DATA01_Story
python txt_a_dat_v2.py --txt Esp/01_Story_esp.txt --out ../Extraer_y_Repaquetar_DATA01/Pruebas/01_Story.dat
cd ../..

# 3. DATA01.DAT con el 01_Story.dat nuevo
python Dialogos/Extraer_y_Repaquetar_DATA01/repack.py --salida Fuente/salida/DATA01.DAT

# 4. EBOOT: volcado DESCIFRADO de PPSSPP (ver abajo) -> EBOOT con espaciado proporcional
python Fuente/parche_eboot.py --eboot ".../PSP/SYSTEM/DUMP/NPJH50809_EBOOT.BIN" --salida Fuente/salida/EBOOT.BIN

# 5. ISO: copia la original y sustituye los ficheros (la original no se toca)
python Fuente/iso_parche.py --iso "Kamigami no Asobi (Japan) (v1.01).iso" --salida "Kamigami ES.iso" \
    --poner PSP_GAME/USRDIR/START.DAT  Fuente/salida/START.DAT \
    --poner PSP_GAME/USRDIR/DATA01.DAT Fuente/salida/DATA01.DAT \
    --poner PSP_GAME/SYSDIR/EBOOT.BIN  Fuente/salida/EBOOT.BIN
```

**EBOOT descifrado**: el `EBOOT.BIN` de la ISO está cifrado. En PPSSPP:
*Ajustes → Herramientas → Herramientas de desarrollador → "Volcar EBOOT.BIN descifrado al
arrancar el juego"*, arranca el juego una vez y aparece en
`Documents/PPSSPP/PSP/SYSTEM/DUMP/NPJH50809_EBOOT.BIN`. No se sube al repo.

> ⚠️ Un EBOOT descifrado funciona en PPSSPP y en PSP con CFW, no en una PSP sin modificar.

Todo lo generado va a `Fuente/salida/`, que está en `.gitignore`.

---

## 📜 Scripts

| Script | Qué hace |
|---|---|
| `kamifont.py` | Librería: leer/escribir `NISPACK`, `TXP` 4bpp, `fontA.fnt`/`.ftd`, y las operaciones de fuente. La usan todos los demás. |
| `anadir_caracteres.py` | Añade caracteres a la fuente. Opciones: `--caracteres`, `--espacio` (px del espacio estrecho), `--separacion` (px entre letras), `--vista` (PNG de las páginas). |
| `parche_eboot.py` | Espaciado proporcional en el diálogo. Busca la secuencia original, no escribe en direcciones a ciegas. Si ya está parcheado, no hace nada. |
| `iso_parche.py` | Sustituye ficheros en una copia de la ISO: en su sitio si caben; si no, al final de la ISO. |
| `tabla_caracteres.json` | Carácter → código nuevo. **Se sube al repo**: si se añaden letras más adelante, las que ya tienen código lo conservan y el texto ya insertado sigue valiendo. |

Scripts que ya existían y se han corregido:

| Script | Fallo | Arreglo |
|---|---|---|
| `Dialogos/.../txt_a_dat_v2.py` | Rellenaba el hueco con `0xFF`, que el juego toma como inicio de registro: salía basura y desaparecían líneas. El modo `half` (ASCII de 1 byte) no se ve en el juego. | Relleno `0x00`. Usa `tabla_caracteres.json`. `a' n'` → `á ñ`. Avisa de caracteres que la fuente no tiene. |
| `Start/repack.py`, `Dialogos/.../repack.py` | Ordenaban alfabéticamente y escribían un CRC32 en el tercer campo; el original no hace ninguna de las dos cosas. | Toman orden y tercer campo del contenedor original. Sin cambios, el resultado es idéntico byte a byte. |
| `Start/nispack.py`, `Dialogos/.../nispack.py` | Avisaban "CRC mismatch" en todos los ficheros. | El tercer campo no es un CRC32 (no coincide en ninguno de los 78 ficheros): se quita el aviso. |
| `Start/Fonts_en_png/png_a_txp.py` | Buscaba el color más cercano por RGB, pero la paleta de las fuentes es toda blanca: se perdía el suavizado. | Si la paleta tiene un solo color, compara por alfa. |
| `Start/ftd_ajustar_ancho.py` | Indexaba el `.ftd` por celda de la imagen, pero va por código: tocaba entradas que no se usan. | Trabaja por caracteres (`--caracteres "il!"`). |

> ⚠️ `Start/Start_extraido_original/` ya no es el original: tiene 18 `FontA*.txp` modificados.
> Para extraer limpio, usa `Start/Original/START.DAT`.

---

## 🧩 Formatos

### NISPACK (`START.DAT`, `DATA01.DAT`, ...)
- Cabecera: `"NISPACK\0"`, `u32 0`, `u32 número de ficheros`.
- Entradas de 44 bytes: `nombre[32]`, `u32 offset`, `u32 tamaño`, `u32 campo3` (no es un CRC32; se conserva).
- Datos alineados a `0x800`, **sin relleno tras el último**. El orden no es alfabético.

### `fontA.fnt` / `fontA.ftd`
- Cabecera `u32 = 11615` y luego **11614 entradas de 2 bytes, una por código**:
  - ASCII `b` (`0x21`-`0x7E`) → entrada `b - 0x21`
  - Shift-JIS `s1 s2` → `94 + L*192 + (s2 - 0x40)`, con `L = s1-0x81` (si `s1 < 0xA0`) o `s1-0xE0+31`
- `.fnt`: `u16` número de glifo (0 = sin glifo). Glifo `g` → página `g >> 8`, celda `g & 255`
  en una rejilla de 16×16 celdas de 18 px.
- `.ftd`: `u8` margen izquierdo, `u8` margen derecho dentro de la celda.
- Tres grupos con numeración de glifos propia:

| Grupo | Códigos | Páginas |
|---|---|---|
| 0 | ASCII y `0x81`-`0x87` (signos, latinas, kana) | `FontA000`-`002` |
| 1 | kanji nivel 1 (`0x889F`-`0x9872`) | `FontA100`-`111` |
| 2 | kanji nivel 2 (`0x989F`-) | `FontA200`-`202` |

### `TXP` (fuentes)
- 16 bytes de cabecera (`u16` ancho, `u16` alto, ...), paleta de 16 colores RGBA (blanco con
  16 niveles de alfa) y píxeles 4bpp en `0x50` con el *swizzle* de PSP (bloques de 16 bytes × 8 filas).
- El juego lee el alto de la cabecera, así que una página puede crecer.

### Texto de `01_Story.dat`
- Shift-JIS con XOR `0xFF`. Cada registro empieza por `0xFF` en el fichero.
- El hueco que sobra en una línea se rellena con `0x00` en el fichero, **nunca** con `0xFF`.
- El motor lee el texto **de 2 en 2 bytes**: todo tiene que ir en códigos de 2 bytes.

---

## 🔧 Qué sigue fijo y por qué

Casi todo se calcula a partir de los ficheros originales:
- los **códigos libres** son los que no tienen glifo en las filas `0x85`-`0x86`;
- las **celdas libres** son las vacías y no usadas;
- la **ampliación de la textura** es la justa;
- los **márgenes** se miden en los píxeles;
- la **posición del parche** del EBOOT se busca por su secuencia de instrucciones.

Lo que no se puede calcular es esto:

| Qué | Dónde | Por qué |
|---|---|---|
| 3 / 12 / 3 páginas por grupo | EBOOT | El juego tiene fijo cuántas carga. No se pueden añadir páginas, solo ampliar la última del grupo 0 hasta 16 filas (288 px): **caben 33 caracteres nuevos más** después de los 17 actuales. |
| Altura de página múltiplo de 8 | swizzle PSP | Por eso la página crece de 4 en 4 filas de celdas (de 216 a 288 px). |
| Columna 0 de la textura | filtrado PSP | Un glifo ahí se ve con una rayita delante: no se usa para letras latinas. |
| Direcciones `0x86998` / `0x86910` | `parche_eboot.py` | Son las funciones del juego v1.01. El script comprueba la secuencia y la firma de la función antes de tocar nada; con otra versión se para. |
| Dibujo de las letras nuevas | `anadir_caracteres.py` | Se componen con piezas de la fuente original (`ａ` + `´`, `？` girado...). Para letras que no estén en esa lista habría que generar la fuente desde un `.ttf` (pendiente). |
| `separacion = 2`, `espacio = 6` px | opciones | Valores probados; se cambian por línea de comandos. |

---

## 📌 Pendiente

- **Menús, opciones y nombres** siguen con 16 px por letra: usan otras rutinas (`0x86910` con
  modo 1 en `0x6d678` y `0x713fc`). Se pueden parchear igual.
- **Longitud de las líneas**: las líneas traducidas tienen que caber en el hueco de la original
  (43 líneas de `01_Story_esp.txt` no caben). Hace falta reconstruir los registros y la tabla de
  etiquetas del principio del fichero.
- Generar la fuente desde un `.ttf`, como en DAL.
- El espacio japonés `　` (`81 40`) siempre mide 16 px: por eso existe el espacio estrecho.
