from __future__ import annotations

import io
import shutil
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageChops

from fastapi import FastAPI, Form, File, UploadFile
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .generator import (
    candidate_from_form,
    build_offer_pdf,
    bulk_generate,
    COMPANY,
    DESIGNATIONS,
    safe_filename,
    CompanyProfile,
    UPLOAD_DIR,
)

app = FastAPI(title="Dynamic Offer Letter Generator")
BASE_DIR = Path(__file__).resolve().parent.parent
app.mount("/assets", StaticFiles(directory=str(BASE_DIR / "assets")), name="assets")

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def _crop_image_whitespace(source: Path, target: Path, padding: int = 18) -> Path:
    """Crop transparent/white empty space so uploaded logos fit neatly in PDF/header."""
    try:
        img = Image.open(source).convert("RGBA")
        alpha_bbox = img.getchannel("A").getbbox()

        # For JPG/non-transparent images, also trim nearly-white borders.
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        diff = ImageChops.difference(img, bg).convert("L")
        white_bbox = diff.point(lambda v: 255 if v > 12 else 0).getbbox()

        bbox = alpha_bbox or white_bbox
        if white_bbox and alpha_bbox:
            bbox = (
                min(alpha_bbox[0], white_bbox[0]),
                min(alpha_bbox[1], white_bbox[1]),
                max(alpha_bbox[2], white_bbox[2]),
                max(alpha_bbox[3], white_bbox[3]),
            )

        if bbox:
            left = max(0, bbox[0] - padding)
            top = max(0, bbox[1] - padding)
            right = min(img.width, bbox[2] + padding)
            bottom = min(img.height, bbox[3] + padding)
            img = img.crop((left, top, right, bottom))

        img.save(target, format="PNG")
        return target
    except Exception:
        return source


def save_upload(file: Optional[UploadFile], prefix: str) -> Optional[Path]:
    if not file or not file.filename:
        return None
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        return None

    raw_target = UPLOAD_DIR / f"{prefix}_{uuid.uuid4().hex}{ext}"
    with raw_target.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Store normalized PNG so logos/signatures align better in generated PDF.
    normalized_target = UPLOAD_DIR / f"{prefix}_{uuid.uuid4().hex}.png"
    return _crop_image_whitespace(raw_target, normalized_target)


def company_from_form(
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
    logo_file: Optional[UploadFile] = None,
    signature_file: Optional[UploadFile] = None,
) -> CompanyProfile:
    logo_path = save_upload(logo_file, "logo")
    signature_path = save_upload(signature_file, "signature")
    return CompanyProfile.from_form(
        company_name=company_name,
        company_website=company_website,
        offer_type=offer_type,
        work_mode=work_mode,
        duration=duration,
        working_days=working_days,
        ceo_name=ceo_name,
        ceo_title=ceo_title,
        tagline=tagline,
        theme_color=theme_color,
        logo_path=logo_path,
        signature_path=signature_path,
    )


