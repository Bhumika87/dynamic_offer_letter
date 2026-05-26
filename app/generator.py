from __future__ import annotations

import random
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    HRFlowable,
    KeepTogether,
)

BASE_DIR = Path(__file__).resolve().parent.parent
ASSET_DIR = BASE_DIR / "assets"
OUTPUT_DIR = BASE_DIR / "output"
UPLOAD_DIR = BASE_DIR / "runtime_uploads"
OUTPUT_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

DEFAULT_COMPANY = {
    "name": "ABC Company",
    "website": "https://abccompany.com/",
    "offer_type": "Internship",
    "work_mode": "Remote",
    "duration": "3 Months",
    "working_days": "Monday to Friday",
    "ceo_name": "Authorized Signatory",
    "ceo_title": "Founder & CEO / Authorized Signatory",
    "tagline": "Your Company Tagline",
    "theme_color": "#2563eb",
}

# kept for backwards compatibility with old imports/templates
COMPANY = DEFAULT_COMPANY

DESIGNATIONS = [
    "Product Intern",
    "Software Intern",
    "QA Intern",
    "Business Analyst Intern",
    "Marketing Intern",
    "Software Engineer",
    "Product Manager",
    "QA Engineer",
    "Business Analyst",
    "Marketing Executive",
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Arjun", "Sai", "Reyansh", "Ishaan", "Krishna", "Kabir", "Rohan",
    "Ananya", "Diya", "Aadhya", "Kavya", "Ira", "Saanvi", "Meera", "Naina", "Riya", "Avni",
    "Devika", "Pranav", "Harsh", "Ritika", "Shreya", "Kunal", "Neha", "Siddharth", "Tanya", "Yash",
    "Aditi", "Rahul", "Pooja", "Nikhil", "Sneha", "Raghav", "Kritika", "Manav", "Anushka", "Varun",
    "Bhumika", "Priya", "Akash", "Aman", "Sakshi", "Ishita", "Mayank", "Saurabh", "Vivek", "Pallavi",
    "Paras", "Mohd Zaid", "Sanskriti"
]
LAST_NAMES = [
    "Sharma", "Verma", "Iyer", "Nair", "Reddy", "Patel", "Gupta", "Mehta", "Singh", "Kumar",
    "Yadav", "Mishra", "Agarwal", "Jain", "Kapoor", "Malhotra", "Choudhary", "Bansal", "Joshi", "Rao",
    "Menon", "Pillai", "Das", "Mukherjee", "Chatterjee", "Banerjee", "Kulkarni", "Deshmukh", "Shetty", "Naidu", "Rathi"
]
EMAIL_DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "proton.me"]


@dataclass
class Candidate:
    candidate_name: str
    candidate_email: str
    designation: str
    stipend: int
    joining_date: date
    offer_date: date
    offer_id: str


@dataclass
class CompanyProfile:
    name: str = DEFAULT_COMPANY["name"]
    website: str = DEFAULT_COMPANY["website"]
    offer_type: str = DEFAULT_COMPANY["offer_type"]
    work_mode: str = DEFAULT_COMPANY["work_mode"]
    duration: str = DEFAULT_COMPANY["duration"]
    working_days: str = DEFAULT_COMPANY["working_days"]
    ceo_name: str = DEFAULT_COMPANY["ceo_name"]
    ceo_title: str = DEFAULT_COMPANY["ceo_title"]
    tagline: str = DEFAULT_COMPANY["tagline"]
    theme_color: str = DEFAULT_COMPANY["theme_color"]
    logo_path: Optional[Path] = None
    signature_path: Optional[Path] = None

    @classmethod
    def from_form(
        cls,
        company_name: str = "",
        company_website: str = "",
        offer_type: str = "",
        work_mode: str = "",
        duration: str = "",
        working_days: str = "",
        ceo_name: str = "",
        ceo_title: str = "",
        tagline: str = "",
        theme_color: str = "",
        logo_path: Optional[str | Path] = None,
        signature_path: Optional[str | Path] = None,
    ) -> "CompanyProfile":
        def pick(value: str, default: str) -> str:
            return (value or "").strip() or default

        color = pick(theme_color, DEFAULT_COMPANY["theme_color"])
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            color = DEFAULT_COMPANY["theme_color"]

        return cls(
            name=pick(company_name, DEFAULT_COMPANY["name"]),
            website=pick(company_website, DEFAULT_COMPANY["website"]),
            offer_type=pick(offer_type, DEFAULT_COMPANY["offer_type"]),
            work_mode=pick(work_mode, DEFAULT_COMPANY["work_mode"]),
            duration=pick(duration, DEFAULT_COMPANY["duration"]),
            working_days=pick(working_days, DEFAULT_COMPANY["working_days"]),
            ceo_name=pick(ceo_name, DEFAULT_COMPANY["ceo_name"]),
            ceo_title=DEFAULT_COMPANY["ceo_title"],
            tagline=pick(tagline, DEFAULT_COMPANY["tagline"]),
            theme_color=color,
            logo_path=Path(logo_path) if logo_path else None,
            signature_path=Path(signature_path) if signature_path else None,
        )


