"""Domain exceptions. `str(exc)` is a message for people."""


class DomainError(Exception):
    """Base class of every error the domain raises."""


class NotFound(DomainError):
    """The requested object does not exist."""


class InvalidInput(DomainError):
    """The input breaks a business rule."""


class InvalidPath(DomainError):
    """The project path is not a folder."""


class Conflict(DomainError):
    """The change clashes with the stored state."""


class NameTaken(Conflict):
    """Another class of the project already has that name."""


class KeyTaken(Conflict):
    """Another class of the project already uses that key."""


class ClassInUse(Conflict):
    """Some label uses the class, so it cannot be deleted."""


class VersionConflict(Conflict):
    """The annotations changed since the client read them."""
