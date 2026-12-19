# API

Version 0.1. The core serves a JSON API under `/api`. All coordinates are in
image pixels. IDs are ULIDs, so they are unique, sortable and can be created
in the browser. Times are Unix milliseconds.

Unless an endpoint says otherwise, a successful `GET`, `PATCH` or `PUT` answers
`200` with the resource, `POST` answers `201` with the new resource, and
`DELETE` answers `204` with no body.

## Health

```
GET    /api/health                    Plain text "ok" when the server is running
```

## Projects

```
GET    /api/projects                  List projects, oldest first, with image counts
POST   /api/projects                  Create a project from a folder  {name, path}
GET    /api/projects/{pid}            Project detail with image counts by status
PATCH  /api/projects/{pid}            Rename  {name}
DELETE /api/projects/{pid}            Delete the project (the images stay on disk)
```

A project:

```json
{"id": "01JA…", "name": "Cats", "path": "/home/ana/cats", "created_at": 1730000000000, "updated_at": 1730000000000}
```

The list and the detail add the image counts, with every status present:

```json
{"id": "01JA…", …, "image_counts": {"todo": 120, "in_progress": 3, "in_review": 0, "done": 40}}
```

The list and the detail also add three summary fields:

```json
{"id": "01JA…", …, "edited_at": 1730000500000, "cover_image_id": "01JC…", "first_unlabeled_image_id": "01JC…"}
```

- `edited_at` is the latest `updated_at` among the project, its images and its
  annotations, so renaming, changing a status and saving annotations all move it.
  `updated_at` keeps changing only on rename.
- `cover_image_id` is the first image by `id`, or `null` with no images.
- `first_unlabeled_image_id` is the first image by `id` whose status is `todo`
  or `in_progress`, or `null` when there is none.

- `name` cannot be blank. Leading and trailing spaces are removed.
- `path` must be absolute or start with `~`. It is stored resolved: `~`
  expanded, `.` and `..` removed and symlinks followed. When it is not a folder
  the core can read, the server answers `422 invalid_path` with a `reason` (see
  Errors).
  The body is checked first, so a blank name with a bad path answers
  `422 invalid_request`.
- A folder holds at most one project. When another project already has the
  same resolved path, the server answers `409 path_taken` with that project's
  `project_id`. Projects created before this rule that share a path are kept.
- Creating a project scans the root of the folder, without subfolders, for
  `.jpg`, `.jpeg` and `.png` files. Hidden files and files that cannot be read
  as images are skipped.

## Folders

```
GET    /api/folders?path=…            List the subfolders of a folder on the core's machine
```

The browser cannot read local paths, so the web app uses this read-only
endpoint to let the user pick the folder of a new project. It lists folders
on the machine that runs the core, which is the container under Docker.

```json
{
  "path": "/home/ana/data",
  "parent": "/home/ana",
  "image_count": 12,
  "project_id": null,
  "folders": [
    {"name": "cats", "path": "/home/ana/data/cats", "project_id": "01JA…"},
    {"name": "dogs", "path": "/home/ana/data/dogs", "project_id": null}
  ],
  "truncated": false
}
```

- Without `path`, or with an empty one, it lists the home folder of the user
  running the core, with the same errors as any other path. `path` follows the
  rules of a project path, and the answer carries it resolved.
- `parent` is the resolved parent folder, or `null` at the root.
- `folders` holds the subfolders only, never files, sorted by name ignoring
  case. Names that start with `.` are left out. A symlink to a folder keeps its
  own `name` and has the resolved `path` of its target. A broken symlink is
  left out.
- `image_count` is the number of files that creating a project here would
  scan: `.jpg`, `.jpeg` and `.png` in any letter case at the root of the
  folder, not hidden, counted by extension without opening them. Subfolders have no count.
- `project_id` is the project that already uses that folder, or `null`, so the
  client can point to it before trying to create a second one.
- At most 1000 subfolders are returned, the first ones by that order, and
  `truncated` is `true` when there were more. Deeper ones are reached by
  passing their `path`.
- A `path` that is not a readable folder answers `422 invalid_path` with a
  `reason`, as in `POST /api/projects`.
- It never writes to the disk or the database.

## Classes

```
GET    /api/projects/{pid}/classes            List classes in panel order
POST   /api/projects/{pid}/classes            Create  {name, color, key}
PATCH  /api/projects/{pid}/classes/{cid}      Update any of  {name, color, key, position}
DELETE /api/projects/{pid}/classes/{cid}      Delete (409 if any label uses it)
```

A class:

```json
{"id": "01JA…", "name": "cat", "color": "#e86a92", "key": "1", "position": 0}
```

- `name` cannot be blank and is unique in the project (`409 name_taken`).
- `color` is a hex color like `#e86a92`.
- `key` is the hotkey that selects the class, a digit from `1` to `9`, or
  `null` for none. It is unique in the project (`409 key_taken`).
