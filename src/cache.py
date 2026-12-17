from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID, uuid4

@dataclass
class RecentSearch:
    id: UUID
    location: str
    start_date: date
    end_date: date
    interval_hours: int
    data: dict
    fetched_at: datetime
    saved_query_id: UUID | None = None

class RecentSearches:
    def __init__(self, max_items: int = 20, ttl: timedelta = timedelta(hours=1)):
        self._items: OrderedDict[UUID, RecentSearch] = OrderedDict()
        self._max_items = max_items
        self._ttl = ttl

    def _purge(self) -> None:
        now = datetime.now(timezone.utc)
        expired = [k for k, v in self._items.items() if now - v.fetched_at > self._ttl]
        for k in expired:
            del self._items[k]

    def find(self, location: str, start_date: date, end_date: date, interval_hours: int) -> RecentSearch | None:
        self._purge()
        wanted = (location.strip().lower(), start_date, end_date, interval_hours)
        for item in self._items.values():
            if (item.location.lower(), item.start_date, item.end_date, item.interval_hours) == wanted:
                self._items.move_to_end(item.id)
                return item
        return None

    def get(self, search_id: UUID) -> RecentSearch | None:
        self._purge()
        return self._items.get(search_id)

    def add(self, location: str, start_date: date, end_date: date, interval_hours: int, data: dict) -> RecentSearch:
        self._purge()
        item = RecentSearch(
            id=uuid4(),
            location=location.strip(),
            start_date=start_date,
            end_date=end_date,
            interval_hours=interval_hours,
            data=data,
            fetched_at=datetime.now(timezone.utc),
        )
        self._items[item.id] = item
        while len(self._items) > self._max_items:
            self._items.popitem(last=False)
        return item

    def recent(self) -> list[RecentSearch]:
        self._purge()
        return list(reversed(self._items.values()))
