"""
Extract and structure "The Art of Seduction" by Robert Greene into JSON.

Offset = 28 (PDF page = printed page + 28)
Verified: PDF 33 = printed 5 = The Siren, PDF 195 = printed 167 = Ch 1
"""
import json
import fitz

PDF_PATH = "data/raw/Books/the-art-of-seduction-robert-greene.pdf"
OUTPUT_PATH = "data/structured/books/art-of-seduction_structured.json"
OFFSET = 28  # PDF page = printed page + OFFSET

def pp(printed_page):
    """Convert printed page to PDF 0-indexed page."""
    return printed_page + OFFSET - 1

def extract_pages(doc, start_printed, end_printed):
    """Extract text from a range of printed pages (inclusive)."""
    texts = []
    for p in range(pp(start_printed), pp(end_printed) + 1):
        if 0 <= p < len(doc):
            texts.append(doc[p].get_text())
    return '\n'.join(texts)

def extract_preface(doc):
    """Extract preface from PDF pages 19-25 (printed xix-xxv)."""
    texts = []
    for p in range(18, 25):  # 0-indexed
        texts.append(doc[p].get_text())
    return '\n'.join(texts)

def make_summary(content, max_len=500):
    """Create a summary from first meaningful sentences."""
    lines = [l.strip() for l in content.split('\n') if l.strip()]
    # Skip page numbers at start
    meaningful = []
    for line in lines:
        # Skip standalone page numbers and headers
        if line.isdigit() or line in ['•', 'ò']:
            continue
        if len(line) < 3:
            continue
        meaningful.append(line)
    text = ' '.join(meaningful[:20])
    if len(text) > max_len:
        text = text[:max_len] + '...'
    return text

def make_key_points(content, title):
    """Extract key points from content."""
    points = []
    lines = content.split('\n')
    for line in lines:
        line = line.strip()
        # Look for bold/capitalized themes, key phrases
        if line.startswith('Key') or line.startswith('The key'):
            points.append(line[:200])
        if 'must' in line.lower() and len(line) > 30 and len(line) < 200:
            points.append(line)
            if len(points) >= 5:
                break
    if not points:
        points = [f"Study of {title}"]
    return points[:5]


doc = fitz.open(PDF_PATH)

# ============================================================
# STRUCTURE DEFINITION
# ============================================================

# Preliminary section: Preface
preface_content = extract_preface(doc)

# Part One: The Seductive Character
part1_sections = [
    {"title": "The Seductive Character", "start": 1, "end": 4},
    {"title": "The Siren", "start": 5, "end": 16},
    {"title": "The Rake", "start": 17, "end": 28},
    {"title": "The Ideal Lover", "start": 29, "end": 40},
    {"title": "The Dandy", "start": 41, "end": 52},
    {"title": "The Natural", "start": 53, "end": 66},
    {"title": "The Coquette", "start": 67, "end": 78},
    {"title": "The Charmer", "start": 79, "end": 94},
    {"title": "The Charismatic", "start": 95, "end": 118},
    {"title": "The Star", "start": 119, "end": 130},
    {"title": "The Anti-Seducer", "start": 131, "end": 146},
    {"title": "The Seducer's Victims - The Eighteen Types", "start": 147, "end": 160},
]

# Part Two: The Seductive Process
# Introduction to Part Two
part2_intro = {"title": "The Seductive Process", "start": 161, "end": 166}

# Phase One: Separation - Stirring Interest and Desire
phase1_chapters = [
    {"num": 1, "title": "Choose the Right Victim", "start": 167, "end": 176},
    {"num": 2, "title": "Create a False Sense of Security - Approach Indirectly", "start": 177, "end": 184},
    {"num": 3, "title": "Send Mixed Signals", "start": 185, "end": 194},
    {"num": 4, "title": "Appear to Be an Object of Desire - Create Triangles", "start": 195, "end": 202},
    {"num": 5, "title": "Create a Need - Stir Anxiety and Discontent", "start": 203, "end": 210},
    {"num": 6, "title": "Master the Art of Insinuation", "start": 211, "end": 218},
    {"num": 7, "title": "Enter Their Spirit", "start": 219, "end": 228},
    {"num": 8, "title": "Create Temptation", "start": 229, "end": 240},
]

# Phase Two: Lead Astray - Creating Pleasure and Confusion
phase2_chapters = [
    {"num": 9, "title": "Keep Them in Suspense - What Comes Next?", "start": 241, "end": 250},
    {"num": 10, "title": "Use the Demonic Power of Words to Sow Confusion", "start": 251, "end": 264},
    {"num": 11, "title": "Pay Attention to Detail", "start": 265, "end": 276},
    {"num": 12, "title": "Poeticize Your Presence", "start": 277, "end": 284},
    {"num": 13, "title": "Disarm Through Strategic Weakness and Vulnerability", "start": 285, "end": 294},
    {"num": 14, "title": "Confuse Desire and Reality - The Perfect Illusion", "start": 295, "end": 308},
    {"num": 15, "title": "Isolate the Victim", "start": 309, "end": 320},
]

