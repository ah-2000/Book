"""
Preprocessing script for Books (How to Win Friends and Influence People)
Properly extracts the book structure with Parts and Chapters.
Uses smarter page detection to skip Table of Contents.
"""

import json
import os
import re
import sys

try:
    import fitz  # PyMuPDF
except ImportError:
    print("PyMuPDF not installed. Run: pip install PyMuPDF")
    sys.exit(1)

# Paths
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
RAW_BOOKS_DIR = os.path.join(ROOT_DIR, "data", "raw", "Books")
OUTPUT_DIR = os.path.join(ROOT_DIR, "data", "structured", "books")

# Book structure based on actual PDF content
BOOK_STRUCTURE = {
    "book_id": "how-to-win-friends",
    "title": "How to Win Friends and Influence People",
    "author": "Dale Carnegie",
    "eight_things": [
        "Get out of a mental rut, think new thoughts, acquire new visions, discover new ambitions.",
        "Make friends quickly and easily.",
        "Increase your popularity.",
        "Win people to your way of thinking.",
        "Increase your influence, your prestige, your ability to get things done.",
        "Handle complaints, avoid arguments, keep your human contacts smooth and pleasant.",
        "Become a better speaker, a more entertaining conversationalist.",
        "Arouse enthusiasm among your associates."
    ],
    "parts": [
        {
            "part_number": 1,
            "part_title": "Fundamental Techniques In Handling People",
            "chapters": [
                {"number": 1, "title": "If You Want To Gather Honey, Don't Kick Over The Beehive", "principle": "Don't criticize, condemn or complain."},
                {"number": 2, "title": "The Big Secret Of Dealing With People", "principle": "Give honest and sincere appreciation."},
                {"number": 3, "title": "He Who Can Do This Has The Whole World With Him", "principle": "Arouse in the other person an eager want."}
            ]
        },
        {
            "part_number": 2,
            "part_title": "Six Ways To Make People Like You",
            "chapters": [
                {"number": 4, "title": "Do This And You'll Be Welcome Anywhere", "principle": "Become genuinely interested in other people."},
                {"number": 5, "title": "A Simple Way To Make A Good Impression", "principle": "Smile."},
                {"number": 6, "title": "If You Don't Do This, You Are Headed For Trouble", "principle": "Remember that a person's name is to that person the sweetest sound."},
                {"number": 7, "title": "An Easy Way To Become A Good Conversationalist", "principle": "Be a good listener. Encourage others to talk about themselves."},
                {"number": 8, "title": "How To Interest People", "principle": "Talk in terms of the other person's interests."},
                {"number": 9, "title": "How To Make People Like You Instantly", "principle": "Make the other person feel important—and do it sincerely."}
            ]
        },
        {
            "part_number": 3,
            "part_title": "How To Win People To Your Way Of Thinking",
            "chapters": [
                {"number": 10, "title": "You Can't Win An Argument", "principle": "The only way to get the best of an argument is to avoid it."},
                {"number": 11, "title": "A Sure Way Of Making Enemies—And How To Avoid It", "principle": "Show respect for the other person's opinions. Never say 'You're wrong.'"},
                {"number": 12, "title": "If You're Wrong, Admit It", "principle": "If you are wrong, admit it quickly and emphatically."},
                {"number": 13, "title": "A Drop Of Honey", "principle": "Begin in a friendly way."},
                {"number": 14, "title": "The Secret Of Socrates", "principle": "Get the other person saying 'yes, yes' immediately."},
                {"number": 15, "title": "The Safety Valve In Handling Complaints", "principle": "Let the other person do a great deal of the talking."},
                {"number": 16, "title": "How To Get Cooperation", "principle": "Let the other person feel that the idea is his or hers."},
                {"number": 17, "title": "A Formula That Will Work Wonders For You", "principle": "Try honestly to see things from the other person's point of view."},
                {"number": 18, "title": "What Everybody Wants", "principle": "Be sympathetic with the other person's ideas and desires."},
                {"number": 19, "title": "An Appeal That Everybody Likes", "principle": "Appeal to the nobler motives."},
                {"number": 20, "title": "The Movies Do It. TV Does It. Why Don't You Do It?", "principle": "Dramatize your ideas."},
                {"number": 21, "title": "When Nothing Else Works, Try This", "principle": "Throw down a challenge."}
            ]
        },
        {
            "part_number": 4,
            "part_title": "Be A Leader: How To Change People Without Giving Offense Or Arousing Resentment",
            "chapters": [
                {"number": 22, "title": "If You Must Find Fault, This Is The Way To Begin", "principle": "Begin with praise and honest appreciation."},
                {"number": 23, "title": "How To Criticize—And Not Be Hated For It", "principle": "Call attention to people's mistakes indirectly."},
                {"number": 24, "title": "Talk About Your Own Mistakes First", "principle": "Talk about your own mistakes before criticizing the other person."},
                {"number": 25, "title": "No One Likes To Take Orders", "principle": "Ask questions instead of giving direct orders."},
                {"number": 26, "title": "Let The Other Person Save Face", "principle": "Let the other person save face."},
                {"number": 27, "title": "How To Spur People On To Success", "principle": "Praise the slightest improvement and praise every improvement."},
                {"number": 28, "title": "Give A Dog A Good Name", "principle": "Give the other person a fine reputation to live up to."},
                {"number": 29, "title": "Make The Fault Seem Easy To Correct", "principle": "Use encouragement. Make the fault seem easy to correct."},
                {"number": 30, "title": "Making People Glad To Do What You Want", "principle": "Make the other person happy about doing the thing you suggest."}
            ]
        }
    ]
}


