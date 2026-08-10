"""
Document loader: loads ONLY the ITSM_data.csv from knowledge_base.
Each CSV row is converted into a structured Document that describes a real
historical IT incident — category, subcategory, priority, closure code.
"""
import csv
import logging
from pathlib import Path
from typing import List

from langchain_core.documents import Document

logger = logging.getLogger(__name__)


def load_documents(knowledge_base_path: str) -> List[Document]:
    """
    Load ITSM_data.csv and convert each row into a LangChain Document.
    Skips .txt files — the CSV is the sole knowledge source.
    """
    kb_path = Path(knowledge_base_path)
    csv_path = kb_path / "ITSM_data.csv"

    if not csv_path.exists():
        logger.warning("ITSM_data.csv not found at %s", csv_path)
        return []

    docs: List[Document] = []
    try:
        with open(csv_path, encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            for row in reader:
                text = _row_to_text(row)
                if not text.strip():
                    continue
                docs.append(
                    Document(
                        page_content=text,
                        metadata={
                            "source": "ITSM_data.csv",
                            "incident_id": row.get("Incident_ID", ""),
                            "ci_name": row.get("CI_Name", ""),
                            "ci_subcat": row.get("CI_Subcat", ""),
                            "category": row.get("Category", ""),
                            "priority": row.get("Priority", ""),
                            "closure_code": row.get("Closure_Code", ""),
                        },
                    )
                )
    except Exception as exc:
        logger.error("Failed to load ITSM_data.csv: %s", exc)

    logger.info("Loaded %d ITSM incident records from CSV", len(docs))
    return docs


def _row_to_text(row: dict) -> str:
    """
    Convert a CSV row into a human-readable text chunk for embedding.
    Only includes fields useful for RAG retrieval.
    """
    parts = []

    subcat = row.get("CI_Subcat", "").strip()
    category = row.get("Category", "").strip()
    ci_name = row.get("CI_Name", "").strip()
    priority = row.get("Priority", "").strip()
    impact = row.get("Impact", "").strip()
    urgency = row.get("Urgency", "").strip()
    closure = row.get("Closure_Code", "").strip()
    status = row.get("Status", "").strip()
    kb = row.get("KB_number", "").strip()
    reassign = row.get("No_of_Reassignments", "").strip()

    if not subcat and not category:
        return ""

    parts.append(f"Incident Type: {category}")
    parts.append(f"Component: {subcat} ({ci_name})")
    parts.append(f"Priority: {priority} | Impact: {impact} | Urgency: {urgency}")
    parts.append(f"Status: {status} | Resolution: {closure}")
    if kb:
        parts.append(f"Knowledge Article: {kb}")
    if reassign and reassign != "0":
        parts.append(f"Reassignments required: {reassign}")

    return "\n".join(parts)
