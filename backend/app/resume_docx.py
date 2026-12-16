"""Render a structured resume as an ATS-friendly single-column DOCX."""
import io

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt


def _heading(doc, text):
    p = doc.add_paragraph()
    r = p.add_run(text.upper())
    r.bold = True
    r.font.size = Pt(11)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)


def render(r: dict) -> bytes:
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Pt(42)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(r.get("name") or "Your Name")
    run.bold = True
    run.font.size = Pt(16)
    contact = " | ".join(x for x in [r.get("phone"), r.get("email"), r.get("location"), r.get("linkedin"),
                                     r.get("github"), r.get("portfolio")] if x)
    if contact:
        c = doc.add_paragraph(contact)
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if r.get("headline"):
        h = doc.add_paragraph(r["headline"])
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if r.get("summary"):
        _heading(doc, "Summary")
        doc.add_paragraph(r["summary"])
    if r.get("skills"):
        _heading(doc, "Skills")
        doc.add_paragraph(", ".join(r["skills"]))
    if r.get("experience"):
        _heading(doc, "Experience")
        for e in r["experience"]:
            q = doc.add_paragraph()
            q.add_run(f"{e.get('title', '')}, {e.get('company', '')}").bold = True
            dates = " - ".join(x for x in [e.get("start"), e.get("end")] if x)
            if dates:
                q.add_run(f"   {dates}")
            for b in e.get("bullets", []):
                doc.add_paragraph(b, style="List Bullet")
    if r.get("projects"):
        _heading(doc, "Projects")
        for pr in r["projects"]:
            q = doc.add_paragraph()
            q.add_run(pr.get("name", "")).bold = True
            if pr.get("tech"):
                q.add_run(f"  ({', '.join(pr['tech'])})")
            if pr.get("link"):
                q.add_run(f"  {pr['link']}")
            if pr.get("description"):
                doc.add_paragraph(pr["description"], style="List Bullet")
    if r.get("education"):
        _heading(doc, "Education")
        for ed in r["education"]:
            line = ", ".join(x for x in [ed.get("degree"), ed.get("institution"), ed.get("year")] if x)
            if ed.get("score"):
                line += f" | {ed['score']}"
            doc.add_paragraph(line)
    if r.get("certifications"):
        _heading(doc, "Certifications & Achievements")
        for c in r["certifications"]:
            doc.add_paragraph(c, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
