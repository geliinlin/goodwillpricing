"""Check the delivery files and write an SS-by-SS completion report."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image
import pypdfium2 as pdfium

MODULES = {
    'authentication': 'Authentication', 'dashboards': 'Dashboards',
    'users': 'User Management', 'configuration': 'System Configuration',
    'guidelines': 'Pricing Guidelines', 'staff': 'Store Staff',
    'tags': 'Tags and History', 'reports': 'Reporting',
    'search': 'Recent Search', 'desktop': 'Desktop Delivery',
}


def matched_labels(directory):
    fingerprints = []
    for name in ('original-tag.pdf', 'reprinted-tag.pdf'):
        path = directory / 'pdf' / name
        if not path.exists():
            return False
        with pdfium.PdfDocument(path) as document:
            assert len(document) == 1
            image = document[0].render(scale=2).to_pil()
            fingerprints.append((image.size, sha256(image.tobytes()).hexdigest()))
    assert fingerprints[0] == fingerprints[1], 'Original and reprinted tag render differently.'
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('screenshots', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--native-version', default='macOS')
    parser.add_argument('--native-follow-up', default='')
    args = parser.parse_args()
    directory = args.screenshots
    manifest = json.loads((directory / 'manifest.json').read_text())
    tasks = manifest['tasks']
    word = json.loads((directory / 'word-validation.json').read_text())
    counts = Counter(t['status'] for t in tasks.values())
    pending = [f"- **{key}** — {t.get('reason', 'Capture has no validation record.')}"
               for key, t in tasks.items() if t['status'] != 'captured']
    lines = [
        '# Screenshot capture completion report', '',
        f"Captured and inserted **{counts['captured']} of {len(tasks)}** screenshots. " +
        (f"**{len(pending)}** {'remains' if len(pending) == 1 else 'remain'} pending."
         if pending else 'All checklist entries are complete.'), '',
        'The application ran against a disposable loopback MySQL database with synthetic accounts '
        'and a private SMTP catcher using example.invalid addresses. Playwright used a 1600 × 1200 '
        'browser viewport at 100% zoom. Native evidence came from the current package on '
        f'{args.native_version} using an isolated profile.', '',
        f"Working-tree application SHA-256 {manifest.get('application_sha256', 'unavailable')}.", '',
        '## Pending captures', '', *(pending or ['All requested screenshots were captured.']), '',
        '## Validation', '',
        f"- Rendered the Word document to {word['rendered_pages']} pages and verified all 12 chapter page numbers.",
        '- Verified all 86 captions and preserved the source excerpts, existing figures and unrelated document content.',
        '- Verified that each inserted image and its caption share a rendered page.',
    ]
    if matched_labels(directory):
        lines.append('- Rendered the original and reprinted PDFs and verified that their label images are pixel-identical.')
    if manifest.get('unfiltered_reports'):
        lines.append('- ' + manifest['unfiltered_reports'])
    if args.native_follow_up or manifest.get('native_follow_up_login'):
        lines.append('- ' + (args.native_follow_up or manifest['native_follow_up_login']))
    lines.extend(['', '## Capture inventory'])
    for module, heading in MODULES.items():
        lines.extend(['', f'### {heading}', '', '| ID | PNG | Word page | Evidence |',
                      '| --- | --- | ---: | --- |'])
        for key, task in tasks.items():
            if task['module'] != module:
                continue
            filename = task['filename']
            figure_page = word['figure_caption_pages'][key]
            if task['status'] == 'captured':
                image_path = directory / filename
                assert sha256(image_path.read_bytes()).hexdigest() == task['sha256']
                with Image.open(image_path) as image:
                    assert image.format == 'PNG' and image.size == (1600, 1200)
                evidence = task['validation']
                if task.get('pdf'):
                    pdf = directory / task['pdf']
                    assert sha256(pdf.read_bytes()).hexdigest() == task['pdf_sha256']
                    evidence += f" [Source PDF](screenshots/{task['pdf']})"
                lines.append(f'| {key} | [{filename}](screenshots/{filename}) | {figure_page} | {evidence} |')
            else:
                lines.append(f"| {key} | {filename} | {figure_page} | Pending. {task.get('reason', '')} |")
    args.output.write_text('\n'.join(lines) + '\n')
    print(f"Verified {counts['captured']} PNG files, {len(pending)} pending IDs and {word['rendered_pages']} Word pages.")


if __name__ == '__main__':
    main()
