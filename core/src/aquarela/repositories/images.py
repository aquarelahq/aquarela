from sqlalchemy import Connection, text

from aquarela.errors import ApiError
from aquarela.utils import new_id, now_ms

STATUSES = ("todo", "in_progress", "in_review", "done")


def _view(row) -> dict:
    return {
        "id": row.id,
        "name": row.rel_path,
        "width": row.width,
        "height": row.height,
        "status": row.status,
    }


class ImageRepository:
    """All access to the `images` table."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def add_many(self, pid: str, found: list[tuple[str, int, int]]) -> int:
        """Insert (rel_path, width, height); paths already stored are skipped."""
        now = now_ms()
        rows = [
            {"id": new_id(), "p": pid, "path": p, "w": w, "h": h, "now": now}
            for p, w, h in found
        ]
        if rows:
            self.conn.execute(
                text(
                    "INSERT OR IGNORE INTO images "
                    "(id, project_id, rel_path, width, height, status, "
                    "created_at, updated_at) "
                    "VALUES (:id, :p, :path, :w, :h, 'todo', :now, :now)"
                ),
                rows,
            )
        return len(rows)

    def page(
        self, pid: str, status: str | None, cursor: str | None, limit: int
    ) -> dict:
        sql = "SELECT * FROM images WHERE project_id = :p"
        params: dict = {"p": pid, "limit": limit + 1}
        if status:
            sql += " AND status = :s"
            params["s"] = status
        if cursor:
            sql += " AND id > :c"
            params["c"] = cursor
        rows = list(self.conn.execute(text(sql + " ORDER BY id LIMIT :limit"), params))
        more = len(rows) > limit
        rows = rows[:limit]
        return {
            "items": [_view(r) for r in rows],
            "next": rows[-1].id if more else None,
        }

    def get(self, iid: str):
        row = self.conn.execute(
            text(
                "SELECT i.*, p.root_path FROM images i "
                "JOIN projects p ON p.id = i.project_id WHERE i.id = :id"
            ),
            {"id": iid},
        ).one_or_none()
        if row is None:
            raise ApiError(404, "not_found", "Image not found.")
        return row

    def set_status(self, iid: str, status: str) -> dict:
        self.get(iid)
        self.conn.execute(
            text("UPDATE images SET status = :s, updated_at = :now WHERE id = :id"),
            {"s": status, "now": now_ms(), "id": iid},
        )
        return _view(self.get(iid))
