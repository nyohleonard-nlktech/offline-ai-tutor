"""
Fast, robust stream extraction for PDF content.
"""
import re
import zlib
import os

def extract_text_from_pdf(pdf_path):
    with open(pdf_path, "rb") as f:
        content = f.read()

    extracted_text = []
    idx = 0
    total_len = len(content)

    while idx < total_len:
        start_idx = content.find(b"stream",pp idx)
        if start_idx == -1:
            break
        stream_data_start = start_idx + 6
        if stream_data_start < total_len and content[stream_data_start:stream_data_start+1] == b"\r":
            stream_data_start += 1
        if stream_data_start < total_len and content[stream_data_start:stream_data_start+1] == b"\n":
            stream_data_start += 1

        end_idx = content.find(b"endstream", stream_data_start)
        if end_idx == -1:
            break

        raw_stream = content[stream_data_start:end_idx].rstrip(b"\r\n")
        idx = end_idx + 9

        # Text streams are small (< 250KB). Skip large media/image streams
        if len(raw_stream) > 250000:
            continue

        data = None
        try:
            data = zlib.decompress(raw_stream)
        except Exception:
            try:
                data = zlib.decompress(raw_stream, -15)
            except Exception:
                continue

        try:
            text_block = data.decode("latin1", errors="ignore")
            if "BT" not in text_block:
                continue

            tjs = re.findall(r"\((.*?)\)\s*Tj", text_block)
            for t in tjs:
                clean_t = t.replace("\\(", "(").replace("\\)", ")").replace("\\n", " ")
                if len(clean_t.strip()) > 1:
                    extracted_text.append(clean_t.strip())

            tj_arrays = re.findall(r"\[(.*?)\]\s*TJ", text_block)
            for arr in tj_arrays:
                items = re.findall(r"\((.*?)\)", arr)
                merged = "".join(items).replace("\\(", "(").replace("\\)", ")")
                if len(merged.strip()) > 1:
                    extracted_text.append(merged.strip())
        except Exception:
            continue

    return " ".join(extracted_text)

if __name__ == "__main__":
    pdf1 = os.path.join("resources", "Algorithm and programming languages UNIT 1.pdf")
    t1 = extract_text_from_pdf(pdf1)
    print(f"PDF 1 extracted: {len(t1)} chars. Preview: {t1[:100]}")

    pdf2 = os.path.join("resources", "Unit 2 Python_Programming.pdf")
    t2 = extract_text_from_pdf(pdf2)
    print(f"PDF 2 extracted: {len(t2)} chars. Preview: {t2[:100]}")
