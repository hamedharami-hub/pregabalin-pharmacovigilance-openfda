#!/usr/bin/env python3
"""Build the manuscript-style PDF report from REPORT.md.

Tables and figures are pulled live from results/ and figures/ so the PDF can
never drift from the pipeline outputs. Requires reportlab (build-time only).
"""
from __future__ import annotations

import html
import re
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
MD = Path(__file__).resolve().parent / "REPORT.md"
OUT = Path(__file__).resolve().parent / "REPORT.pdf"

ss = getSampleStyleSheet()
styles = {
    "title": ParagraphStyle("title", parent=ss["Title"], fontSize=17, leading=21, spaceAfter=6),
    "h1": ParagraphStyle("h1", parent=ss["Heading1"], fontSize=13.5, leading=16, spaceBefore=10, spaceAfter=4),
    "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, leading=14, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", parent=ss["BodyText"], fontSize=9.6, leading=13.2, alignment=4, spaceAfter=5),
    "small": ParagraphStyle("small", parent=ss["BodyText"], fontSize=8.4, leading=11, textColor=colors.HexColor("#444444")),
    "cell": ParagraphStyle("cell", parent=ss["BodyText"], fontSize=8.2, leading=10.4),
    "cellb": ParagraphStyle("cellb", parent=ss["BodyText"], fontSize=8.2, leading=10.4, fontName="Helvetica-Bold"),
}


def md_inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
    return text


def styled_table(data, widths, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B6B93")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#BBBBBB")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6F8")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def cell(x, bold=False):
    return Paragraph(md_inline(str(x)), styles["cellb"] if bold else styles["cell"])


def extras_for(heading: str):
    """Data-driven tables/figures inserted at the end of key Results sections."""
    out = []
    W = 170 * mm
    if heading.startswith("3.2"):
        sig = pd.read_csv(ROOT / "results" / "signal_table.csv")
        rob = sig[sig["robust"] == True]  # noqa: E712
        preg = rob[rob["ror_sens"] > 1].sort_values("ror_sens", ascending=False)
        preg = preg[preg[["n_preg_sens", "n_gab_sens"]].min(axis=1) >= 2].head(8)
        gab = rob[rob["ror_sens"] < 1].sort_values("ror_sens")
        gab = gab[gab[["n_preg_sens", "n_gab_sens"]].min(axis=1) >= 5].head(3)
        data = [[cell("Robust signal (sensitivity cohort)", True), cell("n preg / gab", True),
                 cell("Comparative ROR (95% CI)", True)]]
        for r in pd.concat([preg, gab]).itertuples():
            data.append([cell(r.reaction), cell(f"{int(r.n_preg_sens)} / {int(r.n_gab_sens)}"),
                         cell(f"{r.ror_sens:.2f} ({r.ror_sens_low:.2f}–{r.ror_sens_high:.2f})")])
        out += [Paragraph("<b>Table 1.</b> Selected robust comparative signals.", styles["small"]),
                styled_table(data, [70 * mm, 32 * mm, 68 * mm]), Spacer(1, 4),
                Image(str(ROOT / "figures" / "fig4_volcano.png"), width=W, height=W * 0.636),
                Paragraph("<b>Figure 1.</b> Volcano plot, sensitivity cohort, robust signals only.", styles["small"])]
    if heading.startswith("3.3"):
        o = pd.read_csv(ROOT / "results" / "older_adults_summary.csv")
        o = o[o["group"] == "Age 65+"].set_index("drug")
        rows = [("Reports", "n_reports", "{:.0f}"), ("Fall", "fall_pct", "{:.1f}%"),
                ("Fall or fracture", "fall_or_fracture_pct", "{:.1f}%"),
                ("Any fracture", "any_fracture_pct", "{:.1f}%"),
                ("Sedation cluster", "sedation_cluster_pct", "{:.1f}%"),
                ("Hospitalisation", "hospitalization_pct", "{:.1f}%"), ("Death", "death_pct", "{:.1f}%")]
        data = [[cell("Age 65+", True), cell("Pregabalin", True), cell("Gabapentin", True)]]
        for label, col, fmt in rows:
            data.append([cell(label), cell(fmt.format(o.loc["Pregabalin", col])),
                         cell(fmt.format(o.loc["Gabapentin", col]))])
        out += [Paragraph("<b>Table 2.</b> Older-adult (65+) sub-analysis.", styles["small"]),
                styled_table(data, [60 * mm, 55 * mm, 55 * mm]), Spacer(1, 4),
                Image(str(ROOT / "figures" / "fig6_older_adults.png"), width=W, height=W * 0.49),
                Paragraph("<b>Figure 2.</b> Older adults vs adults 18–64.", styles["small"])]
    if heading.startswith("3.4"):
        c = pd.read_csv(ROOT / "results" / "comedication_summary.csv")
        data = [[cell("Stratum", True), cell("Any sedative class", True), cell("Opioid", True), cell("Benzodiazepine", True)]]
        for stratum in ["All reports", "Death reported"]:
            for drug in ["Pregabalin", "Gabapentin"]:
                r = c[(c["stratum"] == stratum) & (c["drug"] == drug)].iloc[0]
                data.append([cell(f"{drug} — {stratum.lower()} (n={int(r.n_reports)})"),
                             cell(f"{r.any_sedative_class_pct:.1f}%"), cell(f"{r.Opioid_pct:.1f}%"),
                             cell(f"{r.Benzodiazepine_pct:.1f}%")])
        out += [Paragraph("<b>Table 3.</b> Co-medication classes by outcome stratum (separate sample, n = 2,080).", styles["small"]),
                styled_table(data, [62 * mm, 38 * mm, 35 * mm, 35 * mm]), Spacer(1, 4),
                Image(str(ROOT / "figures" / "fig8_comedication_by_outcome.png"), width=W, height=W * 0.40),
                Paragraph("<b>Figure 3.</b> Co-medication classes, all reports vs death-outcome reports.", styles["small"])]
    return out


