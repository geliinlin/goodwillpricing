"""Offline packaging and launcher checks using disposable machine settings."""
from contextlib import chdir
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop_packager import build_portable, launcher

ROOT = Path(__file__).resolve().parents[1]


class DesktopLayoutTests(unittest.TestCase):
    def test_source_launcher_uses_checkout_and_machine_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            machine = Path(tmp).resolve()
            with chdir(machine), patch.object(launcher, "user_dir", return_value=machine), \
                    patch.dict(os.environ, {"MYSQL_HOST": "fixture.invalid"}), \
                    patch.object(sys, "path", sys.path.copy()), patch.object(sys, "argv", []), \
                    patch.object(launcher, "prepare_bundled_mysql_connector"), \
                    patch("streamlit.web.cli.main") as cli:
                launcher.serve()
                cli.assert_called_once_with()
                self.assertEqual(Path(sys.argv[2]), ROOT / "app.py")
                self.assertEqual(sys.path[0], str(ROOT))
                self.assertIn(f"--secrets.files={machine / '.streamlit' / 'secrets.toml'}", sys.argv)
                self.assertNotIn("MYSQL_HOST", os.environ)

    def test_frozen_first_run_and_existing_machine_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bundle"
            machine = Path(tmp) / "machine"
            payload = bundle / "goodwill_app"
            build_portable.stage_project(ROOT, payload)
            (bundle / "template").mkdir()
            for name in ("team_profile.toml", "secrets.toml.example"):
                shutil.copy2(ROOT / "desktop_packager/template" / name, bundle / "template" / name)
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "_MEIPASS", str(bundle), create=True):
                self.assertEqual(launcher.application_root(), payload)
                secret, created = launcher.prepare_user_config(machine)
                self.assertTrue(created)
                self.assertFalse(launcher.settings_appear_valid(secret))
                self.assertEqual(secret.read_bytes(), (bundle / "template/secrets.toml.example").read_bytes())
                self.assertEqual(secret.with_name("config.toml").read_bytes(),
                                 (ROOT / ".streamlit/config.toml").read_bytes())
                launcher.save_user_config(secret, dict(host="localhost", port=3306, user="fixture",
                                                      password="synthetic", database="test", ssl_ca=""))
                self.assertTrue(launcher.settings_appear_valid(secret))
                saved = secret.read_bytes()
                self.assertEqual(launcher.prepare_user_config(machine), (secret, False))
                self.assertEqual(secret.read_bytes(), saved)

    def test_staged_imports_styles_and_relative_ca_from_another_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp)
            payload = bundle / "goodwill_app"
            build_portable.stage_project(ROOT, payload)
            (payload / "ca.pem").write_text("test fixture")
            # A module loaded from the frozen Python archive has __file__ under
            # _MEIPASS, while the bundled CSS and CA are under goodwill_app/.
            shutil.copytree(payload / "goodwill", bundle / "goodwill")
            # -I prevents a checkout or PYTHONPATH from satisfying missing imports.
            check = """
import importlib, os, pkgutil, sys
from pathlib import Path
bundle = Path.cwd()
payload = bundle / "goodwill_app"
if sys.argv[1] == "frozen":
    sys.frozen = True
    sys._MEIPASS = str(bundle)
    sys.path.insert(0, str(bundle))
else:
    sys.path.insert(0, str(payload))
import goodwill
for module in pkgutil.walk_packages(goodwill.__path__, "goodwill."):
    importlib.import_module(module.name)
from goodwill.ui import style_loader
from goodwill.core import database
from unittest.mock import patch
with patch.object(style_loader.st, "html") as render:
    style_loader.load_styles(*sorted(style_loader.ALLOWED_STYLES))
    assert {c.args[0] for c in render.call_args_list} == set((payload / "styles").glob("*.css"))
settings = dict(MYSQL_HOST="localhost", MYSQL_USER="test", MYSQL_DATABASE="test",
                MYSQL_PORT="3306", MYSQL_PASSWORD="synthetic")
with patch.dict(os.environ, settings, clear=True):
    assert Path(database.get_config()["ssl_ca"]) == payload / "ca.pem"
"""
            for mode in ("source", "frozen"):
                with self.subTest(mode=mode):
                    subprocess.run([sys.executable, "-I", "-c", check, mode], cwd=bundle, check=True)

    def test_windows_build_arguments_include_nested_modules_and_shared_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            build_portable.stage_project(ROOT, project)
            with patch.object(build_portable, "os", SimpleNamespace(name="nt")), \
                    patch.object(build_portable.sys, "platform", "win32"), \
                    patch.object(build_portable, "installed", return_value=True), \
                    patch.object(build_portable.subprocess, "run") as run:
                build_portable.build(project)
            args = run.call_args.args[0]
            hidden = {args[i+1] for i, flag in enumerate(args) if flag == "--hidden-import"}
            expected = {".".join(p.relative_to(ROOT).with_suffix("").parts)
                        for p in (ROOT / "goodwill").rglob("*.py") if p.name != "__init__.py"}
            self.assertEqual(hidden, {"app"} | expected)
            dests = [args[i+1].rsplit(";", 1)[1] for i, flag in enumerate(args) if flag == "--add-data"]
            self.assertEqual(dests, ["goodwill_app", "template", "template"])
            self.assertIn("--onedir", args)
