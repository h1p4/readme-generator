import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import readme_gen  # noqa: E402

MIT_TEXT = "MIT License\n\nCopyright (c) 2026 Example\n\nPermission is hereby granted, free of charge, ..."


def make_files(root, mapping):
    for rel, content in mapping.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)


class ReadmeGenTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self._tmp.name, "demo-app")
        os.makedirs(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_walk_ignores_vendor_dirs(self):
        make_files(self.root, {
            "main.py": "print('hi')\n",
            "node_modules/lib/index.js": "",
            ".git/config": "",
            "__pycache__/x.pyc": "",
            "pkg/util.py": "",
        })
        files = readme_gen.walk_project(self.root)
        self.assertEqual(files, ["main.py", "pkg/util.py"])

    def test_detect_languages_percentages(self):
        langs = readme_gen.detect_languages(["a.py", "b.py", "c.py", "d.js", "x.txt"])
        self.assertEqual(langs[0], ("Python", 3, 75.0))
        self.assertEqual(langs[1], ("JavaScript", 1, 25.0))

    def test_detect_license_mit_and_none(self):
        make_files(self.root, {"LICENSE": MIT_TEXT})
        files = readme_gen.walk_project(self.root)
        self.assertEqual(readme_gen.detect_license(self.root, files), "MIT")
        self.assertIsNone(readme_gen.detect_license(self.root, []))

    def test_python_project_stack(self):
        make_files(self.root, {
            "requirements.txt": "requests==2.31.0\n",
            "tool.py": "if __name__ == '__main__':\n    pass\n",
            "tests/test_tool.py": "",
        })
        info = readme_gen.analyze(self.root)
        self.assertEqual(info["name"], "demo-app")
        self.assertIn("pip install -r requirements.txt", info["stack"]["install"])
        self.assertIn("python tool.py --help", info["stack"]["usage"])
        self.assertIn("python -m unittest discover -s tests", info["stack"]["tests"])

    def test_node_project_metadata(self):
        make_files(self.root, {
            "package.json": json.dumps({
                "name": "cool-lib", "description": "Una libreria genial",
                "scripts": {"start": "node index.js", "test": "jest"},
            }),
            "index.js": "",
        })
        info = readme_gen.analyze(self.root)
        self.assertEqual(info["name"], "cool-lib")
        self.assertEqual(info["description"], "Una libreria genial")
        self.assertIn("npm install", info["stack"]["install"])
        self.assertIn("npm test", info["stack"]["tests"])
        self.assertIn("npm start", info["stack"]["usage"])

    def test_pyproject_metadata(self):
        make_files(self.root, {
            "pyproject.toml": '[project]\nname = "fancy"\ndescription = "Hace cosas"\n',
        })
        info = readme_gen.analyze(self.root)
        self.assertEqual(info["name"], "fancy")
        self.assertEqual(info["description"], "Hace cosas")
        self.assertIn("pip install .", info["stack"]["install"])

    def test_invalid_package_json_is_tolerated(self):
        make_files(self.root, {"package.json": "{not json"})
        info = readme_gen.analyze(self.root)
        self.assertEqual(info["name"], "demo-app")

    def test_build_tree_depth(self):
        tree = readme_gen.build_tree(["a/b/c/d.py", "z.txt"], max_depth=2)
        self.assertIn("a/", tree)
        self.assertIn("b/", tree)
        self.assertNotIn("d.py", tree)
        self.assertTrue(tree.splitlines()[-1].endswith("z.txt"))

    def test_render_readme_sections(self):
        make_files(self.root, {"LICENSE": MIT_TEXT, "main.py": ""})
        md = readme_gen.render_readme(readme_gen.analyze(self.root), lang="es")
        self.assertTrue(md.startswith("# demo-app"))
        for section in ("## Lenguajes", "## Estructura del proyecto",
                        "## Instalacion", "## Uso", "## Licencia"):
            self.assertIn(section, md)
        self.assertIn("licencia MIT", md)
        en = readme_gen.render_readme(readme_gen.analyze(self.root), lang="en",
                                      title="Custom", description="Desc")
        self.assertTrue(en.startswith("# Custom\n\nDesc"))
        self.assertIn("## Installation", en)

    def test_cli_writes_file_and_respects_force(self):
        make_files(self.root, {"main.py": ""})
        out = os.path.join(self._tmp.name, "OUT.md")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(readme_gen.main([self.root, "-o", out]), 0)
        self.assertTrue(os.path.isfile(out))
        with redirect_stderr(io.StringIO()):
            self.assertEqual(readme_gen.main([self.root, "-o", out]), 1)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(readme_gen.main([self.root, "-o", out, "--force"]), 0)

    def test_cli_missing_dir(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = readme_gen.main([os.path.join(self._tmp.name, "nope")])
        self.assertEqual(code, 1)
        self.assertIn("Error", err.getvalue())

    def test_cli_json_output(self):
        make_files(self.root, {"main.py": ""})
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(readme_gen.main([self.root, "--json"]), 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["name"], "demo-app")


if __name__ == "__main__":
    unittest.main()
