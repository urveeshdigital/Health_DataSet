from __future__ import annotations
import io, os, re, shutil
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pandas as pd
import pytesseract
import streamlit as st
import pymupdf as fitz
from PIL import Image, ImageOps
from pytesseract import Output

# CV-HEART AI - SINGLE FILE OCR APP
# UI + image enhancement + PDF/image OCR + medical table extraction.
# No import from the local ocr_engine folder is required.

st.set_page_config(page_title="CV-HEART AI | Smart OCR Scanner",
                   page_icon="🧾", layout="wide")

TESSERACT_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if shutil.which("tesseract"):
    pytesseract.pytesseract.tesseract_cmd = shutil.which("tesseract")
elif os.path.isfile(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH


def normalize_text(text: str) -> str:
    text = (text or "").replace("\x0c", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def preprocess_image(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image).convert("RGB")
    gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    if w < 1800:
        scale = 1800 / w
        gray = cv2.resize(gray, (1800, max(1, int(h * scale))),
                          interpolation=cv2.INTER_CUBIC)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    denoised = cv2.fastNlMeansDenoising(enhanced, None, 10, 7, 21)
    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
    return Image.fromarray(cv2.filter2D(denoised, -1, kernel))


def run_ocr(image: Image.Image) -> dict[str, Any]:
    processed = preprocess_image(image)
    config = "--oem 3 --psm 6"
    text = pytesseract.image_to_string(processed, lang="eng", config=config)
    data = pytesseract.image_to_data(processed, lang="eng", config=config,
                                     output_type=Output.DICT)
    scores = []
    for raw in data.get("conf", []):
        try:
            score = float(raw)
            if score >= 0:
                scores.append(score)
        except (ValueError, TypeError):
            pass
    confidence = round(sum(scores) / len(scores), 1) if scores else None
    return {"text": normalize_text(text), "confidence": confidence,
            "enhanced_image": processed}


def extract_document(file_bytes: bytes, suffix: str) -> dict[str, Any]:
    pages, confidences = [], []
    if suffix == ".pdf":
        with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
            for number, page in enumerate(pdf, start=1):
                digital = normalize_text(page.get_text("text"))
                if len(digital) >= 30:
                    pages.append({"page_number": number, "text": digital,
                                  "confidence": None, "method": "digital_text",
                                  "needs_review": False, "enhanced_image": None})
                    continue
                pix = page.get_pixmap(matrix=fitz.Matrix(250 / 72, 250 / 72),
                                      alpha=False)
                image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                result = run_ocr(image)
                conf = result["confidence"]
                if conf is not None:
                    confidences.append(conf)
                pages.append({"page_number": number, "text": result["text"],
                              "confidence": conf, "method": "ocr",
                              "needs_review": conf is None or conf < 85,
                              "enhanced_image": result["enhanced_image"]})
    elif suffix in {".jpg", ".jpeg", ".png"}:
        image = Image.open(io.BytesIO(file_bytes)).convert("RGB")
        result = run_ocr(image)
        conf = result["confidence"]
        if conf is not None:
            confidences.append(conf)
        pages.append({"page_number": 1, "text": result["text"],
                      "confidence": conf, "method": "ocr",
                      "needs_review": conf is None or conf < 85,
                      "enhanced_image": result["enhanced_image"]})
    else:
        raise ValueError("Unsupported file format.")

    full_text = "\n\n".join(
        f"--- PAGE {p['page_number']} ---\n{p['text']}" for p in pages)
    if not any(p["text"].strip() for p in pages):
        status = "failed"
    elif any(p["needs_review"] for p in pages):
        status = "completed_with_warnings"
    else:
        status = "completed"
    return {"pages": pages, "full_text": full_text,
            "total_pages": len(pages), "status": status,
            "processing_confidence": round(sum(confidences)/len(confidences), 1)
            if confidences else None}


MEDICAL_PATTERNS = {
    "Systolic Blood Pressure": [r"Systolic\s+Blood\s+Pressure", r"Systolic\s+BP"],
    "Diastolic Blood Pressure": [r"Diastolic\s+Blood\s+Pressure", r"Diastolic\s+BP"],
    "Heart Rate": [r"Heart\s+Rate", r"Pulse\s+Rate"],
    "Total Cholesterol": [r"Total\s+Cholesterol"],
    "HDL Cholesterol": [r"HDL\s+Cholesterol"],
    "LDL Cholesterol": [r"LDL\s+Cholesterol"],
    "Triglycerides": [r"Triglycerides"],
    "Fasting Glucose": [r"Fasting\s+Glucose", r"Fasting\s+Blood\s+Glucose"],
}
UNITS = {
    "Systolic Blood Pressure": "mmHg (verify)",
    "Diastolic Blood Pressure": "mmHg (verify)",
    "Heart Rate": "bpm (verify)",
    "Total Cholesterol": "Not confirmed",
    "HDL Cholesterol": "Not confirmed",
    "LDL Cholesterol": "Not confirmed",
    "Triglycerides": "Not confirmed",
    "Fasting Glucose": "Not confirmed",
}


def extract_medical_table(text: str) -> pd.DataFrame:
    rows = []
    for name, labels in MEDICAL_PATTERNS.items():
        for label in labels:
            pattern = r"(?<![A-Za-z])" + label + r"\s*[:=\-]?\s*([0-9]+(?:\.[0-9]+)?)"
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                rows.append({"Test Name": name,
                             "Extracted Value": float(match.group(1)),
                             "Unit": UNITS[name],
                             "Verification": "Check original report"})
                break
    return pd.DataFrame(rows, columns=["Test Name", "Extracted Value",
                                       "Unit", "Verification"])


# ------------------------- UI -------------------------
st.markdown("# 🧾 CV-HEART AI Smart OCR Scanner")
st.caption("Single-file app: upload, enhance, OCR, structured medical table and downloads.")
st.divider()

with st.sidebar:
    st.header("⚙️ OCR Settings")
    st.write("Supported: PDF, JPG, JPEG, PNG")
    show_preview = st.checkbox("Show enhanced preview", value=True)
    st.warning("OCR may make mistakes. Verify every medical value against the original report.")

uploaded = st.file_uploader("📂 Upload a medical report",
                            type=["pdf", "jpg", "jpeg", "png"])

if uploaded:
    file_bytes = uploaded.getvalue()
    suffix = Path(uploaded.name).suffix.lower()
    if len(file_bytes) > 50 * 1024 * 1024:
        st.error("File is larger than 50 MB.")
        st.stop()

    left, right = st.columns(2)
    with left:
        st.subheader("📄 Original document")
        st.write(f"**File:** {uploaded.name}")
        st.write(f"**Size:** {len(file_bytes)/1024:.1f} KB")
        if suffix in {".jpg", ".jpeg", ".png"}:
            original = Image.open(io.BytesIO(file_bytes)).convert("RGB")
            st.image(original, caption="Original image", width="stretch")
        else:
            st.info("PDF uploaded. All pages will be processed.")

    if show_preview:
        try:
            if suffix == ".pdf":
                with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
                    if len(pdf):
                        pix = pdf[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                        preview = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    else:
                        preview = None
            else:
                preview = Image.open(io.BytesIO(file_bytes)).convert("RGB")
            if preview is not None:
                with right:
                    st.subheader("✨ Enhanced preview")
                    st.image(preprocess_image(preview),
                             caption="Preprocessed image", width="stretch")
        except Exception as exc:
            with right:
                st.warning(f"Preview unavailable: {exc}")

    st.divider()
    if st.button("🔍 Extract Medical Data", type="primary", width="stretch"):
        try:
            with st.spinner("Processing document and running OCR..."):
                st.session_state["single_file_result"] = extract_document(file_bytes, suffix)
                st.session_state["single_file_name"] = uploaded.name
        except pytesseract.TesseractNotFoundError:
            st.error("Tesseract not found. Install Tesseract OCR or correct TESSERACT_PATH at the top of this file.")
        except Exception as exc:
            st.error("Document processing failed.")
            st.exception(exc)

if "single_file_result" in st.session_state:
    result = st.session_state["single_file_result"]
    pages = result["pages"]
    full_text = result["full_text"]
    st.divider()
    st.subheader("📊 Extraction Summary")
    c1, c2, c3 = st.columns(3)
    c1.metric("Status", result["status"].replace("_", " ").title())
    c2.metric("Pages", result["total_pages"])
    c3.metric("Average OCR Confidence",
              f"{result['processing_confidence']:.1f}%"
              if result["processing_confidence"] is not None else "N/A (digital PDF text)")

    if result["status"] == "completed_with_warnings":
        st.warning("Some pages need manual verification.")
    elif result["status"] == "failed":
        st.error("No readable text was extracted.")

    st.subheader("📝 Extracted Text")
    st.text_area("OCR output", value=full_text, height=300)
    base = Path(st.session_state.get("single_file_name", "report")).stem
    st.download_button("⬇️ Download extracted text (.txt)",
                       data=full_text.encode("utf-8"),
                       file_name=f"{base}_ocr.txt", mime="text/plain",
                       width="stretch")

    # Structured table is deliberately placed immediately below OCR text.
    st.divider()
    st.subheader("📊 Structured Medical Data")
    medical_df = extract_medical_table(full_text)
    if not medical_df.empty:
        st.success(f"{len(medical_df)} measurements detected.")
        st.dataframe(medical_df, width="stretch", hide_index=True)
        st.download_button("⬇️ Download medical data (.csv)",
                           data=medical_df.to_csv(index=False).encode("utf-8"),
                           file_name=f"{base}_medical_data.csv",
                           mime="text/csv", width="stretch")
    else:
        st.warning("No supported measurements detected. Check OCR text or extend MEDICAL_PATTERNS.")

    st.divider()
    st.subheader("📑 Page-Level Details")
    for page in pages:
        conf = page["confidence"]
        conf_label = f"{conf:.1f}%" if conf is not None else "N/A"
        with st.expander(f"Page {page['page_number']} · {page['method']} · Confidence: {conf_label}"):
            st.write("**Needs review:**", page["needs_review"])
            st.text(page["text"] or "No text extracted.")
            if page.get("enhanced_image") is not None:
                st.image(page["enhanced_image"],
                         caption=f"Enhanced page {page['page_number']}",
                         width="stretch")

st.divider()
st.caption("CV-HEART AI is an assistive OCR tool, not a diagnostic system. Verify all values and units against the original report.")
