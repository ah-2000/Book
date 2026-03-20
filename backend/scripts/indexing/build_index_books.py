"""
Build FAISS index from preprocessed Book JSON files.
Run from books-project/backend/scripts/indexing/:
  python build_index_books.py

Creates a separate FAISS index for each book.
Input: ../../data/structured/books/*_structured.json
Output: ../../data/indices/books/enhanced_faiss_index_{book_id}/
"""
import os
import json
import logging
from pathlib import Path

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Configuration
BOOKS_DIR = Path("../../data/structured/books")
INDEX_DIR = Path("../../data/indices/books")
EMBEDDING_MODEL = "sentence-transformers/all-mpnet-base-v2"


def load_book_data(json_path: Path) -> tuple[dict, list[Document]]:
    """Load book content as LangChain documents"""
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    total_chapters = 0
    total_parts = len(data.get('parts', []))
    for part in data.get('parts', []):
        total_chapters += len(part.get('chapters', []))
    
    book_meta = {
        'book_id': data.get('book_id', ''),
        'title': data.get('title', ''),
        'author': data.get('author', ''),
        'description': data.get('description', ''),
        'total_parts': total_parts,
        'total_chapters': total_chapters,
        'eight_things': data.get('eight_things_this_book_will_help_you_achieve', [])
    }
    
    docs = []
    
    # Index the "Eight Things" as a special document
    eight_things = data.get('eight_things_this_book_will_help_you_achieve', [])
    if eight_things:
        eight_things_text = "\n".join([f"{i+1}. {thing}" for i, thing in enumerate(eight_things)])
        searchable_text = f"""
Book: {book_meta['title']}
Author: {book_meta['author']}

EIGHT THINGS THIS BOOK WILL HELP YOU ACHIEVE:
{eight_things_text}
"""
        docs.append(Document(
            page_content=searchable_text.strip(),
            metadata={
                'book_id': book_meta['book_id'],
                'book_title': book_meta['title'],
                'author': book_meta['author'],
                'doc_type': 'eight_things',
                'section_title': 'Eight Things This Book Will Help You Achieve',
                'content': eight_things_text,
                'source': f"{book_meta['title']} by {book_meta['author']}"
            }
        ))
    
    # Index preliminary sections
    for section in data.get('preliminary_sections', []):
        section_id = section.get('section_id', '')
        section_title = section.get('title', '')
        content = section.get('content', '')
        summary = section.get('summary', '')
        
        searchable_text = f"""
Book: {book_meta['title']}
Author: {book_meta['author']}

Section: {section_title}

Summary:
{summary}

Content:
{content[:2000]}
"""
        docs.append(Document(
            page_content=searchable_text.strip(),
            metadata={
                'book_id': book_meta['book_id'],
                'book_title': book_meta['title'],
                'author': book_meta['author'],
                'doc_type': 'preliminary_section',
                'section_id': section_id,
                'section_title': section_title,
                'summary': summary,
                'content_preview': content[:500] if content else '',
                'full_content': content,
                'page_start': section.get('page_start', 0),
                'page_end': section.get('page_end', 0),
                'source': f"{book_meta['title']} by {book_meta['author']}"
            }
        ))
    
    # Index chapters from each part
    for part in data.get('parts', []):
        part_num = part.get('part_number', 0)
        part_title = part.get('part_title', '')
        
        for chapter in part.get('chapters', []):
            chapter_num = chapter.get('chapter_number', 0)
            chapter_title = chapter.get('chapter_title', '')
            principle = chapter.get('principle', '')
            content = chapter.get('content', '')
            summary = chapter.get('summary', '')
            key_points = chapter.get('key_points', [])
            
            key_points_text = "\n".join([f"\u2022 {kp}" for kp in key_points]) if key_points else ""
            
            searchable_text = f"""
Book: {book_meta['title']}
Author: {book_meta['author']}
Part {part_num}: {part_title}
Chapter {chapter_num}: {chapter_title}

PRINCIPLE: {principle}

Summary:
{summary}

Key Points:
{key_points_text}

Content:
{content[:2000]}
"""
            
            metadata = {
                'book_id': book_meta['book_id'],
                'book_title': book_meta['title'],
                'author': book_meta['author'],
                'doc_type': 'chapter',
                'chapter_number': chapter_num,
                'chapter_title': chapter_title,
                'principle': principle,
                'part_number': part_num,
                'part_title': part_title,
                'summary': summary,
                'key_points': key_points,
                'page_start': chapter.get('page_start', 0),
                'page_end': chapter.get('page_end', 0),
                'content_preview': content[:500] if content else '',
                'full_content': content,
                'source': f"{book_meta['title']} by {book_meta['author']}"
            }
            
            docs.append(Document(page_content=searchable_text.strip(), metadata=metadata))
    
    logger.info(f"Loaded {len(docs)} documents from {json_path.name}")
    logger.info(f"  - 1 eight things, {len(data.get('preliminary_sections', []))} prelim sections, {total_chapters} chapters")
    return book_meta, docs


def build_book_index(book_meta: dict, docs: list[Document], embeddings) -> str:
    """Build FAISS index for a single book"""
    book_id = book_meta['book_id']
    index_path = INDEX_DIR / f"enhanced_faiss_index_{book_id}"
    
    if not docs:
        logger.warning(f"No documents for book: {book_meta['title']}")
        return None
    
    logger.info(f"Building index for: {book_meta['title']} ({len(docs)} documents)")
    
    vectorstore = FAISS.from_documents(docs, embeddings)
    
    index_path.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(index_path))
    
    logger.info(f"Saved index: {index_path}")
    return str(index_path)


def main():
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    
    if not BOOKS_DIR.exists():
        logger.error(f"Books directory not found: {BOOKS_DIR}")
        logger.info("Run preprocess_books_v2.py first")
        return
    
    book_files = list(BOOKS_DIR.glob("*_structured.json"))
    if not book_files:
        logger.error(f"No structured book files found in {BOOKS_DIR}")
        return
    
    logger.info(f"Found {len(book_files)} book(s) to index")
    
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={'device': 'cpu'},
        encode_kwargs={'normalize_embeddings': True},
        cache_folder="../../model_cache"
    )
    logger.info("Embeddings model loaded")
    
    books_indexed = []
    
    for book_file in book_files:
        try:
            book_meta, docs = load_book_data(book_file)
            index_path = build_book_index(book_meta, docs, embeddings)
            
            if index_path:
                books_indexed.append({
                    'book_id': book_meta['book_id'],
                    'title': book_meta['title'],
                    'author': book_meta['author'],
                    'description': book_meta['description'],
                    'total_parts': book_meta['total_parts'],
                    'total_chapters': book_meta['total_chapters'],
                    'eight_things': book_meta['eight_things'],
                    'index_path': index_path
                })
        except Exception as e:
            logger.error(f"Failed to process {book_file.name}: {e}")
            import traceback
            traceback.print_exc()
    
    index_meta_path = INDEX_DIR / "books_index_meta.json"
    with open(index_meta_path, 'w', encoding='utf-8') as f:
        json.dump({
            'total_books': len(books_indexed),
            'books': books_indexed
        }, f, indent=2)
    
    logger.info(f"\n{'='*50}")
    logger.info(f"Indexed {len(books_indexed)} book(s)")
    logger.info(f"Index metadata: {index_meta_path}")


if __name__ == "__main__":
    main()
