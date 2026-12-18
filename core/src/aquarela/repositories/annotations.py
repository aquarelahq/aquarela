import json

from sqlalchemy import Connection, text

from aquarela.errors import ApiError
from aquarela.utils import now_ms


class AnnotationRepository:
    """All access to the `annotations` table."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def get(self, iid: str) -> dict:
        row = self.conn.execute(
            text("SELECT version, shapes FROM annotations WHERE image_id = :i"),
            {"i": iid},
        ).one_or_none()
        if row is None:
            return {"version": 0, "shapes": []}
        return {"version": row.version, "shapes": json.loads(row.shapes)}

    def save(self, iid: str, version: int, shapes: list[dict]) -> dict:
        """Compare-and-set: the version check and the write are one statement."""
        params = {"i": iid, "v": version, "s": json.dumps(shapes), "now": now_ms()}
        if version == 0:
            sql = (
                "INSERT INTO annotations (image_id, version, shapes, updated_at) "
                "VALUES (:i, 1, :s, :now) ON CONFLICT (image_id) DO NOTHING"
            )
        else:
            sql = (
                "UPDATE annotations SET version = version + 1, shapes = :s, "
                "updated_at = :now WHERE image_id = :i AND version = :v"
            )
        if self.conn.execute(text(sql), params).rowcount != 1:
            raise ApiError(
                409,
                "version_conflict",
                "The annotations changed since you loaded them.",
            )
        return {"version": version + 1}
