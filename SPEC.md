# Spec: `oficio-stitch`, unión automática de escaneos de hojas oficio

## Problem Statement

Tengo un escáner HP Laser MFP 135w cuyo cristal mide aproximadamente 215.4 × 296.7 mm, más corto que una hoja oficio (216 × 330 mm). Para digitalizar documentos oficio escaneo cada hoja en dos pasadas: primero la parte superior y luego la hoja girada 180° para capturar la parte inferior. El resultado es un PDF con el doble de páginas, cada una con una porción parcial e incluso al revés. Unir esas mitades a mano en un editor es lento y la alineación queda imprecisa, con texto duplicado o cortado en la costura.

Además, los PDFs que genera HP Smart traen metadatos de resolución incorrectos (declaran 96 dpi o tamaños de página falsos), el papel sale con tono gris y los archivos pesan más de lo necesario.

## Solution

Una herramienta de línea de comandos, `oficio-stitch`, que recibe el PDF con los pares de escaneos y produce un PDF con la mitad de páginas, cada una con la hoja oficio completa a tamaño exacto de 216 × 330 mm, lista para imprimir a escala 1:1.

La herramienta alinea automáticamente cada par midiendo el traslape real (traslación y rotación pequeña) a partir de un desplazamiento inicial conocido. Une sin costura visible, limpia el fondo del papel y decide si la hoja va a color o en gris. Por consola informa cada hoja: el desplazamiento usado, si se aceptó la medición y las advertencias. Un comando opcional `calibrate` ajusta el desplazamiento de referencia a partir de escaneos reales.

## User Stories

