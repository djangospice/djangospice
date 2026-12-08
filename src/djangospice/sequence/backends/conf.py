NATIVE_BACKENDS = {
        "postgresql": (
            "djangospice.sequence.backends.postgresql",
            "PostgreSQLSequenceBackend",
        ),
        "mssql": (
            "djangospice.sequence.backends.mssql",
            "MSSQLSequenceBackend",
        ),
    }

COUNTER_BACKENDS = {
    "mysql": (
        "djangospice.sequence.backends.mysql",
        "MySQLSequenceBackend",
    ),
    "sqlite": (
        "djangospice.sequence.backends.sqlite",
        "SQLiteSequenceBackend",
    ),
}