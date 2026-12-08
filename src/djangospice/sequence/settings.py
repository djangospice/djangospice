from __future__ import annotations


DEFAULTS = {
    "BACKEND": "auto",
    "TABLE_NAME": "djangospice_sequence",
    "RETRY_ATTEMPTS": 5,
    "RETRY_DELAY": 0.05,
    "USE_NATIVE": True,
}

class SequenceSettings:
    SEQUENCE_NAME_TEMPLATE = (
        "{app_label}_{model_name}_{field_name}"
    )
    
    @property
    def config(self):
        return {
            **DEFAULTS,
        }

    def get(self, name: str, default=None):
        return self.config.get(name, default)

    @property
    def backend(self):
        return self.get("BACKEND")

    @property
    def table_name(self):
        return self.get("TABLE_NAME")

    @property
    def retry_attempts(self):
        return self.get("RETRY_ATTEMPTS")

    @property
    def retry_delay(self):
        return self.get("RETRY_DELAY")

    @property
    def use_native(self):
        return self.get("USE_NATIVE")


settings = SequenceSettings()