# Phase Three: The Precipice - Deepening the Effect Through Extreme Measures
phase3_chapters = [
    {"num": 16, "title": "Prove Yourself", "start": 321, "end": 332},
    {"num": 17, "title": "Effect a Regression", "start": 333, "end": 348},
    {"num": 18, "title": "Stir Up the Transgressive and Taboo", "start": 349, "end": 358},
    {"num": 19, "title": "Use Spiritual Lures", "start": 359, "end": 368},
    {"num": 20, "title": "Mix Pleasure with Pain", "start": 369, "end": 382},
]

# Phase Four: Moving In for the Kill
phase4_chapters = [
    {"num": 21, "title": "Give Them Space to Fall - The Pursuer Is Pursued", "start": 383, "end": 392},
    {"num": 22, "title": "Use Physical Lures", "start": 393, "end": 404},
    {"num": 23, "title": "Master the Art of the Bold Move", "start": 405, "end": 414},
    {"num": 24, "title": "Beware the Aftereffects", "start": 415, "end": 430},
]

# Appendices
appendices = [
    {"title": "Seductive Environment / Seductive Time", "start": 431, "end": 440},
    {"title": "Soft Seduction: How to Sell Anything to the Masses", "start": 441, "end": 454},
]

# ============================================================
# BUILD JSON
# ============================================================

print("Extracting content...")

# Preliminary sections
preliminary_sections = [
    {
        "section_id": "preface",
        "title": "Preface",
        "content": preface_content,
        "summary": make_summary(preface_content),
        "page_start": 19,
        "page_end": 25,
    }
]

# Use global sequential chapter numbering (1-39) so API can find any chapter uniquely
global_ch = 0

# Part 1: The Seductive Character
part1_chapters = []
for i, sec in enumerate(part1_sections):
    global_ch += 1
    content = extract_pages(doc, sec["start"], sec["end"])
    part1_chapters.append({
        "chapter_number": global_ch,
        "chapter_title": sec["title"],
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, sec["title"]),
        "page_start": sec["start"],
        "page_end": sec["end"],
    })
    print(f"  Ch {global_ch}: {sec['title']} ({sec['end']-sec['start']+1} pages)")

# Part 2: Phase One
part2_intro_content = extract_pages(doc, part2_intro["start"], part2_intro["end"])
phase1_ch_list = []
global_ch += 1
phase1_ch_list.append({
    "chapter_number": global_ch,
    "chapter_title": "The Seductive Process",
    "content": part2_intro_content,
    "summary": make_summary(part2_intro_content),
    "key_points": make_key_points(part2_intro_content, "The Seductive Process"),
    "page_start": part2_intro["start"],
    "page_end": part2_intro["end"],
})
print(f"  Ch {global_ch}: The Seductive Process (intro, 6 pages)")
for i, ch in enumerate(phase1_chapters):
    global_ch += 1
    content = extract_pages(doc, ch["start"], ch["end"])
    phase1_ch_list.append({
        "chapter_number": global_ch,
        "chapter_title": ch["title"],
        "book_chapter_number": ch["num"],
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, ch["title"]),
        "page_start": ch["start"],
        "page_end": ch["end"],
    })
    print(f"  Ch {global_ch}: [{ch['num']}] {ch['title']} ({ch['end']-ch['start']+1} pages)")

# Part 3: Phase Two
phase2_ch_list = []
for i, ch in enumerate(phase2_chapters):
    global_ch += 1
    content = extract_pages(doc, ch["start"], ch["end"])
    phase2_ch_list.append({
        "chapter_number": global_ch,
        "chapter_title": ch["title"],
        "book_chapter_number": ch["num"],
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, ch["title"]),
        "page_start": ch["start"],
        "page_end": ch["end"],
    })
    print(f"  Ch {global_ch}: [{ch['num']}] {ch['title']} ({ch['end']-ch['start']+1} pages)")

# Part 4: Phase Three
phase3_ch_list = []
for i, ch in enumerate(phase3_chapters):
    global_ch += 1
    content = extract_pages(doc, ch["start"], ch["end"])
    phase3_ch_list.append({
        "chapter_number": global_ch,
        "chapter_title": ch["title"],
        "book_chapter_number": ch["num"],
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, ch["title"]),
        "page_start": ch["start"],
        "page_end": ch["end"],
    })
    print(f"  Ch {global_ch}: [{ch['num']}] {ch['title']} ({ch['end']-ch['start']+1} pages)")

