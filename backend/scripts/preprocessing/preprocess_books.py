"""
Preprocess Books (PDFs) into structured JSON with parts/chapters/sections.
Run: python preprocess_books.py

This script processes self-help and other books, extracting:
- Book metadata (title, author)
- Parts/Sections
- Chapters with summaries
- Key principles/points

Example: "How to Win Friends and Influence People" by Dale Carnegie
"""
import re
import json
import os
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional
import fitz  # PyMuPDF

# Configuration
BOOKS_DIR = Path("../../data/raw/Books")
OUTPUT_DIR = Path("../../data/structured/books")


@dataclass
class Chapter:
    chapter_number: int
    chapter_title: str
    part_number: Optional[int]
    part_title: Optional[str]
    content: str
    summary: str
    key_points: list[str]
    page_start: int
    page_end: int


@dataclass
class BookStructure:
    book_id: str
    title: str
    author: str
    description: str
    total_parts: int
    total_chapters: int
    chapters: list[dict]


def extract_text_from_pdf(pdf_path: Path) -> list[tuple[int, str]]:
    """Extract text from PDF with page numbers"""
    doc = fitz.open(pdf_path)
    pages = []
    for page_num, page in enumerate(doc, 1):
        text = page.get_text("text")
        pages.append((page_num, text))
    doc.close()
    return pages


def clean_text(text: str) -> str:
    """Clean extracted text"""
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)
    text = re.sub(r'^\d+\s*$', '', text, flags=re.MULTILINE)
    return text.strip()


def generate_summary(content: str, max_sentences: int = 3) -> str:
    """Generate a simple extractive summary from content"""
    sentences = re.split(r'[.!?]+', content)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 30]
    summary_sentences = sentences[:max_sentences]
    return '. '.join(summary_sentences) + '.' if summary_sentences else ""


def extract_key_points(content: str) -> list[str]:
    """Extract key points/principles from content"""
    key_points = []
    
    numbered = re.findall(r'^\s*(\d+[.)]\s*.+?)(?=\n|$)', content, re.MULTILINE)
    key_points.extend([p.strip() for p in numbered[:5]])
    
    bullets = re.findall(r'^\s*[•\-\*]\s*(.+?)(?=\n|$)', content, re.MULTILINE)
    key_points.extend([p.strip() for p in bullets[:5]])
    
    principles = re.findall(r'Principle\s*\d*[:\s]+(.+?)(?=\n|$)', content, re.IGNORECASE)
    key_points.extend([p.strip() for p in principles])
    
    seen = set()
    unique_points = []
    for p in key_points:
        if p.lower() not in seen and len(p) > 10:
            seen.add(p.lower())
            unique_points.append(p)
    
    return unique_points[:7]


