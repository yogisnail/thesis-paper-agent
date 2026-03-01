"""
pdf_reporter.py
---------------
Generates a structured PDF report of the top-200 ranked papers found by the agent.

Sections:
  1. Methods   — search config, queries, pipeline steps
  2. Summary   — statistics, source breakdown, top-10 table
  3. Results   — full ranked paper cards (up to 200) with abstract
"""

import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable, KeepTogether, PageBreak, Paragraph,
    SimpleDocTemplate, Spacer, Table, TableStyle,
)

PAGE_W, PAGE_H = A4
MARGIN = 2.0 * cm

# ── Colours ──────────────────────────────────────────────────────────────────
DARK_BLUE  = colors.HexColor("#1B3A5C")
MID_BLUE   = colors.HexColor("#2E6DA4")
LIGHT_BLUE = colors.HexColor("#D6E8F7")
ACCENT     = colors.HexColor("#E8A020")
LIGHT_GRAY = colors.HexColor("#F5F5F5")
MID_GRAY   = colors.HexColor("#999999")
TEXT_COL   = colors.HexColor("#2C2C2C")
WHITE      = colors.white

SCORE_COLORS = [
    (0.75, colors.HexColor("#C8F0C8")),
    (0.60, colors.HexColor("#D6E8F7")),
    (0.50, colors.HexColor("#FFF8E7")),
    (0.00, colors.HexColor("#FFE8E8")),
]

def score_color(score: float):
    for threshold, col in SCORE_COLORS:
        if score >= threshold:
            return col
    return LIGHT_GRAY


# ── Styles ───────────────────────────────────────────────────────────────────
def make_styles() -> dict:
    S = {}
    def s(name, **kw):
        S[name] = ParagraphStyle(name, **kw)

    s("cover_title",  fontName="Helvetica-Bold", fontSize=28, textColor=WHITE,
      alignment=TA_CENTER, leading=36, spaceAfter=6)
    s("cover_sub",    fontName="Helvetica",      fontSize=13, textColor=colors.HexColor("#BFD9F0"),
      alignment=TA_CENTER, leading=18)
    s("sec_label",    fontName="Helvetica-Bold", fontSize=10, textColor=WHITE,
      alignment=TA_CENTER, leading=14)
    s("h1",           fontName="Helvetica-Bold", fontSize=17, textColor=DARK_BLUE,
      spaceBefore=16, spaceAfter=5, leading=22)
    s("h2",           fontName="Helvetica-Bold", fontSize=12, textColor=MID_BLUE,
      spaceBefore=12, spaceAfter=4, leading=17)
    s("body",         fontName="Helvetica",      fontSize=9.5, textColor=TEXT_COL,
      leading=14, spaceAfter=5, alignment=TA_JUSTIFY)
    s("body_bold",    fontName="Helvetica-Bold", fontSize=9.5, textColor=TEXT_COL,
      leading=14, spaceAfter=4)
    s("code",         fontName="Courier",        fontSize=8.5, textColor=colors.HexColor("#1A1A2E"),
      leading=13, spaceAfter=3, leftIndent=10, backColor=LIGHT_GRAY)
    s("meta",         fontName="Helvetica",      fontSize=8,   textColor=MID_GRAY,  leading=11)
    s("abstract",     fontName="Helvetica",      fontSize=8.5, textColor=TEXT_COL,
      leading=12, alignment=TA_JUSTIFY)
    s("card_title",   fontName="Helvetica-Bold", fontSize=9.5, textColor=WHITE,     leading=13)
    s("card_rank",    fontName="Helvetica-Bold", fontSize=16,  textColor=WHITE,
      alignment=TA_CENTER, leading=20)
    s("card_score",   fontName="Helvetica-Bold", fontSize=12,  textColor=WHITE,
      alignment=TA_CENTER, leading=15)
    s("caption",      fontName="Helvetica-Oblique", fontSize=8, textColor=MID_GRAY,
      alignment=TA_CENTER, spaceAfter=4)
    s("tbl_hdr",      fontName="Helvetica-Bold", fontSize=8.5, textColor=WHITE,     leading=12)
    s("tbl_cell",     fontName="Helvetica",      fontSize=8.5, textColor=TEXT_COL,  leading=12)
    s("kpi_n",        fontName="Helvetica-Bold", fontSize=30,  textColor=DARK_BLUE,
      alignment=TA_CENTER, leading=34)
    s("kpi_lbl",      fontName="Helvetica",      fontSize=8,   textColor=MID_GRAY,
      alignment=TA_CENTER, leading=11)
    return S


