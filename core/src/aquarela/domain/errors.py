"""Domain exceptions. `str(exc)` is a message for people."""


class DomainError(Exception):
    """Base class of every error the domain raises."""

    def details(self) -> dict[str, str]:
        """Fields for clients, added to the error object next to `code`."""
        return {}


class NotFound(DomainError):
    """The requested object does not exist."""


class InvalidInput(DomainError):
    """The input breaks a business rule."""


class InvalidPath(DomainError):
    """The path is not a folder the core can read. `reason` says why."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason

    def details(self) -> dict[str, str]:
        return {"reason": self.reason}


class Conflict(DomainError):
    """The change clashes with the stored state."""


class NameTaken(Conflict):
    """Another class of the project already has that name."""


class KeyTaken(Conflict):
    """Another class of the project already uses that key."""


class ClassInUse(Conflict):
    """Some label uses the class, so it cannot be deleted."""


class PathTaken(Conflict):
    """Another project already uses the folder."""

    def __init__(self, project_id: str) -> None:
        super().__init__("This folder is already a project.")
        self.project_id = project_id

    def details(self) -> dict[str, str]:
        return {"project_id": self.project_id}


class VersionConflict(Conflict):
    """The annotations changed since the client read them."""
