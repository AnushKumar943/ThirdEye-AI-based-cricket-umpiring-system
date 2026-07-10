from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, KeepTogether
)
import os
from datetime import datetime

REPORT_FOLDER = "static/reports"

def scorecard_logo_path():
    source = os.path.join("static", "images", "thirdeye-logo-transparent.png")
    optimized = os.path.join(REPORT_FOLDER, "thirdeye-logo-pdf.png")
    if os.path.exists(optimized):
        return optimized
    if not os.path.exists(source):
        return None
    try:
        from PIL import Image as PILImage
        os.makedirs(REPORT_FOLDER, exist_ok=True)
        image = PILImage.open(source).convert("RGBA")
        image.thumbnail((180, 180))
        image.save(optimized, optimize=True)
        return optimized
    except Exception:
        return source

def create_pdf_report(row):
    os.makedirs(REPORT_FOLDER, exist_ok=True)

    filename = f"ThirdEye_Report_{row['id']}.pdf"
    path = os.path.join(REPORT_FOLDER, filename)

    c = canvas.Canvas(path, pagesize=A4)
    width, height = A4

    y = height - inch

    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, y, "ThirdEye AI Cricket Analysis Report")

    y -= 35
    c.setFont("Helvetica", 11)

    fields = [
        ("Player/User", row.get("name", "Unknown")),
        ("Email", row.get("email", "-")),
        ("Date", row.get("created_at", "-")),
        ("Module", row.get("module", "-")),
        ("Decision / Result", row.get("decision", "-")),
        ("Ball Speed", f"{row.get('ball_speed', '-')} km/h"),
        ("Bowling Pace Type", row.get("pace_type", "-")),
        ("Pitch Type", row.get("pitch_type", "-")),
        ("Estimated Distance", f"{row.get('estimated_distance', '-')} m"),
        ("Detector Used", row.get("detector_used", "-")),
    ]

    for label, value in fields:
        c.drawString(50, y, f"{label}: {value}")
        y -= 22

    y -= 15
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Note")
    y -= 20

    c.setFont("Helvetica", 10)
    c.drawString(50, y, "This is an AI-assisted cricket practice analysis report, not an official umpiring decision.")

    c.save()
    return path

