from djangospice.package import AppConfig

class QueueConfig(AppConfig):
    name = "djangospice.queue"


namespace = QueueConfig.namespace