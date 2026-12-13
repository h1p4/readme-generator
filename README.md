# readme-generator

Genera un `README.md` a partir de la estructura de un proyecto. Analiza la
carpeta y detecta automáticamente:

- **Lenguajes** usados (por extensión de archivo) con su porcentaje.
- **Estructura** de directorios en forma de árbol (ignora `.git`, `node_modules`, `__pycache__`, `venv`, etc.).
- **Metadatos** (nombre, descripción, scripts) desde `package.json`, `pyproject.toml` o `Cargo.toml`.
- **Instalación**: `requirements.txt`, `pyproject.toml`/`setup.py`, npm/yarn/pnpm, Cargo, Go, Bundler, Composer.
- **Uso**: script principal de Python (`main.py`, `cli.py`, o el que tenga `if __name__ == "__main__"`), `npm start`, `cargo run`.
- **Tests**: `unittest`, `pytest`, `npm test`, `cargo test`, `go test`, `make test`.
- **Licencia** (MIT, Apache-2.0, GPL, BSD, MPL, Unlicense) a partir del archivo `LICENSE`.

El resultado es un borrador en Markdown, en español o inglés, listo para retocar.
Solo usa la librería estándar de Python.

## Requisitos

- Python 3.8 o superior. Sin dependencias externas.

## Instalación

```bash
git clone https://github.com/h1p4/readme-generator.git
cd readme-generator
```

## Uso

```bash
# Mostrar el README generado en pantalla (analiza la carpeta actual)
python readme_gen.py

# Analizar otra carpeta y guardar el resultado
python readme_gen.py ../mi-proyecto -o ../mi-proyecto/README.md

# Sobrescribir un README existente
python readme_gen.py ../mi-proyecto -o ../mi-proyecto/README.md --force

# README en inglés con título y descripción propios
python readme_gen.py ../mi-proyecto --lang en --title "My Tool" --description "Does useful things."

# Árbol de directorios más profundo
python readme_gen.py ../mi-proyecto --depth 3

# Ver el análisis en JSON (útil para integrarlo con otras herramientas)
python readme_gen.py ../mi-proyecto --json
```

### Opciones

| Opción | Descripción |
|---|---|
| `path` | Carpeta a analizar (por defecto `.`) |
| `-o, --output` | Archivo de salida; si se omite, se imprime en pantalla |
| `-f, --force` | Sobrescribe el archivo de salida si ya existe |
| `--lang {es,en}` | Idioma del README generado (por defecto `es`) |
| `--title` | Título del README (por defecto, el nombre del proyecto) |
| `--description` | Descripción corta |
| `--depth N` | Profundidad del árbol de directorios (por defecto `2`) |
| `--json` | Muestra el análisis en JSON en lugar de Markdown |

### Ejemplo de salida

```markdown
# mi-proyecto

Describe aqui en una o dos frases que hace el proyecto.

## Lenguajes

| Lenguaje | Archivos | % |
|---|---:|---:|
| Python | 4 | 100.0 |

## Estructura del proyecto
...
```

Por seguridad, nunca sobrescribe un archivo existente salvo que pases `--force`.

## Tests

```bash
python -m unittest discover -s tests -v
```

Los tests crean proyectos de ejemplo en directorios temporales y no tocan tus archivos.

## Licencia

MIT. Ver [LICENSE](LICENSE).
