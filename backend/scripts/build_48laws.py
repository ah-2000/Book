"""
Extract and structure "The 48 Laws of Power" by Robert Greene into JSON.

Offset = 23 (PDF page = printed page + 23)
Verified: LAW 1 at PDF 24 (printed 1), LAW 3 at PDF 39 (printed 16), LAW 4 at PDF 54 (printed 31), LAW 5 at PDF 60 (printed 37)

TOC extracted printed page numbers (from PDF pages 9-16):
"""
import json
import fitz

PDF_PATH = "data/raw/Books/The 48 Laws Of Power.pdf"
OUTPUT_PATH = "data/structured/books/48-laws-of-power_structured.json"
OFFSET = 23  # PDF page = printed page + OFFSET

# All 48 laws with their printed start pages and titles (from TOC)
LAWS = [
    (1, 1, "Never Outshine the Master"),
    (2, 8, "Never Put Too Much Trust in Friends, Learn How to Use Enemies"),
    (3, 16, "Conceal Your Intentions"),
    (4, 31, "Always Say Less Than Necessary"),
    (5, 37, "So Much Depends on Reputation - Guard It with Your Life"),
    (6, 44, "Court Attention at All Cost"),
    (7, 56, "Get Others to Do the Work for You, but Always Take the Credit"),
    (8, 62, "Make Other People Come to You - Use Bait if Necessary"),
    (9, 69, "Win Through Your Actions, Never Through Argument"),
    (10, 76, "Infection: Avoid the Unhappy and Unlucky"),
    (11, 82, "Learn to Keep People Dependent on You"),
    (12, 89, "Use Selective Honesty and Generosity to Disarm Your Victim"),
    (13, 95, "When Asking for Help, Appeal to People's Self-Interest, Never to Their Mercy or Gratitude"),
    (14, 101, "Pose as a Friend, Work as a Spy"),
    (15, 107, "Crush Your Enemy Totally"),
    (16, 115, "Use Absence to Increase Respect and Honor"),
    (17, 123, "Keep Others in Suspended Terror: Cultivate an Air of Unpredictability"),
    (18, 130, "Do Not Build Fortresses to Protect Yourself - Isolation Is Dangerous"),
    (19, 137, "Know Who You're Dealing With - Do Not Offend the Wrong Person"),
    (20, 145, "Do Not Commit to Anyone"),
    (21, 156, "Play a Sucker to Catch a Sucker - Seem Dumber Than Your Mark"),
    (22, 163, "Use the Surrender Tactic: Transform Weakness into Power"),
    (23, 171, "Concentrate Your Forces"),
    (24, 178, "Play the Perfect Courtier"),
    (25, 191, "Re-Create Yourself"),
    (26, 200, "Keep Your Hands Clean"),
    (27, 215, "Play on People's Need to Believe to Create a Cultlike Following"),
    (28, 227, "Enter Action with Boldness"),
    (29, 236, "Plan All the Way to the End"),
    (30, 245, "Make Your Accomplishments Seem Effortless"),
    (31, 254, "Control the Options: Get Others to Play with the Cards You Deal"),
    (32, 263, "Play to People's Fantasies"),
    (33, 271, "Discover Each Man's Thumbscrew"),
    (34, 282, "Be Royal in Your Own Fashion: Act Like a King to Be Treated Like One"),
    (35, 291, "Master the Art of Timing"),
    (36, 300, "Disdain Things You Cannot Have: Ignoring Them Is the Best Revenge"),
    (37, 309, "Create Compelling Spectacles"),
    (38, 317, "Think as You Like but Behave Like Others"),
    (39, 325, "Stir Up Waters to Catch Fish"),
    (40, 333, "Despise the Free Lunch"),
    (41, 347, "Avoid Stepping into a Great Man's Shoes"),
    (42, 358, "Strike the Shepherd and the Sheep Will Scatter"),
    (43, 367, "Work on the Hearts and Minds of Others"),
    (44, 376, "Disarm and Infuriate with the Mirror Effect"),
    (45, 392, "Preach the Need for Change, but Never Reform Too Much at Once"),
    (46, 400, "Never Appear Too Perfect"),
    (47, 410, "Do Not Go Past the Mark You Aimed For; In Victory, Learn When to Stop"),
    (48, 418, "Assume Formlessness"),
]

# End of content (before bibliography at printed page 431)
CONTENT_END_PRINTED = 430
BIBLIOGRAPHY_PRINTED = 431
PREFACE_PDF_START = 17  # PDF page 17 (0-indexed: 16)
PREFACE_PDF_END = 23    # PDF page 23 (0-indexed: 22), just before LAW 1

def pp(printed_page):
    """Convert printed page to PDF 0-indexed page."""
    return printed_page + OFFSET - 1