def create_scorecard_pdf(scorecard):
    os.makedirs(REPORT_FOLDER, exist_ok=True)

    safe_name = "".join(ch for ch in scorecard.get("title", "Scorecard") if ch.isalnum() or ch in (" ", "_", "-")).strip().replace(" ", "_")
    filename = f"ThirdEye_Scorecard_{safe_name or 'Match'}_{datetime.now().strftime('%Y%m%d%H%M%S')}.pdf"
    path = os.path.join(REPORT_FOLDER, filename)

    green_950 = HexColor("#03140d")
    green_800 = HexColor("#0b3b25")
    green_700 = HexColor("#0f5a36")
    green_500 = HexColor("#19a85b")
    lime = HexColor("#a7f56a")
    soft = HexColor("#f4faf6")
    ink = HexColor("#102018")
    line = HexColor("#dbe7df")

    doc = SimpleDocTemplate(
        path,
        pagesize=A4,
        rightMargin=34,
        leftMargin=34,
        topMargin=34,
        bottomMargin=28
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("Brand", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=28, textColor=colors.white, alignment=TA_CENTER, leading=34))
    styles.add(ParagraphStyle("HeroTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=24, textColor=colors.white, alignment=TA_CENTER, leading=28))
    styles.add(ParagraphStyle("HeroSub", parent=styles["Normal"], fontSize=10, textColor=HexColor("#dff7e8"), alignment=TA_CENTER, leading=14))
    styles.add(ParagraphStyle("Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=13, textColor=ink, spaceBefore=8, spaceAfter=8))
    styles.add(ParagraphStyle("Tiny", parent=styles["Normal"], fontSize=8, textColor=HexColor("#6f7f78"), leading=10))
    styles.add(ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8.2, textColor=ink, leading=10))
    styles.add(ParagraphStyle("HeaderCell", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.2, textColor=colors.white, leading=10))

    def p(value, style="Cell"):
        return Paragraph(str(value if value not in (None, "") else "-"), styles[style])

    def score_value(label):
        return str(scorecard.get(label, "-") or "-")

    def themed_table(data, widths=None, header=True):
        table = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
        commands = [
            ("BOX", (0, 0), (-1, -1), 0.6, line),
            ("GRID", (0, 0), (-1, -1), 0.35, line),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        if header:
            commands.extend([
                ("BACKGROUND", (0, 0), (-1, 0), green_800),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ])
        if len(data) > 1:
            commands.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, soft]))
        table.setStyle(TableStyle(commands))
        return table

    def meta_tile(label, value):
        return [p(label, "Tiny"), Paragraph(f"<b>{value}</b>", styles["Cell"])]

    logo_path = scorecard_logo_path()
    logo = Image(logo_path, width=54, height=54) if logo_path and os.path.exists(logo_path) else Paragraph("<b>TE</b>", styles["Brand"])
    header = Table([[logo, Paragraph("THIRDEYE", styles["Brand"]), ""]], colWidths=[72, 371, 72])
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), green_950),
        ("BOX", (0, 0), (-1, -1), 0, green_950),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))

    hero = Table([
        [Paragraph(scorecard.get("title", "Match Scorecard"), styles["HeroTitle"])],
        [Paragraph(f"{score_value('result')} &nbsp;&nbsp; | &nbsp;&nbsp; Player of the Match: {score_value('playerOfMatch')}", styles["HeroSub"])]
    ], colWidths=[515])
    hero.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), green_800),
        ("BOX", (0, 0), (-1, -1), 0, green_800),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))

    story = [header, hero, Spacer(1, 12)]
    summary_data = [
        meta_tile("Current Score", score_value("score")),
        meta_tile("Overs", score_value("overCount")),
        meta_tile("Run Rate", score_value("runRate")),
        meta_tile("Target", score_value("target")),
    ]
    summary = Table([summary_data], colWidths=[129, 129, 129, 128])
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), soft),
        ("BOX", (0, 0), (-1, -1), 0.6, line),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, line),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend([summary, Spacer(1, 8), Paragraph(score_value("chaseLine"), styles["Tiny"]), Spacer(1, 12)])

    innings_list = scorecard.get("innings", []) or []
    if not innings_list:
        story.append(Paragraph("No innings data available.", styles["Section"]))

    for index, innings in enumerate(innings_list, start=1):
        title = f"{index}{'st' if index == 1 else 'nd'} Innings: {innings.get('team', '-')}"
        innings_bar = Table([[
            Paragraph(f"<b>{title}</b>", styles["Cell"]),
            Paragraph(f"<b>{innings.get('score', '0/0')} ({innings.get('overs', '0.0')})</b>", styles["Cell"]),
            Paragraph(f"RR {innings.get('runRate', '0.00')}", styles["Cell"]),
        ]], colWidths=[290, 135, 90])
        innings_bar.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), HexColor("#eef7f1")),
            ("BOX", (0, 0), (-1, -1), 0.5, line),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story.extend([KeepTogether([innings_bar, Spacer(1, 6), Paragraph("Batting Scorecard", styles["Section"])]),])

        batters = innings.get("batters", []) or []
        batting_rows = [[p("Batter", "HeaderCell"), p("Status", "HeaderCell"), p("R", "HeaderCell"), p("B", "HeaderCell"), p("4s", "HeaderCell"), p("6s", "HeaderCell"), p("SR", "HeaderCell")]]
        for row in batters:
            batting_rows.append([
                p(row.get("name")),
                p("out" if row.get("out") else "not out"),
                p(row.get("runs", 0)),
                p(row.get("balls", 0)),
                p(row.get("fours", 0)),
                p(row.get("sixes", 0)),
                p(row.get("sr", "0.00")),
            ])
        if len(batting_rows) == 1:
            batting_rows.append([p("-"), p("-"), p("-"), p("-"), p("-"), p("-"), p("-")])
        story.extend([themed_table(batting_rows, [185, 80, 45, 45, 45, 45, 70]), Spacer(1, 8)])

        bowlers = innings.get("bowlers", []) or []
        bowling_rows = [[p("Bowler", "HeaderCell"), p("Overs", "HeaderCell"), p("M", "HeaderCell"), p("Runs", "HeaderCell"), p("Wkts", "HeaderCell"), p("Avg", "HeaderCell"), p("Eco", "HeaderCell")]]
        for row in bowlers:
            bowling_rows.append([
                p(row.get("name")),
                p(row.get("overs", "0.0")),
                p(row.get("maidens", 0)),
                p(row.get("runs", 0)),
                p(row.get("wickets", 0)),
                p(row.get("average", "-")),
                p(row.get("economy", "0.00")),
            ])
        if len(bowling_rows) == 1:
            bowling_rows.append([p("-"), p("-"), p("-"), p("-"), p("-"), p("-"), p("-")])
        story.extend([Paragraph("Bowling Scorecard", styles["Section"]), themed_table(bowling_rows, [185, 60, 45, 60, 55, 55, 55]), Spacer(1, 8)])

        overs = innings.get("overDetails", []) or []
        if overs:
            over_rows = [[p("Over", "HeaderCell"), p("Bowler", "HeaderCell"), p("Balls", "HeaderCell"), p("Runs", "HeaderCell"), p("Wkts", "HeaderCell"), p("Score", "HeaderCell")]]
            for over in overs:
                over_rows.append([
                    p(over.get("over")),
                    p(over.get("bowler", "-")),
                    p(over.get("balls", "-")),
                    p(over.get("runs", 0)),
                    p(over.get("wickets", 0)),
                    p(over.get("score", "-")),
                ])
            story.extend([Paragraph("Over Wise Details", styles["Section"]), themed_table(over_rows, [44, 115, 190, 50, 50, 66]), Spacer(1, 12)])

    story.append(Spacer(1, 8))
    story.append(Paragraph(f"Generated by ThirdEye on {datetime.now().strftime('%d %b %Y, %I:%M %p')}", styles["Tiny"]))
    doc.build(story)
    return path