# ── Page decorator ────────────────────────────────────────────────────────────
def _decorate(canvas, doc):
    canvas.saveState()
    w, h = PAGE_W, PAGE_H

    canvas.setFillColor(DARK_BLUE)
    canvas.rect(0, h - 1.1*cm, w, 1.1*cm, fill=1, stroke=0)
    canvas.setFont("Helvetica-Bold", 8.5)
    canvas.setFillColor(WHITE)
    canvas.drawString(MARGIN, h - 0.72*cm, "MSc Thesis  |  BRAIN Study  |  FFD & ADHD")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#90B8D8"))
    canvas.drawRightString(w - MARGIN, h - 0.72*cm, "Wageningen University & Research")

    canvas.setFillColor(LIGHT_GRAY)
    canvas.rect(0, 0, w, 0.85*cm, fill=1, stroke=0)
    canvas.setStrokeColor(colors.HexColor("#DDDDDD"))
    canvas.setLineWidth(0.4)
    canvas.line(0, 0.85*cm, w, 0.85*cm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MID_GRAY)
    canvas.drawCentredString(w/2, 0.28*cm, f"Page {canvas.getPageNumber()}")
    canvas.drawString(MARGIN, 0.28*cm, "Thesis Paper Scraping Agent")
    canvas.drawRightString(w - MARGIN, 0.28*cm,
                           datetime.date.today().strftime("%B %d, %Y"))
    canvas.restoreState()


# ── Helpers ───────────────────────────────────────────────────────────────────
def section_banner(label: str, number: str, S: dict):
    data = [[Paragraph(f"SECTION {number}  |  {label.upper()}", S["sec_label"])]]
    t = Table(data, colWidths=[PAGE_W - 2*MARGIN])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), DARK_BLUE),
        ("TOPPADDING",    (0,0),(-1,-1), 10),
        ("BOTTOMPADDING", (0,0),(-1,-1), 10),
        ("LEFTPADDING",   (0,0),(-1,-1), 16),
    ]))
    return t


def info_table(rows: list, S: dict):
    data = [[Paragraph(f"<b>{k}</b>", S["body"]), Paragraph(v, S["body"])]
            for k, v in rows]
    t = Table(data, colWidths=[4.5*cm, PAGE_W - 2*MARGIN - 4.5*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), LIGHT_BLUE),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 10),
        ("LINEBELOW",     (0,0),(-1,-2), 0.3, colors.HexColor("#BBCCDD")),
        ("LINEAFTER",     (0,0),(0,-1),  1.5, MID_BLUE),
    ]))
    return t


