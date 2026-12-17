from djangospice.package import AppConfig

class LiveConfig(AppConfig):
    name = "djangospice.live"

    def ready(self) -> None:
       self.load_module("components")


namespace = LiveConfig.namespace
