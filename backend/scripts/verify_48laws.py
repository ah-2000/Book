"""
Verify and fix page boundaries for problematic laws.
Issues found:
  LAW 14: 0 pages (same start as LAW 15 at 107)
  LAW 25: 3 pages (start 197, but auto-scan found it at PDF 214 = printed 191)
  LAW 26: 25 pages (200-224, too long)
  LAW 27: 2 pages (225-226, too short - verification showed LAW 27 at PDF 238 = printed 215)
"""
import fitz

PDF_PATH = "data/raw/Books/The 48 Laws Of Power.pdf"
OFFSET = 23

def pp(printed):
    return printed + OFFSET - 1  # 0-indexed

doc = fitz.open(PDF_PATH)

# Check for LAW title pages in ranges where we expect them
checks = {
    "LAW 14 (expect ~101-106)": range(97, 108),
    "LAW 15 (expect ~107-112)": range(105, 116),
    "LAW 25 (expect ~191-199)": range(188, 200),
    "LAW 26 (expect 200)": range(198, 205),
    "LAW 27 (expect ~215)": range(210, 228),
    "LAW 28 (expect 227)": range(225, 230),
    "LAW 20 (expect ~143-145)": range(141, 150),
    "LAW 31 (expect ~252-256)": range(250, 258),
    "LAW 33 (expect ~271)": range(269, 275),
    "LAW 34 (expect ~282)": range(278, 290),
}

for label, page_range in checks.items():
    print(f"\n=== {label} ===")
    for printed_page in page_range:
        pdf_idx = pp(printed_page)
        if pdf_idx >= len(doc):
            continue
        text = doc[pdf_idx].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        
        # Check if this looks like a LAW title page
        has_law = any('LAW' in l for l in lines[:5])
        has_judgment = any('JUDGMENT' in l or 'JUD' in l for l in lines[:8])
        short_page = len(text) < 1500
        
        if has_law or has_judgment or short_page:
            preview = ' | '.join(lines[:6])[:150]
            marker = " <<<" if has_judgment else ""
            print(f"  p.{printed_page} (PDF {pdf_idx+1}): {preview}{marker}")

doc.close()
