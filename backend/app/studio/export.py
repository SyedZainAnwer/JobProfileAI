"""Export document content to DOCX (python-docx) and PDF (PyMuPDF Story, HTML subset).

All text is inserted as plain text (escaped for the PDF's HTML), so content can never inject markup or links.
"""

from __future__ import annotations

import html
import io

from app.studio.content import AnswersContent, CvContent, CvEntry, CvSection, LetterContent

Content = CvContent | LetterContent | AnswersContent

ACCENT = (0x1F, 0x3A, 0x5F)
MUTED = (0x5F, 0x66, 0x70)


def _filename_part(text: str) -> str:
    keep = "".join(ch if ch.isalnum() else "-" for ch in text).strip("-")
    while "--" in keep:
        keep = keep.replace("--", "-")
    return keep[:60] or "document"


def file_stem(*, doc_type: str, company: str, version: int) -> str:
    return f"{_filename_part(doc_type.replace('_', '-'))}_{_filename_part(company)}_v{version}"


# --- DOCX --------------------------------------------------------------------------------------------------------


def to_docx(content: Content) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    for section in doc.sections:
        section.top_margin = section.bottom_margin = Cm(2)
        section.left_margin = section.right_margin = Cm(2.2)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(3)

    def para(text: str = "", *, bold=False, italic=False, size=None, color=None, align=None, after=None, style=None):
        p = doc.add_paragraph(style=style)
        if text:
            run = p.add_run(text)
            run.bold, run.italic = bold, italic
            if size:
                run.font.size = Pt(size)
            if color:
                run.font.color.rgb = RGBColor(*color)
        if align:
            p.alignment = align
        if after is not None:
            p.paragraph_format.space_after = Pt(after)
        return p

    def heading(text: str) -> None:
        p = para(text.upper(), bold=True, size=11, color=ACCENT, after=2)
        p.paragraph_format.space_before = Pt(10)

    def entry(item: CvEntry) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(0)
        p.add_run(item.title).bold = True
        if item.subtitle:
            p.add_run(f" · {item.subtitle}")
        if item.meta:
            para(item.meta, italic=True, size=9.5, color=MUTED, after=1)
        for bullet in item.bullets:
            para(bullet, style="List Bullet", after=0)
        if item.tags:
            para(", ".join(item.tags), size=9.5, color=MUTED, after=2)

    def cv_section(section: CvSection) -> None:
        heading(section.heading)
        if section.text:
            for line in section.text.split("\n"):
                para(line)
        for group in section.groups:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(1)
            p.add_run(f"{group.label}: ").bold = True
            p.add_run(", ".join(group.items))
        for item in section.entries:
            entry(item)

    if isinstance(content, CvContent):
        para(content.header.name, bold=True, size=20, color=ACCENT, after=0)
        if content.header.headline:
            para(content.header.headline, size=12, after=0)
        if content.header.contact:
            para(" · ".join(content.header.contact), size=9.5, color=MUTED, after=4)
        for section in content.sections:
            cv_section(section)
    elif isinstance(content, LetterContent):
        for line in content.sender:
            para(line, size=9.5, color=MUTED, after=0)
        para(after=6)
        for line in content.recipient:
            para(line, after=0)
        if content.date:
            para(content.date, align=WD_ALIGN_PARAGRAPH.RIGHT, after=12)
        para(content.subject, bold=True, after=12)
        para(content.salutation, after=8)
        for paragraph in content.paragraphs:
            para(paragraph, after=8)
        para(content.closing, after=20)
        para(content.signature)
    else:
        for answer in content.answers:
            para(answer.question, bold=True, color=ACCENT, after=2).paragraph_format.space_before = Pt(8)
            for line in answer.answer.split("\n"):
                para(line)

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


# --- PDF ---------------------------------------------------------------------------------------------------------

