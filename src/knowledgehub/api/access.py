from secrets import compare_digest

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from ..config.settings import get_setting


role_key_header = APIKeyHeader(name="X-KnowledgeHub-Key", auto_error=False)


def get_role(key: str | None = Security(role_key_header)):
    if key:
        for role in ("claims_officer", "claims_reviewer"):
            try:
                expected = get_setting(f"KNOWLEDGEHUB_{role.upper()}_KEY")
            except ValueError:
                continue
            if compare_digest(key.encode(), expected.encode()):
                return role
    raise HTTPException(401, "Provide a valid KnowledgeHub role key.")


def require_reviewer(role: str = Depends(get_role)):
    if role != "claims_reviewer":
        raise HTTPException(403, "A reviewer key is required.")
    return role


def require_officer(role: str = Depends(get_role)):
    if role != "claims_officer":
        raise HTTPException(403, "An officer key is required.")
    return role