def process_dale_carnegie(pages: list[tuple[int, str]]) -> BookStructure:
    """Process "How to Win Friends and Influence People" by Dale Carnegie."""
    full_text = "\n".join([text for _, text in pages])
    
    chapters = []
    current_part_num = 0
    current_part_title = ""
    chapter_num = 0
    
    part_pattern = re.compile(
        r'PART\s+(ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|\d+)\s*\n+(.+?)(?=\n)',
        re.IGNORECASE
    )
    
    chapter_pattern = re.compile(
        r'(?:CHAPTER\s*)?(\d+)\s*\n+([A-Z][^\n]+?)(?=\n)',
        re.IGNORECASE
    )
    
    alt_chapter_pattern = re.compile(
        r'^\s*(\d+)\s*[\-\.]\s*([A-Z][^\n]{10,80})\s*$',
        re.MULTILINE | re.IGNORECASE
    )
    
    parts_found = []
    for match in part_pattern.finditer(full_text):
        part_word = match.group(1).upper()
        part_num_map = {
            'ONE': 1, 'TWO': 2, 'THREE': 3, 'FOUR': 4, 'FIVE': 5,
            'SIX': 6, 'SEVEN': 7, 'EIGHT': 8, 'NINE': 9, 'TEN': 10
        }
        part_num = part_num_map.get(part_word, int(part_word) if part_word.isdigit() else 0)
        part_title = match.group(2).strip()
        parts_found.append({
            'num': part_num,
            'title': part_title,
            'start': match.start()
        })
    
    current_chapter_content = []
    current_chapter_title = ""
    current_chapter_start_page = 1
    
    for page_num, page_text in pages:
        for pf in parts_found:
            if pf['title'][:30] in page_text:
                current_part_num = pf['num']
                current_part_title = pf['title']
        
        if 'CHAPTER' in page_text.upper() or re.search(r'^\s*\d+\s*$', page_text.strip()):
            lines = page_text.split('\n')
            for i, line in enumerate(lines):
                line_stripped = line.strip()
                if re.match(r'^CHAPTER\s+\d+', line_stripped, re.IGNORECASE):
                    if current_chapter_content and current_chapter_title:
                        content = clean_text('\n'.join(current_chapter_content))
                        if len(content) > 100:
                            chapter_num += 1
                            chapters.append({
                                'chapter_number': chapter_num,
                                'chapter_title': current_chapter_title,
                                'part_number': current_part_num if current_part_num > 0 else None,
                                'part_title': current_part_title if current_part_title else None,
                                'content': content,
                                'summary': generate_summary(content),
                                'key_points': extract_key_points(content),
                                'page_start': current_chapter_start_page,
                                'page_end': page_num - 1
                            })
                    
                    current_chapter_content = []
                    current_chapter_start_page = page_num
                    if i + 1 < len(lines):
                        current_chapter_title = lines[i + 1].strip()
                    continue
        
        current_chapter_content.append(page_text)
    
    if current_chapter_content and current_chapter_title:
        content = clean_text('\n'.join(current_chapter_content))
        if len(content) > 100:
            chapter_num += 1
            chapters.append({
                'chapter_number': chapter_num,
                'chapter_title': current_chapter_title,
                'part_number': current_part_num if current_part_num > 0 else None,
                'part_title': current_part_title if current_part_title else None,
                'content': content,
                'summary': generate_summary(content),
                'key_points': extract_key_points(content),
                'page_start': current_chapter_start_page,
                'page_end': pages[-1][0]
            })
    
    if len(chapters) < 3:
        chapters = []
        chunk_size = max(5, len(pages) // 20)
        
        for i in range(0, len(pages), chunk_size):
            chunk_pages = pages[i:i + chunk_size]
            content = clean_text('\n'.join([text for _, text in chunk_pages]))
            
            if len(content) > 200:
                chapter_num = (i // chunk_size) + 1
                first_lines = content.split('\n')[:5]
                title = ""
                for line in first_lines:
                    line = line.strip()
                    if 10 < len(line) < 100 and line[0].isupper():
                        title = line
                        break
                
                if not title:
                    title = f"Section {chapter_num}"
                
                chapters.append({
                    'chapter_number': chapter_num,
                    'chapter_title': title[:100],
                    'part_number': None,
                    'part_title': None,
                    'content': content,
                    'summary': generate_summary(content),
                    'key_points': extract_key_points(content),
                    'page_start': chunk_pages[0][0],
                    'page_end': chunk_pages[-1][0]
                })
    
    return BookStructure(
        book_id="how-to-win-friends",
        title="How to Win Friends and Influence People",
        author="Dale Carnegie",
        description="A timeless bestseller on human relations and influence.",
        total_parts=len(parts_found) if parts_found else 0,
        total_chapters=len(chapters),
        chapters=chapters
    )


def process_generic_book(pdf_path: Path, pages: list[tuple[int, str]]) -> BookStructure:
    """Process any book using generic chapter detection"""
    filename = pdf_path.stem
    book_id = re.sub(r'[^a-z0-9]+', '-', filename.lower()).strip('-')
    
    first_page = pages[0][1] if pages else ""
    title = filename.replace('-', ' ').replace('_', ' ').title()
    author = "Unknown Author"
    
    for page_num, text in pages[:5]:
        author_match = re.search(r'(?:by|author[:\s]+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', text, re.IGNORECASE)
        if author_match:
            author = author_match.group(1).strip()
            break
    
    chapters = []
    chapter_num = 0
    chunk_size = max(3, len(pages) // 25)
    
    for i in range(0, len(pages), chunk_size):
        chunk_pages = pages[i:i + chunk_size]
        content = clean_text('\n'.join([text for _, text in chunk_pages]))
        
        if len(content) > 150:
            chapter_num += 1
            first_lines = content.split('\n')[:3]
            chapter_title = f"Section {chapter_num}"
            for line in first_lines:
                line = line.strip()
                if 5 < len(line) < 80 and line[0].isupper():
                    chapter_title = line
                    break
            
            chapters.append({
                'chapter_number': chapter_num,
                'chapter_title': chapter_title,
                'part_number': None,
                'part_title': None,
                'content': content,
                'summary': generate_summary(content),
                'key_points': extract_key_points(content),
                'page_start': chunk_pages[0][0],
                'page_end': chunk_pages[-1][0]
            })
    
    return BookStructure(
        book_id=book_id,
        title=title,
        author=author,
        description=f"A book covering various topics organized into {len(chapters)} sections.",
        total_parts=0,
        total_chapters=len(chapters),
        chapters=chapters
    )


def process_book(pdf_path: Path) -> BookStructure:
    """Process a book PDF and return structured data"""
    print(f"Processing: {pdf_path.name}")
    
    pages = extract_text_from_pdf(pdf_path)
    print(f"  Extracted {len(pages)} pages")
    
    filename_lower = pdf_path.name.lower()
    if 'win-friends' in filename_lower or 'dale-carnegie' in filename_lower:
        return process_dale_carnegie(pages)
    else:
        return process_generic_book(pdf_path, pages)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    if not BOOKS_DIR.exists():
        print(f"Books directory not found: {BOOKS_DIR}")
        return
    
    pdf_files = list(BOOKS_DIR.glob("*.pdf"))
    if not pdf_files:
        print(f"No PDF files found in {BOOKS_DIR}")
        return
    
    print(f"Found {len(pdf_files)} book(s) to process")
    
    all_books = []
    
    for pdf_path in pdf_files:
        try:
            book = process_book(pdf_path)
            
            book_output = OUTPUT_DIR / f"{book.book_id}_structured.json"
            with open(book_output, 'w', encoding='utf-8') as f:
                json.dump(asdict(book), f, indent=2, ensure_ascii=False)
            print(f"  Saved: {book_output.name}")
            print(f"  Chapters: {book.total_chapters}")
            
            all_books.append({
                'book_id': book.book_id,
                'title': book.title,
                'author': book.author,
                'description': book.description,
                'total_chapters': book.total_chapters,
                'file': book_output.name
            })
            
        except Exception as e:
            print(f"  Error processing {pdf_path.name}: {e}")
    
    index_output = OUTPUT_DIR / "books_index.json"
    with open(index_output, 'w', encoding='utf-8') as f:
        json.dump({
            'total_books': len(all_books),
            'books': all_books
        }, f, indent=2, ensure_ascii=False)
    print(f"\nBooks index saved: {index_output}")


if __name__ == "__main__":
    main()
