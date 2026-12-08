
from .counter import CounterSequenceBackend


class SQLiteSequenceBackend(CounterSequenceBackend):
    """
    SQLite sequence implementation.

    Uses the shared counter-table implementation.

    Concurrency handling and retry behavior are inherited from
    CounterSequenceBackend.
    """

    name = "sqlite"
