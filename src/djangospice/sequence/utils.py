from .service import SequenceService


def get_sequence_service(using=None):
    """
    Return a SequenceService for the selected database.
    """
    return SequenceService(using=using)