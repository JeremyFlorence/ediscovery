"""Best-effort text and metadata extraction from common document types.

Heavy/optional dependencies (pypdf, python-docx) are imported lazily so the app
runs without them; unsupported types are recorded rather than raising.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from dataclasses import dataclass
from email import message_from_bytes
from email.utils import parsedate_to_datetime

TEXT_EXTS = {"txt", "log", "md", "rtf"}
CSV_EXTS = {"csv", "tsv"}


@dataclass
class ExtractResult:
    text: str = ""
    title: str = ""
    author: str = ""
    date: dt.date | None = None
    page_count: int | None = None
    status: str = "empty"


def _finish(text: str, **kw) -> ExtractResult:
    text = (text or "").strip()
    kw.setdefault("status", "done" if text else "empty")
    return ExtractResult(text=text, **kw)


def extract(file_obj, ext: str) -> ExtractResult:
    ext = (ext or "").lower()
    data = file_obj.read()
    if isinstance(data, str):
        data = data.encode("utf-8", "replace")

    if ext in TEXT_EXTS or (not ext and _looks_textual(data)):
        return _finish(data.decode("utf-8", "replace"))
    if ext in CSV_EXTS:
        return _extract_csv(data)
    if ext in {"eml"}:
        return _extract_email(data)
    if ext == "pdf":
        return _extract_pdf(data)
    if ext in {"docx"}:
        return _extract_docx(data)
    if ext in {"htm", "html"}:
        return _finish(_strip_html(data.decode("utf-8", "replace")))
    if ext in {"json", "xml", "yaml", "yml"}:
        return _finish(data.decode("utf-8", "replace"))
    return ExtractResult(status="unsupported")


def _looks_textual(data: bytes) -> bool:
    sample = data[:2048]
    if not sample:
        return False
    return b"\x00" not in sample


def _extract_csv(data: bytes) -> ExtractResult:
    text = data.decode("utf-8", "replace")
    try:
        rows = list(csv.reader(io.StringIO(text)))
        flat = "\n".join(" | ".join(r) for r in rows)
        return _finish(flat)
    except csv.Error:
        return _finish(text)


def _extract_email(data: bytes) -> ExtractResult:
    msg = message_from_bytes(data)
    parts = []
    for header in ("From", "To", "Cc", "Subject", "Date"):
        if msg.get(header):
            parts.append(f"{header}: {msg.get(header)}")
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                body += part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body = payload.decode(msg.get_content_charset() or "utf-8", "replace")
    date = None
    if msg.get("Date"):
        try:
            date = parsedate_to_datetime(msg.get("Date")).date()
        except (TypeError, ValueError):
            date = None
    text = "\n".join(parts) + "\n\n" + body
    return _finish(text, title=msg.get("Subject", "")[:512], author=msg.get("From", "")[:255], date=date)


def _extract_pdf(data: bytes) -> ExtractResult:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ExtractResult(status="unsupported")
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or "") for p in reader.pages]
        meta = reader.metadata or {}
        date = None
        raw_date = getattr(meta, "creation_date", None)
        if isinstance(raw_date, dt.datetime):
            date = raw_date.date()
        return _finish(
            "\n\n".join(pages),
            title=(getattr(meta, "title", None) or "")[:512],
            author=(getattr(meta, "author", None) or "")[:255],
            date=date,
            page_count=len(reader.pages),
            status="done" if any(p.strip() for p in pages) else "empty",
        )
    except Exception:
        return ExtractResult(status="error")


def _extract_docx(data: bytes) -> ExtractResult:
    try:
        import docx
    except ImportError:
        return ExtractResult(status="unsupported")
    try:
        document = docx.Document(io.BytesIO(data))
        paras = [p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                paras.append(" | ".join(c.text for c in row.cells))
        props = document.core_properties
        date = props.created.date() if isinstance(props.created, dt.datetime) else None
        return _finish(
            "\n".join(paras),
            title=(props.title or "")[:512],
            author=(props.author or "")[:255],
            date=date,
        )
    except Exception:
        return ExtractResult(status="error")


def _strip_html(html: str) -> str:
    import re

    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html)
