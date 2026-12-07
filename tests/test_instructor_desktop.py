"""Private packaging and startup regression tests; never contacts a real database."""
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from desktop_packager import build_portable, launcher
from desktop_packager.instructor_profile import PROFILE_NAME, CA_NAME, read_profile


SAMPLE = '''[mysql]
host = "db.example.invalid"
port = 3306
user = "fixture_instructor"
password = "synthetic-fixture-only"
database = "goodwill_fixture"
'''


class InstructorDesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bundle = self.root / "bundle"
        self.template = self.bundle / "template"
        self.template.mkdir(parents=True)
        self.profile = self.template / PROFILE_NAME
        self.profile.write_text(SAMPLE, encoding="utf-8")
        self.machine = self.root / "machine"
        self.secret = self.machine / ".streamlit" / "secrets.toml"
        self.secret.parent.mkdir(parents=True)
        self.secret.write_text('[mysql]\nuser="REPLACE_USER"\npassword="REPLACE_PASSWORD"\n')
        self.addCleanup(patch.stopall)

    def private_mode(self):
        patch.object(launcher, "instructor_profile_path", return_value=self.profile).start()
        patch.object(launcher, "team_defaults", return_value={"host": "fixture.invalid"}).start()

    def test_first_run_skips_wizard_and_saves_valid_settings(self):
        self.private_mode()
        with patch.object(launcher, "probe_connection", return_value=True) as probe, \
             patch.object(launcher, "run_setup_wizard") as wizard:
            self.assertTrue(launcher.initialize_database_settings(self.secret, True, False))
        wizard.assert_not_called()
        probe.assert_called_once()
        self.assertEqual(tomllib.loads(self.secret.read_text())["mysql"]["password"],
                         "synthetic-fixture-only")

    def test_restart_preserves_manually_changed_settings(self):
        self.private_mode()
        values = read_profile(self.profile)
        values["database"] = "manual_fixture"
        launcher.save_user_config(self.secret, values)
        before = self.secret.read_bytes()
        with patch.object(launcher, "probe_connection", return_value=True) as probe, \
             patch.object(launcher, "run_setup_wizard") as wizard:
            self.assertTrue(launcher.initialize_database_settings(self.secret, False, False))
        wizard.assert_not_called()
        self.assertEqual(probe.call_args.args[0]["database"], "manual_fixture")
        self.assertEqual(self.secret.read_bytes(), before)

    def test_unreachable_database_uses_wizard_without_saving_bundle_password(self):
        self.private_mode()
        before = self.secret.read_bytes()
        with patch.object(launcher, "probe_connection", return_value=False), \
             patch.object(launcher, "report") as message, \
             patch.object(launcher, "run_setup_wizard", return_value=False) as wizard:
            self.assertFalse(launcher.initialize_database_settings(self.secret, True, False))
        message.assert_called_once()
        wizard.assert_called_once()
        self.assertNotIn("password", wizard.call_args.args[1])
        self.assertEqual(self.secret.read_bytes(), before)

    def test_explicit_setup_overrides_automatic_configuration(self):
        self.private_mode()
        with patch.object(launcher, "probe_connection") as probe, \
             patch.object(launcher, "run_setup_wizard", return_value=True) as wizard:
            self.assertTrue(launcher.initialize_database_settings(self.secret, True, True))
        probe.assert_not_called()
        wizard.assert_called_once()
        self.assertNotIn("password", wizard.call_args.args[1])

    def test_bad_saved_settings_are_not_silently_overwritten(self):
        self.private_mode()
        values = read_profile(self.profile)
        values["database"] = "manual_fixture"
        launcher.save_user_config(self.secret, values)
        before = self.secret.read_bytes()
        with patch.object(launcher, "probe_connection", return_value=False) as probe, \
             patch.object(launcher, "report"), \
             patch.object(launcher, "run_setup_wizard", return_value=False):
            self.assertFalse(launcher.initialize_database_settings(self.secret, False, False))
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(probe.call_args.args[0]["database"], "manual_fixture")
        self.assertEqual(self.secret.read_bytes(), before)

    def test_corrupt_embedded_profile_falls_back_without_leaking_values(self):
        self.private_mode()
        self.profile.write_text("invalid secret fixture")
        with patch.object(launcher, "probe_connection") as probe, \
             patch.object(launcher, "report"), \
             patch.object(launcher, "run_setup_wizard", return_value=False) as wizard:
            self.assertFalse(launcher.initialize_database_settings(self.secret, True, False))
        probe.assert_not_called()
        wizard.assert_called_once()
        self.assertNotIn("password", wizard.call_args.args[1])

    def test_public_mode_preserves_existing_first_run_workflow(self):
        with patch.object(launcher, "instructor_profile_path", return_value=None), \
             patch.object(launcher, "run_setup_wizard", return_value=True) as wizard, \
             patch.object(launcher, "probe_connection") as probe:
            self.assertTrue(launcher.initialize_database_settings(self.secret, True, False))
        wizard.assert_called_once()
        probe.assert_not_called()

    def test_source_mode_never_automatically_uses_bundle_profile(self):
        with patch.object(sys, "frozen", False, create=True), \
             patch.object(launcher, "resource_root", return_value=self.bundle):
            self.assertIsNone(launcher.instructor_profile_path())
            self.assertEqual(launcher.user_dir().name, "GoodwillPricing")

    def test_frozen_private_mode_has_separate_configuration_directory(self):
        with patch.object(sys, "frozen", True, create=True), \
             patch.object(launcher, "resource_root", return_value=self.bundle):
            self.assertEqual(launcher.instructor_profile_path(), self.profile)
            self.assertEqual(launcher.user_dir().name, "GoodwillPricingInstructor")

    def test_bundled_public_ca_is_persisted_in_private_machine_directory(self):
        self.private_mode()
        ca = self.template / CA_NAME
        ca.write_text("-----BEGIN CERTIFICATE-----\nfixture\n-----END CERTIFICATE-----\n")
        self.profile.write_text(SAMPLE + f'ssl_ca = "{CA_NAME}"\n')
        with patch.object(launcher, "probe_connection", return_value=True), \
             patch.object(launcher, "run_setup_wizard") as wizard:
            self.assertTrue(launcher.initialize_database_settings(self.secret, True, False))
        wizard.assert_not_called()
        saved = Path(tomllib.loads(self.secret.read_text())["mysql"]["ssl_ca"])
        self.assertEqual(saved.resolve(), (self.secret.parent / CA_NAME).resolve())
        self.assertEqual(saved.read_bytes(), ca.read_bytes())

    def test_rejects_root_localhost_placeholder_and_extra_secrets(self):
        for content in (SAMPLE.replace("fixture_instructor", "root"),
                        SAMPLE.replace("db.example.invalid", "localhost"),
                        SAMPLE.replace("db.example.invalid", "127.0.0.1"),
                        SAMPLE.replace("synthetic-fixture-only", "REPLACE_PASSWORD"),
                        SAMPLE + '\n[email]\npassword = "fixture"\n',
                        SAMPLE + '\nssl_disabled = true\n'):
            with self.subTest(content=content):
                self.profile.write_text(content)
                with self.assertRaises(ValueError):
                    read_profile(self.profile)

    def test_private_key_is_not_accepted_as_ca(self):
        ca = self.template / CA_NAME
        ca.write_text("-----BEGIN PRIVATE KEY-----\nfixture")
        self.profile.write_text(SAMPLE + f'ssl_ca = "{CA_NAME}"\n')
        with self.assertRaises(ValueError):
            read_profile(self.profile)

    def project(self):
        project = self.root / "checkout"
        project.mkdir()
        (project / "app.py").write_text("# synthetic app")
        return project

    def test_inspection_does_not_stage_private_credentials(self):
        project = self.project()
        build_portable.build(project, True, self.profile)
        self.assertFalse(list(project.rglob(PROFILE_NAME)))

    def test_private_build_is_isolated_and_standard_build_has_no_private_profile(self):
        project = self.project()
        captured = []
        def fake_run(args, **kwargs):
            captured.append(args)
            private = [arg for arg in args if PROFILE_NAME in arg]
            if private:
                self.assertEqual(len(private), 1)
                file = Path(private[0].rsplit(";" if sys.platform == "win32" else ":", 1)[0])
                self.assertEqual(read_profile(file)["password"], "synthetic-fixture-only")
        with patch.object(build_portable, "installed", return_value=True), \
             patch.object(build_portable.subprocess, "run", side_effect=fake_run):
            build_portable.build(project, False, self.profile)
            build_portable.build(project)
        self.assertIn(str(project / ".desktop_build/instructor/dist"), captured[0])
        self.assertIn(str(project / ".desktop_build/dist"), captured[1])
        self.assertFalse(any(PROFILE_NAME in arg for arg in captured[1]))
        self.assertFalse(list(project.rglob(PROFILE_NAME)))
        self.assertFalse(any("synthetic-fixture-only" in arg for cmd in captured for arg in cmd))

    def test_failed_build_removes_private_staging_profile(self):
        project = self.project()
        with patch.object(build_portable, "installed", return_value=True), \
             patch.object(build_portable.subprocess, "run", side_effect=RuntimeError("fixture failure")):
            with self.assertRaises(RuntimeError):
                build_portable.build(project, False, self.profile)
        self.assertFalse(list(project.rglob(PROFILE_NAME)))

    def test_rejects_private_profile_inside_repository(self):
        project = self.project()
        inside = project / PROFILE_NAME
        shutil.copyfile(self.profile, inside)
        with self.assertRaises(SystemExit):
            build_portable.build(project, True, inside)


if __name__ == "__main__":
    unittest.main()
