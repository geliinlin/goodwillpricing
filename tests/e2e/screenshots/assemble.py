"""Insert validated SS captures and refresh the template's printed contents table."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
import pdfplumber
from PIL import Image
from pypdf import PdfReader

CHAPTERS = (
    'SYSTEM DESIGN', 'AUTHENTICATION', 'DASHBOARDS', 'USER MANAGEMENT',
    'SYSTEM CONFIGURATION', 'PRICING GUIDELINES', 'STORE STAFF', 'TAGS & HISTORY',
    'REPORTING', 'SHARED BEHAVIOR', 'DATA DESIGN', 'DELIVERY',
)


def place(document, directory, tasks):
    tables = {}
    for table in document.tables:
        if len(table.rows) == 1 and len(table.columns) == 1:
            cell = table.cell(0, 0)
            if cell.paragraphs[0].text == 'INSERT SCREENSHOT HERE':
                filename = cell.paragraphs[1].text
                screenshot = filename.split('_', 1)[0]
                if screenshot in tables:
                    raise ValueError(f'Duplicate placeholder {screenshot}')
                tables[screenshot] = (filename, cell)
    if tables.keys() != tasks.keys():
        raise ValueError('Word placeholders and capture manifest reference different SS identifiers.')

    for key, task in tasks.items():
        filename, cell = tables[key]
        if filename != task['filename']:
            raise ValueError(f'Filename mismatch at {key}')
        if task['status'] != 'captured':
            continue
        contents = (directory / filename).read_bytes()
        if hashlib.sha256(contents).hexdigest() != task['sha256']:
            raise ValueError(f'Screenshot checksum mismatch at {key}')
        with Image.open(io.BytesIO(contents)) as picture:
            if picture.format != 'PNG' or picture.size != (1600, 1200):
                raise ValueError(f'Unexpected image format or resolution at {key}')
        paragraph = cell.paragraphs[0]
        for item in cell.paragraphs[1:]:
            item._p.getparent().remove(item._p)
        paragraph.clear()
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.keep_with_next = True
        inline = paragraph.add_run().add_picture(io.BytesIO(contents), width=Inches(6.55))
        inline._inline.docPr.set('descr', key + '. ' + task['title'])
        inline._inline.docPr.set('title', filename)
        borders = cell._tc.tcPr.find(qn('w:tcBorders'))
        if borders is not None:
            cell._tc.tcPr.remove(borders)
        shading = cell._tc.tcPr.find(qn('w:shd'))
        if shading is not None:
            cell._tc.tcPr.remove(shading)
        row_properties = cell._tc.getparent().find(qn('w:trPr'))
        height = row_properties.find(qn('w:trHeight'))
        if height is not None:
            row_properties.remove(height)


def render(source, directory):
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir',
                    str(directory), str(source)], check=True)
    pdf = directory / (source.stem + '.pdf')
    return pdf, [page.extract_text(extraction_mode='layout') for page in PdfReader(pdf).pages]


def chapter_pages(pages):
    answer = {}
    for index, chapter in enumerate(CHAPTERS, 1):
        pattern = rf'^\s*{index}\s*/\s*{re.escape(chapter)}\s*$'
        matches = [page for page, contents in enumerate(pages, 1)
                   if re.search(pattern, contents, flags=re.M)]
        if not matches:
            raise ValueError(f'Unable to locate rendered start of chapter {index}.')
        answer[index] = matches[0]
    if sorted(set(answer.values())) != list(answer.values()):
        raise ValueError('The rendered chapter starts are out of order.')
    return answer


def refresh_contents(document, page_numbers):
    table = document.tables[0]
    if len(table.rows) != 13 or [cell.text for cell in table.rows[0].cells][-1] != 'Page':
        raise ValueError('Expected a 12-chapter contents table in the supplied document.')
    for index, row in enumerate(table.rows[1:], 1):
        cell = row.cells[-1]
        if not row.cells[-3].text.startswith(f'{index}.'):
            raise ValueError(f'Unexpected contents table row for chapter {index}.')
        runs = cell.paragraphs[0].runs
        if len(runs) != 1:
            raise ValueError(f'Page number formatting is ambiguous for chapter {index}.')
        runs[0].text = str(page_numbers[index])


def validate(source, final, tasks, pages, rendered_pdf, inserted, expected_paragraphs):
    before, after = Document(source), Document(final)
    assert expected_paragraphs == [p.text for p in after.paragraphs]
    assert len(before.tables) == len(after.tables)
    assert len(before.sections) == len(after.sections)
    baseline = len(before.inline_shapes)
    captured = [key for key, task in tasks.items() if task['status'] == 'captured']
    assert len(after.inline_shapes) == baseline + inserted
    locations = {}
    for key in tasks:
        # The captions are retained even if the scenario is pending.
        pattern = rf'Figure\s+{key}\.'
        found = [index for index, page in enumerate(pages, 1) if re.search(pattern, page)]
        if len(found) != 1:
            raise ValueError(f'Expected one rendered figure caption for {key}, found {found}.')
        locations[key] = found[0]
    with pdfplumber.open(rendered_pdf) as pdf:
        for key in captured:
            number = locations[key]
            page = pdf.pages[number - 1]
            caption = next((word for word in page.extract_words()
                            if word['text'] == key + '.'), None)
            if caption is None:
                raise ValueError(f'Cannot locate rendered caption coordinates for {key}.')
            matches = [image for image in page.images
                       if 471 < image['width'] < 473 and 353 < image['height'] < 355
                       and 0 < image['x0'] < image['x1'] < page.width
                       and 0 < image['top'] < image['bottom'] <= caption['top']
                       and caption['top'] - image['bottom'] < 32]
            if len(matches) != 1:
                raise ValueError(f'{key} image and caption did not render together on page {number}.')
    return locations


def revise_instruction(document, key, instruction):
    paragraphs = document.paragraphs
    matches = [index for index, paragraph in enumerate(paragraphs)
               if paragraph.text.startswith(key + '  |  ')]
    if len(matches) != 1:
        raise ValueError(f'Expected one screenshot heading for {key}.')
    runs = paragraphs[matches[0] + 1].runs
    if len(runs) != 1:
        raise ValueError(f'Cannot update the instruction formatting safely for {key}.')
    runs[0].text = instruction


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template', type=Path)
    parser.add_argument('screenshots', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--review-pdf', type=Path, required=True)
    parser.add_argument('--only', help='Insert one pending capture in an already populated document.')
    args = parser.parse_args()
    tasks = json.loads((args.screenshots / 'manifest.json').read_text())['tasks']
    document = Document(args.template)
    insertions = tasks
    if args.only:
        task = tasks[args.only]
        if task['status'] != 'captured':
            raise ValueError(f'{args.only} has no validated capture.')
        revise_instruction(document, args.only, task['checklist'])
        insertions = {args.only: task}
    expected_paragraphs = [paragraph.text for paragraph in document.paragraphs]
    place(document, args.screenshots, insertions)
    inserted = sum(task['status'] == 'captured' for task in insertions.values())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.review_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        draft = work / 'draft.docx'
        final = work / 'verified.docx'
        document.save(draft)
        pdf, pages = render(draft, work)
        page_numbers = chapter_pages(pages)
        old_numbers = [row.cells[-1].text for row in document.tables[0].rows[1:]]
        if old_numbers == [str(number) for number in page_numbers.values()]:
            final = draft
        else:
            refresh_contents(document, page_numbers)
            document.save(final)
            pdf, pages = render(final, work)
            if chapter_pages(pages) != page_numbers:
                raise ValueError('Refreshing the contents table shifted the chapter pages.')
        locations = validate(args.template, final, tasks, pages, pdf, inserted, expected_paragraphs)
        args.output.write_bytes(final.read_bytes())
        args.review_pdf.write_bytes(pdf.read_bytes())
    verification = {'rendered_pages': len(pages), 'chapter_pages': page_numbers,
                    'figure_caption_pages': locations,
                    'preserved_body_paragraphs': True, 'matched_all_figure_captions': True,
                    'revised_instruction': args.only,
                    'captured_figures_and_captions_share_page': True}
    (args.screenshots / 'word-validation.json').write_text(json.dumps(verification, indent=2) + '\n')
    print(f'Verified {len(pages)} rendered pages and {len(locations)} figure captions.')


if __name__ == '__main__':
    main()