# Part 5: Phase Four
phase4_ch_list = []
for i, ch in enumerate(phase4_chapters):
    global_ch += 1
    content = extract_pages(doc, ch["start"], ch["end"])
    phase4_ch_list.append({
        "chapter_number": global_ch,
        "chapter_title": ch["title"],
        "book_chapter_number": ch["num"],
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, ch["title"]),
        "page_start": ch["start"],
        "page_end": ch["end"],
    })
    print(f"  Ch {global_ch}: [{ch['num']}] {ch['title']} ({ch['end']-ch['start']+1} pages)")

# Part 6: Appendices
appendix_ch_list = []
for i, app in enumerate(appendices):
    global_ch += 1
    content = extract_pages(doc, app["start"], app["end"])
    appendix_ch_list.append({
        "chapter_number": global_ch,
        "chapter_title": app["title"],
        "content": content,
        "summary": make_summary(content),
        "key_points": make_key_points(content, app["title"]),
        "page_start": app["start"],
        "page_end": app["end"],
    })
    print(f"  Ch {global_ch}: {app['title']} ({app['end']-app['start']+1} pages)")

# Assemble final JSON
book_data = {
    "book_id": "art-of-seduction",
    "title": "The Art of Seduction",
    "author": "Robert Greene",
    "description": "A comprehensive guide to the art of seduction by Robert Greene. The book explores the nine types of seducers, the anti-seducer, the eighteen types of victims, and lays out a detailed 24-step process of seduction organized across four phases: separation, leading astray, deepening effects, and moving in for the kill.",
    "preliminary_sections": preliminary_sections,
    "parts": [
        {
            "part_number": 1,
            "part_title": "The Seductive Character",
            "page_start": 1,
            "page_end": 160,
            "summary": "Part One explores the nine types of seducers (Siren, Rake, Ideal Lover, Dandy, Natural, Coquette, Charmer, Charismatic, Star), the Anti-Seducer to avoid becoming, and the eighteen types of victims to target.",
            "chapters": part1_chapters,
        },
        {
            "part_number": 2,
            "part_title": "Phase One: Separation - Stirring Interest and Desire",
            "page_start": 161,
            "page_end": 240,
            "summary": "The first phase of seduction involves choosing the right victim, creating a false sense of security, sending mixed signals, appearing desirable, creating need, mastering insinuation, entering their spirit, and creating temptation.",
            "chapters": phase1_ch_list,
        },
        {
            "part_number": 3,
            "part_title": "Phase Two: Lead Astray - Creating Pleasure and Confusion",
            "page_start": 241,
            "page_end": 320,
            "summary": "The second phase deepens the seduction through suspense, the power of words, attention to detail, poeticizing your presence, strategic weakness, confusing desire and reality, and isolating the victim.",
            "chapters": phase2_ch_list,
        },
        {
            "part_number": 4,
            "part_title": "Phase Three: The Precipice - Deepening the Effect Through Extreme Measures",
            "page_start": 321,
            "page_end": 382,
            "summary": "The third phase intensifies through proving yourself, effecting a regression, stirring the transgressive and taboo, using spiritual lures, and mixing pleasure with pain.",
            "chapters": phase3_ch_list,
        },
        {
            "part_number": 5,
            "part_title": "Phase Four: Moving In for the Kill",
            "page_start": 383,
            "page_end": 430,
            "summary": "The final phase involves giving targets space to fall, using physical lures, mastering the bold move, and managing the aftereffects of seduction.",
            "chapters": phase4_ch_list,
        },
        {
            "part_number": 6,
            "part_title": "Appendices",
            "page_start": 431,
            "page_end": 454,
            "summary": "Supplementary material on creating seductive environments and timing, plus a guide to soft seduction techniques for mass persuasion and selling.",
            "chapters": appendix_ch_list,
        },
    ],
    "total_parts": 6,
    "total_chapters": (len(part1_chapters) + len(phase1_ch_list) + len(phase2_ch_list) +
                       len(phase3_ch_list) + len(phase4_ch_list) + len(appendix_ch_list)),
}

doc.close()

# Write JSON
with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
    json.dump(book_data, f, ensure_ascii=False, indent=2)

print(f"\nDone! Wrote {OUTPUT_PATH}")
print(f"Total parts: {book_data['total_parts']}")
print(f"Total chapters: {book_data['total_chapters']}")
print(f"Part 1: {len(part1_chapters)} chapters")
print(f"Part 2: {len(phase1_ch_list)} chapters")
print(f"Part 3: {len(phase2_ch_list)} chapters")
print(f"Part 4: {len(phase3_ch_list)} chapters")
print(f"Part 5: {len(phase4_ch_list)} chapters")
print(f"Part 6: {len(appendix_ch_list)} chapters")
