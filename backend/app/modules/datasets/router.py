"""Administrator-only dataset listing and CSV simulation imports."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ...core.dependencies import get_current_user
from ...db.session import get_db
from ..auth.models import User
from .schemas import DatasetList, DatasetSummary
from .service import import_dataset, list_datasets

router = APIRouter(prefix="/datasets", tags=["datasets"])


class DatasetImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: str = Field(min_length=1, max_length=8)
    filename: str = Field(min_length=1, max_length=500)
    csv_text: str


def require_administrator(actor: User = Depends(get_current_user)) -> User:
    if "Administrator" not in {role.name for role in actor.roles}:
        raise HTTPException(status_code=403, detail="Solo Administrator puede administrar datasets.")
    return actor


@router.get("", response_model=DatasetList)
def get_datasets(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_administrator),
) -> DatasetList:
    return DatasetList(items=list_datasets(db))


@router.post("", response_model=DatasetSummary, status_code=status.HTTP_201_CREATED)
def create_dataset(
    payload: DatasetImport,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_administrator),
) -> DatasetSummary:
    dataset = import_dataset(db, payload.language, payload.filename, payload.csv_text)
    return DatasetSummary.model_validate(dataset)