# ── Section 1: Methods ────────────────────────────────────────────────────────
def build_methods(S: dict, queries: list, config: dict) -> list:
    story = []
    story.append(section_banner("Methods", "01", S))
    story.append(Spacer(1, 0.4*cm))

    story.append(Paragraph("Pipeline Overview", S["h1"]))
    pipeline = [
        ["#", "Stage",       "Module",                    "Description"],
        ["1", "Search",      "pubmed_scraper.py\nscholar_scraper.py",
         "Query PubMed (Entrez API) and Google Scholar with all queries"],
        ["2", "Normalize",   "main.py",
         "Standardise fields: title, authors, year, abstract, DOI, URL, source"],
        ["3", "Deduplicate", "main.py",
         "Remove duplicates by DOI, then title+source, then URL"],
        ["4", "Rank",        "similarity_ranker.py",
         "Cosine similarity of each abstract vs BRAIN study reference (all-MiniLM-L6-v2)"],
        ["5", "PDF report",  "pdf_reporter.py",
         "Export the top-200 papers by similarity score into this PDF"],
    ]
    col_w = [0.6*cm, 2.5*cm, 4.2*cm, PAGE_W - 2*MARGIN - 7.3*cm]
    pt = Table(pipeline, colWidths=col_w, repeatRows=1)
    pt.setStyle(TableStyle([
        ("BACKGROUND",     (0,0),(-1,0),  DARK_BLUE),
        ("TEXTCOLOR",      (0,0),(-1,0),  WHITE),
        ("FONTNAME",       (0,0),(-1,0),  "Helvetica-Bold"),
        ("FONTSIZE",       (0,0),(-1,-1), 8.5),
        ("ROWBACKGROUNDS", (0,1),(-1,-1), [LIGHT_GRAY, WHITE]),
        ("GRID",           (0,0),(-1,-1), 0.3, colors.HexColor("#CCCCCC")),
        ("TOPPADDING",     (0,0),(-1,-1), 6),
        ("BOTTOMPADDING",  (0,0),(-1,-1), 6),
        ("LEFTPADDING",    (0,0),(-1,-1), 7),
        ("VALIGN",         (0,0),(-1,-1), "TOP"),
    ]))
    story.append(pt)
    story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph("Search Configuration", S["h1"]))
    story.append(info_table([
        ("Year range",        f"{config.get('year_start',2020)} – {config.get('year_end',2025)}"),
        ("Max results/query", "100 (PubMed)  |  30 (Google Scholar)"),
        ("Min similarity",    f"{config.get('min_similarity',0.40)}  (cosine similarity threshold)"),
        ("Top-N in PDF",      f"{config.get('top_n',200)} papers"),
        ("Embedding model",   "all-MiniLM-L6-v2  (sentence-transformers, 384-dim)"),
        ("Deduplication",     "DOI  ->  title+source  ->  URL"),
    ], S))
    story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph("Search Queries", S["h1"]))
    story.append(Paragraph(
        f"The agent ran <b>{len(queries)}</b> queries across both databases:", S["body"]))
    q_rows = [[Paragraph(f"<b>Q{i+1}</b>", S["body_bold"]),
               Paragraph(q, S["code"])] for i, q in enumerate(queries)]
    qt = Table(q_rows, colWidths=[1.0*cm, PAGE_W - 2*MARGIN - 1.0*cm])
    qt.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), LIGHT_GRAY),
        ("TOPPADDING",    (0,0),(-1,-1), 5),
        ("BOTTOMPADDING", (0,0),(-1,-1), 5),
        ("LEFTPADDING",   (0,0),(-1,-1), 8),
        ("LINEBELOW",     (0,0),(-1,-2), 0.3, colors.HexColor("#DDDDDD")),
        ("VALIGN",        (0,0),(-1,-1), "MIDDLE"),
    ]))
    story.append(qt)
    story.append(PageBreak())
    return story


