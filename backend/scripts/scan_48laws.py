"""
Scan The 48 Laws of Power PDF to determine structure, TOC, and page offset.
"""
import fitz

PDF_PATH = "data/raw/Books/The 48 Laws Of Power.pdf"
doc = fitz.open(PDF_PATH)
total = len(doc)
print(f"Total PDF pages: {total}")

# Scan first 30 pages for front matter, TOC
print("\n=== FRONT MATTER (pages 1-30) ===")
for i in range(min(30, total)):
    text = doc[i].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    preview = ' | '.join(lines[:5])[:200] if lines else "[BLANK]"
    print(f"PDF {i+1}: {preview}")

# Look for TOC pages
print("\n=== LOOKING FOR TOC / CONTENTS ===")
for i in range(total):
    text = doc[i].get_text()
    if 'contents' in text.lower()[:100] or 'table of contents' in text.lower()[:150]:
        print(f"\nPDF {i+1}: CONTENTS PAGE FOUND")
        print(text[:2000])

# Scan for "LAW" headers throughout the book
print("\n=== SCANNING FOR LAW HEADERS ===")
import re
for i in range(total):
    text = doc[i].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    
    # Look for "LAW X" or "LAW XX" patterns
    for j, line in enumerate(lines[:5]):
        if re.match(r'^LAW\s+\d+', line, re.IGNORECASE):
            next_lines = ' | '.join(lines[j:j+4])[:150]
            print(f"PDF {i+1}: {next_lines}")
            break

# Check end of book
print("\n=== END OF BOOK (last 20 pages) ===")
for i in range(max(0, total-20), total):
    text = doc[i].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    preview = ' | '.join(lines[:3])[:150] if lines else "[BLANK]"
    print(f"PDF {i+1}: {preview}")

doc.close()