1. Como usuario, quiero ejecutar `oficio-stitch entrada.pdf` y obtener `entrada_unido.pdf` en la misma carpeta, para no tener que pensar en rutas de salida.
2. Como usuario, quiero indicar una ruta de salida con `-o salida.pdf`, para guardar el resultado donde yo decida.
3. Como usuario, quiero que las páginas 1–2 formen la hoja 1, las 3–4 la hoja 2, y así sucesivamente, para escanear siempre con la misma rutina.
4. Como usuario, quiero que la segunda pasada de cada par se gire 180° automáticamente, para no tener que rotarla en HP Smart.
5. Como usuario, quiero que cada hoja de salida mida exactamente 216 × 330 mm, para imprimirla a escala 1:1 en papel oficio.
6. Como usuario, quiero que el contenido quede anclado arriba a la izquierda y que el sobrante se rellene de blanco, para que la página conserve proporciones reales.
7. Como usuario, quiero que la herramienta mida el desplazamiento real entre las dos pasadas, para que el texto en la costura no se duplique ni se corte.
8. Como usuario, quiero que se corrija la rotación pequeña al colocar la hoja a mano, para que las líneas de texto coincidan a lo ancho de la hoja.
9. Como usuario, quiero que, si la medición no es confiable (hoja casi en blanco, poco traslape útil), se use el desplazamiento de referencia y se me advierta, para obtener un resultado razonable en lugar de uno distorsionado.
10. Como usuario, quiero que las hojas que usaron el valor de referencia aparezcan en un resumen final, para revisarlas a ojo.
11. Como usuario, quiero que la costura caiga en la fila con menos tinta cerca del centro del traslape, para que no atraviese una línea de texto.
12. Como usuario, quiero poder activar una mezcla en degradado con `--blend`, para casos con fotos o fondos continuos donde una costura dura se notaría.
13. Como usuario, quiero que el fondo del papel quede blanco parejo por defecto, sin sombras ni tono gris, para que el documento se vea limpio y pese menos.
14. Como usuario, quiero desactivar la limpieza con `--no-clean`, para conservar el escaneo tal cual cuando haga falta.
15. Como usuario, quiero que la limpieza no destruya firmas ni sellos, para que el documento siga siendo válido visualmente.
16. Como usuario, quiero que la herramienta detecte si la hoja tiene color real (tinta azul, sellos) y, si no, la guarde en gris, para ahorrar espacio sin perder información.
17. Como usuario, quiero forzar el modo con `--gray` o `--color`, para anular la detección automática.
18. Como usuario, quiero que el dpi se deduzca del tamaño en píxeles y no de los metadatos, porque HP Smart declara valores incorrectos.
19. Como usuario, quiero que funcione igual con escaneos de 200 y 300 dpi, para elegir el balance entre calidad y tamaño.
20. Como usuario, quiero una advertencia si el dpi deducido no coincide con un valor estándar o si las páginas de un par difieren en tamaño, para detectar configuraciones erróneas del escáner.
21. Como usuario, quiero que las imágenes incrustadas se extraigan a resolución nativa, para no perder calidad por rasterizar.
22. Como usuario, quiero que el PDF de salida use JPEG con calidad configurable (por defecto 90), para controlar el tamaño del archivo.
23. Como usuario, quiero que un PDF con número impar de páginas aborte con un mensaje claro, para darme cuenta de que falta una pasada.
24. Como usuario, quiero la opción `--ignore-last` para procesar un PDF impar descartando la última página, para no tener que editarlo antes.
25. Como usuario, quiero que, si varias hojas consecutivas fallan la medición, el resumen sugiera que los pares podrían estar corridos, para detectar que me salté o dupliqué una pasada.
26. Como usuario, quiero que un fallo grave en una hoja no detenga el proceso, para obtener el resto del documento.
27. Como usuario, quiero que una hoja con error grave igualmente produzca una página con la unión de referencia, para que el PDF conserve el número y el orden de las hojas.
28. Como usuario, quiero que el código de salida sea distinto de cero si alguna hoja tuvo error, para poder detectarlo en scripts.
29. Como usuario, quiero que el archivo de salida se sobrescriba sin preguntar, porque es regenerable.
30. Como usuario, quiero `--debug` para guardar imágenes intermedias y una vista del traslape, para diagnosticar una mala unión.
31. Como usuario, quiero ejecutar `oficio-stitch calibrate escaneo.pdf` con cualquier PDF de pares, para que la herramienta mida el desplazamiento típico de mi escáner y lo guarde.
32. Como usuario, quiero que la calibración use la mediana de todos los pares válidos, para que un par malo no la contamine.
33. Como usuario, quiero que los desplazamientos se guarden en milímetros, para que la misma calibración sirva a cualquier dpi.
34. Como usuario, quiero que la configuración viva en `%APPDATA%\oficio-stitch\config.json` y se cree con valores por defecto si no existe, para usar la herramienta desde cualquier carpeta.
35. Como usuario, quiero `--config ruta` para usar otra configuración, para probar ajustes sin tocar la principal.
36. Como usuario, quiero que el tamaño de la hoja, el área del cristal, la tolerancia y los umbrales estén en la configuración, para adaptarla si cambio de escáner o de papel.
37. Como usuario, quiero que un PDF de 12 páginas se procese en menos de unos 30 segundos, para que sea más rápido que hacerlo a mano.
38. Como usuario, quiero instalar la herramienta con `uv tool install -e .` en Windows sin dependencias externas (sin Poppler ni Tesseract), para que la instalación sea trivial.

## Implementation Decisions

**Geometría (valores por defecto del config, todos en mm)**
- Hoja: 216 × 330 mm.
- Cristal: 215.4 × 296.7 mm, medido de los escaneos de prueba (2544 × 3504 px a 300 dpi).
- Desplazamiento de referencia: `dx = offset_x_mm` y `dy = (alto_hoja − alto_imagen_B) + offset_y_mm`. Los offsets iniciales son −1.0 mm y −3.5 mm, medidos con escaneos reales: el escáner no captura ~1.7 mm junto al borde del cristal y la hoja queda ~1 mm corrida.
- Tolerancia de corrección: 5 mm. Ángulo máximo: 1°.
- Todos los valores se convierten a píxeles según el dpi deducido. Ninguno va fijo en el código.