def extract_pages_from_pdf(pdf_path):
    """Extract all text from PDF with page numbers."""
    doc = fitz.open(pdf_path)
    pages = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        pages.append({
            "page_number": page_num + 1,
            "text": text
        })
    doc.close()
    return pages


def find_content_section(pages, marker, min_page=0, require_content=True):
    """Find the page where a section's actual content starts."""
    marker_lower = marker.lower().replace("'", "\u2019").replace("\u201c", '"').replace("\u201d", '"')
    
    for i in range(min_page, len(pages)):
        text = pages[i]["text"]
        text_lower = text.lower().replace("'", "\u2019").replace("\u201c", '"').replace("\u201d", '"')
        
        first_portion = text_lower[:400]
        
        if marker_lower in first_portion:
            if not require_content or len(text) > 600:
                return i
    
    return -1


def extract_content_between(pages, start_page, end_page):
    """Extract and clean content between page ranges."""
    content_parts = []
    for i in range(start_page, min(end_page, len(pages))):
        content_parts.append(pages[i]["text"])
    
    content = "\n".join(content_parts)
    content = re.sub(r'\n{3,}', '\n\n', content)
    content = content.strip()
    return content


def generate_summary(content, max_length=600):
    """Generate a summary from content."""
    lines = content.split('\n')
    paragraphs = []
    current_para = []
    
    for line in lines:
        line = line.strip()
        if not line:
            if current_para:
                para_text = ' '.join(current_para)
                if len(para_text) > 100:
                    paragraphs.append(para_text)
                current_para = []
        else:
            current_para.append(line)
    
    if current_para:
        para_text = ' '.join(current_para)
        if len(para_text) > 100:
            paragraphs.append(para_text)
    
    summary = paragraphs[0] if paragraphs else content[:max_length]
    
    if len(summary) > max_length:
        summary = summary[:max_length] + "..."
    
    return summary


