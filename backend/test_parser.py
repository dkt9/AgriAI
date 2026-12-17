
from app.services.document_parser import parse_document


content = b"""
Retrieval Augmented Generation

RAG combines information retrieval
with language generation.
"""

result = parse_document(
    filename="rag-notes.txt",
    content=content
)

print("Filename:", result["filename"])
print("Extension:", result["extension"])
print("Characters:", result["character_count"])
print("Extracted text:")
print(result["text"])
