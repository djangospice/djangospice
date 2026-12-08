from djangospice.package import AppConfig


class SequenceConfig(AppConfig):
    name = "djangospice.sequence"

    def ready(self):
        from .signals import register_sequence_signals

        register_sequence_signals()

