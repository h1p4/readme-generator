#!/usr/bin/env python3
"""readme_gen: genera un README.md a partir de la estructura de un proyecto.

Analiza un directorio (lenguajes, archivos de configuracion, licencia,
tests, puntos de entrada) y produce un README en Markdown listo para editar.
Solo usa la libreria estandar de Python (3.8+).
"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from typing import Dict, List, Optional

__version__ = "1.0.0"

IGNORED_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", "node_modules", ".venv", "venv",
    "env", ".env", ".idea", ".vscode", "dist", "build", ".mypy_cache",
    ".pytest_cache", ".tox", "target", ".next", ".cache", "coverage",
}
IGNORED_FILES = {".DS_Store", "Thumbs.db"}

LANGUAGES = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript",
    ".cjs": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
    ".tsx": "TypeScript", ".java": "Java", ".kt": "Kotlin", ".go": "Go",
    ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".c": "C", ".h": "C",
    ".cpp": "C++", ".cc": "C++", ".hpp": "C++", ".cs": "C#",
    ".swift": "Swift", ".sh": "Shell", ".bash": "Shell",
    ".ps1": "PowerShell", ".html": "HTML", ".css": "CSS", ".scss": "SCSS",
    ".vue": "Vue", ".svelte": "Svelte", ".dart": "Dart", ".lua": "Lua",
    ".r": "R", ".sql": "SQL",
}

LICENSE_PATTERNS = [
    ("MIT", r"\bMIT License\b|Permission is hereby granted, free of charge"),
    ("Apache-2.0", r"Apache License,?\s+Version 2\.0"),
    ("GPL-3.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 3"),
    ("GPL-2.0", r"GNU GENERAL PUBLIC LICENSE\s+Version 2"),
    ("BSD-3-Clause", r"Redistributions of source code.*Neither the name"),
    ("BSD-2-Clause", r"Redistributions of source code"),
    ("MPL-2.0", r"Mozilla Public License,? (Version|v\.) ?2\.0"),
    ("Unlicense", r"This is free and unencumbered software"),
]

TEXTS = {
    "es": {
        "default_desc": "Describe aqui en una o dos frases que hace el proyecto.",
        "languages": "Lenguajes",
        "language": "Lenguaje", "files": "Archivos", "share": "%",
        "structure": "Estructura del proyecto",
        "install": "Instalacion",
        "install_none": "No se detectaron dependencias. Clona el repositorio:",
        "usage": "Uso",
        "usage_none": "Describe aqui como usar el proyecto.",
        "tests": "Tests",
        "license": "Licencia",
        "license_text": "Distribuido bajo la licencia {name}. Ver [LICENSE](LICENSE).",
        "license_none": "Sin licencia detectada. Anade un archivo LICENSE.",
        "scripts": "Scripts disponibles:",
        "generated": "README generado con readme-generator.",
    },
    "en": {
        "default_desc": "Describe in one or two sentences what this project does.",
        "languages": "Languages",
        "language": "Language", "files": "Files", "share": "%",
        "structure": "Project structure",
        "install": "Installation",
        "install_none": "No dependencies detected. Clone the repository:",
        "usage": "Usage",
        "usage_none": "Describe here how to use the project.",
        "tests": "Tests",
        "license": "License",
        "license_text": "Distributed under the {name} license. See [LICENSE](LICENSE).",
        "license_none": "No license detected. Add a LICENSE file.",
        "scripts": "Available scripts:",
        "generated": "README generated with readme-generator.",
    },
}


def _read_text(path: str, limit: int = 200_000) -> str:
    """Lee un archivo de texto de forma tolerante; devuelve '' si falla."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def walk_project(root: str, max_files: int = 20_000) -> List[str]:
    """Devuelve rutas relativas (con '/') de los archivos del proyecto."""
    result = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in IGNORED_DIRS and not d.endswith(".egg-info")
        )
        for name in sorted(filenames):
            if name in IGNORED_FILES:
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            result.append(rel.replace(os.sep, "/"))
            if len(result) >= max_files:
                return result
    return result


