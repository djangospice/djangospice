from django.db import models

class Backend(models.TextChoices):
    NATIVE = "native", "Native"
    COUNTER = "counter", "Counter"

class Vendor(models.TextChoices):
    POSTGRESQL = "postgresql", "PostgreSQL"
    MSSQL = "mssql", "Microsoft SQL Server"
    MYSQL = "mysql", "MySQL"
    SQLITE = "sqlite", "SQLite"
    OTHER = "other", "Other"