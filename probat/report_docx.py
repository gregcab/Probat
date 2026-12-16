"""Export a TestSession as a Word (.docx) evidence document."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

from . import __version__
from .session import TestSession, safe_name, status_label

STATUS_COLORS = {
    "Pass": "2E7D32",
    "Fail": "C62828",
    "Blocked": "EF6C00",
    "Info": "1565C0",
    "Not run": "616161",
}


def _shade(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _status_cell(cell, status: str) -> None:
    cell.text = ""
    run = cell.paragraphs[0].add_run(status_label(status))
    run.bold = True
    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    _shade(cell, STATUS_COLORS.get(status, "616161"))


def _label_value_table(doc, rows: list[tuple[str, str]]):
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label, value in rows:
        cells = table.add_row().cells
        cells[0].text = ""
        r = cells[0].paragraphs[0].add_run(label)
        r.bold = True
        _shade(cells[0], "E8EAF6")
        cells[1].text = value or ""
    for row in table.rows:
        row.cells[0].width = Cm(4.5)
        row.cells[1].width = Cm(12.5)
    return table


def _fmt_ts(ts: str) -> str:
    try:
        return datetime.fromisoformat(ts).strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return ts


def default_report_path(session: TestSession) -> Path:
    assert session.folder is not None
    label = "_".join(p for p in (session.test_case_id, session.test_title) if p) or "test"
    return session.folder / f"Preuve_{safe_name(label)}_{session.created[:10]}.docx"


def export_docx(session: TestSession, path: Path | str | None = None) -> Path:
    path = Path(path) if path else default_report_path(session)
    doc = Document()

    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.left_margin = section.right_margin = Cm(2)
    section.top_margin = section.bottom_margin = Cm(1.8)
    usable_width = section.page_width - section.left_margin - section.right_margin
    usable_height = section.page_height - section.top_margin - section.bottom_margin

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10)

    footer = section.footer.paragraphs[0]
    footer.text = f"Preuve de test générée par Probat {__version__} – {datetime.now():%d/%m/%Y %H:%M}"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in footer.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(0x75, 0x75, 0x75)

    title = session.test_title or session.test_case_id or "Preuve de test"
    doc.add_heading(f"Preuve de test – {title}", level=0)

    # Overall result banner
    banner = doc.add_table(rows=1, cols=2)
    banner.alignment = WD_TABLE_ALIGNMENT.LEFT
    banner.cell(0, 0).text = ""
    banner.cell(0, 0).paragraphs[0].add_run("Résultat global").bold = True
    _status_cell(banner.cell(0, 1), session.overall_status)
    banner.cell(0, 0).width = Cm(4.5)
    banner.cell(0, 1).width = Cm(4)
    doc.add_paragraph()

    doc.add_heading("Informations du test", level=1)
    _label_value_table(doc, [
        ("Projet", session.project),
        ("ID du cas de test", session.test_case_id),
        ("Titre du test", session.test_title),
        ("Testeur", session.tester),
        ("Environnement", session.environment),
        ("Version / build", session.version),
        ("Date", _fmt_ts(session.created)),
        ("Nombre d'étapes", str(len(session.steps))),
    ])
    if session.description.strip():
        doc.add_heading("Description / objectif", level=2)
        for line in session.description.strip().splitlines():
            doc.add_paragraph(line)

    if session.steps:
        doc.add_heading("Résumé", level=1)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        for cell, text in zip(hdr, ("N°", "Étape", "Heure", "Statut")):
            cell.text = ""
            cell.paragraphs[0].add_run(text).bold = True
            _shade(cell, "C5CAE9")
        for i, step in enumerate(session.steps, start=1):
            cells = table.add_row().cells
            cells[0].text = str(i)
            cells[1].text = step.caption or step.window_title or f"Étape {i}"
            cells[2].text = _fmt_ts(step.timestamp)[11:]
            _status_cell(cells[3], step.status)
        widths = (Cm(1), Cm(10.5), Cm(2.5), Cm(3))
        for row in table.rows:
            for cell, w in zip(row.cells, widths):
                cell.width = w

        doc.add_heading("Preuves", level=1)
        for i, step in enumerate(session.steps, start=1):
            heading = doc.add_heading(f"Étape {i} – {step.caption or step.window_title or 'Capture'}", level=2)
            heading.paragraph_format.keep_with_next = True
            meta = doc.add_paragraph()
            meta.paragraph_format.keep_with_next = True
            meta.add_run("Statut : ").bold = True
            status_run = meta.add_run(status_label(step.status))
            status_run.bold = True
            status_run.font.color.rgb = RGBColor.from_string(STATUS_COLORS.get(step.status, "616161"))
            meta.add_run("    Heure : ").bold = True
            meta.add_run(_fmt_ts(step.timestamp))
            if step.window_title:
                meta.add_run("    Fenêtre : ").bold = True
                meta.add_run(step.window_title)
            if step.comment.strip():
                p = doc.add_paragraph()
                p.paragraph_format.keep_with_next = True
                p.add_run("Commentaire : ").bold = True
                p.add_run(step.comment.strip())

            img_path = session.image_path(step)
            if img_path.exists():
                with Image.open(img_path) as im:
                    w_px, h_px = im.size
                # Fit inside the page width and ~70% of its height, never upscale
                # beyond 96 dpi natural size.
                natural_w = int(w_px / 96 * 914400)
                width = min(usable_width, natural_w)
                max_h = int(usable_height * 0.7)
                if width * h_px / w_px > max_h:
                    width = int(max_h * w_px / h_px)
                pic_par = doc.add_paragraph()
                pic_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                pic_par.add_run().add_picture(str(img_path), width=width)
            else:
                doc.add_paragraph(f"[image introuvable : {step.image}]")

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path
