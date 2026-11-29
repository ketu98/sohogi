from __future__ import annotations

from abc import ABC, abstractmethod

from app.ingestion.models import RawRecord, SourceDescriptor


class SourceConnector(ABC):
    @abstractmethod
    def fetch(self, source: SourceDescriptor) -> list[RawRecord]:
        """Fetch source records without mutating the production catalogue."""
        raise NotImplementedError
