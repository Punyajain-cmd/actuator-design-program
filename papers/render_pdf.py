from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent
PAPERS = [
    "SW-R0_strain_wave_coupon.md",
    "PRS-R0_planetary_roller_screw.md",
    "machines_from_part_tolerance.md",
    "D0_thermal_derate_board.md",
    "motor_duty_and_envelope.md",
    "actuator_modules.md",
    "motors_drives_and_heat.md",
    "sensing_metrology_and_control.md",
    "families_and_robot_integration.md",
    "module_production_and_cost.md",
]


def styles():
    base = getSampleStyleSheet()
    return {
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Times-Bold", fontSize=16, leading=20, spaceAfter=8),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Times-Bold", fontSize=13, leading=16, spaceBefore=10, spaceAfter=6),
        "body": ParagraphStyle("body", parent=base["BodyText"], fontName="Times-Roman", fontSize=10.5, leading=14, spaceAfter=6),
        "meta": ParagraphStyle("meta", parent=base["BodyText"], fontName="Times-Italic", fontSize=10, leading=13, spaceAfter=4),
        "cell": ParagraphStyle("cell", parent=base["BodyText"], fontName="Times-Roman", fontSize=8.5, leading=11),
    }


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    while "`" in text:
        start = text.find("`")
        end = text.find("`", start + 1)
        if end < 0:
            break
        text = text[:start] + "<font face='Courier'>" + text[start + 1 : end] + "</font>" + text[end + 1 :]
    return text


def parse(md: str, st):
    story = []
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
            continue
        if line.startswith("# "):
            story.append(Paragraph(inline(line[2:]), st["h1"]))
        elif line.startswith("## "):
            story.append(Paragraph(inline(line[3:]), st["h2"]))
        elif line.startswith("| "):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append([Paragraph(inline(c), st["cell"]) for c in cells])
                i += 1
            table = Table(rows, hAlign="LEFT")
            width, _ = table.wrap(174 * mm, 1000 * mm)
            if width > 174 * mm:
                table = Table(rows, colWidths=[174 * mm / len(rows[0])] * len(rows[0]), hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.90, 0.93, 0.92)),
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.Color(0.55, 0.60, 0.62)),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story.append(table)
            story.append(Spacer(1, 6))
            continue
        elif line.startswith("- "):
            story.append(Paragraph("• " + inline(line[2:]), st["body"]))
        elif line.endswith("  ") or line in {"Punya Jain"}:
            story.append(Paragraph(inline(line.strip()), st["meta"]))
        else:
            story.append(Paragraph(inline(line), st["body"]))
        i += 1
    return story


def main() -> None:
    st = styles()
    for name in PAPERS:
        src = ROOT / name
        dest = ROOT / (src.stem + ".pdf")
        doc = SimpleDocTemplate(
            str(dest),
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=src.stem,
            author="Punya Jain",
        )
        doc.build(parse(src.read_text(encoding="utf-8"), st))
        print(dest.name, dest.stat().st_size)


if __name__ == "__main__":
    main()
