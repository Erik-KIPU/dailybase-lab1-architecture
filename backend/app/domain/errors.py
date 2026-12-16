"""Domain-level exceptions independent of HTTP or database drivers."""


class DomainError(Exception):
    """Base class for all domain-layer errors."""


class ErrNotFound(DomainError):
    """Requested entity does not exist."""


class ErrAlreadyExists(DomainError):
    """Unique constraint or business key conflict."""


class ErrConflict(DomainError):
    """State conflict, overlapping schedule, or dependent records restrict operation."""


class ErrInvalidInput(DomainError):
    """Domain business invariant or data constraint violated."""


class ErrUnauthorized(DomainError):
    """Missing, invalid, or expired credentials/token."""


class ErrForbidden(DomainError):
    """Authenticated actor lacks role permissions or resource ownership."""
