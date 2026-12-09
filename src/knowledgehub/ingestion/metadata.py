from datetime import date


REQUIRED_FIELDS = (
    "document_id", "source_type", "title", "effective_date",
    "version", "department", "access_level",
)


def validate_metadata(record):
    missing = [
        field for field in REQUIRED_FIELDS
        if not isinstance(record.get(field), str) or not record[field].strip()
    ]
    if missing:
        raise ValueError("Missing metadata: " + ", ".join(missing))

    effective_date = record["effective_date"]
    if date.fromisoformat(effective_date).isoformat() != effective_date:
        raise ValueError("effective_date must use YYYY-MM-DD")

    metadata = {field: record[field] for field in REQUIRED_FIELDS}
    if record.get("section"):
        metadata["section"] = record["section"]
    return metadata
