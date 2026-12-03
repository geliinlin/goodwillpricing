"""Run screenshot batches against a fresh private database and browser."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from fixture import fixture

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = ROOT / 'documentation' / 'screenshots'


def read_checklist(path):
    text = path.read_text()
    modules = {
        '2': 'authentication', '3': 'dashboards', '4': 'users',
        '5': 'configuration', '6': 'guidelines', '7': 'staff',
        '8': 'tags', '9': 'reports', '10': 'search', '12': 'desktop',
    }
    tasks = {}
    for section in re.split(r'^## ', text, flags=re.M)[1:]:
        module = modules[section.split()[0]]
        entries = re.findall(
            r'^- \[[ xX]\] \*\*(SS-\d{3}) — (.*?)\*\*.*?\n'
            r'  - Filename: `([^/`]+)`\n  - Capture: (.+)$', section, flags=re.M)
        for key, title, name, instruction in entries:
            tasks[key] = dict(module=module, title=title, filename=name, checklist=instruction,
                              status='pending')
    if list(tasks) != [f'SS-{index:03d}' for index in range(1, 87)]:
        raise ValueError('Expected exactly SS-001 through SS-086 in order.')
    return tasks


def application_hash():
    """Hash the inputs that control the captured application and desktop build."""
    paths = [ROOT / 'app.py', ROOT / '.streamlit/config.toml',
             ROOT / 'desktop_packager/launcher.py']
    for folder, pattern in (('goodwill', '*.py'), ('styles', '*.css'), ('migrations', '*.sql')):
        paths.extend((ROOT / folder).rglob(pattern))
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(str(path.relative_to(ROOT)).encode() + b'\0' + path.read_bytes() + b'\0')
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checklist', type=Path)
    parser.add_argument('--mysql-bin', type=Path, required=True)
    parser.add_argument('--modules', nargs='+')
    parser.add_argument('--force', nargs='+', default=[])
    parser.add_argument('--desktop-app', type=Path)
    args = parser.parse_args()
    tasks = read_checklist(args.checklist)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest = OUTPUT / 'manifest.json'
    fingerprint = application_hash()
    previous = {}
    if manifest.exists():
        previous = json.loads(manifest.read_text())
        old = previous['tasks'] if previous.get('application_sha256', fingerprint) == fingerprint else {}
        for key, task in tasks.items():
            if key in old and task['filename'] == old[key]['filename']:
                task.update({k: v for k, v in old[key].items() if k not in task or k == 'status'})
    for key in args.force:
        tasks[key].update(status='pending')
        tasks[key].pop('application_limitation', None)
    data = dict(viewport={'width': 1600, 'height': 1200, 'device_scale_factor': 1},
                fixture='Fresh loopback MySQL with synthetic accounts and a local-only SMTP catcher',
                application_sha256=fingerprint, tasks=tasks)
    for finding in ('native_follow_up_login', 'unfiltered_reports'):
        if finding in previous:
            data[finding] = previous[finding]
    temporary = manifest.with_suffix('.new')
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    temporary.replace(manifest)
    with fixture(args.mysql_bin.resolve()) as (directory, mail):
        env = {key: value for key, value in os.environ.items()
               if not key.startswith('GW_ACCEPTANCE_') and key != 'GW_DESKTOP_APP'}
        env.update(mail, GW_E2E_DIR=str(directory), GW_E2E_PYTHON=sys.executable,
                   GW_SCREENSHOTS=str(OUTPUT))
        if args.desktop_app:
            env['GW_DESKTOP_APP'] = str(args.desktop_app.resolve())
        subprocess.run(['node', HERE / 'capture.cjs', *(args.modules or [])],
                       env=env, check=True)


if __name__ == '__main__':
    main()