def extract_key_points(content, principle=None):
    """Extract key points from chapter content."""
    key_points = []
    
    if principle:
        key_points.append(f"PRINCIPLE: {principle}")
    
    principle_match = re.search(r'PRINCIPLE\s*\d*[:\s]+([^\n]+)', content, re.IGNORECASE)
    if principle_match:
        found_principle = principle_match.group(1).strip()
        if found_principle and found_principle not in str(key_points):
            key_points.append(found_principle)
    
    quotes = re.findall(r'"([^"]{30,150})"', content)
    for quote in quotes[:3]:
        if quote not in str(key_points):
            key_points.append(f'"{quote}"')
    
    return key_points[:5]


def process_book(pdf_path):
    """Process the book PDF and extract structured data."""
    print(f"Processing: {pdf_path}")
    
    pages = extract_pages_from_pdf(pdf_path)
    total_pages = len(pages)
    print(f"Total pages: {total_pages}")
    
    print("\n--- First 10 Pages Preview ---")
    for i in range(min(10, total_pages)):
        text_preview = pages[i]["text"][:100].replace('\n', ' ')
        print(f"Page {i+1}: {text_preview}...")
    print("---\n")
    
    preface_page = find_content_section(pages, "Preface To Revised Edition", min_page=3)
    if preface_page < 0:
        preface_page = find_content_section(pages, "first published in 1937", min_page=3)
    if preface_page < 0:
        preface_page = 3
    
    how_written_page = find_content_section(pages, "How This Book Was Written", min_page=preface_page + 1)
    if how_written_page < 0:
        how_written_page = find_content_section(pages, "publishing houses", min_page=preface_page + 1)
    if how_written_page < 0:
        how_written_page = preface_page + 2
    
    nine_suggestions_page = find_content_section(pages, "Nine Suggestions", min_page=how_written_page + 1)
    if nine_suggestions_page < 0:
        nine_suggestions_page = find_content_section(pages, "indispensable requirement", min_page=how_written_page)
    if nine_suggestions_page < 0:
        nine_suggestions_page = how_written_page + 2
    
    part_one_page = find_content_section(pages, "PART ONE", min_page=nine_suggestions_page + 1)
    if part_one_page < 0:
        part_one_page = find_content_section(pages, "IF YOU WANT TO GATHER HONEY", min_page=nine_suggestions_page)
    if part_one_page < 0:
        part_one_page = 10
    
    part_two_page = find_content_section(pages, "PART TWO", min_page=part_one_page + 5)
    if part_two_page < 0:
        part_two_page = find_content_section(pages, "Six Ways To Make People Like You", min_page=part_one_page + 5)
    if part_two_page < 0:
        part_two_page = part_one_page + 20
    
    part_three_page = find_content_section(pages, "PART THREE", min_page=part_two_page + 5)
    if part_three_page < 0:
        part_three_page = find_content_section(pages, "Win People To Your Way Of Thinking", min_page=part_two_page + 5)
    if part_three_page < 0:
        part_three_page = part_two_page + 30
    
    part_four_page = find_content_section(pages, "PART FOUR", min_page=part_three_page + 5)
    if part_four_page < 0:
        part_four_page = find_content_section(pages, "Be A Leader", min_page=part_three_page + 5)
    if part_four_page < 0:
        part_four_page = part_three_page + 40
    
    print(f"\nDetected Section Pages:")
    print(f"  Preface: {preface_page + 1}")
    print(f"  How Written: {how_written_page + 1}")
    print(f"  Nine Suggestions: {nine_suggestions_page + 1}")
    print(f"  Part One: {part_one_page + 1}")
    print(f"  Part Two: {part_two_page + 1}")
    print(f"  Part Three: {part_three_page + 1}")
    print(f"  Part Four: {part_four_page + 1}")
    
    book_data = {
        "book_id": BOOK_STRUCTURE["book_id"],
        "title": BOOK_STRUCTURE["title"],
        "author": BOOK_STRUCTURE["author"],
        "description": "A timeless bestseller on human relations and influence by Dale Carnegie.",
        "eight_things_this_book_will_help_you_achieve": BOOK_STRUCTURE["eight_things"],
        "preliminary_sections": [],
        "parts": [],
        "total_parts": 4,
        "total_chapters": 30
    }
    
    prelim_sections = [
        ("preface", "Preface To Revised Edition", preface_page, how_written_page),
        ("how_written", "How This Book Was Written\u2014And Why", how_written_page, nine_suggestions_page),
        ("nine_suggestions", "Nine Suggestions On How To Get The Most Out Of This Book", nine_suggestions_page, part_one_page)
    ]
    
    for section_id, title, start, end in prelim_sections:
        content = extract_content_between(pages, start, end)
        book_data["preliminary_sections"].append({
            "section_id": section_id,
            "title": title,
            "content": content,
            "summary": generate_summary(content),
            "page_start": start + 1,
            "page_end": end
        })
    
    part_pages = [
        (part_one_page, part_two_page),
        (part_two_page, part_three_page),
        (part_three_page, part_four_page),
        (part_four_page, total_pages)
    ]
    
    for part_idx, part_info in enumerate(BOOK_STRUCTURE["parts"]):
        part_start, part_end = part_pages[part_idx]
        
        part_data = {
            "part_number": part_info["part_number"],
            "part_title": part_info["part_title"],
            "page_start": part_start + 1,
            "page_end": part_end,
            "summary": f"Part {part_info['part_number']}: {part_info['part_title']} - Contains {len(part_info['chapters'])} chapters covering practical principles.",
            "chapters": []
        }
        
        chapters_in_part = len(part_info["chapters"])
        pages_in_part = part_end - part_start
        pages_per_chapter = max(1, pages_in_part // chapters_in_part)
        
        for ch_idx, chapter_info in enumerate(part_info["chapters"]):
            ch_start = part_start + (ch_idx * pages_per_chapter)
            ch_end = ch_start + pages_per_chapter
            
            if ch_idx == chapters_in_part - 1:
                ch_end = part_end
            
            ch_content = extract_content_between(pages, ch_start, ch_end)
            
            chapter_data = {
                "chapter_number": chapter_info["number"],
                "chapter_title": chapter_info["title"],
                "principle": chapter_info["principle"],
                "content": ch_content,
                "summary": generate_summary(ch_content),
                "key_points": extract_key_points(ch_content, chapter_info["principle"]),
                "page_start": ch_start + 1,
                "page_end": ch_end
            }
            part_data["chapters"].append(chapter_data)
        
        book_data["parts"].append(part_data)
    
    return book_data


def main():
    """Main function to process books."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    if not os.path.exists(RAW_BOOKS_DIR):
        print(f"Books directory not found: {RAW_BOOKS_DIR}")
        return
    
    pdf_files = [f for f in os.listdir(RAW_BOOKS_DIR) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print(f"No PDF files found in {RAW_BOOKS_DIR}")
        return
    
    for pdf_file in pdf_files:
        pdf_path = os.path.join(RAW_BOOKS_DIR, pdf_file)
        print(f"\n{'='*60}")
        
        try:
            book_data = process_book(pdf_path)
            
            output_filename = book_data["book_id"] + "_structured.json"
            output_path = os.path.join(OUTPUT_DIR, output_filename)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(book_data, f, indent=2, ensure_ascii=False)
            
            print(f"\nSaved: {output_path}")
            print(f"\nBook Structure:")
            print(f"  Eight Things: {len(book_data['eight_things_this_book_will_help_you_achieve'])} items")
            print(f"  Preliminary sections: {len(book_data['preliminary_sections'])}")
            for ps in book_data["preliminary_sections"]:
                print(f"    - {ps['title']} (pages {ps['page_start']}-{ps['page_end']})")
            print(f"  Parts: {len(book_data['parts'])}")
            for p in book_data['parts']:
                print(f"    Part {p['part_number']}: {p['part_title']} ({len(p['chapters'])} chapters, pages {p['page_start']}-{p['page_end']})")
            
        except Exception as e:
            print(f"Error processing {pdf_file}: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()
