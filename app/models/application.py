from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

if TYPE_CHECKING:
    from app.models.listing import Listing
    from app.models.user import User


class Application(Base):
    """Отклик на вакансию с резюме."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    vacancy_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    resume_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    applicant_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    message: Mapped[str] = mapped_column(String(1000), default="")
    status: Mapped[str] = mapped_column(String(10), default="new")  # new, viewed, invited, rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    vacancy: Mapped["Listing"] = relationship(foreign_keys=[vacancy_id])
    resume: Mapped["Listing"] = relationship(foreign_keys=[resume_id])
    applicant: Mapped["User"] = relationship()

    __table_args__ = (UniqueConstraint("vacancy_id", "applicant_id", name="uq_applications_vacancy_user"),)
