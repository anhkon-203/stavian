import sys
sys.stdout.reconfigure(encoding='utf-8')
from docx import Document
doc = Document(r'd:\workspace\stavian\data_cuss\Participants.docx')
print('=== PARAGRAPHS ===')
for p in doc.paragraphs:
    t = p.text.strip()
    if t:
        print(t)
for i, t in enumerate(doc.tables):
    print(f'=== TABLE {i} ===')
    for row in t.rows:
        cells = [c.text.strip() for c in row.cells]
        print(' | '.join(cells))
