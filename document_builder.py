"""Offline PDF document rendering for Nyoh's Create workspace."""
import re
from io import BytesIO
from xml.sax.saxutils import escape


def safe_filename(value: str) -> str:
    """Return a portable, predictable PDF filename."""
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", str(value or "nyoh-document").strip()).strip("-_")
    return (stem[:70] or "nyoh-document") + ".pdf"


def markdown_to_pdf(title: str, markdown_text: str) -> BytesIO:
    """Render simple Markdown headings, paragraphs and lists into an in-memory PDF."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, PageBreak, ListFlowable,
        ListItem, KeepTogether,
    )

    output = BytesIO()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="NyohTitle", parent=styles["Title"], alignment=TA_LEFT,
        textColor=colors.HexColor("#17231d"), fontSize=23, leading=28,
        spaceAfter=16,
    ))
    styles.add(ParagraphStyle(
        name="NyohH1", parent=styles["Heading1"], textColor=colors.HexColor("#1d5945"),
        spaceBefore=13, spaceAfter=7,
    ))
    styles.add(ParagraphStyle(
        name="NyohH2", parent=styles["Heading2"], textColor=colors.HexColor("#315d4d"),
        spaceBefore=10, spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="NyohBody", parent=styles["BodyText"], leading=15, spaceAfter=7,
        fontSize=9.5,
    ))
    styles.add(ParagraphStyle(
        name="NyohSmall", parent=styles["Normal"], fontSize=8,
        textColor=colors.HexColor("#718078"),
    ))

    doc = SimpleDocTemplate(
        output, pagesize=A4, rightMargin=20*mm, leftMargin=20*mm,
        topMargin=19*mm, bottomMargin=18*mm, title=str(title)[:120],
        author="Nyoh — created by Nyoh Leonard",
    )
    story = [
        Paragraph("NYOH  /  LEARNING STUDIO", styles["NyohSmall"]),
        Spacer(1, 5*mm),
        Paragraph(escape(str(title)[:160]), styles["NyohTitle"]),
        Paragraph("Prepared locally by Nyoh", styles["NyohSmall"]),
        Spacer(1, 7*mm),
    ]
    bullet_buffer = []

    def flush_bullets():
        if bullet_buffer:
            items = [ListItem(Paragraph(item, styles["NyohBody"])) for item in bullet_buffer]
            story.append(ListFlowable(items, bulletType="bullet", leftIndent=16, bulletFontSize=7))
            story.append(Spacer(1, 3))
            bullet_buffer.clear()

    for raw_line in str(markdown_text).splitlines():
        line = raw_line.strip()
        if not line:
            flush_bullets()
            story.append(Spacer(1, 3))
            continue
        if line in {"---", "***", "___"}:
            flush_bullets()
            story.append(Spacer(1, 5))
            continue
        if line.startswith("#"):
            flush_bullets()
            level = len(line) - len(line.lstrip("#"))
            heading = escape(line[level:].strip())
            story.append(Paragraph(heading, styles["NyohH1" if level <= 1 else "NyohH2"]))
            continue
        if line.startswith(("- ", "* ", "+ ")):
            bullet_buffer.append(escape(line[2:]))
            continue
        numbered = re.match(r"^\d+[.)]\s+(.*)$", line)
        if numbered:
            flush_bullets()
            story.append(Paragraph(escape(numbered.group(1)), styles["NyohBody"], bulletText="1."))
            continue
        flush_bullets()
        # Escape all generated text before adding the small safe inline Markdown subset.
        safe = escape(line)
        safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
        safe = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", safe)
        safe = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", safe)
        story.append(Paragraph(safe, styles["NyohBody"]))
    flush_bullets()
    doc.build(story)
    output.seek(0)
    return output
