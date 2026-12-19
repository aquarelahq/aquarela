"""Contracts the service layer depends on. Adapters implement them."""

from typing import Protocol

from typing_extensions import Self

from aquarela.domain.model import (
    Annotations,
    Image,
    ImagePage,
    ImageStats,
    LabelClass,
    Project,
)


class ProjectRepository(Protocol):
    def get(self, id: str) -> Project:
        """The project, or `NotFound`."""

    def get_all(self) -> list[Project]: ...

    def add(self, project: Project) -> None: ...

    def update(self, project: Project) -> None:
        """Store the name and `updated_at`, or `NotFound`."""

    def delete(self, id: str) -> None:
        """Delete the project with its classes and images, or `NotFound`."""


class ClassRepository(Protocol):
    def get(self, id: str) -> LabelClass:
        """The class, or `NotFound`."""

    def get_all(self, project_id: str) -> list[LabelClass]:
        """The classes of a project in panel order."""

    def add(self, label_class: LabelClass) -> None:
        """Store a new class, or `NameTaken` / `KeyTaken`."""

    def update(self, label_class: LabelClass) -> None:
        """Store every field, or `NotFound` / `NameTaken` / `KeyTaken`."""

    def delete(self, id: str) -> None:
        """Delete the class, or `NotFound`."""


class ImageRepository(Protocol):
    def get(self, id: str) -> Image:
        """The image, or `NotFound`."""

    def add(self, image: Image) -> None:
        """Store a new image, or `Conflict` if its name is already stored."""

    def update(self, image: Image) -> None:
        """Store the status and `updated_at`, or `NotFound`."""

    def names(self, project_id: str) -> list[str]:
        """The names of every image of the project."""

    def page(
        self, project_id: str, status: str | None, cursor: str | None, limit: int
    ) -> ImagePage:
        """Images after `cursor` in id order, optionally with one status."""

    def count_by_status(self, project_id: str) -> dict[str, int]:
        """How many images of the project have each status."""

    def stats(self, project_id: str) -> ImageStats:
        """Counts, cover, first unlabeled image and last edit of a project."""

    def stats_per_project(self) -> dict[str, ImageStats]:
        """`stats` of every project that has images, by project id, in one query."""


class AnnotationRepository(Protocol):
    def get(self, image_id: str) -> Annotations:
        """The saved shapes, or version 0 with no shapes."""

    def add(self, annotations: Annotations) -> None:
        """Save the first version, or `VersionConflict` if one exists."""

    def update(self, annotations: Annotations) -> None:
        """Save over `annotations.version`, or `VersionConflict` if it changed."""

    def uses_class(self, class_id: str) -> bool:
        """Whether any saved shape has this class."""

    def with_class(self, class_id: str) -> list[Annotations]:
        """The saved annotations of every image with a shape of this class."""

    def shape_counts(self, project_id: str) -> dict[str, int]:
        """How many saved shapes of the project's images use each class id."""

    def shapes_of(self, image_ids: list[str]) -> dict[str, list[dict]]:
        """The saved shapes of each image that has some, in one query."""


class UnitOfWork(Protocol):
    """One transaction over every repository. Exiting without commit discards it."""

    projects: ProjectRepository
    classes: ClassRepository
    images: ImageRepository
    annotations: AnnotationRepository

    def __enter__(self) -> Self: ...

    def __exit__(self, *exc: object) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
