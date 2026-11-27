# oficio-stitch

Une escaneos de hojas oficio (216 × 330 mm) hechos en dos pasadas en un escáner de cristal carta, y produce un PDF con cada hoja completa a tamaño real.

El cristal del HP Laser MFP 135w mide ~215.4 × 296.7 mm, así que cada hoja oficio se escanea dos veces: la parte superior y luego la hoja girada 180°. `oficio-stitch` gira la segunda pasada, mide el traslape real (traslación y rotación pequeña), une sin costura visible, limpia el fondo y decide color o gris.

## Instalación

Requiere Python ≥ 3.11 y [uv](https://docs.astral.sh/uv/). Sin dependencias externas (ni Poppler ni Tesseract).

```powershell
git clone https://github.com/mariovwgt/oficio-stitch
cd oficio-stitch
uv tool install -e .
```

## Rutina de escaneo

Por cada hoja, en orden:

1. Escanea la parte superior.
2. Gira la hoja 180° y escanea la parte inferior.

Las páginas 1–2 forman la hoja 1, las 3–4 la hoja 2, etc. Funciona a 200 o 300 dpi; el dpi se deduce del ancho en píxeles porque HP Smart declara metadatos incorrectos.

## Uso

```powershell
oficio-stitch acta.pdf                 # escribe acta_unido.pdf
oficio-stitch acta.pdf -o salida.pdf
```

| Opción | Efecto |
|---|---|
| `-o, --output` | Ruta de salida (se sobrescribe sin preguntar) |
| `--blend` | Degradado en la costura en vez de corte duro (útil con fotos) |
| `--no-clean` | Conserva el fondo del papel tal cual |
| `--gray` / `--color` | Fuerza el modo; por defecto se detecta |
| `--ignore-last` | Descarta la última página si el total es impar |
| `--debug` | Guarda imágenes intermedias en `<salida>_debug/` |
| `--config ruta` | Usa otro archivo de configuración |

Por consola se reporta cada hoja con su estado:

- **OK**: medición aceptada.
- **RESPALDO**: la medición no fue confiable (hoja casi en blanco, poco traslape) y se usó el desplazamiento de referencia. Revísala a ojo.
- **ERROR**: fallo grave; la hoja se une con la referencia para conservar el orden.

Si varias hojas seguidas no salen OK, el resumen sugiere que los pares podrían estar corridos (una pasada saltada o duplicada).

Códigos de salida: `0` éxito, `1` alguna hoja con ERROR, `2` número impar de páginas.

## Calibración

```powershell
oficio-stitch calibrate escaneo.pdf
```

Mide el desplazamiento típico entre pasadas (mediana de los pares válidos) y lo guarda en milímetros, de modo que sirve a cualquier dpi.

## Configuración

`%APPDATA%\oficio-stitch\config.json`, creado con valores por defecto la primera vez. Contiene tamaño de hoja, ancho del cristal, desplazamientos de referencia, tolerancias, umbrales de validación, calidad JPEG y parámetros de detección de color. Ajústalo si cambias de escáner o de papel.

## Desarrollo

```powershell
uv sync
uv run pytest            # -m "not slow" para omitir la prueba de rendimiento
uv run mypy src
```

Las pruebas con escaneos reales leen PDFs de `tests/fixtures/`, que no se versionan; si faltan, se omiten. El diseño completo está en [SPEC.md](SPEC.md).
