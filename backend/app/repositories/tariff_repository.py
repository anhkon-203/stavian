from typing import List, Optional
from sqlalchemy.orm import Session

from app.models.tariff_schema import Tariff
from app.repositories.base_repository import BaseRepository


class TariffRepository(BaseRepository[Tariff]):
    def __init__(self, db: Session):
        super().__init__(Tariff, db)

    def get_tariff(self, commodity: str, destination_country: str) -> Optional[Tariff]:
        return (
            self.db.query(Tariff)
            .filter(
                Tariff.commodity == commodity.lower(),
                Tariff.destination_country == destination_country,
                Tariff.is_active == True,
            )
            .first()
        )

    def list_active(self) -> List[Tariff]:
        return (
            self.db.query(Tariff)
            .filter(Tariff.is_active == True)
            .order_by(Tariff.commodity, Tariff.destination_country)
            .all()
        )