**Deducción de dpi**
- Se calcula como ancho en px ÷ ancho del cristal en pulgadas y se redondea al estándar más cercano (150/200/300/600). Se advierte si la desviación supera unos pocos por ciento.
- Los metadatos del PDF y del JPEG se ignoran: en las pruebas, un PDF de 200 dpi declaraba página de 11.3 in y JPEG de 96 dpi.

**Registro por par (método único, validado con los escaneos de prueba)**
1. Extraer la imagen incrustada de cada página a resolución nativa. Si no hay una imagen única por página, rasterizar al dpi de referencia.
2. Rotar B 180°.
3. Paso grueso: `matchTemplate` (correlación normalizada) de una franja central del traslape de B, buscada en A dentro de una ventana de ±tolerancia alrededor del desplazamiento de referencia.
4. Paso fino: ECC con modelo euclidiano (traslación + rotación, sin escala) sobre las imágenes invertidas y suavizadas con blur, con máscara al traslape e inicializado con el resultado grueso. ECC sola desde el valor de referencia no converge porque el error de ~40 px es demasiado para texto.
5. Validación: score grueso ≥ 0.5, correlación ECC ≥ 0.9, |ángulo| ≤ 1° y corrección respecto a la referencia ≤ tolerancia. Si algo falla, se usa la referencia sin rotación y se registra una advertencia. Los umbrales son configurables.
6. Resultados medidos en las pruebas: cc ≈ 0.998, ángulo de 0.03°–0.12°, corrección de unos 40 px en vertical y unos 10 px en horizontal a 300 dpi.

**Fusión**
- Lienzo con el tamaño de la hoja en px. A va en el origen; B se transforma con la matriz estimada.
- Costura dura por defecto: dentro de una banda centrada en el traslape se elige la fila con menos tinta. Con `--blend`, degradado lineal de unos 150 px centrado en esa fila.
- Relleno blanco fuera del contenido.

**Postproceso (después de unir; el registro siempre usa las imágenes originales)**
- Limpieza (`--clean`, activa por defecto): se estima el fondo (cierre morfológico o blur grande), se divide la imagen entre él y se aplica un ajuste de niveles (negros ≤ ~60 → 0, papel → 255). Sin binarización.
- Modo de color: se mide el croma de la hoja unida. Por debajo del umbral sale en gris, si no en color. `--gray` y `--color` lo fuerzan.

**Salida**
- PDF con una página por hoja, de exactamente 216 × 330 mm (según el config), con la imagen colocada a su dpi real y anclada arriba a la izquierda.
- JPEG con calidad configurable (90 por defecto). Se escribe con PyMuPDF.

**Módulos**
- `config`: carga y crea el config en `%APPDATA%\oficio-stitch\config.json` y fusiona con los valores por defecto. Expone un objeto de config tipado. Escribe los offsets que produce `calibrate`.
- `stitch`: interfaz pública principal `stitch_pdf(entrada, salida, config, opciones) → Informe`. El informe tiene una entrada por hoja con: estado (OK / RESPALDO / ERROR), dx, dy, ángulo, métricas de validación y advertencias. Internamente: extracción de imágenes, deducción de dpi, registro, fusión, postproceso y escritura.
- `calibrate`: `calibrate_pdf(entrada, config) → offsets medidos (mm)`. Reutiliza el registro de `stitch`, toma la mediana de los pares válidos y persiste el resultado.
- `cli`: capa delgada con argparse. Subcomando por defecto para unir y `calibrate`. Imprime el informe y el resumen final, y fija el código de salida.

**Manejo de errores**
- Número impar de páginas: aborta, salvo con `--ignore-last`.
- Una excepción en una hoja produce una página con la unión de referencia, marcada como ERROR. Si incluso eso falla, la hoja se omite y se reporta. El proceso continúa con las demás.
- Si al terminar hay alguna hoja en ERROR, el código de salida es ≠ 0. Las hojas en RESPALDO solo generan advertencia.
- Si hay dos o más hojas consecutivas en RESPALDO o ERROR, el resumen sugiere que los pares podrían estar corridos a partir de la primera.

**Proyecto**
- Python ≥ 3.11, gestionado con `uv`. `pyproject.toml` con el entry point `oficio-stitch`.
- Dependencias: `pymupdf`, `opencv-python`, `numpy`. `pillow` solo si hace falta.
- Repositorio git local.

