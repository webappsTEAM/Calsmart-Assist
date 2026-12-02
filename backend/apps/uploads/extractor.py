import io
import os
import csv
import hashlib
import logging
from typing import Tuple
from PIL import Image

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    '.pdf': 'application/pdf',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.txt': 'text/plain',
    '.csv': 'text/csv',
}

def calculate_checksum(file_obj) -> str:
    """Calculates SHA-256 checksum of an uploaded file."""
    sha = hashlib.sha256()
    file_obj.seek(0)
    for chunk in file_obj.chunks():
        sha.update(chunk)
    file_obj.seek(0)
    return sha.hexdigest()

def validate_file_content(file_obj, filename: str) -> Tuple[bool, str, str]:
    """Validates file extension and binary magic signatures.
    Returns (is_valid, error_message, detected_extension).
    """
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return False, f"Unsupported file extension '{ext}'. Allowed: PDF, DOCX, XLSX, PPTX, PNG, JPG, WebP, TXT, CSV.", ext

    file_obj.seek(0)
    header = file_obj.read(16)
    file_obj.seek(0)

    # Magic byte verification
    if ext == '.pdf':
        if not header.startswith(b'%PDF'):
            return False, "Corrupt or invalid PDF file header.", ext
    elif ext in ['.docx', '.xlsx', '.pptx']:
        if not header.startswith(b'PK\x03\x04'):
            return False, f"Corrupt or invalid Office document '{ext}'. Expected standard OpenXML package.", ext
    elif ext == '.png':
        if not header.startswith(b'\x89PNG\r\n\x1a\n'):
            return False, "Corrupt or invalid PNG image.", ext
    elif ext in ['.jpg', '.jpeg']:
        if not header.startswith(b'\xff\xd8\xff'):
            return False, "Corrupt or invalid JPEG image.", ext
    elif ext == '.webp':
        if not (header.startswith(b'RIFF') and b'WEBP' in header):
            return False, "Corrupt or invalid WebP image.", ext

    # Deep verification for images (prevent decompression bombs) and OpenXML zip packages (prevent zip-bombs/executables)
    if ext in ['.png', '.jpg', '.jpeg', '.webp']:
        try:
            Image.MAX_IMAGE_PIXELS = 40_000_000
            file_obj.seek(0)
            with Image.open(file_obj) as img:
                img.verify()
            file_obj.seek(0)
        except Exception as e:
            file_obj.seek(0)
            return False, f"Corrupted or unsafe image file ({ext.upper()}): {str(e)}", ext
    elif ext in ['.docx', '.xlsx', '.pptx']:
        import zipfile
        try:
            file_obj.seek(0)
            with zipfile.ZipFile(file_obj, 'r') as zf:
                total_uncompressed = 0
                for info in zf.infolist():
                    lower_member = info.filename.lower()
                    if '..' in lower_member or lower_member.startswith(('/', '\\')):
                        return False, "Unsafe archive path detected in document.", ext
                    if lower_member.endswith(('.exe', '.bat', '.cmd', '.sh', '.ps1', '.vbs', 'vbaproject.bin', '.dll')):
                        return False, "Executable or macro payload detected and rejected.", ext
                    total_uncompressed += info.file_size
                    if total_uncompressed > 150 * 1024 * 1024:
                        return False, "Archive exceeds safe uncompressed size limit.", ext
            file_obj.seek(0)
        except zipfile.BadZipFile:
            file_obj.seek(0)
            return False, f"Malformed Office package '{ext}'.", ext

    return True, "", ext

def extract_document_text(file_path: str, ext: str) -> Tuple[str, str]:
    """Extracts text content and brief summary from the document for AI grounding.
    Returns (extracted_text, summary).
    """
    ext = ext.lower()
    text = ""
    summary = ""

    try:
        if ext == '.pdf':
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            num_pages = len(reader.pages)
            extracted_pages = []
            for i, page in enumerate(reader.pages[:25]): # Extract up to 25 pages
                page_text = page.extract_text() or ""
                if page_text.strip():
                    extracted_pages.append(f"--- Page {i+1} ---\n{page_text.strip()}")
            text = "\n\n".join(extracted_pages)
            summary = f"PDF Document with {num_pages} page(s)."

        elif ext == '.docx':
            import docx
            doc = docx.Document(file_path)
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            
            # Also extract tables
            table_texts = []
            for t_idx, table in enumerate(doc.tables):
                table_rows = []
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells]
                    table_rows.append(" | ".join(row_cells))
                if table_rows:
                    table_texts.append(f"[Table {t_idx+1}]:\n" + "\n".join(table_rows))

            full_parts = paragraphs + table_texts
            text = "\n\n".join(full_parts)
            summary = f"Word Document with {len(paragraphs)} paragraph(s) and {len(doc.tables)} table(s)."

        elif ext == '.xlsx':
            import openpyxl
            wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
            sheet_texts = []
            for sheet_name in wb.sheetnames[:5]: # Up to 5 sheets
                sheet = wb[sheet_name]
                rows = []
                for row_idx, row in enumerate(sheet.iter_rows(values_only=True)):
                    if row_idx > 100: # Limit rows per sheet for RAG context
                        rows.append(f"... ({row_idx}+ rows truncated)")
                        break
                    non_empty = [str(c).strip() for c in row if c is not None and str(c).strip()]
                    if non_empty:
                        rows.append(" | ".join(non_empty))
                if rows:
                    sheet_texts.append(f"=== Sheet: {sheet_name} ===\n" + "\n".join(rows))
            text = "\n\n".join(sheet_texts)
            summary = f"Excel Spreadsheet containing sheets: {', '.join(wb.sheetnames[:5])}."

        elif ext == '.pptx':
            from pptx import Presentation
            prs = Presentation(file_path)
            slide_texts = []
            for idx, slide in enumerate(prs.slides[:20]):
                slide_content = []
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for paragraph in shape.text_frame.paragraphs:
                            if paragraph.text.strip():
                                slide_content.append(paragraph.text.strip())
                if slide_content:
                    slide_texts.append(f"--- Slide {idx+1} ---\n" + "\n".join(slide_content))
            text = "\n\n".join(slide_texts)
            summary = f"PowerPoint Presentation with {len(prs.slides)} slide(s)."

        elif ext == '.csv':
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                reader = csv.reader(f)
                lines = []
                for row_idx, row in enumerate(reader):
                    if row_idx > 150:
                        lines.append(f"... ({row_idx}+ rows truncated)")
                        break
                    lines.append(" | ".join([cell.strip() for cell in row]))
                text = "\n".join(lines)
                summary = f"CSV Dataset ({len(lines)} rows parsed)."

        elif ext == '.txt':
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                text = f.read(100000) # up to 100KB of text
                summary = f"Plain Text Document ({len(text)} characters)."

        elif ext in ['.png', '.jpg', '.jpeg', '.webp']:
            with Image.open(file_path) as img:
                w, h = img.size
                format_name = img.format or ext.replace('.', '').upper()
                text = f"[Visual Image Input: {format_name} Image ({w}x{h} px, mode {img.mode}). Active for Gemini multimodal visual reasoning.]"
                summary = f"Visual Input ({w}x{h} px, {format_name})"

    except Exception as e:
        logger.error(f"Failed to extract text from {file_path}: {e}")
        text = f"[Automated extraction notice: {str(e)}]"
        summary = f"Document uploaded ({ext.upper()}). Extraction partial."

    return text.strip(), summary

