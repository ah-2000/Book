"""
Clean side quotations from any structured book JSON.
Works for both 48 Laws and Art of Seduction.
"""
import json
import re
import os
import sys

def clean_content(content: str) -> tuple:
    """Remove side quotations and page headers from content."""
    lines = content.split('\n')
    
    # Phase 1: Remove standalone page header lines
    phase1_lines = []
    removed_headers = 0
    
    PAGE_HEADER_PATTERNS = [
        r'^LAW[\s\]HI]*$',
        r'^PREFACE$',
        r'^\d{1,3}$',
        r'^-?\d[\'\,\.]?$',
        r'^[.\s]+$',
        r'^[,;:\-\'\"\s]+$',
    ]
    
    for line in lines:
        stripped = line.strip()
        is_header = False
        if stripped:
            for pattern in PAGE_HEADER_PATTERNS:
                if re.match(pattern, stripped):
                    is_header = True
                    break
        if is_header:
            removed_headers += 1
        else:
            phase1_lines.append(line)
    
    # Phase 2: Find and remove runs of consecutive short lines (side quotations)
    SHORT_THRESHOLD = 38
    MIN_RUN_LENGTH = 8
    
    KEEP_MARKERS = [
        'Image:', 'Image.', 'Authority:', 'OBSERVANCE', 'TRANSGRESSION',
        'KEYS TO POWER', 'REVERSAL', 'Interpretation', 'JUDGMENT',
        'JUD', 'RE VE RSAL', 'PART I:', 'PART II:',
    ]
    
    n = len(phase1_lines)
    to_remove = set()
    
    i = 0
    while i < n:
        stripped = phase1_lines[i].strip()
        
        if stripped and len(stripped) < SHORT_THRESHOLD:
            run_start = i
            run_end = i
            
            j = i + 1
            consecutive_empty = 0
            while j < n:
                s = phase1_lines[j].strip()
                if not s:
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
            
            run_lines = [phase1_lines[k] for k in range(run_start, run_end + 1) if phase1_lines[k].strip()]
            
            has_marker = any(marker in line for line in run_lines for marker in KEEP_MARKERS)
            
            if len(run_lines) >= MIN_RUN_LENGTH and not has_marker:
                for k in range(run_start, run_end + 1):
                    to_remove.add(k)
                i = run_end + 1
                continue
        
        i += 1
    
    phase2_lines = [line for idx, line in enumerate(phase1_lines) if idx not in to_remove]
    removed_quotes = len(to_remove)
    
    # Phase 3: Clean up whitespace
    result = '\n'.join(phase2_lines)
    result = re.sub(r'\n{3,}', '\n\n', result)
    result = result.strip()
    
    return result, removed_headers + removed_quotes


# Process file
if len(sys.argv) < 2:
    print("Usage: python clean_book.py <path_to_book_json>")
    sys.exit(1)

input_path = sys.argv[1]
output_path = input_path

with open(input_path, 'r', encoding='utf-8') as f:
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
        original_len = len(chapter['content']) if 'content' in chapter else 0
        original_total_size += original_len
        
        if 'content' in chapter:
            chapter['content'], removed = clean_content(chapter['content'])
            new_len = len(chapter['content'])
            new_total_size += new_len
            total_removed += removed
            
            ch_num = chapter.get('chapter_number', '?')
            reduction = ((original_len - new_len) / original_len * 100) if original_len else 0
            if removed > 0:
                print(f"  Chapter {ch_num}: removed {removed} lines ({original_len} -> {new_len} chars, -{reduction:.0f}%)")

# Update summaries
for part in data['parts']:
    for chapter in part['chapters']:
        if 'content' in chapter:
            content = chapter['content']
            lines = [l.strip() for l in content.split('\n') if l.strip() and len(l.strip()) > 3]
            summary = ' '.join(lines[:10])
            if len(summary) > 500:
                summary = summary[:500] + '...'
            chapter['summary'] = summary

# Save
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

size = os.path.getsize(output_path)
total_reduction = ((original_total_size - new_total_size) / original_total_size * 100) if original_total_size else 0
print(f"\nTotal lines removed: {total_removed}")
print(f"Content reduction: {original_total_size/1024:.0f} KB -> {new_total_size/1024:.0f} KB ({-total_reduction:+.0f}%)")
print(f"Output file: {output_path} ({size / 1024:.0f} KB)")
