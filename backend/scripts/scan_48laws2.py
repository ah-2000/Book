"""
Find all 48 law start pages and determine the page offset.
The TOC shows LAW 1 at page 1, LAW 2 at page 8, etc.
We need to find where these actually start in the PDF.
"""
import re
import fitz

PDF_PATH = "data/raw/Books/The 48 Laws Of Power.pdf"
doc = fitz.open(PDF_PATH)
total = len(doc)

# Strategy: Search for pages with large "LAW" + number headers
# These are typically standalone title pages for each law

# First, let's find LAW 1 to determine offset
# TOC says LAW 1 is at page 1. Let's find it in PDF.
print("=== FINDING LAW 1 (should be around PDF 24-30) ===")
for i in range(20, 35):
    text = doc[i].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    print(f"PDF {i+1}: {' | '.join(lines[:6])[:200]}")

# Now systematically find all law title pages
# Law title pages typically have: "LAW" and a number, plus the law title in caps
print("\n=== ALL LAW TITLE PAGES ===")
law_pages = {}
for i in range(20, 460):
    text = doc[i].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    
    # Look for title pages: short text with LAW + number
    # Title pages tend to have the law number, the page number, and the law title
    full_text = text.strip()
    
    # Pattern 1: "LAW" on one line, number on next
    for j, line in enumerate(lines):
        if line == 'LAW' and j+1 < len(lines):
            next_line = lines[j+1].strip()
            # Check if next line starts with a number
            m = re.match(r'^(\d+)', next_line)
            if m:
                law_num = int(m.group(1))
                if 1 <= law_num <= 48:
                    # Get the law title (usually a few lines after)
                    title_parts = []
                    for k in range(j+2, min(j+8, len(lines))):
                        if lines[k] and not lines[k].isdigit() and lines[k] not in ['LAW', 'ò', '•']:
                            # Skip page references
                            if not lines[k].startswith('page'):
                                title_parts.append(lines[k])
                    title = ' '.join(title_parts)[:100]
                    
                    # Only record if this looks like a title page (relatively short)
                    if len(full_text) < 1500 and law_num not in law_pages:
                        law_pages[law_num] = (i+1, title)
                        print(f"LAW {law_num:2d} -> PDF page {i+1}: {title}")
            break
    
    # Pattern 2: "LAW X" on one line (combined)
    for j, line in enumerate(lines):
        m = re.match(r'^LAW\s+(\d+)$', line)
        if m:
            law_num = int(m.group(1))
            if 1 <= law_num <= 48 and law_num not in law_pages:
                title_parts = []
                for k in range(j+1, min(j+6, len(lines))):
                    if lines[k] and not lines[k].isdigit() and not lines[k].startswith('page'):
                        title_parts.append(lines[k])
                title = ' '.join(title_parts)[:100]
                if len(full_text) < 1500:
                    law_pages[law_num] = (i+1, title)
                    print(f"LAW {law_num:2d} -> PDF page {i+1}: {title}")
            break

# Report missing laws
print(f"\n=== FOUND {len(law_pages)} LAWS ===")
missing = [i for i in range(1, 49) if i not in law_pages]
if missing:
    print(f"Missing: {missing}")

# Determine offset
if 1 in law_pages:
    offset = law_pages[1][0] - 1  # printed page 1 -> PDF page X, offset = X - 1
    print(f"\nOffset: {offset} (PDF page = printed page + {offset})")
    
    # Verify with a few laws
    for law_num in [2, 10, 20, 30, 40, 48]:
        if law_num in law_pages:
            print(f"  LAW {law_num}: PDF {law_pages[law_num][0]}")

# Find preface boundaries
print("\n=== PREFACE PAGES ===")
for i in range(16, 24):
    text = doc[i].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    has_preface = any('PREFACE' in l.upper() or 'preface' in l for l in lines[:3])
    print(f"PDF {i+1}: {'[PREFACE] ' if has_preface else ''}{' | '.join(lines[:3])[:120]}")

doc.close()