## Testing Decisions

**Qué es una buena prueba aquí:** solo comportamiento externo a través de las interfaces públicas (`stitch_pdf`, `calibrate_pdf` y la CLI). Las pruebas verifican el PDF de salida (número de páginas, tamaño de página, contenido de la imagen) y el informe (estado, desplazamientos, advertencias), nunca funciones internas como la elección de la fila de costura o los pasos de ECC.

**Seams propuestos**
- Principal (casi todas las pruebas): `stitch_pdf`. Las pruebas sintéticas generan un PDF de entrada a partir de una imagen grande de "hoja": la cortan en dos pasadas con un desplazamiento y un ángulo conocidos, rotan la segunda 180°, la meten en un PDF, ejecutan `stitch_pdf` y comparan contra el original.
- `calibrate_pdf`, con el mismo generador sintético.
- CLI: pocas pruebas de humo (código de salida, nombre por defecto `_unido`, aborto con número impar, `--ignore-last`).

**Casos**
- Unión sintética con el desplazamiento de referencia exacto: error de registro < 2 px (comparado vía el informe y vía la imagen de salida con `--no-clean`).
- Desplazamiento perturbado dentro de la tolerancia, con y sin ángulo pequeño (≤ 0.2°): se acepta la medición y el error es < 2 px.
- Desplazamiento perturbado fuera de la tolerancia: estado RESPALDO y uso de la referencia.
- Hoja casi en blanco: estado RESPALDO con advertencia.
- Número impar de páginas: aborta; con `--ignore-last` procesa N−1.
- Página de salida de 216 × 330 mm a 200 y 300 dpi.
- Detección de color: hoja gris → salida en gris; hoja con trazos de color → salida en color; `--gray` y `--color` lo fuerzan.
- Limpieza: el fondo gris (≈ 240) queda en ≈ 255 y el texto oscuro se conserva.
- Varias hojas consecutivas en RESPALDO: aparece la sugerencia de pares corridos.
- `calibrate_pdf` sobre pares sintéticos con un offset conocido recupera ese offset (en mm) y lo persiste en el config indicado.
- Integración con los 2 PDFs reales en `tests/fixtures/` (fuera de git vía `.gitignore`; la prueba se salta si no existen): 4 páginas → 2, todas en estado OK, dpi deducido 300 y 200 respectivamente, y desplazamientos cercanos a los medidos (dy ≈ 350–357 px a 300 dpi, ≈ 228–233 px a 200 dpi).
- Rendimiento: 12 páginas sintéticas a 300 dpi en menos de unos 30 s (marcada como lenta).

**Prior art:** no hay; el repositorio está vacío. Se usará pytest con fixtures que generen los PDFs sintéticos en `tmp_path`.

## Out of Scope

- OCR, texto buscable y PDF/A.
- Enderezado o recorte automático de la hoja completa (más allá de la rotación pequeña del par).
- Hojas de más de dos pasadas, otros tamaños de hoja en un mismo PDF u orden de pasadas distinto del acordado.
- Autocorrección del orden de páginas (solo se detecta y se sugiere).
- Binarización a 1 bit, compresión CCITT/JBIG2.
- Ejecutable empaquetado (PyInstaller) e interfaz gráfica.
- Integración directa con HP Smart o con el escáner.

## Further Notes

- Escaneos de prueba de referencia: `oficio_test_300dpi.pdf` (RGB casi sin croma, 2544 × 3504 px) y `oficio_test_150dpi.pdf` (en realidad 200 dpi, gris guardado como RGB, 1696 × 2336 px). Contienen un acta real; no deben salir del equipo.
- El contenido unido mide ≈ 215.4 × 326.6 mm. Los ~3 mm faltantes son el margen que el escáner no captura en el borde del cristal en cada pasada. El relleno blanco inferior es esperado.
- Si cambian el escáner o los ajustes de HP Smart, basta con correr `calibrate` sobre un PDF de pares.