# ── Section 2: Summary ────────────────────────────────────────────────────────
def build_summary(S: dict, all_papers: list, ranked: list, config: dict) -> list:
    story = []
    story.append(section_banner("Summary", "02", S))
    story.append(Spacer(1, 0.4*cm))

    total     = len(all_papers)
    n_ranked  = len(ranked)
    top_n     = config.get("top_n", 200)
    shown     = min(n_ranked, top_n)
    n_pubmed  = sum(1 for p in all_papers if p.get("source") == "pubmed")
    n_scholar = sum(1 for p in all_papers if p.get("source") == "scholar")
    avg_score = (sum(p.get("similarity_score", 0) for p in ranked) / n_ranked
                 if n_ranked else 0)

    # KPIs
    kpis = [
        (str(total),           "Papers collected"),
        (str(n_ranked),        f"Above {config.get('min_similarity',0.40)} threshold"),
        (str(shown),           "Papers in this PDF"),
        (f"{avg_score:.2f}",   "Avg similarity score"),
    ]
    kw = (PAGE_W - 2*MARGIN) / 4
    kt = Table(
        [[Paragraph(v, S["kpi_n"])   for v, _ in kpis],
         [Paragraph(l, S["kpi_lbl"]) for _, l in kpis]],
        colWidths=[kw]*4,
    )
    kt.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), LIGHT_BLUE),
        ("TOPPADDING",    (0,0),(-1,0),  14),
        ("BOTTOMPADDING", (0,0),(-1,0),  2),
        ("TOPPADDING",    (0,1),(-1,-1), 0),
        ("BOTTOMPADDING", (0,1),(-1,-1), 12),
        ("GRID",          (0,0),(-1,-1), 1.0, WHITE),
    ]))
    story.append(kt)
    story.append(Spacer(1, 0.5*cm))

    # Source breakdown
    story.append(Paragraph("Source Breakdown", S["h1"]))
    src_data = [
        ["Source",         "Papers found", "% of total"],
        ["PubMed",         str(n_pubmed),
         f"{n_pubmed/total*100:.1f}%" if total else "0%"],
        ["Google Scholar", str(n_scholar),
         f"{n_scholar/total*100:.1f}%" if total else "0%"],
        ["Total",          str(total),     "100%"],
    ]
    st = Table(src_data,
               colWidths=[5*cm, 4*cm, PAGE_W - 2*MARGIN - 9*cm],
               repeatRows=1)
    st.setStyle(TableStyle([
        ("BACKGROUND",     (0,0),(-1,0),  DARK_BLUE),
        ("TEXTCOLOR",      (0,0),(-1,0),  WHITE),
        ("FONTNAME",       (0,0),(-1,0),  "Helvetica-Bold"),
        ("FONTNAME",       (0,-1),(-1,-1),"Helvetica-Bold"),
        ("BACKGROUND",     (0,-1),(-1,-1),LIGHT_BLUE),
        ("FONTSIZE",       (0,0),(-1,-1), 9),
        ("GRID",           (0,0),(-1,-1), 0.3, colors.HexColor("#CCCCCC")),
        ("TOPPADDING",     (0,0),(-1,-1), 7),
        ("BOTTOMPADDING",  (0,0),(-1,-1), 7),
        ("LEFTPADDING",    (0,0),(-1,-1), 10),
        ("ROWBACKGROUNDS", (0,1),(-1,-2), [WHITE, LIGHT_GRAY]),
    ]))
    story.append(st)
    story.append(Spacer(1, 0.5*cm))

    # Score legend
    story.append(Paragraph("Similarity Score Legend", S["h1"]))
    leg = [
        ["Score",   "Label",               "Description"],
        [">= 0.75", "Highly relevant",     "Directly covers FFD + ADHD + microbiome"],
        [">= 0.60", "Relevant",            "Covers 2+ major topic areas"],
        [">= 0.50", "Moderately relevant", "Overlaps in method or condition"],
        [">= 0.40", "Low relevance",       "Included but review carefully"],
    ]
    leg_bg = [colors.HexColor("#C8F0C8"), colors.HexColor("#D6E8F7"),
              colors.HexColor("#FFF8E7"), colors.HexColor("#FFE8E8")]
    lt = Table(leg, colWidths=[2*cm, 4.5*cm, PAGE_W - 2*MARGIN - 6.5*cm], repeatRows=1)
    ts_leg = [
        ("BACKGROUND",    (0,0),(-1,0),  DARK_BLUE),
        ("TEXTCOLOR",     (0,0),(-1,0),  WHITE),
        ("FONTNAME",      (0,0),(-1,0),  "Helvetica-Bold"),
        ("FONTSIZE",      (0,0),(-1,-1), 8.5),
        ("GRID",          (0,0),(-1,-1), 0.3, colors.HexColor("#CCCCCC")),
        ("TOPPADDING",    (0,0),(-1,-1), 6),
        ("BOTTOMPADDING", (0,0),(-1,-1), 6),
        ("LEFTPADDING",   (0,0),(-1,-1), 8),
    ]
    for i, c in enumerate(leg_bg):
        ts_leg.append(("BACKGROUND", (0, i+1), (-1, i+1), c))
    lt.setStyle(TableStyle(ts_leg))
    story.append(lt)
    story.append(Spacer(1, 0.5*cm))

    # Top-10 table
    story.append(Paragraph("Top 10 Papers at a Glance", S["h1"]))
    hdr = [Paragraph(h, S["tbl_hdr"]) for h in ["#", "Score", "Title", "Journal", "Year"]]
    rows = [hdr]
    for i, p in enumerate(ranked[:10], 1):
        title = (p.get("title") or "")
        title = title[:85] + "..." if len(title) > 85 else title
        rows.append([
            Paragraph(str(i),                                      S["tbl_cell"]),
            Paragraph(f"<b>{p.get('similarity_score',0):.3f}</b>", S["tbl_cell"]),
            Paragraph(title,                                        S["tbl_cell"]),
            Paragraph((p.get("journal") or "")[:35],               S["tbl_cell"]),
            Paragraph(str(p.get("year", "") or ""),                 S["tbl_cell"]),
        ])
    t10 = Table(rows,
                colWidths=[0.6*cm, 1.4*cm, 8.5*cm, 3.2*cm, 1.3*cm],
                repeatRows=1)
    t10.setStyle(TableStyle([
        ("BACKGROUND",     (0,0),(-1,0),  DARK_BLUE),
        ("ROWBACKGROUNDS", (0,1),(-1,-1), [WHITE, LIGHT_GRAY]),
        ("FONTSIZE",       (0,0),(-1,-1), 8),
        ("GRID",           (0,0),(-1,-1), 0.3, colors.HexColor("#CCCCCC")),
        ("TOPPADDING",     (0,0),(-1,-1), 5),
        ("BOTTOMPADDING",  (0,0),(-1,-1), 5),
        ("LEFTPADDING",    (0,0),(-1,-1), 5),
        ("VALIGN",         (0,0),(-1,-1), "TOP"),
    ]))
    story.append(t10)
    story.append(PageBreak())
    return story


