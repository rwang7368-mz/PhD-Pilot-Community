"""Run with Python 3.9+. Read selected files only. Refuse to overwrite output."""
import argparse
import json
import re
from pathlib import Path


def pairs(text):
    blocks = re.split(r"(?im)(?=^(?:Q|问题)\s*[:：])", text.replace("\r", ""))
    for block in blocks:
        if not re.match(r"(?i)^(?:Q|问题)\s*[:：]", block):
            continue
        parts = re.split(r"(?im)^(?:A|回答|答案)\s*[:：]", block, maxsplit=1)
        if len(parts) != 2:
            raise ValueError("问题缺少独立的 A: 答案行")
        yield re.sub(r"(?i)^(?:Q|问题)\s*[:：]", "", parts[0]), parts[1]


def read(path):
    kind = path.suffix.lower()
    if kind == ".docx":
        from docx import Document
        doc = Document(str(path))
        yield from pairs("\n".join(p.text for p in doc.paragraphs))
        for table in doc.tables:
            for row in table.rows:
                if len(row.cells) >= 2:
                    yield row.cells[0].text, row.cells[1].text
    elif kind == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for sheet in book:
                if sheet.sheet_state == "visible":
                    yield from sheet.iter_rows(max_col=2, values_only=True)
        finally:
            book.close()
    elif kind == ".pdf":
        from pypdf import PdfReader
        yield from pairs("\n".join(p.extract_text() or "" for p in PdfReader(path).pages))
    elif kind in (".txt", ".md"):
        yield from pairs(path.read_text(encoding="utf-8-sig"))
    else:
        raise ValueError("仅支持 docx、xlsx、文本型 pdf、txt、md")


def convert(paths, output):
    data = []
    for path in paths:
        count = len(data)
        for q, a in read(path):
            q, a = (str(x).strip() if x is not None else "" for x in (q, a))
            if (not q and not a) or (q.lower() in ("question", "问题") and a.lower() in ("answer", "回答", "答案")):
                continue
            if not q or not a:
                raise ValueError(f"{path.name} 存在不完整问答")
            data.append(dict(q=q, a=a))
        if count == len(data):
            raise ValueError(f"{path.name} 未识别出问答，请核对格式或先做 OCR")
    content = json.dumps(data, ensure_ascii=False, indent=2)
    if len(data) > 500 or len(content.encode()) > 2000000:
        raise ValueError("超过导入上限，请拆分为多批")
    with output.open("x", encoding="utf-8") as f:
        f.write(content)
    return len(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("-o", "--output", required=True, type=Path)
    args = parser.parse_args()
    print(convert(args.files, args.output), "questions")