def detect_languages(files: List[str]) -> List[tuple]:
    """Cuenta archivos por lenguaje. Devuelve [(lenguaje, n, porcentaje)]."""
    counts = Counter()
    for f in files:
        lang = LANGUAGES.get(os.path.splitext(f)[1].lower())
        if lang:
            counts[lang] += 1
    total = sum(counts.values())
    return [
        (lang, n, round(100.0 * n / total, 1))
        for lang, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


def detect_license(root: str, files: List[str]) -> Optional[str]:
    """Identifica la licencia a partir de LICENSE/COPYING en la raiz."""
    candidates = [f for f in files if "/" not in f
                  and re.match(r"(?i)^(license|licence|copying)(\.\w+)?$", f)]
    for name in candidates:
        text = _read_text(os.path.join(root, name), 20_000)
        flat = " ".join(text.split())
        for spdx, pattern in LICENSE_PATTERNS:
            if re.search(pattern, flat, re.IGNORECASE):
                return spdx
        return "custom"
    return None


def _pyproject_field(text: str, field: str) -> Optional[str]:
    """Extrae un campo simple de [project] o [tool.poetry] sin tomllib."""
    m = re.search(r'(?m)^\s*%s\s*=\s*["\']([^"\']*)["\']' % re.escape(field), text)
    return m.group(1).strip() if m else None


def read_metadata(root: str, files: List[str]) -> Dict[str, object]:
    """Lee nombre/descripcion/scripts de package.json, pyproject.toml, etc."""
    meta = {"name": None, "description": None, "scripts": {}}
    if "package.json" in files:
        try:
            data = json.loads(_read_text(os.path.join(root, "package.json")))
            if isinstance(data, dict):
                meta["name"] = data.get("name") or None
                meta["description"] = data.get("description") or None
                scripts = data.get("scripts")
                if isinstance(scripts, dict):
                    meta["scripts"] = {str(k): str(v) for k, v in scripts.items()}
        except ValueError:
            pass
    if "pyproject.toml" in files:
        text = _read_text(os.path.join(root, "pyproject.toml"))
        meta["name"] = meta["name"] or _pyproject_field(text, "name")
        meta["description"] = (meta["description"]
                               or _pyproject_field(text, "description"))
    if "Cargo.toml" in files:
        text = _read_text(os.path.join(root, "Cargo.toml"))
        meta["name"] = meta["name"] or _pyproject_field(text, "name")
        meta["description"] = (meta["description"]
                               or _pyproject_field(text, "description"))
    return meta


def _python_entry_point(root: str, files: List[str]) -> Optional[str]:
    """Busca el script principal de Python (main.py, cli.py o uno con __main__)."""
    top = [f for f in files if "/" not in f and f.endswith(".py")]
    for preferred in ("main.py", "cli.py", "app.py", "__main__.py"):
        if preferred in top:
            return preferred
    for f in top:
        if f.startswith("test") or f == "setup.py":
            continue
        if "__name__" in _read_text(os.path.join(root, f), 50_000):
            return f
    return None


def detect_stack(root: str, files: List[str], meta: Dict[str, object]) -> Dict[str, List[str]]:
    """Deduce comandos de instalacion, uso y tests."""
    fileset = set(files)
    install, usage, tests = [], [], []
    has_test_dir = any(f.split("/")[0] in ("tests", "test") for f in files if "/" in f)
    py_tests = has_test_dir or any(
        re.match(r"(.*/)?test_.*\.py$", f) for f in files)

    if "requirements.txt" in fileset:
        install.append("pip install -r requirements.txt")
    elif "pyproject.toml" in fileset or "setup.py" in fileset:
        install.append("pip install .")
    if "package.json" in fileset:
        install.append("yarn install" if "yarn.lock" in fileset
                       else "pnpm install" if "pnpm-lock.yaml" in fileset
                       else "npm install")
    if "Cargo.toml" in fileset:
        install.append("cargo build --release")
        usage.append("cargo run -- --help")
        tests.append("cargo test")
    if "go.mod" in fileset:
        install.append("go build ./...")
        tests.append("go test ./...")
    if "Gemfile" in fileset:
        install.append("bundle install")
    if "composer.json" in fileset:
        install.append("composer install")

    entry = _python_entry_point(root, files)
    if entry:
        usage.append("python %s --help" % entry)
    scripts = meta.get("scripts") or {}
    if "start" in scripts:
        usage.append("npm start")
    if "test" in scripts and "no test specified" not in scripts["test"]:
        tests.append("npm test")
    if py_tests and any(f.endswith(".py") for f in files):
        uses_pytest = any(f in fileset for f in ("pytest.ini", "conftest.py")) \
            or "pytest" in _read_text(os.path.join(root, "requirements.txt"))
        tests.append("pytest" if uses_pytest else "python -m unittest discover -s tests"
                     if has_test_dir else "python -m unittest")
    if "Makefile" in fileset and not tests:
        if re.search(r"(?m)^test\s*:", _read_text(os.path.join(root, "Makefile"))):
            tests.append("make test")
    return {"install": install, "usage": usage, "tests": tests}


def build_tree(files: List[str], max_depth: int = 2, max_entries: int = 40) -> str:
    """Construye un arbol de directorios en texto a partir de rutas relativas."""
    tree: Dict[str, dict] = {}
    for f in files:
        parts = f.split("/")
        node = tree
        for i, part in enumerate(parts):
            if i >= max_depth:
                break
            is_dir = i < len(parts) - 1
            key = part + "/" if is_dir else part
            node = node.setdefault(key, {})

    lines: List[str] = []

    def render(node: dict, prefix: str) -> None:
        keys = sorted(node, key=lambda k: (not k.endswith("/"), k.lower()))
        for idx, key in enumerate(keys):
            if len(lines) >= max_entries:
                if lines[-1] != "...":
                    lines.append("...")
                return
            last = idx == len(keys) - 1
            lines.append(prefix + ("└── " if last else "├── ") + key)
            render(node[key], prefix + ("    " if last else "│   "))

    render(tree, "")
    return "\n".join(lines)


def analyze(root: str, max_depth: int = 2) -> Dict[str, object]:
    """Analiza el proyecto y devuelve un diccionario con toda la informacion."""
    if not os.path.isdir(root):
        raise NotADirectoryError("No es un directorio: %s" % root)
    files = walk_project(root)
    meta = read_metadata(root, files)
    name = meta["name"] or os.path.basename(os.path.abspath(root)) or "project"
    return {
        "name": name,
        "description": meta["description"],
        "languages": detect_languages(files),
        "license": detect_license(root, files),
        "stack": detect_stack(root, files, meta),
        "scripts": meta["scripts"],
        "tree": build_tree(files, max_depth=max_depth),
        "file_count": len(files),
    }


def render_readme(info: Dict[str, object], lang: str = "es",
                  title: Optional[str] = None,
                  description: Optional[str] = None) -> str:
    """Convierte el resultado de analyze() en Markdown."""
    t = TEXTS[lang]
    out = ["# %s" % (title or info["name"]), ""]
    out += [description or info["description"] or t["default_desc"], ""]

    if info["languages"]:
        out += ["## %s" % t["languages"], "",
                "| %s | %s | %s |" % (t["language"], t["files"], t["share"]),
                "|---|---:|---:|"]
        out += ["| %s | %d | %s |" % row for row in info["languages"]]
        out.append("")

    if info["tree"]:
        out += ["## %s" % t["structure"], "", "```text", info["tree"], "```", ""]

    stack = info["stack"]
    out += ["## %s" % t["install"], ""]
    if not stack["install"]:
        out.append(t["install_none"])
        out.append("")
    out += ["```bash", "git clone https://github.com/TU_USUARIO/%s.git" % info["name"],
            "cd %s" % info["name"]] + stack["install"] + ["```", ""]

    out += ["## %s" % t["usage"], ""]
    if stack["usage"]:
        out += ["```bash"] + stack["usage"] + ["```", ""]
    else:
        out += [t["usage_none"], ""]
    if info["scripts"]:
        out += [t["scripts"], ""]
        out += ["- `npm run %s`: `%s`" % (k, v) for k, v in info["scripts"].items()]
        out.append("")

    if stack["tests"]:
        out += ["## %s" % t["tests"], "", "```bash"] + stack["tests"] + ["```", ""]

    out += ["## %s" % t["license"], ""]
    lic = info["license"]
    if lic and lic != "custom":
        out.append(t["license_text"].format(name=lic))
    elif lic == "custom":
        out.append("Ver [LICENSE](LICENSE).")
    else:
        out.append(t["license_none"])
    out += ["", "---", "", "_%s_" % t["generated"], ""]
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="readme_gen",
        description="Genera un README.md a partir de la estructura de un proyecto.",
        epilog="Ejemplo: python readme_gen.py ./mi-proyecto -o README.md",
    )
    p.add_argument("path", nargs="?", default=".",
                   help="carpeta del proyecto a analizar (por defecto: .)")
    p.add_argument("-o", "--output",
                   help="archivo de salida; si se omite, se imprime en pantalla")
    p.add_argument("-f", "--force", action="store_true",
                   help="sobrescribir el archivo de salida si ya existe")
    p.add_argument("--lang", choices=sorted(TEXTS), default="es",
                   help="idioma del README generado (por defecto: es)")
    p.add_argument("--title", help="titulo del README (por defecto: nombre del proyecto)")
    p.add_argument("--description", help="descripcion corta del proyecto")
    p.add_argument("--depth", type=int, default=2,
                   help="profundidad maxima del arbol de directorios (por defecto: 2)")
    p.add_argument("--json", action="store_true",
                   help="mostrar el analisis en JSON en lugar de Markdown")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.depth < 1:
        print("Error: --depth debe ser >= 1", file=sys.stderr)
        return 2
    try:
        info = analyze(args.path, max_depth=args.depth)
    except (NotADirectoryError, OSError) as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 1

    if args.json:
        content = json.dumps(info, ensure_ascii=False, indent=2) + "\n"
    else:
        content = render_readme(info, lang=args.lang, title=args.title,
                                description=args.description)

    if not args.output:
        try:  # el arbol usa caracteres Unicode; evita errores en consolas cp1252
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
        sys.stdout.write(content)
        return 0
    if os.path.exists(args.output) and not args.force:
        print("Error: %s ya existe (usa --force para sobrescribir)" % args.output,
              file=sys.stderr)
        return 1
    try:
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
    except OSError as exc:
        print("Error al escribir %s: %s" % (args.output, exc), file=sys.stderr)
        return 1
    print("README escrito en %s" % args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
