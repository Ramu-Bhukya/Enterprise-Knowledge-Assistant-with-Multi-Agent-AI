import pypdf

reader = pypdf.PdfReader("data/introduction-aws-security.pdf")
print("Pages:", len(reader.pages))
print(reader.pages[0].extract_text()[:300])