# ── Section 3: Results (paper cards) ─────────────────────────────────────────
def build_results(S: dict, ranked: list, top_n: int = 200) -> list:
    story = []
    story.append(section_banner("Results — Top Papers", "03", S))
    story.append(Spacer(1, 0.3*cm))

    papers = ranked[:top_n]
    story.append(Paragraph(
        f"Showing <b>{len(papers)}</b> papers ranked by semantic similarity "
        f"to the BRAIN study reference abstract (highest score first).", S["body"]))
    story.append(Spacer(1, 0.3*cm))

    CW = PAGE_W - 2*MARGIN

    for i, p in enumerate(papers, 1):
        score = p.get("similarity_score", 0.0)
        title = (p.get("title")    or "No title")
        auth  = (p.get("authors")  or "Unknown")
        year  = str(p.get("year")  or "")
        jrnl  = (p.get("journal")  or "")
        doi   = (p.get("doi")      or "")
        url   = (p.get("url")      or "")
        src   = (p.get("source")   or "").upper()
        abst  = (p.get("abstract") or "No abstract available.")
        if len(abst) > 450:
            abst = abst[:447] + "..."

        bg = score_color(score)

        # Header row: rank | title | score
        hdr_data = [[
            Paragraph(f"#{i}",          S["card_rank"]),
            Paragraph(title,            S["card_title"]),
            Paragraph(f"{score:.3f}<br/>score", S["card_score"]),
        ]]
        hdr = Table(hdr_data, colWidths=[1.1*cm, CW - 3.1*cm, 2.0*cm])
        hdr.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(-1,-1), DARK_BLUE),
            ("TOPPADDING",    (0,0),(-1,-1), 7),
            ("BOTTOMPADDING", (0,0),(-1,-1), 7),
            ("LEFTPADDING",   (0,0),(-1,-1), 7),
            ("VALIGN",        (0,0),(-1,-1), "MIDDLE"),
        ]))

        # Meta row
        meta_str = (
            f"<b>Authors:</b> {auth[:90]}{'...' if len(auth)>90 else ''}  "
            f"<b>Year:</b> {year}  "
            f"<b>Journal:</b> {jrnl[:55]}{'...' if len(jrnl)>55 else ''}  "
            f"<b>Source:</b> {src}"
        )
        meta_t = Table([[Paragraph(meta_str, S["meta"])]], colWidths=[CW])
        meta_t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(-1,-1), bg),
            ("TOPPADDING",    (0,0),(-1,-1), 5),
            ("BOTTOMPADDING", (0,0),(-1,-1), 4),
            ("LEFTPADDING",   (0,0),(-1,-1), 9),
            ("LINEBELOW",     (0,0),(-1,-1), 0.3, colors.HexColor("#CCCCCC")),
        ]))

        # Abstract row
        abst_t = Table([[Paragraph(f"<b>Abstract:</b> {abst}", S["abstract"])]],
                       colWidths=[CW])
        abst_t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(-1,-1), bg),
            ("TOPPADDING",    (0,0),(-1,-1), 4),
            ("BOTTOMPADDING", (0,0),(-1,-1), 4),
            ("LEFTPADDING",   (0,0),(-1,-1), 9),
            ("RIGHTPADDING",  (0,0),(-1,-1), 9),
            ("LINEBELOW",     (0,0),(-1,-1), 0.3, colors.HexColor("#CCCCCC")),
        ]))

        # DOI/URL row
        link = doi or url or "—"
        doi_t = Table([[Paragraph(
            f"<b>DOI/URL:</b> <font name='Courier' size='7.5'>{link[:110]}</font>",
            S["meta"])]], colWidths=[CW])
        doi_t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0),(-1,-1), bg),
            ("TOPPADDING",    (0,0),(-1,-1), 3),
            ("BOTTOMPADDING", (0,0),(-1,-1), 6),
            ("LEFTPADDING",   (0,0),(-1,-1), 9),
        ]))

        story.append(KeepTogether([hdr, meta_t, abst_t, doi_t, Spacer(1, 0.35*cm)]))

    return story


