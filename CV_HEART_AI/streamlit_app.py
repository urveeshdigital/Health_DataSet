from __future__ import annotations

import io
import os
import sys
import tempfile
from pathlib import Path

import streamlit as st
from PIL import Image
import pymupdf as fitz

# Run this app from the CV_HEART_AI project root so the existing package is importable.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from ocr_engine.ocr_engine import extract_text_from_report, preprocess_image
except Exception as exc:
    st.error(
        "Could not import the existing OCR engine. Place streamlit_app.py "
        "in the CV_HEART_AI project root (beside the ocr_engine folder)."
    )
    st.exception(exc)
    st.stop()


st.set_page_config(
    page_title="CV-HEART AI | Smart OCR Scanner",
    page_icon="🧾",
    layout="wide",
)

st.markdown("""
<style>
    .main-title {font-size: 2.25rem; font-weight: 800; letter-spacing: -1px;}
    .sub-title {color: #64748b; margin-top: -12px;}
    .metric-card {padding: 14px; border: 1px solid rgba(128,128,128,.25);
                  border-radius: 14px; background: rgba(128,128,128,.04);}
    div[data-testid="stFileUploader"] {border: 1px dashed #64748b; border-radius: 14px; padding: 10px;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-title">🧾 CV-HEART AI Smart OCR Scanner</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">Upload documents • Enhance scans • Extract searchable text</div>', unsafe_allow_html=True)
st.divider()

with st.sidebar:
    st.header("⚙️ OCR Settings")
    st.write("Supported: PDF, JPG, JPEG, PNG")
    show_preview = st.checkbox("Show enhanced preview", value=True)
    st.caption("The existing OCR engine handles orientation, deskewing, denoising, contrast and text extraction.")
    st.warning("OCR output can contain errors, especially on severely blurred or damaged documents.")

uploaded = st.file_uploader(
    "Choose a document",
    type=["pdf", "jpg", "jpeg", "png"],
    accept_multiple_files=False,
    help="Upload a digital PDF, scanned PDF, JPG, JPEG or PNG image.",
)

if uploaded:
    file_bytes = uploaded.getvalue()
    suffix = Path(uploaded.name).suffix.lower()

    if len(file_bytes) > 50 * 1024 * 1024:
        st.error("File is larger than 50 MB. Please upload a smaller file.")
        st.stop()

    left, right = st.columns([1, 1], gap="large")

    with left:
        st.subheader("📄 Uploaded document")
        st.write(f"**File:** {uploaded.name}")
        st.write(f"**Size:** {len(file_bytes) / 1024:.1f} KB")
        if suffix in {".jpg", ".jpeg", ".png"}:
            try:
                source_image = Image.open(io.BytesIO(file_bytes)).convert("RGB")
                st.image(source_image, caption="Original image", use_container_width=True)
            except Exception as exc:
                st.error(f"Could not preview image: {exc}")
        else:
            st.info("PDF uploaded. The first page preview appears after processing.")

    if show_preview:
        try:
            if suffix == ".pdf":
                with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
                    if len(pdf) > 0:
                        page = pdf[0]
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                        preview_image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    else:
                        preview_image = None
            else:
                preview_image = Image.open(io.BytesIO(file_bytes)).convert("RGB")

            if preview_image is not None:
                enhanced_image = preprocess_image(preview_image)
                with right:
                    st.subheader("✨ Enhanced preview")
                    st.image(enhanced_image, caption="Preprocessed image (preview)", use_container_width=True)
        except Exception as exc:
            with right:
                st.warning(f"Preview enhancement unavailable: {exc}")

    st.divider()
    if st.button("🔍 Extract text", type="primary", use_container_width=True):
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_file.write(file_bytes)
                temp_path = temp_file.name

            try:
                with st.spinner("Processing document and extracting text..."):
                    result = extract_text_from_report(temp_path)
            finally:
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

            st.session_state["ocr_result"] = result
            st.session_state["ocr_filename"] = uploaded.name

        except Exception as exc:
            st.error("OCR processing failed.")
            st.exception(exc)

if "ocr_result" in st.session_state:
    result = st.session_state["ocr_result"]
    pages = result.get("pages", [])
    full_text = "\n\n".join(
        f"--- PAGE {page.get('page_number', index + 1)} ---\n{page.get('text', '')}"
        for index, page in enumerate(pages)
    )

    st.subheader("📊 Extraction summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Status", result.get("status", "unknown").replace("_", " ").title())
    c2.metric("Pages", result.get("total_pages", len(pages)))
    c3.metric("Processing time", f"{result.get('processing_time_seconds', 0):.2f}s")
    confidences = [p.get("confidence") for p in pages if p.get("confidence") is not None]
    c4.metric("Average OCR confidence", f"{sum(confidences)/len(confidences):.1f}%" if confidences else "N/A")

    if result.get("status") == "completed_with_warnings":
        st.warning("Some pages have low OCR confidence or need manual review. Please verify extracted values.")
    elif result.get("status") == "failed":
        st.error("No readable text was detected. Try a clearer scan or a different enhancement.")

    st.subheader("📝 Extracted text")
    st.text_area("OCR output", value=full_text, height=360)
    st.download_button(
        "⬇️ Download extracted text (.txt)",
        data=full_text.encode("utf-8"),
        file_name=f"{Path(st.session_state.get('ocr_filename', 'document')).stem}_ocr.txt",
        mime="text/plain",
        use_container_width=True,
    )

    st.subheader("Page-level details")
    for index, page in enumerate(pages, start=1):
        label = f"Page {page.get('page_number', index)} · {page.get('method', 'unknown')} · "
        confidence = page.get("confidence")
        label += f"Confidence: {confidence:.1f}%" if confidence is not None else "Confidence: N/A"
        with st.expander(label):
            st.write("**Needs review:**", page.get("needs_review", False))
            st.write("**Orientation:**", page.get("orientation", {}).get("status", "N/A"))
            st.write("**Deskew:**", page.get("deskew", {}).get("status", "N/A"))
            st.text(page.get("text", "") or "No text extracted on this page.")

st.caption("CV-HEART AI OCR is an assistive extraction tool. It does not diagnose conditions; verify all medical values against the original report.")
