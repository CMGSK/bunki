from uuid import UUID

from pydantic.main import BaseModel


class ExecuteRequest(BaseModel):
    id: UUID
    user: str
    code: str
    requirements: list[str] = []
