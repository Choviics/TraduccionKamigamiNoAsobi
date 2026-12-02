# 💬 Carpeta Dialogos – Sistema de extracción y conversión 📂
<img src="https://c.tenor.com/AqbFEjoxOPYAAAAd/tenor.gif" width="100%"/>

![Sección](https://img.shields.io/badge/Sección-Diálogos-purple)
![Formato](https://img.shields.io/badge/Formato-DAT%20%7C%20DID-orange)
![Encoding](https://img.shields.io/badge/Encoding-Shift--JIS-red)
![Scripts](https://img.shields.io/badge/Scripts-Python-darkblue)
![Proyecto](https://img.shields.io/badge/Kamigami%20no%20Asobi-PSP-blue)

---

## 🌸 ¿Qué es esta carpeta?

La carpeta **Dialogos** contiene:

- 📦 Sistema de extracción y repack de `DATA01.dat`
- 🏷️ Sistema de trabajo para `TITLE01.dat`
- 🔄 Conversión `.dat ↔ .txt`
- 🧪 Pruebas de formato japonés (Shift-JIS)
- 🇪🇸 Adaptaciones al español

Los archivos originales del juego se encuentran en:
`KamigamiNoAsobi\PSP_GAME\USRDIR`

Dentro de esa ruta están:

- `DATA01.dat` hasta `DATA12.dat`
- `TITLE01.dat` hasta `TITLE11.dat`

Cada `DATAnn.DAT` lleva el guion de un capítulo, `nn_Story.dat` (más `nn_Story.did`,
`nn_Keyword.dat` y, a partir del 03, una animación `anm06xx.dat`). Los 12 guiones tienen el
mismo formato (ver "Formato de `01_Story.dat`" más abajo).

---

# 🗣️ guion.py y Guion/ (los 12 capítulos)

La forma recomendada de trabajar. Lee los `DATAnn.DAT` originales de `NoLabel/PSP_GAME/USRDIR`
y nunca los modifica.

- `Guion/nn_Story_esp.txt` → el TXT que se traduce, uno por capítulo. Una línea por línea del
  juego (`Offset 0x...: texto`) y una línea en blanco entre cajas de diálogo.
- `python Dialogos/guion.py exportar [nn ...]` → crea los TXT que falten, en japonés.
  Con `--fusionar` rehace los que ya existen conservando lo traducido (deja una copia `.bak`).
- `python Dialogos/guion.py estado` → líneas y cajas traducidas por capítulo.
- `python Dialogos/guion.py importar [nn ...]` → mete cada TXT en su `nn_Story.dat` (modo
  reconstruir, con el reparto en líneas de 368 px) y escribe `salida/DATAnn.DAT`. Sin `nn`, todos
  los capítulos con alguna línea traducida. `--solo-informe` solo avisa (cajas de más de 3 líneas,
  cajas a medio traducir, letras que no tiene la fuente). Admite las opciones de `txt_a_dat_v2.py`.
- `python Dialogos/guion.py iso --iso ORIGINAL.iso --salida NUEVA.iso` → copia la ISO y le pone
  `salida/START.DAT`, `salida/EBOOT.BIN` y todos los `salida/DATAnn.DAT`.

La lógica de inserción está en `kamigami.story_traducir`, la misma que usa `txt_a_dat_v2.py`.

Las cajas que empiezan con un registro de texto especial (`0x7dd`, `0xd5`, `0x74`, `0xc9`) se
insertan pero no se reparten en líneas: el informe las lista y hay que ajustar su longitud a mano.

---

# 📂 Estructura detallada

---

# 🗂️ Codigos_txt_a_dat_formato_japones

Carpeta estable que respeta el formato japonés original (Shift-JIS).

### Contiene:

- `01_Story.dat`  
  → Archivo DAT original.

- `01_Story_esp.txt`  
  → TXT convertido desde el DAT y editado con contenido en español.

- `dat_a_txt_con_formato.py`  
  → Convierte el DAT a TXT verificando que el formato interno se mantenga correcto.

- `txt_a_dat_esp_formato.py`  
  → Convierte el TXT a DAT transformando caracteres ASCII a JIS para que el juego los acepte.

>📌 Esta es la versión más segura cuando queremos mantener compatibilidad con el motor del juego.

---

# 🧪 Codigos_txt_a_dat_prueba_formato

Carpeta de pruebas y experimentación.

### Contiene:

- `01_Story.dat` → DAT original  
- `01_Story_esp.txt` → TXT editado en español  

### Scripts:

- `dat_a_txt_con_formato.py`  
  → Convierte a TXT comprobando formato JIS.

- `dat_a_txt_sin_formato.py`  
  → Convierte a TXT sin comprobar que se respete el formato JIS.

- `txt_a_dat_esp.py`  
  → Convierte TXT a DAT conservando el formato de caracteres en español.

>📌 Aquí se prueban comportamientos distintos del encoding y validación.

---

# 📦 Extraer_y_Repaquetar_DATA01

Sistema completo para extraer y reconstruir `DATA01.dat`.

---

## 📜 Scripts principales

- `nispack.bms`  
  → Script para QuickBMS que extrae archivos del DAT.

- `nispack.py`  
  → Versión en Python para no depender de QuickBMS.

- `repack.py`  
  → Script para reconstruir `DATA01.dat` y volver a insertarlo en el juego.  
  Toma el orden y el tercer campo del `DATA01.DAT` original (antes los cambiaba).

---

## 📂 Archivos_originales_DAT01

`DATA01.dat` contiene 3 archivos principales:

- `01_Story.dat`
- `01_Keyword.dat`
- `01_Story.did`

Aquí están los originales sin modificar para referencia segura.

---

## 📂 Pruebas

Carpeta de trabajo.

Aquí:

- Se copian los archivos originales.
- Se reemplaza el `01_Story.dat` editado.
- Se usa `repack.py` para generar un nuevo `DATA01.dat`.
- Ese archivo se prueba dentro del juego.

>⚠️ Nunca se modifican los originales directamente.

---

# 📖 Ficheros_DATA01_Story

Zona aislada para trabajar únicamente con `01_Story`.

Se duplicaron los archivos aquí para no tocar los de otras carpetas.

### Contiene:

- `01_Story.dat` → Copia del original  
- `01_Story_esp.txt` → Copia del archivo traducido  
- `dat_a_txt.py` → Saca el texto a TXT registro a registro. La versión anterior perdía 384
  líneas (las que empiezan por la sangría `㌻`). Con `--fusionar ../Guion/01_Story_esp.txt` genera un TXT
  completo que conserva lo ya traducido y añade en japonés las líneas que faltaban.  
- `txt_a_dat.py` → Conversión rápida sin modificar formato  
- `txt_a_dat_v2.py` → Inserción de un solo guion (para los 12 a la vez, `guion.py`). Escribe `á é í ó ú ñ ¿ ¡` con los códigos de
  `Start/tabla_caracteres.json`. Dos modos:
  - `--modo sitio`: cada línea en el hueco de la japonesa; si no cabe, se queda en japonés.
  - `--modo reconstruir`: reconstruye el fichero, así que caben todas, y reparte el texto de cada
    caja en líneas de como mucho 368 px (`--ancho`).  

---

## 📂 Subcarpetas

### 🔹 Original

- `01_Story.dat` → Archivo original
- `01_Story.txt` → Archivo original convertido a TXT

---

### 🔹 Esp

- El TXT que se traduce se ha movido a `Dialogos/Guion/01_Story_esp.txt`, junto con los de los
  demás capítulos.

---

# 🏷️ Ficheros_Title_Selecters

Trabajo específico sobre los archivos de selección de título (`TITLE01.dat`).

---

## Contiene:

- `01_Selecter_prueba.txt`
- `dat_a_txt.py`
- `txt_a_dat.py`

Scripts usados para pruebas rápidas sin alterar formato complejo.

---

## 📂 Subcarpetas

### 🔹 Original

- `01_Selecter.dat`
- `01_Selecter.txt`

---

### 🔹 Eng

- `01_Selecter_eng.txt`  
  → Archivo traducido al inglés para pruebas.

---

### 🔹 Esp

- `01_Selecter_esp.txt`  
  → Archivo traducido al español.

---

# ⚙️ Flujo de trabajo general

1️⃣ Extraer `DATA01.dat`  
2️⃣ Convertir `01_Story.dat → TXT`  
3️⃣ Traducir TXT  
4️⃣ Convertir `TXT → DAT`  
5️⃣ Reemplazar en carpeta `Pruebas`  
6️⃣ Repackear  
7️⃣ Probar en PSP / emulador  

---

# 📜 Formato de `01_Story.dat`

- **Cabecera**: `u32` inicio del guion (`8 + 8*n`), `u32 n` y `n` pares `(u32 id de etiqueta,
  u32 posición)`. Las etiquetas apuntan a registros `0x0001`.
- **Registros**, uno tras otro y alineados a 4 bytes:
  `ff`, `u8 LL`, `u16 opcode`, `u16 tamaño del registro ANTERIOR` (0 al empezar etiqueta), `u16 LL`...
  La cabecera ocupa `LL` redondeado a 4.
- **Texto**: detrás de la cabecera, Shift-JIS con XOR `0xFF`, rellenado con `0x00` (en el fichero)
  hasta múltiplo de 4. Nunca `0xFF`: marca el inicio de un registro.
  - `0x7de` primera línea de una caja, `0xcc` líneas siguientes, `0x38d` línea con nombre,
    `0x7dd` con palabra clave (en su cabecera), `0xd5`, `0x74` otros.
  - `0xcc` con `01 03` y sin texto: fin de la caja (esperar al botón).
  - `87 6e` (`㌻`) al principio: sangría de las líneas que siguen un `「diálogo`, 8 px.
- Los saltos del guion van por **id de etiqueta**, no por posición: para alargar un texto basta con
  recalcular el campo "anterior" de cada registro y la tabla de etiquetas (`txt_a_dat_v2.py --modo
  reconstruir`). Sin cambios, la reconstrucción da el fichero idéntico byte a byte.
- Una caja tiene normalmente de 1 a 3 líneas (hay alguna de 4 y 5) y la línea más larga del
  original mide 368 px (23 caracteres).

---

# ⚠️ Consideraciones técnicas importantes

- El juego usa **Shift-JIS**
- No trae caracteres españoles: se añaden con `Start/anadir_caracteres.py`
- El texto se lee de 2 en 2 bytes: el ASCII de 1 byte no se ve
- El hueco sobrante de una línea se rellena con `0x00` en el fichero, nunca con `0xFF`
- Es obligatorio respetar:
  - Longitud de bloques
  - Offsets
  - Bytes de control
  - Estructura interna

>Un error de bytes puede romper completamente el archivo.

---

# 💖 Nota para colaboradores

- No modificar archivos originales
- Trabajar siempre sobre copias
- Documentar cambios en scripts
- Indicar qué versión de conversión se está usando
- No borrar scripts de prueba sin revisar

>Esta carpeta mezcla versión estable + experimentación.

---

<img src="https://i.pinimg.com/originals/73/43/1a/73431a4309666bb54bb834846b3340ed.gif" width="100%"/>