# ── Cover ─────────────────────────────────────────────────────────────────────
def build_cover(S: dict, total: int, ranked: int, shown: int) -> list:
    story = []
    story.append(Spacer(1, 1.2*cm))

    td = [[Paragraph("Thesis Paper<br/>Scraping Agent", S["cover_title"])]]
    tt = Table(td, colWidths=[PAGE_W - 2*MARGIN])
    tt.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), DARK_BLUE),
        ("TOPPADDING",    (0,0),(-1,-1), 36),
        ("BOTTOMPADDING", (0,0),(-1,-1), 36),
    ]))
    story.append(tt)

    sd = [[Paragraph("BRAIN Study — Few-Foods Diet (FFD) &amp; ADHD", S["cover_sub"])]]
    st = Table(sd, colWidths=[PAGE_W - 2*MARGIN])
    st.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), MID_BLUE),
        ("TOPPADDING",    (0,0),(-1,-1), 12),
        ("BOTTOMPADDING", (0,0),(-1,-1), 12),
    ]))
    story.append(st)
    story.append(Spacer(1, 0.6*cm))
    story.append(HRFlowable(width="100%", thickness=3, color=ACCENT, spaceAfter=0.6*cm))

    story.append(Paragraph(
        "This report presents the <b>top-ranked academic papers</b> retrieved by the "
        "automated literature search agent. Papers were collected from <b>PubMed</b> and "
        "<b>Google Scholar</b>, deduplicated, and ranked by semantic similarity to the "
        "BRAIN study reference abstract using the <i>all-MiniLM-L6-v2</i> sentence transformer.",
        S["body"]))
    story.append(Spacer(1, 0.8*cm))

    kw = (PAGE_W - 2*MARGIN) / 3
    kt = Table(
        [[Paragraph(str(total),  S["kpi_n"]),
          Paragraph(str(ranked), S["kpi_n"]),
          Paragraph(str(shown),  S["kpi_n"])],
         [Paragraph("Papers collected",    S["kpi_lbl"]),
          Paragraph("Above threshold",     S["kpi_lbl"]),
          Paragraph("In this report",      S["kpi_lbl"])]],
        colWidths=[kw]*3,
    )
    kt.setStyle(TableStyle([
        ("BACKGROUND",    (0,0),(-1,-1), LIGHT_BLUE),
        ("TOPPADDING",    (0,0),(-1,0),  16),
        ("BOTTOMPADDING", (0,0),(-1,0),  4),
        ("TOPPADDING",    (0,1),(-1,-1), 0),
        ("BOTTOMPADDING", (0,1),(-1,-1), 14),
        ("GRID",          (0,0),(-1,-1), 1, WHITE),
    ]))
    story.append(kt)
    story.append(Spacer(1, 1.0*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MID_GRAY))
    story.append(Spacer(1, 0.3*cm))

    mt = Table([
        [Paragraph("<b>Institution:</b>", S["body"]),
         Paragraph("Wageningen University &amp; Research", S["body"])],
        [Paragraph("<b>Generated:</b>",   S["body"]),
         Paragraph(datetime.date.today().strftime("%B %d, %Y"), S["body"])],
        [Paragraph("<b>Contents:</b>",    S["body"]),
         Paragraph("Section 01 — Methods  |  Section 02 — Summary  |  Section 03 — Results",
                   S["body"])],
    ], colWidths=[3.2*cm, PAGE_W - 2*MARGIN - 3.2*cm])
    mt.setStyle(TableStyle([
        ("TOPPADDING",    (0,0),(-1,-1), 4),
        ("BOTTOMPADDING", (0,0),(-1,-1), 4),
        ("LEFTPADDING",   (0,0),(-1,-1), 0),
    ]))
    story.append(mt)
    story.append(PageBreak())
    return story