def extract_pdf_range(doc, pdf_start_0idx, pdf_end_0idx):
    """Extract text from a range of PDF pages (0-indexed, inclusive)."""
    texts = []
    for p in range(pdf_start_0idx, pdf_end_0idx + 1):
        if 0 <= p < len(doc):
            texts.append(doc[p].get_text())
    return '\n'.join(texts)

def extract_pages(doc, start_printed, end_printed):
    """Extract text from a range of printed pages (inclusive)."""
    return extract_pdf_range(doc, pp(start_printed), pp(end_printed))

def make_summary(content, max_len=500):
    """Create a summary from content."""
    lines = [l.strip() for l in content.split('\n') if l.strip()]
    meaningful = []
    for line in lines:
        if line.isdigit() or line in ['•', 'ò', '-', ','] or len(line) < 3:
            continue
        meaningful.append(line)
    text = ' '.join(meaningful[:15])
    if len(text) > max_len:
        text = text[:max_len] + '...'
    return text

def make_key_points(content, title):
    """Extract key points from content."""
    points = [f"LAW: {title}"]
    lines = content.split('\n')
    for line in lines:
        line = line.strip()
        if 'Authority:' in line and len(line) > 20:
            points.append(line[:200])
        if 'REVERSAL' in line:
            points.append("Contains Reversal (exception/counter-strategy)")
            break
    return points[:5]


doc = fitz.open(PDF_PATH)
total = len(doc)

print("Extracting content...")

# First verify LAW 14/15 page issue (both show page 107 in TOC)
# Check what's at PDF page 130 (printed 107) and nearby
print("\n  Verifying LAW 14/15 boundaries...")
for check_p in [129, 130, 131, 132, 133]:
    text = doc[check_p].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    preview = ' | '.join(lines[:4])[:120]
    print(f"    PDF {check_p+1}: {preview}")

# Check LAW 26 page (TOC says 200, but LAW 27 also at 225)
# And LAW 28 at 227 (very close to LAW 27 at 225)
print("\n  Verifying LAW 26-28 boundaries...")
for check_p in [pp(200), pp(210), pp(215), pp(225), pp(227)]:
    text = doc[check_p].get_text()
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    preview = ' | '.join(lines[:4])[:120]
    print(f"    PDF {check_p+1} (printed {check_p+1-OFFSET}): {preview}")

# Extract preface
print("\n  Extracting preface...")
preface_content = extract_pdf_range(doc, 16, 22)  # PDF pages 17-23 (0-indexed 16-22)

preliminary_sections = [
    {
        "section_id": "preface",
        "title": "Preface",
        "content": preface_content,
        "summary": make_summary(preface_content),
        "page_start": 17,
        "page_end": 23,
    }
]

# Extract all 48 laws
chapters = []
for i, (law_num, start_printed, title) in enumerate(LAWS):
    # End page is one before the next law starts, or end of content
    if i + 1 < len(LAWS):
        end_printed = LAWS[i + 1][1] - 1
    else:
        end_printed = CONTENT_END_PRINTED
    
    content = extract_pages(doc, start_printed, end_printed)
    page_count = end_printed - start_printed + 1
    
    chapters.append({
        "chapter_number": law_num,
        "chapter_title": f"Law {law_num}: {title}",
        "law_number": law_num,
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, title),
        "page_start": start_printed,
        "page_end": end_printed,
    })
    print(f"  Law {law_num:2d}: {title[:50]} ({page_count} pages)")

doc.close()

# Build the JSON
# This book doesn't have "parts" like the others - it's just 48 laws.
# We'll group them in a single part for consistency.
book_data = {
    "book_id": "48-laws-of-power",
    "title": "The 48 Laws of Power",
    "author": "Robert Greene",
    "description": "A comprehensive guide to power by Robert Greene. Drawing on the philosophies of Machiavelli, Sun Tzu, and Carl Von Clausewitz, this amoral, cunning, and instructive book synthesizes the wisdom of the most illustrious strategists in history into 48 clear laws of power. Each law is accompanied by historical examples of its observance and transgression.",
    "preliminary_sections": preliminary_sections,
    "parts": [
        {
            "part_number": 1,
            "part_title": "The 48 Laws of Power",
            "page_start": 1,
            "page_end": CONTENT_END_PRINTED,
            "summary": "All 48 laws of power, each illustrated with historical examples, observances, transgressions, keys to power, and reversals.",
            "chapters": chapters,
        }
    ],
    "total_parts": 1,
    "total_chapters": len(chapters),
}

# Write JSON
with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
    json.dump(book_data, f, ensure_ascii=False, indent=2)

print(f"\nDone! Wrote {OUTPUT_PATH}")
print(f"Total laws: {len(chapters)}")

# Verify file size
import os
size = os.path.getsize(OUTPUT_PATH)
print(f"File size: {size / 1024:.0f} KB")