def _clean_text(value: Optional[str]) -> str:
    return (value or "").strip()


def safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip()).strip("_")
    return cleaned or "Candidate"


def professional_email_for_name(name: str) -> str:
    parts = [p for p in re.split(r"\s+", name.strip().lower()) if p]
    if not parts:
        return f"candidate{random.randint(100,999)}@gmail.com"
    first = re.sub(r"[^a-z0-9]", "", parts[0]) or "candidate"
    last = re.sub(r"[^a-z0-9]", "", parts[-1]) if len(parts) > 1 else "intern"
    variants = [
        f"{first}.{last}",
        f"{first}.{last}{random.randint(10,99)}",
        f"{first}{last}{random.randint(100,999)}",
    ]
    return f"{random.choice(variants)}@{random.choice(EMAIL_DOMAINS)}"


def generate_candidate() -> Candidate:
    first = random.choice(FIRST_NAMES)
    last = random.choice(LAST_NAMES)
    name = f"{first} {last}"
    return Candidate(
        candidate_name=name,
        candidate_email=professional_email_for_name(name),
        designation=random.choice(DESIGNATIONS),
        stipend=random.choice([7000, 10000, 12000, 15000, 18000, 20000, 22000, 25000, 30000, 35000]),
        joining_date=date.today() + timedelta(days=random.randint(7, 45)),
        offer_date=date.today(),
        offer_id=f"{date.today():%Y%m%d}{random.randint(100000, 999999)}",
    )


def _parse_date(value: str) -> date | None:
    value = _clean_text(value)
    if not value:
        return None
    formats = ["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %B %Y", "%d %b %Y"]
    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt).date()
            if 2020 <= parsed.year <= 2100:
                return parsed
        except ValueError:
            pass
    return None


def candidate_from_form(
    candidate_name: str = "",
    candidate_email: str = "",
    designation: str = "",
    stipend: str | int = "",
    joining_date: str = "",
    company: Optional[CompanyProfile] = None,
) -> Candidate:
    """Create candidate data. User-entered fields always override random values."""
    company = company or CompanyProfile()
    cand = Candidate(
        candidate_name="Candidate Name",
        candidate_email="candidate@example.com",
        designation="Software Intern" if company.offer_type.lower() == "internship" else "Software Engineer",
        stipend=10000,
        joining_date=date.today() + timedelta(days=7),
        offer_date=date.today(),
        offer_id=f"{date.today():%Y%m%d}{random.randint(100000, 999999)}",
    )

    name = _clean_text(candidate_name)
    email = _clean_text(candidate_email)
    role = _clean_text(designation)
    stipend_value = _clean_text(str(stipend))
    join_value = _clean_text(joining_date)

    if name:
        cand.candidate_name = name
        cand.candidate_email = professional_email_for_name(name)
    if email:
        cand.candidate_email = email
    if role:
        cand.designation = role
    if stipend_value:
        parsed_stipend = int(float(stipend_value))
        if 0 < parsed_stipend < 1000:
            parsed_stipend *= 100
        cand.stipend = parsed_stipend
    parsed_joining_date = _parse_date(join_value)
    if parsed_joining_date:
        cand.joining_date = parsed_joining_date

    prefix = safe_filename(company.name).upper()[:5] or "OFF"
    cand.offer_id = f"{date.today():%Y%m%d}{random.randint(100000, 999999)}"
    return cand