# ── Public API ────────────────────────────────────────────────────────────────
def generate_pdf(
    all_papers: list,
    ranked_papers: list,
    queries: list,
    output_path,
    config: dict = None,
) -> Path:
    """
    Build and save the PDF report.

    Args:
        all_papers    : full deduplicated paper list (for stats)
        ranked_papers : papers sorted by similarity_score descending
        queries       : search query strings used by the agent
        output_path   : path where the PDF will be written
        config        : optional dict — year_start, year_end,
                        min_similarity, top_n

    Returns:
        Path to the written PDF file.
    """
    cfg = {"year_start": 2020, "year_end": 2025,
           "min_similarity": 0.40, "top_n": 200}
    if config:
        cfg.update(config)

    top_n  = cfg["top_n"]
    shown  = min(len(ranked_papers), top_n)
    out    = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    S = make_styles()

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=1.8*cm,  bottomMargin=1.4*cm,
        title="Thesis Paper Agent — Top-200 Results",
        author="Wageningen University & Research",
        subject="FFD | ADHD | Gut Microbiome | Multi-omics",
    )

    story = []
    story += build_cover(S, len(all_papers), len(ranked_papers), shown)
    story += build_methods(S, queries, cfg)
    story += build_summary(S, all_papers, ranked_papers, cfg)
    story += build_results(S, ranked_papers, top_n)

    doc.build(story, onFirstPage=_decorate, onLaterPages=_decorate)
    print(f"[pdf_reporter] PDF saved -> {out}  ({shown} papers)")
    return out