def main() -> None:
    lines = MD.read_text(encoding="utf-8").splitlines()
    story = []
    current_h2 = ""
    pending_extras: list = []
    buffer_para: list[str] = []

    def flush_para():
        if buffer_para:
            story.append(Paragraph(md_inline(" ".join(buffer_para)), styles["body"]))
            buffer_para.clear()

    def flush_extras():
        for e in pending_extras:
            story.append(e)
        pending_extras.clear()

    for raw in lines:
        line = raw.rstrip()
        if line.startswith("### "):
            flush_para(); flush_extras()
            current_h2 = line[4:]
            story.append(Paragraph(md_inline(current_h2), styles["h2"]))
            pending_extras = extras_for(current_h2)
        elif line.startswith("## "):
            flush_para(); flush_extras()
            current_h2 = ""
            story.append(Paragraph(md_inline(line[3:]), styles["h1"]))
        elif line.startswith("# "):
            flush_para()
            story.append(Paragraph(md_inline(line[2:]), styles["title"]))
        elif line.strip() in ("---", ""):
            flush_para()
        elif line.startswith("*Competing") or line.startswith("**Keywords"):
            flush_para()
            story.append(Paragraph(md_inline(line), styles["small"]))
        elif line.startswith("**") and line.endswith("**") and len(line) < 90:
            flush_para()
            story.append(Paragraph(md_inline(line), styles["body"]))
        elif re.match(r"^\d+\. ", line):
            flush_para()
            story.append(Paragraph(md_inline(line), styles["body"]))
        else:
            buffer_para.append(line)
    flush_para(); flush_extras()

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(15 * mm, 10 * mm, "Haramipour H. Gabapentinoid Safety Observatory — comparative FAERS report v1.0 (3 Dec 2026). FAERS reports do not establish causality.")
        canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm,
                            title="Comparative Safety Reporting of Pregabalin and Gabapentin in FAERS",
                            author="Hamed Haramipour")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Wrote {OUT} ({OUT.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
