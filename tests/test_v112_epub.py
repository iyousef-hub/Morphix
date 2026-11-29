"""Morphix 1.12: EPUB tools (PDF → EPUB, images → EPUB, EPUB → PDF), languages and right-to-left books."""
import os
import sys
import zipfile
from pathlib import Path
from xml.dom import minidom

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import epub_engine as ee
import pymupdf


def _pdf(path, paragraphs, heading='Chapter', rtl=False, font='DejaVu Sans'):
    html = ''.join(f'<p>{p}</p>' for p in paragraphs)
    direction = " dir='rtl'" if rtl else ''
    story = pymupdf.Story(html=f"<div{direction}><h1>{heading}</h1>{html}</div>", user_css=f"* {{font-family:'{font}'}}")
    writer = pymupdf.DocumentWriter(str(path))
    box = pymupdf.paper_rect('a5')
    more = 1
    while more:
        dev = writer.begin_page(box)
        more, _ = story.place(box + (36, 40, -36, -40))
        story.draw(dev)
        writer.end_page()
    writer.close()
    return path


def _check_epub(path, lang, rtl):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert names[0] == 'mimetype' and z.getinfo('mimetype').compress_type == zipfile.ZIP_STORED
        assert z.read('mimetype') == b'application/epub+zip'
        for n in names:
            if n.endswith(('.xhtml', '.opf', '.ncx', '.xml')):
                minidom.parseString(z.read(n))          # well-formed XML
        opf = z.read('OEBPS/content.opf').decode()
        assert f'<dc:language>{lang}</dc:language>' in opf
        assert ('page-progression-direction="rtl"' in opf) is rtl
        assert 'properties="nav"' in opf
    return names


def test_language_detection():
    assert ee.detect_language('هذا كتاب عربي عن الحاسوب والبرمجة') == 'ar'
    assert ee.detect_language('این یک کتاب فارسی است که چگونه پژوهش گچ') == 'fa'
    assert ee.detect_language('The book is about the history of the city and it is good for you') == 'en'
    assert ee.detect_language('Le livre est dans la maison et il est très content de nous') == 'fr'
    assert ee.detect_language('El libro es de los niños y no se puede ver con el sol') == 'es'
    assert ee.detect_language('Das ist ein Buch und es ist nicht von mir auf dem Tisch') == 'de'
    assert ee.detect_language('Это тестовый текст на русском языке') == 'ru'
    assert ee.detect_language('这是一个中文测试文本') == 'zh'
    assert ee.detect_language('これは日本語のテストです。ひらがなとカタカナ') == 'ja'
    assert ee.detect_language('이것은 한국어 테스트 문장입니다') == 'ko'
    assert ee.detect_language('זהו ספר בעברית על מחשבים') == 'he'


def test_clean_text_arabic_fixes():
    assert ee.clean_text('األول') == 'الأول'
    assert ee.clean_text('كلمةEnglish رقم1') == 'كلمة English رقم 1'
    assert ee.clean_text('reﬂow') == 'reflow'


def test_english_pdf_to_epub_and_back(tmp_path):
    src = _pdf(tmp_path / 'en.pdf', [f'This is paragraph {i} of the English book. ' * 3 for i in range(60)], 'Chapter One')
    out = ee.pdf_to_epub([src], tmp_path)[0]
    _check_epub(out, 'en', False)
    chapter = zipfile.ZipFile(out).read('OEBPS/ch001.xhtml').decode()
    assert abs(chapter.count('<p ') - 60) <= 3 and 'paragraph 1 of' in chapter          # lines were joined into paragraphs
    pdf = ee.epub_to_pdf([out], tmp_path)[0]
    with pymupdf.open(pdf) as d:
        assert len(d) > 3 and 'paragraph 5' in ''.join(p.get_text() for p in d)


def test_arabic_book_is_right_to_left(tmp_path):
    src = _pdf(tmp_path / 'ar.pdf', ['هذه الفقرة رقم %d من الكتاب العربي التجريبي مع كلمة English داخل الجملة.' % i for i in range(50)],
               'الفصل الأول', rtl=True)
    out = ee.pdf_to_epub([src], tmp_path)[0]
    _check_epub(out, 'ar', True)
    z = zipfile.ZipFile(out)
    chapter = z.read('OEBPS/ch001.xhtml').decode()
    assert 'dir="rtl"' in chapter and 'class="rtl"' in chapter and 'English' in chapter
    assert 'direction: rtl' in z.read('OEBPS/style.css').decode()


def test_language_can_be_chosen_and_fixed_layout(tmp_path):
    src = _pdf(tmp_path / 'fr.pdf', ['Le livre est dans la maison et il est très content.'] * 20)
    out = ee.pdf_to_epub([src], tmp_path, language='fr', mode='fixed')[0]
    names = _check_epub(out, 'fr', False)
    assert any(n.endswith('.jpg') for n in names)
    assert 'rendition:layout' in zipfile.ZipFile(out).read('OEBPS/content.opf').decode()


def test_several_images_make_one_epub(tmp_path):
    from PIL import Image, ImageDraw
    paths = []
    for i in range(3):
        im = Image.new('RGB', (600, 800), 'white')
        ImageDraw.Draw(im).text((100, 100), f'PAGE {i + 1}', fill='black')
        p = tmp_path / f'p{i}.png'
        im.save(p)
        paths.append(p)
    out = ee.images_to_epub(paths, tmp_path, mode='fixed', title='Photos')
    assert len(out) == 1
    names = _check_epub(out[0], 'en', False)
    assert len([n for n in names if n.startswith('OEBPS/page')]) == 3


def test_dispatch_and_menus(tmp_path):
    from main import ACTIONS, supported_actions
    from file_intelligence import selection_profile
    from engine_core import execute
    import tools_library
    for key in ('pdf_epub', 'epub_pdf', 'images_epub'):
        assert key in ACTIONS
        assert any(key in keys for _, keys in tools_library.GROUPS)
    assert selection_profile(['/x/a.epub']) == 'ebook_single'
    assert 'epub_pdf' in supported_actions(['/x/a.epub'])
    assert 'pdf_epub' in supported_actions(['/x/a.pdf'])
    assert 'images_epub' in supported_actions(['/x/a.png', '/x/b.png'])
    assert 'images_epub' in supported_actions(['/x/a.png', '/x/b.pdf'])


def test_arabic_labels_exist():
    from i18n_ar import AR
    for key in ('PDF → EPUB (Kindle)', 'Images / PDFs → one EPUB', 'To EPUB', 'Book type'):
        assert key in AR
