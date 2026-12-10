from ..services.reliability import read_database


ACCESS_BY_ROLE = {
    "claims_officer": ["shared", "claims_officer"],
    "claims_reviewer": ["shared", "claims_officer", "claims_reviewer"],
}


def combine_filters(conditions):
    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def build_filter(collection, source_types=None, access_levels=None,
                 department=None, version=None, as_of=None, document_ids=None):
    conditions = []
    if source_types:
        conditions.append({"source_type": {"$in": source_types}})
    if access_levels is not None:
        if not access_levels:
            return None, False
        conditions.append({"access_level": {"$in": access_levels}})
    if document_ids:
        conditions.append({"document_id": {"$in": document_ids}})
    if department:
        conditions.append({"department": department})
    if version:
        conditions.append({"version": version})
    if as_of:
        # ChromaDB stores these dates as ISO strings. Compare them before ranking.
        result = read_database(collection.get, where=combine_filters(conditions), include=["metadatas"])
        dates = {
            metadata["effective_date"] for metadata in result["metadatas"]
            if metadata.get("effective_date") and metadata["effective_date"] <= as_of
        }
        if not dates:
            return None, False
        conditions.append({"effective_date": {"$in": sorted(dates)}})
    return combine_filters(conditions), True
