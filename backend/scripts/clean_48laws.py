"""
Clean side quotations and page headers from The 48 Laws of Power structured JSON.
Works at line-level since side quotes are interspersed (no double-newline separation).

Side quotations are margin quotes from historical figures, OCR-garbled into short lines.
They form runs of 8+ consecutive short lines (< 38 chars each).
"""
import json
import re
import os

INPUT_PATH = "data/structured/books/48-laws-of-power_structured.json"
OUTPUT_PATH = INPUT_PATH

# Section markers that indicate real content (should never be removed)
KEEP_MARKERS = [
    'Image:', 'Image.', 'Authority:', 'OBSERVANCE', 'TRANSGRESSION',
    'KEYS TO POWER', 'REVERSAL', 'Interpretation', 'JUDGMENT',
    'JUD', 'RE VE RSAL', 'PART I:', 'PART II:', 'Key',
]

# Lines that are page headers/footers (exact or regex match)
PAGE_HEADER_PATTERNS = [
    r'^LAW[\s\]HI]*$',        # "LAW", "LAW]", "LAW H", "LAW I"
    r'^PREFACE$',
    r'^\d{1,3}$',             # Standalone page numbers
    r'^-?\d[\'\,\.]?$',       # Things like "-1'", "9", ","
    r'^[.\s]+$',              # Just dots
    r'^[,;:\-\'\"\s]+$',      # Just punctuation
]


def is_page_header_line(line: str) -> bool:
    """Check if a single line is a page header/number."""
    stripped = line.strip()
    if not stripped:
        return False
    for pattern in PAGE_HEADER_PATTERNS:
        if re.match(pattern, stripped):
            return True
    return False


def has_keep_marker(lines: list) -> bool:
    """Check if any line in the group contains a marker that should be kept."""
    for line in lines:
        for marker in KEEP_MARKERS:
            if marker in line:
                return True
    return False


def clean_content(content: str) -> tuple:
    """Remove side quotations and page headers from chapter content."""
    lines = content.split('\n')
    
    # Phase 1: Remove standalone page header lines
    phase1_lines = []
    removed_headers = 0
    for line in lines:
        if is_page_header_line(line):
            removed_headers += 1
        else:
            phase1_lines.append(line)
    
    # Phase 2: Find and remove runs of consecutive short lines (side quotations)
    # A "short line" is non-empty and < 38 chars after stripping
    SHORT_THRESHOLD = 38
    MIN_RUN_LENGTH = 8
    
    n = len(phase1_lines)
    to_remove = set()  # indices to remove
    
    i = 0
    while i < n:
        stripped = phase1_lines[i].strip()
        
        # Start tracking a potential run of short lines
        if stripped and len(stripped) < SHORT_THRESHOLD:
            run_start = i
            run_end = i
            
            # Extend the run: consecutive short or empty lines
            j = i + 1
            consecutive_empty = 0
            while j < n:
                s = phase1_lines[j].strip()
                if not s:
                    # Allow up to 2 consecutive empty lines within a run
                    consecutive_empty += 1
                    if consecutive_empty > 2:
                        break
                    j += 1
                    continue
                consecutive_empty = 0
                if len(s) < SHORT_THRESHOLD:
                    run_end = j
                    j += 1
                else:
                    break
            
            # Count non-empty lines in the run
            run_lines = [phase1_lines[k] for k in range(run_start, run_end + 1) if phase1_lines[k].strip()]
            
            if len(run_lines) >= MIN_RUN_LENGTH and not has_keep_marker(run_lines):
                # Mark all lines in this run for removal
                for k in range(run_start, run_end + 1):
                    to_remove.add(k)
                i = run_end + 1
                continue
        
        i += 1
    
    # Build result, excluding removed lines
    phase2_lines = [line for idx, line in enumerate(phase1_lines) if idx not in to_remove]
    removed_quotes = len(to_remove)
    
    # Phase 3: Clean up resulting whitespace
    result = '\n'.join(phase2_lines)
    # Collapse 3+ consecutive newlines to 2
    result = re.sub(r'\n{3,}', '\n\n', result)
    result = result.strip()
    
    return result, removed_headers + removed_quotes


# Load
with open(INPUT_PATH, 'r', encoding='utf-8') as f:
    data = json.load(f)

total_removed = 0
original_total_size = 0
new_total_size = 0

# Clean preliminary sections
for section in data.get('preliminary_sections', []):
    if 'content' in section:
        original_len = len(section['content'])
        original_total_size += original_len
        section['content'], removed = clean_content(section['content'])
        new_len = len(section['content'])
        new_total_size += new_len
        total_removed += removed
        reduction = ((original_len - new_len) / original_len * 100) if original_len else 0
        print(f"  Preface: removed {removed} lines ({original_len} -> {new_len} chars, -{reduction:.0f}%)")

# Clean all chapters
for part in data['parts']:
    for chapter in part['chapters']:
        original_len = len(chapter['content'])
        original_total_size += original_len
        chapter['content'], removed = clean_content(chapter['content'])
        new_len = len(chapter['content'])
        new_total_size += new_len
        total_removed += removed
        
        law = chapter.get('law_number', chapter['chapter_number'])
        reduction = ((original_len - new_len) / original_len * 100) if original_len else 0
        print(f"  Law {law:2d}: removed {removed} lines, {original_len} -> {new_len} chars ({-reduction:+.0f}%)")

# Also update summaries by regenerating from cleaned content
for part in data['parts']:
    for chapter in part['chapters']:
        content = chapter['content']
        lines = [l.strip() for l in content.split('\n') if l.strip() and len(l.strip()) > 3]
        summary = ' '.join(lines[:10])
        if len(summary) > 500:
            summary = summary[:500] + '...'
        chapter['summary'] = summary

# Save
with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

size = os.path.getsize(OUTPUT_PATH)
total_reduction = ((original_total_size - new_total_size) / original_total_size * 100) if original_total_size else 0
print(f"\nTotal lines removed: {total_removed}")
print(f"Content reduction: {original_total_size/1024:.0f} KB -> {new_total_size/1024:.0f} KB ({-total_reduction:+.0f}%)")
print(f"Output file: {OUTPUT_PATH} ({size / 1024:.0f} KB)")
