from app.books_engine import BooksEngine

engine = BooksEngine()
engine.initialize()
books = engine.get_books_list()
print(f"Total books loaded: {len(books)}")
for b in books:
    print(f"  {b['book_id']}: {b['title']} ({b['total_chapters']} chapters)")

# Test 48 Laws specifically
book = engine.get_book_details("48-laws-of-power")
print(f"\n48 Laws Details:")
print(f"  Parts: {book['total_parts']}")
print(f"  Chapters: {book['total_chapters']}")
for part in book["parts"]:
    chapters = part["chapters"]
    print(f"  Part {part['part_number']}: {len(chapters)} chapters (ch {chapters[0]['chapter_number']}-{chapters[-1]['chapter_number']})")

# Test getting a specific chapter
ch = engine.get_chapter_content("48-laws-of-power", 1)
print(f"\nChapter 1 title: {ch['chapter_title']}")
print(f"Content length: {len(ch['content'])} chars")
print(f"First 200 chars: {ch['content'][:200]}")

ch48 = engine.get_chapter_content("48-laws-of-power", 48)
print(f"\nChapter 48 title: {ch48['chapter_title']}")
print(f"Content length: {len(ch48['content'])} chars")
