from .mixins import ShouldQueue
from .queueable import Queueable
from .reportable import Reportable


class Job(Queueable, Reportable, ShouldQueue):
    pass


