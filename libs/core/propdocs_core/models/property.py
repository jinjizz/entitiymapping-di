from sqlalchemy import Boolean, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from propdocs_core.db import Base


class Property(Base):
    """Property master record (the entity documents resolve to)."""

    __tablename__ = "PROPERTIES"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pin: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    property_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    street_number: Mapped[str] = mapped_column(String(8))
    street_name: Mapped[str] = mapped_column(String(80))
    city: Mapped[str] = mapped_column(String(40))
    zipcode: Mapped[str] = mapped_column(String(5), index=True)
    building_sqft: Mapped[int] = mapped_column(Integer)
    lot_sqft: Mapped[int] = mapped_column(Integer)
    year_built: Mapped[int] = mapped_column(Integer)
    condition: Mapped[int] = mapped_column(Integer)
    grade: Mapped[int] = mapped_column(Integer)
    lat: Mapped[float] = mapped_column(Float)
    long: Mapped[float] = mapped_column(Float)
    is_listed: Mapped[bool] = mapped_column(Boolean, default=True)

    @property
    def address_line(self) -> str:
        return f"{self.street_number} {self.street_name}"

    @property
    def full_address(self) -> str:
        return f"{self.address_line}, {self.city}, WA {self.zipcode}"
