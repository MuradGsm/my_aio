from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.listing_service import ListingService


def get_listing_service(db: Annotated[Session, Depends(get_db)]) -> ListingService:
    return ListingService(db)


ListingServiceDep = Annotated[ListingService, Depends(get_listing_service)]