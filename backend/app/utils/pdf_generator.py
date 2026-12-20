from typing import Iterable, Sequence


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf_document(
    title: str,
    subtitle: str,
    meta_rows: Sequence[tuple[str, str]],
    table_headers: Sequence[str],
    table_rows: Iterable[Sequence[str]],
    footer_note: str = "DEMO SYSTEM - Fictional data & simulated transactions only. Not for live financial use.",
) -> bytes:
    """Minimal pure-Python PDF 1.4 generator with zero native DLL dependencies."""
    lines: list[tuple[str, int, str]] = []
    lines.append((f"Aurelia Gold CRM - {title}", 14, "F2"))
    lines.append((subtitle, 10, "F1"))
    lines.append(("", 8, "F1"))

    for label, value in meta_rows:
        lines.append((f"{label}: {value}", 9, "F1"))
    lines.append(("", 8, "F1"))

    header_line = " | ".join(str(h) for h in table_headers)
    lines.append((header_line, 9, "F2"))
    lines.append(("-" * min(95, max(40, len(header_line))), 8, "F1"))

    rows_list = list(table_rows)
    if not rows_list:
        lines.append(("No records found.", 9, "F1"))
    else:
        for row in rows_list[:45]:
            lines.append((" | ".join(str(c) for c in row), 8, "F1"))

    lines.append(("", 8, "F1"))
    lines.append((footer_note, 8, "F1"))

    stream_cmds = ["BT"]
    y = 800
    for text, size, font in lines:
        if y < 40:
            break
        safe = _pdf_escape(str(text).encode("latin-1", "replace").decode("latin-1"))
        stream_cmds.append(f"/{font} {size} Tf")
        stream_cmds.append(f"1 0 0 1 36 {y} Tm")
        stream_cmds.append(f"({safe}) Tj")
        y -= size + 5
    stream_cmds.append("ET")
    stream_bytes = "\n".join(stream_cmds).encode("latin-1")

    objects: list[bytes] = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n",
        f"6 0 obj << /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1") + stream_bytes + b"\nendstream\nendobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(pdf)
