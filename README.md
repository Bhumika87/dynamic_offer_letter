# Dynamic Offer Letter Generator

A FastAPI project to generate branded offer letters in PDF format.

## Features

- Dynamic company name and website
- Dynamic offer type: Internship, Full Time, Contract, Part Time
- Dynamic duration and work mode
- Working days selection from dropdown
- Upload company logo from UI
- Upload CEO/signatory signature from UI
- Fixed signatory title: Founder & CEO / Authorized Signatory
- PDF theme color picker; website UI remains fixed blue
- Candidate details form
- Bulk PDF generation as ZIP
- Numeric Offer ID format

## Run

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000
```
