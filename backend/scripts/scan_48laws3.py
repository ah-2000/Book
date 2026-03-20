"""
Detailed TOC extraction and offset verification for 48 Laws of Power.
"""
import fitz

PDF_PATH = "data/raw/Books/The 48 Laws Of Power.pdf"
doc = fitz.open(PDF_PATH)

# Print FULL TOC text from pages 9-16
print("=== COMPLETE TOC TEXT ===")
for i in range(8, 17):  # 0-indexed
    print(f"\n{'='*60}")
    print(f"PDF PAGE {i+1}")
    print('='*60)
    print(doc[i].get_text())

# Verify offset by checking specific pages
# LAW 1 title page should be at PDF 24 based on earlier scan
# Let's check PDF 24 and nearby pages
print("\n=== VERIFYING LAW 1 AT PDF 24 ===")
print(doc[23].get_text()[:500])

print("\n=== VERIFYING LAW 2 AT PDF 31 ===")
print(doc[30].get_text()[:500])

# Check what's at specific calculated positions (offset=23)
# LAW 3 at printed 16 -> PDF 39
print("\n=== CHECK PDF 39 (LAW 3 at page 16?) ===")
print(doc[38].get_text()[:500])

# LAW 4 at printed 31 -> PDF 54
print("\n=== CHECK PDF 54 (LAW 4 at page 31?) ===")
print(doc[53].get_text()[:500])

# LAW 5 at printed 37 -> PDF 60  
print("\n=== CHECK PDF 60 (LAW 5?) ===")
print(doc[59].get_text()[:500])

# LAW 48 at printed 418 -> PDF 441
print("\n=== CHECK PDF 441 (LAW 48?) ===")  
print(doc[440].get_text()[:500])

doc.close()
