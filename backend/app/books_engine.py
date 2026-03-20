"""
Books Data Engine - Loads and serves structured book data.
Pure data access layer — no AI/RAG/LLM dependencies.
"""
import json
import logging
import os
from pathlib import Path
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

BOOKS_STRUCTURED_DIR = Path(__file__).parent.parent / "data/structured/books"

class BookInfo:
    """Book metadata"""
    def __init__(self, book_id: str, title: str, author: str, description: str,
                 total_parts: int, total_chapters: int, eight_things: List[str] = None):
        self.book_id = book_id
        self.title = title
        self.author = author
        self.description = description
        self.total_parts = total_parts
        self.total_chapters = total_chapters
        self.eight_things = eight_things or []


class BooksEngine:
    """Data engine for books — loads structured JSON and serves content."""

    def __init__(self):
        self.books: Dict[str, BookInfo] = {}
        self.book_data: Dict[str, dict] = {}
        self._file_paths: Dict[str, Path] = {}      # book_id -> json file path
        self._file_mtimes: Dict[str, float] = {}     # book_id -> last mtime
        self.ready = False

    def initialize(self):
        """Load all book data from structured JSON files."""
        logger.info("Initializing Books Data Engine...")

        # Try loading books_index.json first
        index_path = BOOKS_STRUCTURED_DIR / "books_index.json"
        if index_path.exists():
            with open(index_path, 'r', encoding='utf-8') as f:
                index = json.load(f)

            for entry in index.get('books', []):
                book_id = entry['book_id']
                structured_file = BOOKS_STRUCTURED_DIR / entry.get('file', f"{book_id}_structured.json")

                if not structured_file.exists():
                    logger.warning(f"Structured file not found: {structured_file}")
                    continue

                self._load_book_file(book_id, structured_file)
        else:
            # Fallback: load any *_structured.json files
            for json_file in BOOKS_STRUCTURED_DIR.glob("*_structured.json"):
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    book_id = data.get('book_id', json_file.stem.replace('_structured', ''))
                    self._load_book_file(book_id, json_file)
                except Exception as e:
                    logger.error(f"Failed to load {json_file}: {e}")

        self.ready = len(self.books) > 0
        logger.info(f"Books Data Engine ready — {len(self.books)} book(s) loaded")

    def _load_book_file(self, book_id: str, file_path: Path):
        """Load or reload a single book from its JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self.book_data[book_id] = data
            self._file_paths[book_id] = file_path
            self._file_mtimes[book_id] = os.path.getmtime(file_path)

            self.books[book_id] = BookInfo(
                book_id=book_id,
                title=data.get('title', ''),
                author=data.get('author', ''),
                description=data.get('description', ''),
                total_parts=data.get('total_parts', 0),
                total_chapters=data.get('total_chapters', 0),
                eight_things=data.get('eight_things_this_book_will_help_you_achieve', [])
            )
            logger.info(f"Loaded book: {self.books[book_id].title} "
                        f"({self.books[book_id].total_parts} parts, "
                        f"{self.books[book_id].total_chapters} chapters)")
        except Exception as e:
            logger.error(f"Failed to load book {book_id} from {file_path}: {e}")

    def _check_and_reload(self, book_id: str):
        """Check if the JSON file has been modified and reload if needed."""
        file_path = self._file_paths.get(book_id)
        if not file_path or not file_path.exists():
            return
        current_mtime = os.path.getmtime(file_path)
        if current_mtime != self._file_mtimes.get(book_id):
            logger.info(f"Book file changed on disk, reloading: {book_id}")
            self._load_book_file(book_id, file_path)

    def get_books_list(self) -> List[dict]:
        """Get list of available books."""
        return [
            {
                'book_id': b.book_id,
                'title': b.title,
                'author': b.author,
                'description': b.description,
                'total_parts': b.total_parts,
                'total_chapters': b.total_chapters,
                'eight_things': b.eight_things
            }
            for b in self.books.values()
        ]

    def get_book_details(self, book_id: str) -> Optional[dict]:
        """Get detailed book info including parts and chapters."""
        if book_id not in self.books:
            return None

        # Auto-reload if file changed
        self._check_and_reload(book_id)

        book = self.books[book_id]
        data = self.book_data.get(book_id, {})

        eight_things = data.get('eight_things_this_book_will_help_you_achieve', [])

        preliminary_sections = [
            {
                'section_id': s.get('section_id'),
                'title': s.get('title'),
                'page_start': s.get('page_start'),
                'page_end': s.get('page_end')
            }
            for s in data.get('preliminary_sections', [])
        ]

        parts = []
        for part in data.get('parts', []):
            chapters = [
                {
                    'chapter_number': ch.get('chapter_number'),
                    'chapter_title': ch.get('chapter_title'),
                    'principle': ch.get('principle', ''),
                    'page_start': ch.get('page_start'),
                    'page_end': ch.get('page_end')
                }
                for ch in part.get('chapters', [])
            ]
            parts.append({
                'part_number': part.get('part_number'),
                'part_title': part.get('part_title'),
                'page_start': part.get('page_start'),
                'page_end': part.get('page_end'),
                'chapters': chapters
            })

        return {
            'book_id': book.book_id,
            'title': book.title,
            'author': book.author,
            'description': book.description,
            'eight_things': eight_things,
            'preliminary_sections': preliminary_sections,
            'total_parts': len(parts),
            'total_chapters': book.total_chapters,
            'parts': parts
        }

    def get_chapter_content(self, book_id: str, chapter_number: int) -> Optional[dict]:
        """Get full content of a specific chapter."""
        if book_id not in self.book_data:
            return None

        # Auto-reload if file changed
        self._check_and_reload(book_id)

        data = self.book_data[book_id]

        for part in data.get('parts', []):
            for ch in part.get('chapters', []):
                if ch.get('chapter_number') == chapter_number:
                    return {
                        'chapter_number': ch.get('chapter_number'),
                        'chapter_title': ch.get('chapter_title'),
                        'principle': ch.get('principle', ''),
                        'part_number': part.get('part_number'),
                        'part_title': part.get('part_title'),
                        'content': ch.get('content', ''),
                        'page_start': ch.get('page_start'),
                        'page_end': ch.get('page_end')
                    }
        return None

    def get_chapter_text(self, book_id: str, chapter_number: int) -> Optional[str]:
        """Get plain text content for a chapter (for TTS)."""
        ch = self.get_chapter_content(book_id, chapter_number)
        return ch['content'] if ch else None

    def get_chapter_title(self, book_id: str, chapter_number: int) -> Optional[str]:
        """Get the title of a chapter."""
        ch = self.get_chapter_content(book_id, chapter_number)
        return ch['chapter_title'] if ch else None