- A new class goes last. Setting `position` moves the class to that index,
  counted from 0, and the others shift to make room. An index past the end
  moves it last.

## Images

```
GET    /api/projects/{pid}/images?status=todo&cursor=…&limit=100
                                      {items: [{id, name, width, height, status}], next}
GET    /api/images/{iid}/file         The original file
PATCH  /api/images/{iid}              Change status  {status}
```

- `status` is one of `todo`, `in_progress`, `in_review`, `done`. New images
  start as `todo`. Without `status` the list returns every image.
- `name` is the file name inside the project folder.
- Images are listed in the order they were found, by `id`.
- `limit` goes from 1 to 1000 and is 100 by default.
- `next` is the cursor for the following page, or `null` on the last page.
  Pass it back as `cursor` without changing it. Cursors stay fast with 100,000
  images.
- `PATCH` answers with the image. `file` answers `404 not_found` when the file
  is no longer on disk.

## Annotations

```
GET    /api/images/{iid}/annotations  {version, shapes}
PUT    /api/images/{iid}/annotations  Replace all shapes  {version, shapes}
```

`version` is an integer. An image with no annotations yet answers
`{"version": 0, "shapes": []}`.

`PUT` sends the `version` it last read. If someone saved in between, the
server answers `409 version_conflict` and the client reloads. On success the
server answers `{"version": …}` with the new version, which is the old one plus
1.

A shape is a box, a polygon or a point, with `class_id` set to a class ID:

```json
{"id": "01JB…", "class_id": "01JA…", "type": "box", "x": 120, "y": 80, "w": 64, "h": 40}
{"id": "01JB…", "class_id": "01JA…", "type": "polygon", "points": [[10, 20], [40, 22], [30, 60]]}
{"id": "01JB…", "class_id": "01JA…", "type": "point", "x": 300, "y": 210}
```

A `PUT` is rejected with `422 invalid_request`, and nothing is saved, when any
shape breaks these rules:

- `id` is a non-empty string, unique among the image's shapes. The client
  creates it.
- `class_id` is a class of the image's project.
- Every coordinate is a number from 0 to the image's width or height,
  both included. A box must fit whole, so `x + w` and `y + h` stay inside too.
- A box has `w` and `h` greater than 0. A polygon has at least 3 points.
- A shape has only the fields of its type. Unknown fields are rejected.

The body itself must have an integer `version` and a `shapes` list, or the
server answers `422 invalid_request`. Checks run in this order: `404
not_found` if the image does not exist, then `422 invalid_request` for the
body and its shapes, then `409 version_conflict` if `version` is not the
current one, whether lower or higher. `GET` returns the shapes in the order
they were saved.

In v0.2 live collaboration adds a WebSocket at `/api/images/{iid}/sync` that
carries Yjs updates. The rest of the API stays the same.

## Export

```
GET    /api/projects/{pid}/export?format=yolo|coco    Download a .zip
```

## Errors

Errors use the HTTP status code and this body:

```json
{"error": {"code": "version_conflict", "message": "The annotations changed since you loaded them."}}
```

`message` is for people and may change. Clients act on `code`, and some codes
add fields to the error object:

- `invalid_path` adds `reason`, one of `not_found`, `not_a_folder`,
  `not_absolute` or `not_readable`.
- `path_taken` adds `project_id`, the project that already uses the folder.

```json
{"error": {"code": "invalid_path", "reason": "not_readable", "message": "The folder cannot be read."}}
```


| Status | Code               | When                                                  |
| ------ | ------------------ | ----------------------------------------------------- |
| 400    | `invalid_host`     | The `Host` header is not a name of this machine       |
| 404    | `not_found`        | The project, class, image or file does not exist      |
| 409    | `name_taken`       | Another class in the project has that name            |
| 409    | `key_taken`        | Another class in the project uses that key            |
| 409    | `class_in_use`     | A class that some label uses cannot be deleted        |
| 409    | `version_conflict` | The annotations changed since the client read them    |
| 409    | `path_taken`       | Another project already uses that folder              |
| 422    | `invalid_request`  | The body or a parameter is missing or not valid       |
| 422    | `invalid_path`     | The path is not a readable folder, see `reason`       |

## Allowed hosts

The core listens on `127.0.0.1` and answers only requests whose `Host` header
is `localhost`, `127.0.0.1` or `[::1]`, with any port and in any letter case.
Any other host, or a request with no `Host` header, gets `400 invalid_host`, on
every path, the web app included. This stops a page on
another site from reading the API through DNS rebinding, which matters since
the API can list local folders. Docker with `-p 8080:8080` keeps working
because the browser sends `Host: localhost:8080`. Team mode will make the list
configurable.

The core sends no CORS headers, so a page on another origin cannot send the
JSON requests that change data.