def inr(amount: int) -> str:
    return f"INR {amount:,.0f}/month"


def _blend_with_white(hex_color: str, white_ratio: float = 0.92):
    """Return a very light version of selected brand color for table/note backgrounds."""
    base = colors.HexColor(hex_color)
    r = base.red * (1 - white_ratio) + white_ratio
    g = base.green * (1 - white_ratio) + white_ratio
    b = base.blue * (1 - white_ratio) + white_ratio
    return colors.Color(r, g, b)


def _theme_alpha(hex_color: str, alpha: float):
    base = colors.HexColor(hex_color)
    return colors.Color(base.red, base.green, base.blue, alpha=alpha)


def _asset_path(filename: str) -> Optional[Path]:
    path = ASSET_DIR / filename
    return path if path.exists() and path.stat().st_size > 0 else None


def _image_from_path(path: Optional[Path], width: float, height: float, align: str = "LEFT") -> Optional[Image]:
    if not path or not Path(path).exists() or Path(path).stat().st_size <= 0:
        return None
    try:
        img = Image(str(path), width=width, height=height)
        img.hAlign = align
        return img
    except Exception:
        return None


def _asset_image(filename: str, width: float, height: float, align: str = "LEFT") -> Optional[Image]:
    return _image_from_path(_asset_path(filename), width, height, align)


