"""Safe per-chat attachment storage and lightweight content extraction."""
import csv
import io
import json
import re
import uuid
import zipfile
from pathlib import Path

from fastapi import HTTPException, UploadFile

MAX_ATTACHMENTS_PER_MESSAGE = 5
MAX_FILE_BYTES = 15 * 1024 * 1024
TEXT_EXTENSIONS = {"txt", "md", "rtf", "js", "ts", "jsx", "tsx", "json", "html", "css", "scss", "sql", "py", "java", "cpp", "c", "cs", "php", "go", "rs", "rust", "swift", "kt", "kotlin"}
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx"}
SHEET_EXTENSIONS = {"csv", "xlsx", "xls", "ods"}
ALLOWED_EXTENSIONS = TEXT_EXTENSIONS | IMAGE_EXTENSIONS | DOCUMENT_EXTENSIONS | SHEET_EXTENSIONS | {"zip"}
UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "data" / "chat_uploads"


def attachment_kind(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in IMAGE_EXTENSIONS: return "image"
    if ext in SHEET_EXTENSIONS: return "spreadsheet"
    if ext in TEXT_EXTENSIONS: return "code" if ext not in {"txt", "md", "rtf"} else "document"
    if ext == "zip": return "archive"
    return "document"


async def save_upload(upload: UploadFile, user_id: str, chat_id: str) -> tuple[str, bytes, str]:
    filename = Path(upload.filename or "attachment").name
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail=f"{filename}: unsupported file type")
    data = await upload.read(MAX_FILE_BYTES + 1)
    if not data: raise HTTPException(status_code=422, detail=f"{filename}: the file is empty")
    if len(data) > MAX_FILE_BYTES: raise HTTPException(status_code=413, detail=f"{filename}: files must be 15 MB or smaller")
    key = f"{user_id}/{chat_id}/{uuid.uuid4().hex}_{filename}"
    path = UPLOAD_ROOT / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return key, data, filename


def extract_content(filename: str, raw: bytes) -> tuple[str, str, str]:
    """Return (status, extracted text, user-safe error). Never executes content."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    try:
        if ext in TEXT_EXTENSIONS:
            if ext == "rtf":
                from striprtf.striprtf import rtf_to_text
                return "ready", f"[Rich text document: {filename}]\\n{rtf_to_text(raw.decode('utf-8', errors='replace'))[:120_000]}", ""
            text = raw.decode("utf-8", errors="replace")[:120_000]
            if ext in {"js", "ts", "jsx", "tsx", "py", "java", "cpp", "c", "cs", "php", "go", "rs", "rust", "swift", "kt", "kotlin"}:
                symbols = re.findall(r"(?:def|class|function|async\s+function|interface|struct)\s+([A-Za-z_]\w*)", text)
                header = f"[Code file: {filename}. Detected symbols: {', '.join(symbols[:80]) or 'none detected'}]\n"
                return "ready", (header + text)[:120_000], ""
            return "ready", f"[Document: {filename}]\n{text}"[:120_000], ""
        if ext == "csv":
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig", errors="replace"))))[:500]
            header = rows[0] if rows else []
            return "ready", (f"[Spreadsheet: {filename}. Rows read: {len(rows)}. Columns: {', '.join(header[:30])}]\n" + "\n".join(" | ".join(cell[:500] for cell in row) for row in rows))[:120_000], ""
        if ext == "pdf":
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            text = "\n".join((page.extract_text() or "") for page in reader.pages[:40])
            if not text.strip(): return "failed", "", "No readable text was found in this PDF. Try an OCR-enabled scan."
            return "ready", f"[PDF document: {filename}. Pages read: {len(reader.pages)}]\n{text}"[:120_000], ""
        if ext == "docx":
            from docx import Document
            doc = Document(io.BytesIO(raw))
            tables = [" | ".join(str(cell.text) for cell in row.cells) for table in doc.tables for row in table.rows]
            return "ready", (f"[Word document: {filename}]\n" + "\n".join([paragraph.text for paragraph in doc.paragraphs] + tables))[:120_000], ""
        if ext in {"xlsx", "xls", "ods"}:
            if ext == "xlsx":
                from openpyxl import load_workbook
                workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
                sheets = [(sheet.title, [list(row) for row in sheet.iter_rows(values_only=True, max_row=500)]) for sheet in workbook.worksheets[:8]]
            else:
                import pandas as pd
                source = pd.ExcelFile(io.BytesIO(raw), engine="xlrd" if ext == "xls" else "odf")
                sheets = [(name, pd.read_excel(source, sheet_name=name, header=None, nrows=500).fillna("").values.tolist()) for name in source.sheet_names[:8]]
            lines = []
            for sheet_name, rows in sheets:
                lines.append(f"Sheet: {sheet_name}")
                for row in rows: lines.append(" | ".join("" if cell is None else str(cell)[:500] for cell in row))
            return "ready", (f"[Spreadsheet workbook: {filename}. Sheets: {len(sheets)}]\n" + "\n".join(lines))[:120_000], ""
        if ext in IMAGE_EXTENSIONS:
            return "ready", "[Image attached. Visual analysis is available to compatible vision models.]", ""
        if ext == "zip":
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                members = [item for item in archive.infolist() if not item.is_dir() and not item.filename.startswith("__MACOSX/")][:20]
                if any(item.file_size > 5 * 1024 * 1024 for item in members):
                    return "failed", "", "This ZIP contains a file larger than 5 MB and cannot be safely read."
                sections = [f"[ZIP archive: {filename}. Files: {len(members)}]"]
                total = 0
                for member in members:
                    child = Path(member.filename).name
                    ext_name = child.rsplit(".", 1)[-1].lower() if "." in child else ""
                    if not child or ext_name not in TEXT_EXTENSIONS | {"csv"}:
                        continue
                    status, child_text, _ = extract_content(child, archive.read(member))
                    if status == "ready":
                        section = f"\n--- {member.filename} ---\n{child_text[:20_000]}"
                        sections.append(section)
                        total += len(section)
                    if total >= 100_000:
                        break
                return "ready", "\n".join(sections)[:120_000], ""
        return "failed", "", "This file could not be read."
    except Exception:
        return "failed", "", "This file could not be read. It may be encrypted, corrupted, or unsupported."


def attachment_context(attachments) -> list[dict]:
    return [{"id": str(item.id), "name": item.filename, "kind": item.kind, "status": item.extraction_status, "text": (item.extracted_text or "")[:30_000]} for item in attachments if item.extraction_status == "ready"]


def read_storage(key: str) -> bytes:
    return (UPLOAD_ROOT / key).read_bytes()


def render_pdf_pages(raw: bytes, limit: int = 3) -> list[bytes]:
    """Render early PDF pages for vision/OCR fallback on scanned PDFs."""
    import fitz
    document = fitz.open(stream=raw, filetype="pdf")
    try:
        return [document.load_page(index).get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).tobytes("png") for index in range(min(len(document), limit))]
    finally:
        document.close()
