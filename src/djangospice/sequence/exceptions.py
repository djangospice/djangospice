class SequenceError(Exception):
    """Base exception for all sequence infrastructure errors."""


class SequenceNotFound(SequenceError):
    """Raised when a requested sequence does not exist."""


class SequenceAlreadyExists(SequenceError):
    """Raised when attempting to register an existing sequence."""


class SequenceConfigurationError(SequenceError):
    """Raised when a sequence definition is invalid."""


class SequenceAllocationError(SequenceError):
    """Raised when a sequence value cannot be allocated."""


class SequenceResetError(SequenceError):
    """Raised when a sequence cannot be reset."""


class SequenceBackendError(SequenceError):
    """Raised when a database backend operation fails."""


class UnsupportedSequenceBackend(SequenceBackendError):
    """Raised when a database backend is not supported."""


class SequenceConcurrencyError(SequenceAllocationError):
    """Raised when allocation cannot safely complete under contention."""