def _draw_logo(canvas, x: float, y: float, w: float, h: float, company: CompanyProfile):
    # Dynamic project: use uploaded company logo only. If no logo is uploaded,
    # draw a clean fallback mark using the selected theme color and company name.
    path = company.logo_path if company and company.logo_path else None
    if path:
        try:
            canvas.drawImage(str(path), x, y, width=w, height=h, preserveAspectRatio=True, mask="auto")
            return
        except Exception:
            pass

    # fallback logo using dynamic company initial + name
    theme = colors.HexColor(company.theme_color)
    canvas.setFillColor(theme)
    canvas.roundRect(x, y, 11 * mm, 11 * mm, 3 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawCentredString(x + 5.5 * mm, y + 3.3 * mm, (company.name[:1] or "C").upper())
    canvas.setFillColor(theme)
    canvas.setFont("Helvetica-Bold", 15)
    canvas.drawString(x + 14 * mm, y + 2.7 * mm, company.name[:35])


def _header_footer(canvas, doc, company: CompanyProfile):
    canvas.saveState()
    page_w, page_h = A4
    theme = colors.HexColor(company.theme_color)

    canvas.setFillColor(colors.HexColor("#f8fbff"))
    canvas.rect(0, page_h - 30 * mm, page_w, 30 * mm, fill=1, stroke=0)
    canvas.setFillColor(theme)
    canvas.rect(0, page_h - 1.8 * mm, page_w, 1.8 * mm, fill=1, stroke=0)
    _draw_logo(canvas, 17 * mm, page_h - 23 * mm, 55 * mm, 14 * mm, company)

    canvas.setFillColor(colors.HexColor("#0f172a"))
    canvas.setFont("Helvetica-Bold", 8.7)
    canvas.drawRightString(page_w - 18 * mm, page_h - 15 * mm, company.website)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.setFont("Helvetica", 7.6)
    canvas.drawRightString(page_w - 18 * mm, page_h - 20 * mm, company.tagline)

    canvas.setFillColor(_theme_alpha(company.theme_color, 0.035))
    canvas.setFont("Helvetica-Bold", 56)
    canvas.saveState()
    canvas.translate(page_w / 2, page_h / 2)
    canvas.rotate(35)
    canvas.drawCentredString(0, 0, company.name[:24])
    canvas.restoreState()

    canvas.setFillColor(theme)
    canvas.rect(0, 0, page_w, 1.8 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(theme)
    canvas.setLineWidth(0.9)
    canvas.line(18 * mm, 14 * mm, page_w - 18 * mm, 14 * mm)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.setFont("Helvetica", 7.4)
    canvas.drawString(18 * mm, 9 * mm, f"Confidential - {company.offer_type} Offer Letter")
    canvas.drawRightString(page_w - 18 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _styles(theme_color: str = "#2563eb"):
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        "SmallRight", parent=styles["Normal"], fontSize=8.6, leading=11.5, alignment=TA_RIGHT,
        textColor=colors.HexColor("#334155")
    ))
    styles.add(ParagraphStyle(
        "Body", parent=styles["Normal"], fontSize=9.1, leading=13.4,
        textColor=colors.HexColor("#1f2937"), alignment=TA_LEFT, spaceAfter=2.5
    ))
    styles.add(ParagraphStyle("BodyBold", parent=styles["Body"], fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(
        "Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=9.8, leading=12.5,
        textColor=colors.HexColor(theme_color), spaceBefore=4, spaceAfter=2.5
    ))
    styles.add(ParagraphStyle(
        "Tiny", parent=styles["Normal"], fontSize=7.8, leading=10, textColor=colors.HexColor("#64748b")
    ))
    styles.add(ParagraphStyle(
        "Note", parent=styles["Normal"], fontSize=8.3, leading=10.5, textColor=colors.HexColor("#475569"),
        backColor=_blend_with_white(theme_color, 0.95), borderColor=_blend_with_white(theme_color, 0.72), borderWidth=0.45,
        borderPadding=5.5
    ))
    styles.add(ParagraphStyle(
        "Label", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.0, leading=10.0,
        textColor=colors.HexColor("#0f172a")
    ))
    styles.add(ParagraphStyle(
        "Value", parent=styles["Normal"], fontSize=8.0, leading=10.0,
        textColor=colors.HexColor("#1f2937")
    ))
    return styles


def _details_table(candidate: Candidate, company: CompanyProfile, styles=None) -> Table:
    styles = styles or _styles(company.theme_color)
    pairs = [
        ("Candidate Name", candidate.candidate_name, "Offer Type", company.offer_type),
        ("Candidate Email", candidate.candidate_email, "Work Mode", company.work_mode),
        ("Designation / Role", candidate.designation, "Duration", company.duration),
        ("Company Name", company.name, "Working Days", company.working_days),
        ("Company Website", company.website, "Joining Date", candidate.joining_date.strftime("%d %B %Y")),
        ("Monthly Stipend / Salary", inr(candidate.stipend), "", ""),
    ]
    data = []
    for l1, v1, l2, v2 in pairs:
        data.append([
            Paragraph(l1, styles["Label"]), Paragraph(v1, styles["Value"]),
            Paragraph(l2, styles["Label"]) if l2 else "", Paragraph(v2, styles["Value"]) if v2 else "",
        ])

    table = Table(data, colWidths=[33 * mm, 50 * mm, 33 * mm, 50 * mm], hAlign="CENTER")
    theme_light = _blend_with_white(company.theme_color, 0.93)
    theme_lighter = _blend_with_white(company.theme_color, 0.97)
    theme_border = _blend_with_white(company.theme_color, 0.70)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), theme_light),
        ("BACKGROUND", (0, 2), (-1, 2), theme_lighter),
        ("BACKGROUND", (0, 4), (-1, 4), theme_lighter),
        ("SPAN", (1, 5), (3, 5)),
        ("GRID", (0, 0), (-1, -1), 0.35, theme_border),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.4),
        ("BOX", (0, 0), (-1, -1), 0.7, theme_border),
    ]))
    return table


