from __future__ import annotations

import csv
import io
from pathlib import Path

from .files import FileManager


class DocumentError(RuntimeError):
    pass


class DocumentManager:
    def __init__(self, root: str | Path, files: FileManager | None = None):
        self.files = files or FileManager(root)

    def _target(self, path: str | Path) -> Path:
        return self.files._resolve(path)

    def create(self, path: str | Path, content: str = "") -> str:
        target = self._target(path)
        suffix = target.suffix.lower()
        target.parent.mkdir(parents=True, exist_ok=True)
        if suffix in {".txt", ".md", ".csv"}:
            target.write_text(content, encoding="utf-8")
        elif suffix == ".docx":
            from docx import Document

            document = Document()
            for line in content.splitlines() or [""]:
                document.add_paragraph(line)
            document.save(str(target))
        elif suffix == ".xlsx":
            from openpyxl import Workbook

            workbook = Workbook()
            sheet = workbook.active
            rows = list(csv.reader(io.StringIO(content))) if content.strip() else [[""]]
            for row in rows:
                sheet.append(row)
            workbook.save(str(target))
        elif suffix == ".pdf":
            from reportlab.pdfgen import canvas

            pdf = canvas.Canvas(str(target))
            pdf.setFont("Helvetica", 11)
            y = 800
            for line in content.splitlines() or [""]:
                pdf.drawString(40, y, line.encode("latin-1", "replace").decode("latin-1"))
                y -= 16
                if y < 40:
                    pdf.showPage()
                    pdf.setFont("Helvetica", 11)
                    y = 800
            pdf.save()
        else:
            raise DocumentError(f"Format non pris en charge : {suffix}")
        return str(target.relative_to(self.files.root))

    def read(self, path: str | Path) -> str:
        target = self._target(path)
        if not target.is_file():
            raise DocumentError("Le document est introuvable.")
        suffix = target.suffix.lower()
        if suffix in {".txt", ".md", ".csv"}:
            return target.read_text(encoding="utf-8")
        if suffix == ".docx":
            from docx import Document

            return "\n".join(paragraph.text for paragraph in Document(str(target)).paragraphs)
        if suffix == ".xlsx":
            from openpyxl import load_workbook

            workbook = load_workbook(str(target), read_only=True, data_only=True)
            lines = []
            for sheet in workbook.worksheets:
                for row in sheet.iter_rows(values_only=True):
                    lines.append(" | ".join("" if value is None else str(value) for value in row))
            workbook.close()
            return "\n".join(lines)
        if suffix == ".pdf":
            from pypdf import PdfReader

            return "\n".join(page.extract_text() or "" for page in PdfReader(str(target)).pages)
        raise DocumentError(f"Format non pris en charge : {suffix}")
