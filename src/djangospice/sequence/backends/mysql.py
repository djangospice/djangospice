
from .counter import CounterSequenceBackend


class MySQLSequenceBackend(CounterSequenceBackend):
    """
    MySQL implementation using the shared sequence counter table.

    Requires the sequence counter table to use InnoDB
    for transactional row locking.
    """

    name = "mysql"