def _signature_table(styles, company: CompanyProfile) -> Table:
    # Use uploaded signature only. If not uploaded, keep blank space for manual signature.
    sig_img = _image_from_path(company.signature_path, 50 * mm, 14 * mm, align="LEFT")

    left_sig = [
        Paragraph(f"For {company.name}", styles["BodyBold"]),
        Spacer(1, 2.2 * mm),
    ]
    if sig_img:
        left_sig.append(sig_img)
    else:
        left_sig.append(Spacer(1, 14 * mm))
    left_sig.extend([
        HRFlowable(width="76%", thickness=0.75, color=colors.HexColor("#334155")),
        Paragraph(f"<b>{company.ceo_name}</b>", styles["Body"]),
        Paragraph(company.ceo_title, styles["Tiny"]),
        Paragraph(company.name, styles["Tiny"]),
    ])

    right_sig = [
        Paragraph("Accepted by Candidate", styles["BodyBold"]),
        Spacer(1, 17 * mm),
        HRFlowable(width="80%", thickness=0.75, color=colors.HexColor("#334155")),
        Paragraph("Candidate Signature & Date", styles["Tiny"]),
    ]
    sign_table = Table([[left_sig, right_sig]], colWidths=[82 * mm, 82 * mm], hAlign="CENTER")
    sign_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return sign_table



def _clean_clause_text(value: str) -> str:
    """Escape user-entered clause text for ReportLab Paragraph and preserve line breaks."""
    text = (value or "").strip()
    if not text:
        return ""
    return escape(text).replace("\n", "<br/>")


def _apply_clause_placeholders(text: str, candidate: Candidate, company: CompanyProfile) -> str:
    """Allow users to write reusable custom text with placeholders."""
    replacements = {
        "{candidate_name}": candidate.candidate_name,
        "{candidate}": candidate.candidate_name,
        "{role}": candidate.designation,
        "{designation}": candidate.designation,
        "{company}": company.name,
        "{company_name}": company.name,
        "{offer_type}": company.offer_type,
        "{stipend}": inr(candidate.stipend),
        "{salary}": inr(candidate.stipend),
        "{duration}": company.duration,
        "{joining_date}": candidate.joining_date.strftime("%d %B %Y"),
        "{working_days}": company.working_days,
        "{work_mode}": company.work_mode,
    }
    for key, value in replacements.items():
        text = text.replace(key, value)
    return text

