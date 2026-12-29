from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path
from datetime import date, datetime
from typing import Any

import pandas as pd
import streamlit as st
from PIL import Image

st.set_page_config(
    page_title="CV-HEART AI | Medical Records",
    page_icon="🫀",
    layout="wide",
)

# -----------------------------------------------------------------------------
# CV-HEART AI — OCR + EXISTING MYSQL DATABASE
# Put this file in: D:\Health_DataSet\CV_HEART_AI\streamlit_app.py
# It reuses the existing OCR engine and the existing AWS RDS connection helper.
# It reuses existing medical tables and creates only app_reminders if absent.
# -----------------------------------------------------------------------------

APP_DIR = Path(__file__).resolve().parent
REPO_ROOT = APP_DIR.parent
for path in (str(APP_DIR), str(REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

try:
    from abhishek.medical_ocr.src.mysql_connection import get_mysql_connection
except Exception as exc:
    st.error("Could not import the existing MySQL connection helper.")
    st.code("from abhishek.medical_ocr.src.mysql_connection import get_mysql_connection")
    st.exception(exc)
    st.stop()

try:
    from ocr_engine.ocr_engine import extract_text_from_report, preprocess_image
except Exception as exc:
    st.error("Could not import the existing OCR engine.")
    st.info("Keep the ocr_engine folder beside this streamlit_app.py file.")
    st.exception(exc)
    st.stop()

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
UPLOAD_DIR = APP_DIR / "uploaded_reports"

# Only these existing tables are used by this app.
ALLOWED_TABLES = {
    "patients", "medical_reports", "ocr_results", "medical_test_catalog",
    "medical_test_results", "extracted_measurements", "vital_signs",
    "lipid_profile", "ml_predictions",
}

st.markdown("""
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
.hero {font-size: 2rem; font-weight: 800; letter-spacing: -.5px;}
.subtle {color: #64748b; margin-top: -.5rem;}
div[data-testid="stFileUploader"] {border: 1px dashed #64748b; border-radius: 12px; padding: 8px;}
</style>
""", unsafe_allow_html=True)


def db_connection():
    """Use the already configured AWS RDS MySQL connection function."""
    return get_mysql_connection()


def ensure_reminders_table() -> None:
    """Create only the approved additional reminders table if it does not exist."""
    conn = None
    cursor = None
    try:
        conn = db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS app_reminders (
                reminder_id BIGINT NOT NULL AUTO_INCREMENT,
                patient_id INT NULL,
                report_id INT NULL,
                reminder_type VARCHAR(50) NOT NULL,
                title VARCHAR(255) NOT NULL,
                message TEXT NULL,
                due_at DATETIME NOT NULL,
                priority VARCHAR(20) NOT NULL DEFAULT 'normal',
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                source_rule VARCHAR(100) NOT NULL,
                dedupe_key VARCHAR(190) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at DATETIME NULL,
                PRIMARY KEY (reminder_id),
                UNIQUE KEY uq_app_reminders_dedupe (dedupe_key),
                KEY idx_app_reminders_due_status (status, due_at),
                KEY idx_app_reminders_patient (patient_id),
                KEY idx_app_reminders_report (report_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        conn.commit()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def parse_explicit_followup_date(text: str) -> date | None:
    """Use only dates explicitly labelled as follow-up/review dates in the report."""
    patterns = [
        r"(?:follow[ -]?up|next\s+(?:visit|appointment)|review)\s+(?:date|on|:)?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        r"(?:follow[ -]?up|next\s+(?:visit|appointment)|review)\s*[:=-]\s*(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text or "", flags=re.IGNORECASE)
        if not match:
            continue
        raw = match.group(1)
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%d.%m.%y"):
            try:
                parsed = datetime.strptime(raw, fmt).date()
                if parsed >= date.today():
                    return parsed
            except ValueError:
                pass
    return None


def create_automatic_reminders(cursor, patient_id: int, report_id: int,
                               extraction: dict[str, Any], measurement_count: int) -> int:
    """Generate deduplicated reminders from extraction status and explicit report content."""
    now = datetime.now().replace(second=0, microsecond=0)
    pages = extraction.get("pages", [])
    low_confidence = any(
        p.get("needs_review") is True
        or (p.get("confidence") is not None and float(p.get("confidence")) < 85)
        for p in pages
    )
    candidates = []
    if low_confidence:
        candidates.append((
            "ocr_review", "Verify OCR extraction",
            "One or more pages need review. Compare the extracted text and values with the original report.",
            now, "high", "low_ocr_confidence", f"report:{report_id}:ocr_review"
        ))
    if measurement_count:
        candidates.append((
            "measurement_review", "Verify extracted medical values",
            f"{measurement_count} extracted measurement(s) need manual verification against the original report, units and printed reference intervals.",
            now, "normal", "new_measurements_need_verification", f"report:{report_id}:measurement_review"
        ))
    followup_date = parse_explicit_followup_date(extraction.get("full_text", ""))
    if followup_date:
        candidates.append((
            "doctor_followup", "Doctor follow-up mentioned in report",
            "The report contains an explicitly labelled follow-up/review date. Confirm appointment details with the healthcare provider.",
            datetime.combine(followup_date, datetime.min.time()).replace(hour=9),
            "high", "explicit_followup_date_in_report",
            f"report:{report_id}:followup:{followup_date.isoformat()}"
        ))
    for item in candidates:
        cursor.execute("""
            INSERT IGNORE INTO app_reminders
                (patient_id, report_id, reminder_type, title, message, due_at,
                 priority, status, source_rule, dedupe_key)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'pending', %s, %s)
        """, (patient_id, report_id, *item))
    return len(candidates)


def load_reminders(include_completed: bool = False) -> pd.DataFrame:
    where = "" if include_completed else "WHERE r.status = 'pending'"
    return pd.DataFrame(read_rows(f"""
        SELECT r.reminder_id, r.patient_id, p.patient_name, r.report_id,
               r.reminder_type, r.title, r.message, r.due_at,
               r.priority, r.status, r.source_rule, r.created_at
        FROM app_reminders r
        LEFT JOIN patients p ON p.patient_id = r.patient_id
        {where}
        ORDER BY CASE WHEN r.status = 'pending' AND r.due_at <= NOW() THEN 0 ELSE 1 END,
                 r.due_at ASC
    """))


def complete_reminder(reminder_id: int) -> None:
    conn = None
    cursor = None
    try:
        conn = db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE app_reminders
            SET status = 'completed', completed_at = NOW()
            WHERE reminder_id = %s AND status = 'pending'
        """, (int(reminder_id),))
        conn.commit()
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def read_rows(query: str, params: tuple = ()) -> list[dict[str, Any]]:
    conn = None
    cursor = None
    try:
        conn = db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, params)
        return list(cursor.fetchall())
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_table_columns(table_name: str) -> set[str]:
    if table_name not in ALLOWED_TABLES:
        raise ValueError("Table is not approved for this application.")
    conn = None
    cursor = None
    try:
        conn = db_connection()
        cursor = conn.cursor()
        cursor.execute(f"SHOW COLUMNS FROM `{table_name}`")
        return {row[0] for row in cursor.fetchall()}
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def insert_dynamic(cursor, table_name: str, values: dict[str, Any]) -> int | None:
    """Insert only columns confirmed to exist in the existing table."""
    if table_name not in ALLOWED_TABLES:
        raise ValueError("Table is not approved for this application.")
    existing = get_columns_cached(table_name)
    usable = {k: v for k, v in values.items() if k in existing}
    if not usable:
        raise ValueError(f"No compatible columns found for {table_name}.")
    columns = list(usable)
    quoted = ", ".join(f"`{c}`" for c in columns)
    placeholders = ", ".join(["%s"] * len(columns))
    sql = f"INSERT INTO `{table_name}` ({quoted}) VALUES ({placeholders})"
    cursor.execute(sql, tuple(usable[c] for c in columns))
    return cursor.lastrowid


@st.cache_data(ttl=60, show_spinner=False)
def get_columns_cached(table_name: str) -> set[str]:
    return get_table_columns(table_name)


@st.cache_data(ttl=30, show_spinner=False)
def load_patients() -> pd.DataFrame:
    rows = read_rows("""
        SELECT patient_id, patient_code, patient_name, age, sex, created_at
        FROM patients
        ORDER BY patient_name, patient_id
    """)
    return pd.DataFrame(rows)


@st.cache_data(ttl=30, show_spinner=False)
def load_recent_reports(limit: int = 300) -> pd.DataFrame:
    rows = read_rows("""
        SELECT mr.report_id, mr.patient_id, p.patient_name, p.patient_code,
               mr.filename, mr.report_type, mr.report_date,
               mr.extraction_status, mr.extraction_method, mr.created_at
        FROM medical_reports mr
        LEFT JOIN patients p ON p.patient_id = mr.patient_id
        ORDER BY mr.created_at DESC
        LIMIT %s
    """, (limit,))
    return pd.DataFrame(rows)


def safe_filename(filename: str) -> str:
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return name or "medical_report"


def as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def parse_measurements(text: str) -> pd.DataFrame:
    """Conservative label/value extraction; every extracted value needs review."""
    definitions = [
        ("Systolic Blood Pressure", "systolic_bp", [r"Systolic\s+Blood\s+Pressure", r"Systolic\s+BP", r"\bSBP\b"], "mmHg"),
        ("Diastolic Blood Pressure", "diastolic_bp", [r"Diastolic\s+Blood\s+Pressure", r"Diastolic\s+BP", r"\bDBP\b"], "mmHg"),
        ("Heart Rate", "heart_rate", [r"Heart\s+Rate", r"Pulse\s+Rate", r"\bPulse\b"], "bpm"),
        ("Total Cholesterol", "total_cholesterol", [r"Total\s+Cholesterol", r"\bTC\b"], ""),
        ("LDL Cholesterol", "ldl", [r"LDL\s+Cholesterol", r"\bLDL\b"], ""),
        ("HDL Cholesterol", "hdl", [r"HDL\s+Cholesterol", r"\bHDL\b"], ""),
        ("Triglycerides", "triglycerides", [r"Triglycerides", r"\bTG\b"], ""),
        ("Blood Glucose", "blood_glucose", [r"Fasting\s+Blood\s+Glucose", r"Fasting\s+Glucose", r"Blood\s+Glucose", r"Glucose"], ""),
        ("BMI", "bmi", [r"Body\s+Mass\s+Index", r"\bBMI\b"], "kg/m2"),
        ("SpO2", "spo2", [r"Oxygen\s+Saturation", r"\bSpO2\b", r"\bSPO2\b"], "%"),
    ]
    found: dict[str, dict[str, Any]] = {}
    text_lines = [line.strip() for line in (text or "").splitlines() if line.strip()]

    # Handle common BP format such as "BP: 120/80 mmHg".
    for line in text_lines:
        bp = re.search(r"\b(?:BP|Blood\s+Pressure)\b\s*[:=\-]?\s*(\d{2,3})\s*/\s*(\d{2,3})", line, re.I)
        if bp:
            found.setdefault("Systolic Blood Pressure", {"Test_Name": "Systolic Blood Pressure", "DB_Column": "systolic_bp", "Result_Value": float(bp.group(1)), "Unit": "mmHg"})
            found.setdefault("Diastolic Blood Pressure", {"Test_Name": "Diastolic Blood Pressure", "DB_Column": "diastolic_bp", "Result_Value": float(bp.group(2)), "Unit": "mmHg"})

    for test_name, db_column, aliases, default_unit in definitions:
        if test_name in found:
            continue
        for line in text_lines:
            for alias in aliases:
                pattern = r"(?<![A-Za-z])(?:" + alias + r")\b\s*[:=\-]?\s*([<>]?\s*\d{1,4}(?:\.\d+)?)\s*([A-Za-z%/0-9².-]+)?"
                match = re.search(pattern, line, re.I)
                if not match:
                    continue
                raw_value = match.group(1).replace(" ", "").lstrip("<>")
                try:
                    numeric_value = float(raw_value)
                except ValueError:
                    continue
                unit = (match.group(2) or default_unit).strip()
                found[test_name] = {
                    "Test_Name": test_name,
                    "DB_Column": db_column,
                    "Result_Value": numeric_value,
                    "Unit": unit,
                }
                break
            if test_name in found:
                break

    return pd.DataFrame(
        list(found.values()),
        columns=["Test_Name", "DB_Column", "Result_Value", "Unit"],
    )


def run_ocr_on_upload(uploaded_file) -> dict[str, Any]:
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, JPG, JPEG and PNG files are supported.")
    raw = uploaded_file.getvalue()
    if not raw:
        raise ValueError("The uploaded file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds 50 MB. Please upload a smaller file.")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw)
            temp_path = tmp.name
        result = extract_text_from_report(temp_path)
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

    pages = result.get("pages", [])
    full_text = "\n\n".join(
        f"--- PAGE {page.get('page_number', idx + 1)} ---\n{page.get('text', '')}"
        for idx, page in enumerate(pages)
    )
    result["full_text"] = full_text
    result["file_hash"] = hashlib.sha256(raw).hexdigest()
    result["file_bytes"] = raw
    result["file_name"] = uploaded_file.name
    result["suffix"] = suffix
    result["measurements"] = parse_measurements(full_text)
    return result


def create_patient(cursor, name: str, age: int | None, sex: str) -> int:
    code = "PT-" + uuid.uuid4().hex[:10].upper()
    values = {
        "patient_code": code,
        "patient_name": name.strip(),
        "age": age,
        "sex": sex if sex != "Not specified" else None,
    }
    columns = get_columns_cached("patients")
    required = {"patient_code", "patient_name"}
    if not required.issubset(columns):
        raise RuntimeError("The patients table is missing patient_code or patient_name.")
    return insert_dynamic(cursor, "patients", values)


def save_report_to_mysql(
    pending: dict[str, Any],
    patient_id: int | None,
    report_date: date,
    measurements: pd.DataFrame,
    new_patient: dict[str, Any] | None = None,
) -> tuple[int, int, int]:
    """Save patient (when new), report, OCR pages and measurements in one transaction."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    file_hash = pending["file_hash"]
    stored_name = f"{file_hash[:12]}_{safe_filename(pending['file_name'])}"
    stored_path = UPLOAD_DIR / stored_name
    created_file = not stored_path.exists()
    if created_file:
        stored_path.write_bytes(pending["file_bytes"])

    conn = None
    cursor = None
    try:
        conn = db_connection()
        conn.start_transaction()
        cursor = conn.cursor()

        cursor.execute("SELECT report_id FROM medical_reports WHERE file_hash = %s LIMIT 1", (file_hash,))
        duplicate = cursor.fetchone()
        if duplicate:
            conn.rollback()
            raise ValueError(f"This exact file is already saved as Report ID {duplicate[0]}.")

        if patient_id is None:
            if not new_patient or not str(new_patient.get("patient_name", "")).strip():
                raise ValueError("Patient details are missing.")
            patient_id = create_patient(
                cursor,
                str(new_patient["patient_name"]),
                new_patient.get("age"),
                str(new_patient.get("sex", "Not specified")),
            )

        extraction = pending
        pages = extraction.get("pages", [])
        methods = sorted({str(p.get("method", "unknown")) for p in pages})
        report_values = {
            "patient_id": patient_id,
            "filename": pending["file_name"],
            "file_path": str(stored_path),
            "file_hash": file_hash,
            "report_type": pending["suffix"].lstrip("."),
            "report_date": report_date,
            "extraction_status": extraction.get("status", "completed"),
            "extraction_method": ", ".join(methods) or "OCR",
        }
        report_id = insert_dynamic(cursor, "medical_reports", report_values)

        elapsed = extraction.get("processing_time_seconds")
        for idx, page in enumerate(pages, start=1):
            insert_dynamic(cursor, "ocr_results", {
                "report_id": report_id,
                "page_number": page.get("page_number", idx),
                "extracted_text": page.get("text", ""),
                "extraction_method": page.get("method", "unknown"),
                "confidence": page.get("confidence"),
                "processing_time": elapsed,
            })

        valid_rows = measurements.copy()
        if not valid_rows.empty:
            for _, row in valid_rows.iterrows():
                value = float(row["Result_Value"])
                name = str(row["Test_Name"])
                db_column = str(row["DB_Column"])
                insert_values = {
                    "report_id": report_id,
                    "measurement_name": name,
                    "measurement_value": value,
                    "measurement_date": report_date,
                    "source": "OCR",
                    "validation_status": "Needs manual verification",
                    "test_name": name,
                    "test_date": report_date,
                    "result": str(value),
                    db_column: value,
                }
                insert_dynamic(cursor, "extracted_measurements", insert_values)

            wide_values = {
                "report_id": report_id,
                "patient_id": patient_id,
            }
            for _, row in valid_rows.iterrows():
                wide_values[str(row["DB_Column"])] = float(row["Result_Value"])

            vital_values = {k: v for k, v in wide_values.items() if k in {
                "report_id", "patient_id", "systolic_bp", "diastolic_bp", "heart_rate", "spo2"
            }}
            if any(k in vital_values for k in ("systolic_bp", "diastolic_bp", "heart_rate", "spo2")):
                insert_dynamic(cursor, "vital_signs", vital_values)

            lipid_values = {k: v for k, v in wide_values.items() if k in {
                "report_id", "total_cholesterol", "hdl", "ldl", "triglycerides"
            }}
            if any(k in lipid_values for k in ("total_cholesterol", "hdl", "ldl", "triglycerides")):
                insert_dynamic(cursor, "lipid_profile", lipid_values)

            # Populate the normalized results table only when a matching catalog item exists.
            cursor.execute("SELECT test_id, test_name, unit FROM medical_test_catalog")
            catalog = cursor.fetchall()
            norm_catalog = {re.sub(r"[^a-z0-9]", "", str(r[1]).lower()): r for r in catalog}
            aliases = {
                "systolicbloodpressure": ["systolicbloodpressure", "systolicbp"],
                "diastolicbloodpressure": ["diastolicbloodpressure", "diastolicbp"],
                "heartrate": ["heartrate", "pulserate"],
                "totalcholesterol": ["totalcholesterol"],
                "ldlcholesterol": ["ldlcholesterol", "ldl"],
                "hdlcholesterol": ["hdlcholesterol", "hdl"],
                "triglycerides": ["triglycerides"],
                "bloodglucose": ["bloodglucose", "fastingglucose", "glucose"],
                "bmi": ["bmi", "bodymassindex"],
                "spo2": ["spo2", "oxygensaturation"],
            }
            for _, row in valid_rows.iterrows():
                test_key = re.sub(r"[^a-z0-9]", "", str(row["Test_Name"]).lower())
                candidate_keys = aliases.get(test_key, [test_key])
                match = next((norm_catalog[k] for k in candidate_keys if k in norm_catalog), None)
                if match:
                    insert_dynamic(cursor, "medical_test_results", {
                        "report_id": report_id,
                        "patient_id": patient_id,
                        "test_id": match[0],
                        "test_value": float(row["Result_Value"]),
                        "test_unit": str(row.get("Unit") or match[2] or ""),
                        "test_date": report_date,
                        "validation_status": "Needs manual verification",
                    })

        reminder_count = create_automatic_reminders(
            cursor, int(patient_id), int(report_id), extraction, len(valid_rows)
        )
        conn.commit()
        return int(report_id), int(patient_id), int(reminder_count)
    except Exception:
        if conn:
            conn.rollback()
        # Do not remove a pre-existing file; only clean up newly created uploads on failure.
        if created_file and stored_path.exists():
            try:
                stored_path.unlink()
            except OSError:
                pass
        raise
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def get_report_measurements(report_id: int) -> pd.DataFrame:
    rows = read_rows("""
        SELECT measurement_id, measurement_name, measurement_value,
               measurement_date, source, validation_status, test_name, test_date
        FROM extracted_measurements
        WHERE report_id = %s
        ORDER BY measurement_id
    """, (report_id,))
    return pd.DataFrame(rows)


def get_all_measurements(patient_id: int | None = None) -> pd.DataFrame:
    base = """
        SELECT em.measurement_id, em.report_id, p.patient_id, p.patient_name,
               em.measurement_name, em.measurement_value, em.measurement_date,
               em.source, em.validation_status, em.test_name
        FROM extracted_measurements em
        JOIN medical_reports mr ON mr.report_id = em.report_id
        LEFT JOIN patients p ON p.patient_id = mr.patient_id
    """
    params: tuple = ()
    if patient_id is not None:
        base += " WHERE p.patient_id = %s"
        params = (patient_id,)
    base += " ORDER BY em.measurement_date DESC, em.measurement_id DESC"
    return pd.DataFrame(read_rows(base, params))


def get_dashboard_metrics() -> tuple[int, int, int]:
    reports = read_rows("SELECT COUNT(*) AS n FROM medical_reports")[0]["n"]
    patients = read_rows("SELECT COUNT(*) AS n FROM patients")[0]["n"]
    measurements = read_rows("SELECT COUNT(*) AS n FROM extracted_measurements")[0]["n"]
    return int(patients), int(reports), int(measurements)


# -----------------------------------------------------------------------------
# APP UI
# -----------------------------------------------------------------------------
st.markdown('<div class="hero">🫀 CV-HEART AI — Medical OCR & Records</div>', unsafe_allow_html=True)
st.markdown('<div class="subtle">OCR extraction • Existing MySQL records • Patient-wise trends • Automatic reminders</div>', unsafe_allow_html=True)
st.divider()

with st.sidebar:
    st.header("System status")
    if st.button("Test MySQL connection", use_container_width=True):
        try:
            conn = db_connection()
            cur = conn.cursor()
            cur.execute("SELECT VERSION(), DATABASE()")
            version, database = cur.fetchone()
            cur.close()
            conn.close()
            st.success(f"Connected to {database}")
            st.caption(f"MySQL {version}")
        except Exception as exc:
            st.error("MySQL connection failed")
            st.exception(exc)
    st.caption("Credentials are read by your existing .env-based connection helper.")
    st.warning("OCR values must be checked against the original report. This app does not diagnose disease.")

try:
    ensure_reminders_table()
    patient_df = load_patients()
    st.sidebar.success(f"Patients in database: {len(patient_df)}")
except Exception as exc:
    st.error("Could not load the existing MySQL tables. Check the connection and table names.")
    st.exception(exc)
    st.stop()

page_dashboard, page_upload, page_records, page_trends, page_review, page_reminders = st.tabs([
    "Dashboard", "Upload & Save", "All Records", "Patient Trends", "Review Queue", "Reminders"
])

with page_dashboard:
    st.subheader("Database overview")
    try:
        n_patients, n_reports, n_measurements = get_dashboard_metrics()
        c1, c2, c3 = st.columns(3)
        c1.metric("Patients", n_patients)
        c2.metric("Medical reports", n_reports)
        c3.metric("Extracted measurements", n_measurements)
        recent = load_recent_reports(8)
        st.markdown("#### Recently saved reports")
        if recent.empty:
            st.info("No reports saved yet. Go to Upload & Save to add the first report.")
        else:
            st.dataframe(recent, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error("Dashboard could not read one or more existing tables.")
        st.exception(exc)

with page_upload:
    st.subheader("Upload a medical report")
    uploaded = st.file_uploader(
        "Choose PDF, JPG, JPEG or PNG",
        type=["pdf", "jpg", "jpeg", "png"],
        key="medical_report_file",
    )
    if uploaded:
        raw = uploaded.getvalue()
        suffix = Path(uploaded.name).suffix.lower()
        if len(raw) > MAX_UPLOAD_BYTES:
            st.error("File is larger than 50 MB.")
        elif suffix not in ALLOWED_EXTENSIONS:
            st.error("Unsupported file type.")
        else:
            left, right = st.columns(2)
            with left:
                st.write(f"**File:** {uploaded.name}")
                st.write(f"**Size:** {len(raw) / 1024:.1f} KB")
                if suffix in {".jpg", ".jpeg", ".png"}:
                    try:
                        st.image(Image.open(uploaded).convert("RGB"), caption="Original image", use_container_width=True)
                    except Exception as exc:
                        st.warning(f"Preview unavailable: {exc}")
                else:
                    st.info("PDF file selected. All pages will be processed.")
            with right:
                if st.button("🔍 Run OCR and extract measurements", type="primary", use_container_width=True):
                    try:
                        with st.spinner("Enhancing document and running OCR..."):
                            output = run_ocr_on_upload(uploaded)
                        st.session_state["pending_mysql_report"] = output
                        st.success("OCR completed. Review the extracted text and values before saving.")
                    except Exception as exc:
                        st.error("OCR processing failed.")
                        st.exception(exc)

    pending = st.session_state.get("pending_mysql_report")
    if pending:
        st.divider()
        st.markdown("#### OCR result — review before saving")
        pages = pending.get("pages", [])
        confs = [p.get("confidence") for p in pages if p.get("confidence") is not None]
        a, b, c = st.columns(3)
        a.metric("Status", str(pending.get("status", "unknown")).replace("_", " ").title())
        b.metric("Pages", pending.get("total_pages", len(pages)))
        c.metric("Average OCR confidence", f"{sum(confs)/len(confs):.1f}%" if confs else "N/A")
        if pending.get("status") != "completed":
            st.warning("Some pages may need manual review. Check the source document carefully.")
        with st.expander("View full extracted text", expanded=True):
            st.text_area("OCR text", pending.get("full_text", ""), height=240, key="ocr_text_review")
        st.markdown("#### Detected measurements")
        detected = pending.get("measurements", pd.DataFrame()).copy()
        if detected.empty:
            st.warning("No supported measurements were detected. The OCR text can still be saved; add values only after manually confirming them.")
        else:
            edited = st.data_editor(
                detected,
                use_container_width=True,
                hide_index=True,
                num_rows="fixed",
                column_config={
                    "Result_Value": st.column_config.NumberColumn("Result value", format="%.3f"),
                    "Test_Name": st.column_config.TextColumn("Test name", required=True),
                    "Unit": st.column_config.TextColumn("Unit"),
                    "DB_Column": st.column_config.TextColumn("Database field", disabled=True),
                },
                key="measurements_editor",
            )
        st.markdown("#### Link this report to a patient")
        patient_mode = st.radio("Patient option", ["Select existing patient", "Create new patient"], horizontal=True, key="patient_mode")
        patient_id = None
        new_patient_name = ""
        new_patient_age = None
        new_patient_sex = "Not specified"
        if patient_mode == "Select existing patient":
            if patient_df.empty:
                st.info("There are no existing patients. Select Create new patient.")
            else:
                patient_options = patient_df.to_dict("records")
                selected = st.selectbox(
                    "Choose patient",
                    options=patient_options,
                    format_func=lambda p: f"{p.get('patient_name') or 'Unnamed'} · {p.get('patient_code') or 'No code'} · ID {p.get('patient_id')}",
                    key="existing_patient_selection",
                )
                patient_id = int(selected["patient_id"])
        else:
            new_patient_name = st.text_input("Patient name", key="new_patient_name")
            age_text = st.text_input("Age (optional)", key="new_patient_age")
            new_patient_sex = st.selectbox("Sex (optional)", ["Not specified", "Female", "Male", "Other"], key="new_patient_sex")
            try:
                new_patient_age = int(age_text) if age_text.strip() else None
                if new_patient_age is not None and not (0 <= new_patient_age <= 120):
                    raise ValueError
            except ValueError:
                st.error("Enter an age from 0 to 120, or leave it blank.")
                new_patient_age = -1
        default_date = date.today()
        report_date = st.date_input("Report date", value=default_date, key="report_date_to_save")
        st.caption("A date is required for trend analysis. Change it to the date printed on the report.")
        if st.button("💾 Save report and measurements to existing MySQL database", type="primary", use_container_width=True):
            try:
                if patient_mode == "Select existing patient" and patient_id is None:
                    raise ValueError("Choose an existing patient or create a new one.")
                if patient_mode == "Create new patient" and not new_patient_name.strip():
                    raise ValueError("Enter the patient's name.")
                if new_patient_age == -1:
                    raise ValueError("Correct the patient age or leave it blank.")
                rows_to_save = edited.copy() if not detected.empty else pd.DataFrame(columns=["Test_Name", "DB_Column", "Result_Value", "Unit"])
                if not rows_to_save.empty:
                    rows_to_save["Result_Value"] = pd.to_numeric(rows_to_save["Result_Value"], errors="coerce")
                    rows_to_save = rows_to_save.dropna(subset=["Result_Value", "Test_Name"])
                    rows_to_save = rows_to_save[rows_to_save["Test_Name"].astype(str).str.strip() != ""]
                    # Only recognized database fields may be written to numeric columns.
                    allowed_metric_columns = {"systolic_bp", "diastolic_bp", "heart_rate", "total_cholesterol", "ldl", "hdl", "triglycerides", "blood_glucose", "bmi", "spo2"}
                    if not set(rows_to_save["DB_Column"].astype(str)).issubset(allowed_metric_columns):
                        raise ValueError("A detected metric has an unsupported database field. Please reload the OCR extraction.")
                new_patient = None
                if patient_mode == "Create new patient":
                    new_patient = {
                        "patient_name": new_patient_name,
                        "age": new_patient_age,
                        "sex": new_patient_sex,
                    }
                    patient_id = None
                report_id, saved_patient_id, reminder_count = save_report_to_mysql(
                    pending, patient_id, report_date, rows_to_save, new_patient
                )
                st.success(
                    f"Saved successfully. Report ID: {report_id}; Patient ID: {saved_patient_id}. "
                    f"{reminder_count} automatic reminder(s) generated."
                )
                st.session_state.pop("pending_mysql_report", None)
                st.cache_data.clear()
                st.rerun()
            except Exception as exc:
                st.error("Could not save the report. No database table was created or changed.")
                st.exception(exc)

with page_records:
    st.subheader("All saved reports")
    try:
        reports = load_recent_reports(1000)
        if reports.empty:
            st.info("No records available yet.")
        else:
            st.dataframe(reports, use_container_width=True, hide_index=True)
            st.download_button("Download report list CSV", reports.to_csv(index=False).encode("utf-8"), "cv_heart_ai_reports.csv", "text/csv")
        st.markdown("#### Extracted measurement rows")
        measurements_all = get_all_measurements()
        if measurements_all.empty:
            st.info("No measurements have been saved yet.")
        else:
            st.dataframe(measurements_all, use_container_width=True, hide_index=True)
            st.download_button("Download measurements CSV", measurements_all.to_csv(index=False).encode("utf-8"), "cv_heart_ai_measurements.csv", "text/csv")
    except Exception as exc:
        st.error("Could not load records.")
        st.exception(exc)

with page_trends:
    st.subheader("Patient-wise measurement trends")
    if patient_df.empty:
        st.info("Add a patient and save reports before viewing trends.")
    else:
        trend_patient = st.selectbox(
            "Select patient",
            options=patient_df.to_dict("records"),
            format_func=lambda p: f"{p.get('patient_name') or 'Unnamed'} · ID {p.get('patient_id')}",
            key="trend_patient",
        )
        trend_data = get_all_measurements(int(trend_patient["patient_id"]))
        if trend_data.empty:
            st.info("No measurements for this patient yet.")
        else:
            metric_names = sorted(trend_data["measurement_name"].dropna().astype(str).unique().tolist())
            selected_metric = st.selectbox("Choose measurement", metric_names, key="trend_metric")
            series = trend_data[trend_data["measurement_name"] == selected_metric].copy()
            series["measurement_date"] = pd.to_datetime(series["measurement_date"], errors="coerce")
            series["measurement_value"] = pd.to_numeric(series["measurement_value"], errors="coerce")
            series = series.dropna(subset=["measurement_date", "measurement_value"]).sort_values("measurement_date")
            if series.empty:
                st.warning("The saved rows do not have usable dates or numeric values for a chart.")
            else:
                st.line_chart(series.set_index("measurement_date")["measurement_value"])
                st.dataframe(series[["measurement_date", "measurement_name", "measurement_value", "validation_status", "report_id"]], use_container_width=True, hide_index=True)

with page_review:
    st.subheader("Manual verification queue")
    st.caption("OCR confidence is not medical validation. Every extracted value should be checked against the original report and its printed unit/reference interval.")
    try:
        review = get_all_measurements()
        if review.empty:
            st.info("No measurements waiting for review.")
        else:
            review = review[review["validation_status"].astype(str).str.contains("review|verify|pending", case=False, na=False)]
            if review.empty:
                st.success("No rows are currently marked for review.")
            else:
                st.dataframe(review, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error("Could not load the review queue.")
        st.exception(exc)

with page_reminders:
    st.subheader("Automatic reminders")
    st.caption("Generated automatically from OCR quality, extracted values awaiting verification, and explicitly stated follow-up dates. No manual scheduling is required.")
    try:
        reminders = load_reminders(include_completed=False)
        if reminders.empty:
            st.success("No pending automatic reminders.")
        else:
            reminder_view = reminders.copy()
            reminder_view["due_at"] = pd.to_datetime(reminder_view["due_at"], errors="coerce")
            overdue = reminder_view[reminder_view["due_at"] <= pd.Timestamp.now()]
            upcoming = reminder_view[reminder_view["due_at"] > pd.Timestamp.now()]
            m1, m2 = st.columns(2)
            m1.metric("Due / overdue", len(overdue))
            m2.metric("Upcoming", len(upcoming))
            if not overdue.empty:
                st.markdown("#### Due now / overdue")
                st.dataframe(overdue, use_container_width=True, hide_index=True)
            if not upcoming.empty:
                st.markdown("#### Upcoming")
                st.dataframe(upcoming, use_container_width=True, hide_index=True)
            st.markdown("#### Complete a reminder")
            choices = reminders.to_dict("records")
            selected = st.selectbox(
                "Select reminder",
                options=choices,
                format_func=lambda r: f"#{r['reminder_id']} · {r['title']} · {r['due_at']}",
                key="complete_reminder_choice",
            )
            if st.button("Mark selected reminder complete", type="primary"):
                complete_reminder(int(selected["reminder_id"]))
                st.success("Reminder marked complete.")
                st.rerun()
        with st.expander("Reminder history"):
            history = load_reminders(include_completed=True)
            if history.empty:
                st.info("No reminder history yet.")
            else:
                st.dataframe(history, use_container_width=True, hide_index=True)
    except Exception as exc:
        st.error("Could not load automatic reminders.")
        st.exception(exc)
    st.info(
        "Reminders are stored in AWS RDS MySQL and appear in this app when it is open or refreshed. "
        "This version does not yet send phone push notifications, SMS or email in the background."
    )
    st.caption(
        "Hydration reminders are not inferred from medical reports because fluid needs and restrictions vary. "
        "Do not follow generic hydration prompts if a clinician has restricted fluid intake."
    )

st.divider()
st.caption("CV-HEART AI is an assistive OCR and record-keeping tool, not a diagnostic system. Verify all extracted values with the original report and a qualified clinician. ML predictions are intentionally not generated until a validated model is integrated.")
