"""Use cases of label classes."""

from collections.abc import Mapping

from aquarela.domain.errors import ClassInUse, InvalidInput, NotFound
from aquarela.domain.model import LabelClass
from aquarela.domain.ports import UnitOfWork
from aquarela.ids import new_id

FIELDS = ("name", "color", "key")


def list_classes(uow: UnitOfWork, pid: str) -> list[LabelClass]:
    with uow:
        uow.projects.get(pid)
        return uow.classes.get_all(pid)


def create_class(
    uow: UnitOfWork, pid: str, name: str, color: str, key: str | None
) -> LabelClass:
    """Add a class at the end of the panel."""
    with uow:
        uow.projects.get(pid)
        last = max((c.position for c in uow.classes.get_all(pid)), default=-1)
        label_class = LabelClass(new_id(), pid, name, color, key, last + 1)
        uow.classes.add(label_class)
        uow.commit()
        return label_class


def update_class(
    uow: UnitOfWork,
    pid: str,
    cid: str,
    changes: Mapping[str, str | None],
    position: int | None = None,
) -> LabelClass:
    """Apply `changes` to name, color or key and optionally move to `position`."""
    if set(changes) - set(FIELDS):
        raise InvalidInput(f"Only {', '.join(FIELDS)} can change.")
    with uow:
        label_class = _get(uow, pid, cid)
        for field, value in changes.items():
            setattr(label_class, field, value)
        moved = []
        if position is not None:
            moved = _move(uow.classes.get_all(pid), label_class, position)
        uow.classes.update(label_class)
        for other in moved:
            uow.classes.update(other)
        uow.commit()
        return label_class


def delete_class(uow: UnitOfWork, pid: str, cid: str) -> None:
    """Delete a class that no label uses."""
    with uow:
        _get(uow, pid, cid)
        if uow.annotations.uses_class(cid):
            raise ClassInUse("Some labels use this class.")
        uow.classes.delete(cid)
        uow.commit()


def _get(uow: UnitOfWork, pid: str, cid: str) -> LabelClass:
    uow.projects.get(pid)
    label_class = uow.classes.get(cid)
    if label_class.project_id != pid:
        raise NotFound("Class not found.")
    return label_class


def _move(
    ordered: list[LabelClass], label_class: LabelClass, position: int
) -> list[LabelClass]:
    """Renumber the panel with `label_class` at `position`; return the others moved."""
    others = [c for c in ordered if c.id != label_class.id]
    others.insert(min(position, len(others)), label_class)
    moved = []
    for index, item in enumerate(others):
        if item.position != index and item is not label_class:
            moved.append(item)
        item.position = index
    return moved