def build_offer_pdf(
    candidate: Candidate,
    output_path: Path | None = None,
    company: Optional[CompanyProfile] = None,
    opening_paragraph: str = "",
    offer_confirmation: str = "",
    compensation_clause: str = "",
    confidentiality_clause: str = "",
    acceptance_clause: str = "",
) -> Path:
    company = company or CompanyProfile()
    output_path = output_path or OUTPUT_DIR / f"{safe_filename(candidate.candidate_name)}_Offer_Letter.pdf"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=19 * mm,
        rightMargin=19 * mm,
        topMargin=37 * mm,
        bottomMargin=17 * mm,
    )
    styles = _styles(company.theme_color)
    story = []

    offer_type_lower = (company.offer_type or "offer").strip().lower()
    if offer_type_lower == "internship":
        default_opening = (
            f"We are pleased to offer you the position of <b>{candidate.designation}</b> at <b>{company.name}</b>. "
            f"This offer confirms your selection for an <b>internship</b> opportunity with our team, "
            "subject to the terms and conditions mentioned below."
        )
    elif offer_type_lower in {"full time", "full-time"}:
        default_opening = (
            f"We are pleased to offer you the position of <b>{candidate.designation}</b> at <b>{company.name}</b>. "
            "This offer confirms your selection for a <b>full-time employment</b> opportunity with our team, "
            "subject to the terms and conditions mentioned below."
        )
    else:
        article = "an" if offer_type_lower[:1] in "aeiou" else "a"
        default_opening = (
            f"We are pleased to offer you the position of <b>{candidate.designation}</b> at <b>{company.name}</b>. "
            f"This offer confirms your selection for {article} <b>{company.offer_type}</b> opportunity with our team, "
            "subject to the terms and conditions mentioned below."
        )

    default_offer_confirmation = (
        "During the engagement, you will work with the assigned team on responsibilities aligned with your role. "
        "Your reporting manager may define goals, deliverables, review checkpoints, and expected outcomes during the period."
    )
    default_compensation = (
        f"You will be eligible for a monthly stipend/salary of <b>{inr(candidate.stipend)}</b>. "
        "The payment will be processed as per the company's payment cycle, subject to attendance, "
        "completion of assigned responsibilities, and applicable deductions, if any."
    )
    default_confidentiality = (
        "You agree to maintain strict confidentiality of company information, client data, product designs, source code, "
        "documents, pricing, business plans, and any proprietary information shared during the engagement. "
        "This obligation continues even after completion or termination of the engagement."
    )
    default_acceptance = (
        "Please sign and return a copy of this offer letter as confirmation of your acceptance. By signing, you acknowledge "
        "that you have read, understood, and agreed to the terms of this offer."
    )

    opening_text = _clean_clause_text(_apply_clause_placeholders(opening_paragraph, candidate, company)) or default_opening
    offer_confirmation_text = _clean_clause_text(_apply_clause_placeholders(offer_confirmation, candidate, company)) or default_offer_confirmation
    compensation_text = _clean_clause_text(_apply_clause_placeholders(compensation_clause, candidate, company)) or default_compensation
    confidentiality_text = _clean_clause_text(_apply_clause_placeholders(confidentiality_clause, candidate, company)) or default_confidentiality
    acceptance_text = _clean_clause_text(_apply_clause_placeholders(acceptance_clause, candidate, company)) or default_acceptance

    meta = Table(
        [[Paragraph(
            f"<b>Offer ID:</b> {candidate.offer_id}<br/><b>Date:</b> {candidate.offer_date.strftime('%d %B %Y')}",
            styles["SmallRight"],
        )]],
        colWidths=[64 * mm],
        hAlign="RIGHT",
    )
    meta.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(meta)
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph(f"Dear <b>{candidate.candidate_name}</b>,", styles["Body"]))
    story.append(Spacer(1, 2.5 * mm))
    story.append(Paragraph(opening_text, styles["Body"]))

    story.append(Spacer(1, 4 * mm))
    story.append(_details_table(candidate, company, styles))

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Offer Confirmation", styles["Section"]))
    story.append(Paragraph(offer_confirmation_text, styles["Body"]))

    story.append(Spacer(1, 2.2 * mm))
    story.append(Paragraph("Compensation and Payment", styles["Section"]))
    story.append(Paragraph(compensation_text, styles["Body"]))

    story.append(Spacer(1, 2.2 * mm))
    story.append(Paragraph("Confidentiality Clause", styles["Section"]))
    story.append(Paragraph(confidentiality_text, styles["Body"]))

    story.append(Spacer(1, 2.2 * mm))
    story.append(Paragraph("Acceptance", styles["Section"]))
    story.append(Paragraph(acceptance_text, styles["Body"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        f"This letter is issued digitally by {company.name} and is valid only for the candidate and role mentioned above.",
        styles["Note"],
    ))
    story.append(Spacer(1, 4.8 * mm))
    story.append(KeepTogether([_signature_table(styles, company)]))

    doc.build(
        story,
        onFirstPage=lambda canvas, doc: _header_footer(canvas, doc, company),
        onLaterPages=lambda canvas, doc: _header_footer(canvas, doc, company),
    )
    return output_path


def bulk_generate(count: int, company: Optional[CompanyProfile] = None) -> List[Path]:
    company = company or CompanyProfile()
    count = max(1, min(int(count), 100))
    paths = []
    for _ in range(count):
        cand = generate_candidate()
        cand.offer_id = f"{date.today():%Y%m%d}{random.randint(100000, 999999)}"
        paths.append(build_offer_pdf(cand, company=company))
    return paths
