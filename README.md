# 🎮 Kamigami no Asobi PSP – Traducción al Español 🇪🇸
<img src="https://entresabanasyalmohadas.com/wp-content/uploads/2014/06/aso.gif" width="100%"/>

![Estado](https://img.shields.io/badge/Estado-Traducción%20En%20progreso-yellow)
![Idioma](https://img.shields.io/badge/Idioma-Japonés%20→%20Español-red)
![Plataforma](https://img.shields.io/badge/Plataforma-PSP-blue)
![Python](https://img.shields.io/badge/Script-Python-darkblue)
![Licencia](https://img.shields.io/badge/Licencia-FanProject%20💖-lightgrey)
![Owzi](https://img.shields.io/badge/Autora-Owzi%20-pink)

---

## 🌸 Acerca del juego

**Kamigami no Asobi** es un juego de aventuras y romance en PSP donde conocerás a diversos dioses de distintas mitologías.  
Originalmente lanzado únicamente en japonés, este proyecto permite disfrutar la historia en español, manteniendo la esencia del juego.  

---

## 🛠️ Objetivo del proyecto

- Traducir todos los textos del juego del japonés al español.  
- Mantener la integridad de los archivos originales del juego.  
- Facilitar que otros fans puedan jugar sin necesidad de conocer japonés.  

---

## 📂 Estructura del repositorio

El proyecto está organizado por sistemas del juego y módulos de trabajo:

- `/Dialogos` → Sistema principal de extracción, edición y recompilación de los diálogos (`DATA01.DAT` … `DATA12.DAT`) y selectores.
  - `guion.py` → exportar / importar el texto de los 12 capítulos
  - `Guion/` → los TXT que se traducen (`01_Story_esp.txt` … `12_Story_esp.txt`)
  - Conversión `.dat ↔ .txt`
  - Pruebas de formato japonés
  - Repack del contenedor DATA01
  - Archivos originales y pruebas separadas

- `/Start` → Sistema completo de extracción y repack de `START.DAT`.
  - Análisis de fuentes (`.fnt`, `.ftd`, `.txp`)
  - Conversión de fuentes a PNG
  - Tablas Shift-JIS (`jis2ucs.bin`, `ucs2jis.bin`)
  - Sistema de pruebas sin modificar originales

- `/System` → Análisis y extracción de `SYSTEM.DAT`.
  - Extracción del contenedor principal
  - Análisis del archivo comprimido `start.lzs`
  - Scripts para inspección de estructura LZS
  - Carpeta de originales intactos

- `kamigami.py` → Librería común que usan los scripts (formatos NISPACK, TXP, fuente y guion).
- `parche_eboot.py` → Espaciado proporcional en el diálogo (parche del EBOOT descifrado).
- `iso_parche.py` → Mete los ficheros modificados en una **copia** de la ISO.
- `salida/` → Lo que generan los scripts (no se sube al repo).

- `fnt(sin_comprobar).py` → Script experimental relacionado con fuentes

- `/README.md` → Documento principal del proyecto

---

### 📦 Tipos de archivos del juego

**DAT / DID**  
Archivos de datos del juego que contienen diálogos, estructura narrativa y selectores.

**TXP / TX2**  
Archivos gráficos (texturas, ventanas, iconos, fuentes gráficas).

**FNT / FTD**  
Definición estructural de fuentes del juego.

**LZS**  
Archivos comprimidos internos (ej: `start.lzs` dentro de `SYSTEM.DAT`).

**BIN (jis2ucs / ucs2jis)**  
Tablas de conversión de caracteres (Shift-JIS ↔ UCS).

**Scripts (Python)**  
Herramientas propias para:
- Extraer contenedores
- Convertir texto
- Reempaquetar DAT
- Analizar estructuras internas 

---

## 📈 Actualizaciones y progreso de la traducción

**Estado actual:** Extracción de archivos y prueba de modificación completada ✅  

- ✅ Archivos de diálogo extraídos (`DATA01.dat` y otros)  
- ✅ Modificación de los archivos posible  
- ✅ El juego acepta y corre los archivos editados  
- ✅ Caracteres españoles (`á é í ó ú ñ ¿ ¡ ü`) añadidos a la fuente sin reemplazar ninguno, y
  espaciado proporcional en el diálogo (probado en PPSSPP)
- 🧪 Reconstrucción de los guiones: las líneas traducidas pueden ser más largas que las japonesas
  y se reparten solas en la caja de diálogo (probado en el juego con el capítulo 01; los 12
  capítulos tienen el mismo formato y ya están exportados a TXT para traducir)
- ⚠️ Pendiente: el historial, los menús, las opciones y los nombres siguen con 16 px fijos por
  letra (en el historial las letras se ven separadas)

---

## ✍️ Para quien traduce

Se traducen los TXT de `Dialogos/Guion/`, uno por capítulo (`01_Story_esp.txt` … `12_Story_esp.txt`):
una línea por cada línea del juego, `Offset 0x...: texto`, y una línea en blanco entre cajas de
diálogo. **No cambies el `Offset`**, solo el texto.

- Escribe normal: `á é í ó ú ñ ü ¿ ¡` y la puntuación española `. , ... ! ?`. No dejes `。 、 ……`
  del japonés: se ven como signos japoneses.
- `a' e' i' o' u' n'` también valen (se convierten en `á é í ó ú ñ`).
- `㌻` al principio de una línea es una sangría del juego (líneas que siguen un `「diálogo`): déjalo.
- La longitud da igual: el texto de cada caja se reparte solo en líneas. Pero una caja muestra
  **3 líneas**; si sale más largo, la sobrante se sale por abajo. El script lo avisa:
  ```bash
  python Dialogos/guion.py importar --solo-informe        # todos los capítulos con algo traducido
  python Dialogos/guion.py importar 04 --solo-informe     # solo el 04
  ```
- Traduce cada caja entera (lo que hay entre dos líneas en blanco): si una caja mezcla líneas
  traducidas y en japonés, no se reparte.
- Cuánto falta: `python Dialogos/guion.py estado`.

---

## ⚙️ Generar la ISO traducida

Desde la raíz del repo, con Python 3, `numpy` y `pillow` (`pip install numpy pillow`):

```bash
# 1. Fuente con los caracteres nuevos -> salida/START.DAT y Start/tabla_caracteres.json
python Start/anadir_caracteres.py

# 2. Textos traducidos -> salida/DATA01.DAT ... DATA12.DAT (solo los capítulos con algo traducido;
#    cada guion se reconstruye: las líneas pueden medir lo que haga falta)
python Dialogos/guion.py importar

# 3. EBOOT con espaciado proporcional (a partir del volcado DESCIFRADO de PPSSPP, ver abajo)
python parche_eboot.py --eboot ".../PSP/SYSTEM/DUMP/NPJH50809_EBOOT.BIN" --salida salida/EBOOT.BIN

# 4. ISO: copia la original y le pone START.DAT, EBOOT.BIN y los DATAxx.DAT de salida/
#    (la original no se toca)
python Dialogos/guion.py iso --iso "Kamigami no Asobi (Japan) (v1.01).iso" --salida "Kamigami ES.iso"
```

`python Dialogos/guion.py exportar` crea los TXT de los capítulos que falten (en japonés), y
`exportar --fusionar` completa los que ya existen sin perder lo traducido. Los pasos sueltos de
antes (`txt_a_dat_v2.py`, `repack.py`, `iso_parche.py`) siguen funcionando.

**EBOOT descifrado**: el `EBOOT.BIN` de la ISO está cifrado. En PPSSPP: *Ajustes → Herramientas →
Herramientas de desarrollador → "Volcar EBOOT.BIN descifrado al arrancar el juego"*; al arrancar el
juego aparece en `Documents/PPSSPP/PSP/SYSTEM/DUMP/NPJH50809_EBOOT.BIN`. No se sube al repo.

> ⚠️ Un EBOOT descifrado funciona en PPSSPP y en PSP con CFW, no en una PSP sin modificar.

### Qué hace el parche del EBOOT

El diálogo se maqueta letra a letra en `0x79cd8`, que avanzaba siempre `16 px` (`0x86998`). Se
cambia por `0x86910(código, tamaño, 0)`, que ya existe en el juego y mide la letra con `fontA.ftd`:
`(18 - izq - der) * 16/18 px`. Son 4 instrucciones. El script busca la secuencia original (debe
salir una vez) y comprueba la función destino: con otra versión del juego se para.

### Barra de progreso aproximada de la traducción

| Tarea | Progreso |
|-------|---------|
| ✅ Extracción de archivos | ██████████ 100% |
| ✅ Modificación de archivos | ██████████ 100% |
| 📝 Soporte de caracteres españoles | ████░░░░░░ 40% |
| ⚠️ Traducción de diálogos | ░░░░░░░░░░ 0% |
| ⚠️ Pruebas y correcciones | ░░░░░░░░░░ 0% |

> Esta barra se irá actualizando a medida que avancemos con la traducción y la adaptación completa del juego.

---

<img src="https://entresabanasyalmohadas.com/wp-content/uploads/2014/06/asobi.gif" width="100%"/>
