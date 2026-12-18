from sqlalchemy import Connection, text

from aquarela.domain.errors import Conflict, NotFound
from aquarela.domain.model import STATUSES, Image, ImagePage


def _to_entity(row) -> Image:
    return Image(
        id=row.id,
        project_id=row.project_id,
        name=row.rel_path,
        width=row.width,
        height=row.height,
        status=row.status,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class SqlImageRepository:
    """Images stored in the `images` table."""

    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    def get(self, id: str) -> Image:
        row = self._conn.execute(
            text("SELECT * FROM images WHERE id = :id"), {"id": id}
        ).first()
        if row is None:
            raise NotFound("Image not found.")
        return _to_entity(row)

    def add(self, image: Image) -> None:
        result = self._conn.execute(
            text(
                "INSERT INTO images (id, project_id, rel_path, width, height, "
                "status, created_at, updated_at) VALUES (:id, :project_id, :name, "
                ":width, :height, :status, :created_at, :updated_at) "
                "ON CONFLICT (project_id, rel_path) DO NOTHING"
            ),
            vars(image),
        )
        if result.rowcount == 0:
            raise Conflict(f"The image {image.name} is already stored.")

    def update(self, image: Image) -> None:
        result = self._conn.execute(
            text(
                "UPDATE images SET status = :status, updated_at = :updated_at "
                "WHERE id = :id"
            ),
            vars(image),
        )
        if result.rowcount == 0:
            raise NotFound("Image not found.")

    def page(
        self, project_id: str, status: str | None, cursor: str | None, limit: int
    ) -> ImagePage:
        sql = "SELECT * FROM images WHERE project_id = :p"
        params: dict = {"p": project_id, "limit": limit + 1}
        if status:
            sql += " AND status = :s"
            params["s"] = status
        if cursor:
            sql += " AND id > :c"
            params["c"] = cursor
        rows = list(self._conn.execute(text(sql + " ORDER BY id LIMIT :limit"), params))
        more = len(rows) > limit
        items = [_to_entity(r) for r in rows[:limit]]
        return ImagePage(items=items, next=items[-1].id if more else None)

    def count_by_status(self, project_id: str) -> dict[str, int]:
        counts = dict.fromkeys(STATUSES, 0)
        rows = self._conn.execute(
            text(
                "SELECT status, COUNT(*) AS n FROM images "
                "WHERE project_id = :p GROUP BY status"
            ),
            {"p": project_id},
        )
        for row in rows:
            counts[row.status] = row.n
        return counts

    def count_by_status_per_project(self) -> dict[str, dict[str, int]]:
        counts: dict[str, dict[str, int]] = {}
        rows = self._conn.execute(
            text(
                "SELECT project_id, status, COUNT(*) AS n FROM images "
                "GROUP BY project_id, status"
            )
        )
        for row in rows:
            counts.setdefault(row.project_id, dict.fromkeys(STATUSES, 0))
            counts[row.project_id][row.status] = row.n
        return counts