CSS = """
* { font-family: sans-serif; }
body { font-size: 10pt; line-height: 1.35; color: #1d2228; }
h1 { font-size: 19pt; color: #1f3a5f; margin: 0; }
h2 { font-size: 10.5pt; color: #1f3a5f; margin: 12pt 0 3pt 0; text-transform: uppercase; }
p { margin: 0 0 4pt 0; }
ul { margin: 1pt 0 2pt 14pt; padding: 0; }
li { margin: 0 0 1pt 0; }
.headline { font-size: 11.5pt; margin: 2pt 0 2pt 0; }
.muted { color: #5f6670; font-size: 9pt; }
.entry { margin: 5pt 0 0 0; }
.right { text-align: right; }
.letter p { margin: 0 0 9pt 0; }
.q { color: #1f3a5f; font-weight: bold; margin: 10pt 0 2pt 0; }
"""


def _e(text: str | None) -> str:
    return html.escape(text or "", quote=True)


def _lines(text: str) -> str:
    return "<br>".join(_e(line) for line in text.split("\n"))


def to_html(content: Content) -> str:
    parts: list[str] = []
    if isinstance(content, CvContent):
        parts.append(f"<h1>{_e(content.header.name)}</h1>")
        if content.header.headline:
            parts.append(f'<p class="headline">{_e(content.header.headline)}</p>')
        if content.header.contact:
            parts.append(f'<p class="muted">{" · ".join(_e(c) for c in content.header.contact)}</p>')
        for section in content.sections:
            parts.append(f"<h2>{_e(section.heading)}</h2>")
            if section.text:
                parts.append(f"<p>{_lines(section.text)}</p>")
            for group in section.groups:
                parts.append(f"<p><b>{_e(group.label)}:</b> {_e(', '.join(group.items))}</p>")
            for item in section.entries:
                title = f"<b>{_e(item.title)}</b>" + (f" · {_e(item.subtitle)}" if item.subtitle else "")
                parts.append(f'<p class="entry">{title}</p>')
                if item.meta:
                    parts.append(f'<p class="muted"><i>{_e(item.meta)}</i></p>')
                if item.bullets:
                    parts.append("<ul>" + "".join(f"<li>{_e(b)}</li>" for b in item.bullets) + "</ul>")
                if item.tags:
                    parts.append(f'<p class="muted">{_e(", ".join(item.tags))}</p>')
    elif isinstance(content, LetterContent):
        parts.append('<div class="letter">')
        if content.sender:
            parts.append(f'<p class="muted">{"<br>".join(_e(x) for x in content.sender)}</p>')
        if content.recipient:
            parts.append(f"<p>{'<br>'.join(_e(x) for x in content.recipient)}</p>")
        if content.date:
            parts.append(f'<p class="right">{_e(content.date)}</p>')
        parts.append(f"<p><b>{_e(content.subject)}</b></p>")
        parts.append(f"<p>{_e(content.salutation)}</p>")
        parts += [f"<p>{_lines(p)}</p>" for p in content.paragraphs]
        parts.append(f"<p>{_e(content.closing)}<br><br>{_e(content.signature)}</p>")
        parts.append("</div>")
    else:
        for answer in content.answers:
            parts.append(f'<p class="q">{_e(answer.question)}</p>')
            parts.append(f"<p>{_lines(answer.answer)}</p>")
    return "<body>" + "\n".join(parts) + "</body>"


def to_pdf(content: Content) -> bytes:
    import pymupdf

    story = pymupdf.Story(html=to_html(content), user_css=CSS)
    out = io.BytesIO()
    writer = pymupdf.DocumentWriter(out)
    page = pymupdf.paper_rect("a4")
    area = pymupdf.Rect(page.x0 + 56, page.y0 + 50, page.x1 - 56, page.y1 - 50)
    more = True
    pages = 0
    while more and pages < 20:
        device = writer.begin_page(page)
        more, _ = story.place(area)
        story.draw(device)
        writer.end_page()
        pages += 1
    writer.close()
    return out.getvalue()