def page_template(message: str = "") -> str:
    options = "".join([f'<option value="{d}"></option>' for d in DESIGNATIONS])
    return f"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Dynamic Offer Letter Generator</title>
  <style>
    :root {{ --ui-brand:#2563eb; --ui-brand-dark:#1e40af; --text:#111827; --muted:#64748b; --bg:#f8fafc; --card:#ffffff; --border:#e5e7eb; }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:Inter, Segoe UI, Arial, sans-serif; background:linear-gradient(180deg,#fbfdff,#f3f6fb); color:var(--text); }}
    header {{ height:82px; display:flex; align-items:center; justify-content:space-between; padding:0 42px; background:rgba(255,255,255,.92); border-bottom:1px solid color-mix(in srgb, var(--ui-brand) 14%, #e5e7eb); position:sticky; top:0; backdrop-filter:blur(10px); z-index:5; }}
    .brand {{ display:flex; align-items:center; gap:12px; font-weight:900; font-size:18px; color:var(--ui-brand); min-width:250px; }}
    .app-logo {{ height:58px; width:210px; object-fit:contain; object-position:left center; display:block; }}
    .brand-text {{ display:none; }}
    .pill {{ background:color-mix(in srgb, var(--ui-brand) 10%, white); color:var(--ui-brand); border:1px solid color-mix(in srgb, var(--ui-brand) 18%, white); padding:10px 16px; border-radius:999px; font-weight:800; font-size:14px; }}
    main {{ max-width:1280px; margin:34px auto; padding:0 24px; display:grid; grid-template-columns:1fr 1fr; gap:28px; }}
    .hero, .card {{ background:var(--card); border:1px solid #e5e7eb; border-radius:26px; padding:30px; box-shadow:0 24px 70px rgba(15,23,42,.08); }}
    .hero h1 {{ font-size:42px; line-height:1.05; margin:0 0 16px; letter-spacing:-1px; }}
    .hero h1 span {{ color:var(--ui-brand); }}
    .hero p {{ color:var(--muted); font-size:17px; line-height:1.7; margin:0; max-width:760px; }}
    .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; margin-top:24px; }}
    .feature {{ padding:16px; border:1px solid color-mix(in srgb, var(--ui-brand) 18%, #e5e7eb); border-radius:18px; background:color-mix(in srgb, var(--ui-brand) 5%, white); }}
    .feature b {{ display:block; margin-bottom:4px; color:var(--ui-brand); }}
    .form-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
    .full {{ grid-column:1/-1; }}
    fieldset {{ border:1px solid color-mix(in srgb, var(--ui-brand) 24%, #e5e7eb); border-radius:18px; padding:18px; margin:16px 0; }}
    legend {{ font-weight:900; color:var(--ui-brand); padding:0 8px; }}
    label {{ display:block; font-size:13px; font-weight:800; margin:10px 0 7px; color:#374151; }}
    input, select, textarea {{ width:100%; padding:12px 13px; border:1px solid #d1d5db; border-radius:14px; font-size:15px; background:#fff; font-family:inherit; }}
    textarea {{ min-height:92px; resize:vertical; line-height:1.55; }}
    input:focus, select:focus, textarea:focus {{ outline:3px solid color-mix(in srgb, var(--ui-brand) 22%, white); border-color:var(--ui-brand); }}
    input[type=color] {{ padding:4px; height:46px; cursor:pointer; }}
    button {{ border:0; padding:14px 18px; border-radius:14px; font-size:15px; font-weight:800; cursor:pointer; }}
    .primary {{ background:var(--ui-brand); color:#fff; width:100%; box-shadow:0 12px 26px color-mix(in srgb, var(--ui-brand) 22%, transparent); }}
    .secondary {{ background:color-mix(in srgb, var(--ui-brand) 12%, white); color:var(--ui-brand); border:1px solid color-mix(in srgb, var(--ui-brand) 18%, white); width:100%; }}
    .note {{ color:#64748b; font-size:13px; line-height:1.6; margin-top:16px; }}
    .success {{ background:#dcfce7; color:#166534; padding:12px 14px; border-radius:12px; margin-bottom:14px; font-weight:700; }}
    footer {{ text-align:center; color:#64748b; margin:26px 0; font-size:13px; }}
    @media(max-width:1000px) {{ main {{ grid-template-columns:1fr; }} header {{ padding:0 20px; }} .app-logo {{ height:50px; width:175px; }} .hero h1 {{ font-size:34px; }} .form-grid {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <img class="app-logo" src="/assets/app_logo.png" alt="Dynamic Offer Letter Generator" />
      <span class="brand-text">Dynamic Offer Letter Generator</span>
    </div>
    <div class="pill">Dynamic Offer Automation</div>
  </header>
  <main>
    <section class="hero">
      <h1>Dynamic <span>Offer Letter</span> Generator</h1>
      <p>Upload company logo, CEO signature, company name, website, offer type, PDF theme color, candidate details, stipend or salary, and generate branded PDF offer letters.</p>
      <div class="grid">
        <div class="feature"><b>Dynamic Company</b> Company name, website, tagline, work mode and duration.</div>
        <div class="feature"><b>Upload Branding</b> Upload company logo and CEO signature from UI.</div>
        <div class="feature"><b>Offer Type</b> Internship, Full Time, Contract or custom offer type.</div>
        <div class="feature"><b>Theme Color</b> Pick PDF brand color dynamically.</div>
      </div>
    </section>
    <section class="card">
      {f'<div class="success">{message}</div>' if message else ''}
      <h2 style="margin:0 0 10px">Generate Offer Letter</h2>
      <form action="/generate" method="post" enctype="multipart/form-data">
        <fieldset>
          <legend>Company Info</legend>
          <div class="form-grid">
            <div><label>Company Name</label><input name="company_name" placeholder="Company Name" autocomplete="off" /></div>
            <div><label>Company Website</label><input name="company_website" placeholder="https://companywebsite.com" autocomplete="off" /></div>
            <div><label>Offer Type</label><select name="offer_type"><option>Internship</option><option>Full Time</option><option>Contract</option><option>Part Time</option></select></div>
            <div><label>Work Mode</label><select name="work_mode"><option>Remote</option><option>Hybrid</option><option>On-site</option></select></div>
            <div><label>Duration / Employment Term</label><input name="duration" placeholder="3 Months / Permanent / 1 Year" autocomplete="off" /></div>
            <div><label>Working Days</label><select name="working_days"><option>Monday to Friday</option><option>Monday to Saturday</option><option>Sunday to Thursday</option><option>Flexible</option></select></div>
            <div><label>CEO / Signatory Name</label><input name="ceo_name" placeholder="Founder Name" autocomplete="off" /></div>
            <div class="full"><label>Company Tagline</label><input name="tagline" placeholder="Company Tagline" autocomplete="off" /></div>
            <div><label>Offer Letter Theme Color</label><input name="theme_color" type="color" value="{COMPANY['theme_color']}" /></div>
            <div><label>Company Logo</label><input name="logo_file" type="file" accept="image/png,image/jpeg,image/webp" /></div>
            <div class="full"><label>CEO Signature Image</label><input name="signature_file" type="file" accept="image/png,image/jpeg,image/webp" /></div>
          </div>
        </fieldset>
        <fieldset>
          <legend>Candidate Info</legend>
          <div class="form-grid">
            <div><label>Candidate Name</label><input name="candidate_name" placeholder="Candidate Name" autocomplete="off" /></div>
            <div><label>Candidate Email</label><input name="candidate_email" placeholder="candidate@email.com" autocomplete="off" /></div>
            <div><label>Designation / Role</label><input name="designation" list="designation_options" placeholder="Select or type role, e.g. Fashion Designer" autocomplete="off" />
              <datalist id="designation_options">{options}</datalist>
            </div>
            <div><label>Salary / Stipend Per Month</label><input name="stipend" type="number" placeholder="10000" min="1000" /></div>
            <div class="full"><label>Joining Date</label><input name="joining_date" type="date" /></div>
          </div>
        </fieldset>
        <fieldset>
          <legend>Offer Letter Content Optional</legend>
          <p class="note" style="margin-top:0">Keep these blank to use professional default wording. Fill any field only if you want custom wording in the PDF.</p>
          <div class="form-grid">
            <div class="full"><label>Opening Paragraph</label><textarea name="opening_paragraph" placeholder="Default: We are pleased to offer you the position..."></textarea></div>
            <div class="full"><label>Offer Confirmation</label><textarea name="offer_confirmation" placeholder="Default: During the engagement, you will work with the assigned team..."></textarea></div>
            <div class="full"><label>Compensation and Payment</label><textarea name="compensation_clause" placeholder="Default: You will be eligible for a monthly stipend/salary..."></textarea></div>
            <div class="full"><label>Confidentiality Clause</label><textarea name="confidentiality_clause" placeholder="Default: You agree to maintain strict confidentiality..."></textarea></div>
            <div class="full"><label>Acceptance Clause</label><textarea name="acceptance_clause" placeholder="Default: Please sign and return a copy of this offer letter..."></textarea></div>
          </div>
        </fieldset>
        <button class="primary" type="submit">Download PDF</button>
      </form>
      <hr style="border:0;border-top:1px solid #e5e7eb;margin:24px 0"/>
      <form action="/bulk" method="post" enctype="multipart/form-data">
        <fieldset>
          <legend>Bulk Generation With Same Company Branding</legend>
          <div class="form-grid">
            <div><label>Company Name</label><input name="company_name" placeholder="Company Name" autocomplete="off" /></div>
            <div><label>Company Website</label><input name="company_website" placeholder="https://companywebsite.com" autocomplete="off" /></div>
            <div><label>Offer Type</label><select name="offer_type"><option>Internship</option><option>Full Time</option><option>Contract</option><option>Part Time</option></select></div>
            <div><label>Work Mode</label><select name="work_mode"><option>Remote</option><option>Hybrid</option><option>On-site</option></select></div>
            <div><label>Duration / Employment Term</label><input name="duration" placeholder="3 Months / Permanent / 1 Year" autocomplete="off" /></div>
            <div><label>Working Days</label><select name="working_days"><option>Monday to Friday</option><option>Monday to Saturday</option><option>Sunday to Thursday</option><option>Flexible</option></select></div>
            <div><label>CEO / Signatory Name</label><input name="ceo_name" placeholder="Founder Name" autocomplete="off" /></div>
            <div class="full"><label>Company Tagline</label><input name="tagline" placeholder="Company Tagline" autocomplete="off" /></div>
            <div><label>Offer Letter Theme Color</label><input name="theme_color" type="color" value="{COMPANY['theme_color']}" /></div>
            <div><label>Logo</label><input name="logo_file" type="file" accept="image/png,image/jpeg,image/webp" /></div>
            <div><label>CEO Signature</label><input name="signature_file" type="file" accept="image/png,image/jpeg,image/webp" /></div>
            <div><label>Bulk Count</label><input name="count" type="number" min="1" max="100" value="10" /></div>
          </div>
        </fieldset>
        <button class="secondary" type="submit">Download Bulk ZIP</button>
      </form>
      <p class="note">Tip: Upload transparent PNG signature for best result. Logo PNG/JPG/WebP supported.</p>
    </section>
  </main>
  <footer>Dynamic professional offer letter automation.</footer>

</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def home():
    return page_template()


@app.post("/generate")
def generate(
    candidate_name: Optional[str] = Form(default=""),
    candidate_email: Optional[str] = Form(default=""),
    designation: Optional[str] = Form(default=""),
    stipend: Optional[str] = Form(default=""),
    joining_date: Optional[str] = Form(default=""),
    company_name: Optional[str] = Form(default=""),
    company_website: Optional[str] = Form(default=""),
    offer_type: Optional[str] = Form(default=""),
    work_mode: Optional[str] = Form(default=""),
    duration: Optional[str] = Form(default=""),
    working_days: Optional[str] = Form(default=""),
    ceo_name: Optional[str] = Form(default=""),
    ceo_title: Optional[str] = Form(default=""),
    tagline: Optional[str] = Form(default=""),
    theme_color: Optional[str] = Form(default=""),
    logo_file: Optional[UploadFile] = File(default=None),
    signature_file: Optional[UploadFile] = File(default=None),
    opening_paragraph: Optional[str] = Form(default=""),
    offer_confirmation: Optional[str] = Form(default=""),
    compensation_clause: Optional[str] = Form(default=""),
    confidentiality_clause: Optional[str] = Form(default=""),
    acceptance_clause: Optional[str] = Form(default=""),
):
    company = company_from_form(
        company_name, company_website, offer_type, work_mode, duration, working_days,
        ceo_name, ceo_title, tagline, theme_color, logo_file, signature_file
    )
    cand = candidate_from_form(candidate_name, candidate_email, designation, stipend, joining_date, company=company)
    path = build_offer_pdf(
        cand,
        company=company,
        opening_paragraph=opening_paragraph or "",
        offer_confirmation=offer_confirmation or "",
        compensation_clause=compensation_clause or "",
        confidentiality_clause=confidentiality_clause or "",
        acceptance_clause=acceptance_clause or "",
    )
    download_name = f"{safe_filename(cand.candidate_name)}_Offer_Letter.pdf"
    return FileResponse(str(path), media_type="application/pdf", filename=download_name)


@app.post("/bulk")
def bulk(
    count: int = Form(default=10),
    company_name: Optional[str] = Form(default=""),
    company_website: Optional[str] = Form(default=""),
    offer_type: Optional[str] = Form(default=""),
    work_mode: Optional[str] = Form(default="Remote"),
    duration: Optional[str] = Form(default="3 Months"),
    working_days: Optional[str] = Form(default="Monday to Friday"),
    ceo_name: Optional[str] = Form(default=""),
    ceo_title: Optional[str] = Form(default=""),
    tagline: Optional[str] = Form(default=""),
    theme_color: Optional[str] = Form(default=""),
    logo_file: Optional[UploadFile] = File(default=None),
    signature_file: Optional[UploadFile] = File(default=None),
):
    company = company_from_form(
        company_name, company_website, offer_type, work_mode, duration, working_days,
        ceo_name, ceo_title, tagline, theme_color, logo_file, signature_file
    )
    paths = bulk_generate(count, company=company)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in paths:
            zf.write(path, arcname=path.name)
    zip_buffer.seek(0)
    headers = {"Content-Disposition": f"attachment; filename={safe_filename(company.name)}_Bulk_Offer_Letters.zip"}
    return StreamingResponse(zip_buffer, media_type="application/zip", headers=headers)
