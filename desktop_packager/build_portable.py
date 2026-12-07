"""Build a native .app (macOS) or .exe (Windows) from the CURRENT repo.

Place desktop_packager/ inside the goodwillpricing repo. Run from same OS
as intended recipients, in a venv with all project dependencies installed.
Standard builds never bundle credentials. An explicitly requested private
instructor build embeds only its designated database connection profile.
"""
from __future__ import annotations
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

if __package__:
    from .instructor_profile import PROFILE_NAME, CA_NAME, read_profile, profile_text
else:
    from instructor_profile import PROFILE_NAME, CA_NAME, read_profile, profile_text

# Only these application inputs belong in the desktop payload. The launcher
# templates are validated and added separately by build().
RUNTIME_INPUTS = (
    "app.py", "goodwill/**/*.py", "styles/*.css", ".streamlit/config.toml", "ca.pem",
)


def safe_files(project: Path):
    for pattern in RUNTIME_INPUTS:
        for path in sorted(project.glob(pattern)):
            relative = path.relative_to(project)
            if path.is_symlink() or not path.is_file():
                continue
            if any((project / parent).is_symlink() for parent in relative.parents):
                continue
            if path.suffix == ".py" and (
                not all(part.isidentifier() for part in relative.with_suffix("").parts)
                or "secret" in path.name.lower()
            ):
                continue
            if path.name == "ca.pem" and b"PRIVATE KEY" in path.read_bytes():
                raise SystemExit("ca.pem contains private key material")
            yield path, relative


def stage_project(project: Path, dest: Path) -> int:
    if not (project / "app.py").is_file():
        raise SystemExit(f"Expected app.py at project root: {project}")
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    count = 0
    for source, rel in safe_files(project):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        count += 1
    if any("secret" in p.name.lower() for p in dest.rglob("*")):
        raise SystemExit("Safety check failed: credential file appeared in bundle")
    return count


def installed(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except Exception:
        return False


def validate_team_profile(packager: Path) -> None:
    """Prevent credentials from leaking into the shared team defaults."""
    path = packager / "template" / "team_profile.toml"
    if not path.is_file():
        raise SystemExit(f"Missing non-secret team profile: {path}")
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise SystemExit("Invalid team_profile.toml") from exc
    example_path = packager / "template" / "secrets.toml.example"
    example = tomllib.loads(example_path.read_text(encoding="utf-8"))
    credentials = example.get("mysql", {})
    if (set(example) - {"mysql", "app"} or
            set(credentials) - {"host", "port", "database", "user", "password", "ssl_ca"} or
            set(example.get("app", {})) - {"base_url"} or
            any(not str(credentials.get(k, "")).startswith("REPLACE_") for k in ("user", "password"))):
        raise SystemExit("The distributed example must contain placeholder credentials only")
    if set(parsed) - {"mysql", "app"}:
        raise SystemExit("Team profile cannot include additional sections")
    mysql = parsed.get("mysql", {})
    app = parsed.get("app", {})
    if not isinstance(mysql, dict) or not isinstance(app, dict):
        raise SystemExit("Team profile must use [mysql] and [app] tables")
    if set(mysql) - {"host", "port", "database"} or set(app) - {"base_url"}:
        raise SystemExit("Team profile may contain host, port, database and base_url only; no credentials")
    if app.get("base_url", "http://127.0.0.1:8501") != "http://127.0.0.1:8501":
        raise SystemExit("Desktop reset links must remain local only")


def build(project: Path, inspect_only: bool = False,
          instructor_config: Path | None = None) -> None:
    packager = Path(__file__).resolve().parent
    validate_team_profile(packager)
    private_values = None
    if instructor_config is not None:
        profile = instructor_config.expanduser().resolve()
        if profile.is_relative_to(project.resolve()):
            raise SystemExit("Keep the private instructor profile outside the project repository.")
        try:
            private_values = read_profile(profile)
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        print("PRIVATE instructor build: database credentials are extractable. Do not publish.")
    work = project / ".desktop_build"
    if private_values is not None:
        work = work / "instructor"
    stage = work / "goodwill_app"
    count = stage_project(project, stage)
    print(f"Staged {count} application files without secrets in: {stage}")
    print("Builds must be made on the recipients' OS; macOS .app and Windows .exe are separate.")
    if inspect_only:
        return
    if not installed("PyInstaller"):
        raise SystemExit("PyInstaller not installed. Run: python -m pip install pyinstaller")
    if not installed("streamlit"):
        raise SystemExit("Streamlit missing from this Python. Activate the project's .venv first.")
    sep = ";" if os.name == "nt" else ":"
    data_args = ["--add-data", f"{stage}{sep}goodwill_app"]
    for name in ("team_profile.toml", "secrets.toml.example"):
        data_args.extend(["--add-data", f"{packager / 'template' / name}{sep}template"])
    opts = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
            "--name", "GoodwillPricing", "--distpath", str(work / "dist"),
            "--workpath", str(work / "pyinstaller_work"), "--specpath", str(work / "spec"),
            "--paths", str(stage), "--collect-all", "streamlit"]
    for lib in ["altair", "pyarrow", "reportlab", "PIL", "pydeck", "mysql", "certifi"]:
        if installed(lib):
            opts += ["--collect-all", lib]
    # Local imports are not statically visible in launcher.py: ask PyInstaller
    # to scan every local module and follow its dependency graph.
    for file in sorted(stage.rglob("*.py")):
        if file.name != "__init__.py":
            module = ".".join(file.relative_to(stage).with_suffix("").parts)
            opts += ["--hidden-import", module]
    private_stage = work / "private_template"
    try:
        if private_values is not None:
            if private_stage.exists():
                shutil.rmtree(private_stage)
            private_stage.mkdir(mode=0o700)
            profile_path = private_stage / PROFILE_NAME
            fd = os.open(profile_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(profile_text(private_values))
            data_args.extend(["--add-data", f"{profile_path}{sep}template"])
            if private_values.get("ssl_ca"):
                ca = private_stage / CA_NAME
                shutil.copyfile(private_values["ssl_ca"], ca)
                data_args.extend(["--add-data", f"{ca}{sep}template"])
        opts += data_args + [str(packager / "launcher.py")]
        print("Building GoodwillPricing for:", sys.platform)
        subprocess.run(opts, cwd=project, check=True)
    finally:
        if private_values is not None and private_stage.exists():
            shutil.rmtree(private_stage)
    dist = work / "dist"
    if sys.platform == "darwin":
        print(f"Build output (Mac): {dist / 'GoodwillPricing.app'}")
    elif os.name == "nt":
        print(f"Build output (Windows): {dist / 'GoodwillPricing' / 'GoodwillPricing.exe'}")
        print("Distribute the ENTIRE GoodwillPricing folder, not only the .exe")
    else:
        print(f"Build output: {dist / 'GoodwillPricing'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--inspect-only", action="store_true", help="Stage and audit files, without PyInstaller")
    parser.add_argument("--instructor-config", type=Path,
                        help="PRIVATE build only: absolute or local path to an authorized MySQL TOML profile outside the repo")
    args = parser.parse_args()
    build(args.project.resolve(), args.inspect_only, args.instructor_config)
