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
POST   /api/projects                  Create a project and its folder  {name}
GET    /api/projects/{pid}            Project detail with image counts by status
PATCH  /api/projects/{pid}            Rename  {name}
DELETE /api/projects/{pid}            Delete the project, sending its folder to the trash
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
- `name` is unique among projects, ignoring letter case, or the server answers
  `409 name_taken`. `PATCH` checks it too, against the other projects only,
  so a project can be renamed to its own name with another letter case.
  Projects that already share a name are kept.
- The body of `POST` and `PATCH` is `{name}` only. Any other field, `path`
  included, is rejected with `422 invalid_request`. The user never chooses a
  folder.
- `path` is read-only. It is the absolute path of the folder that holds the
  project's images.

### The project folder

Creating a project also creates its own empty folder inside the projects
root, `~/aquarela` by default, or the folder in `AQUARELA_PROJECTS_DIR`. The
root is created when a project is created, not at startup. When it cannot be
created or is not a folder, for example a file, creating a project answers
`500 storage_error`.

Aquarela never scans the folder. An image exists for the API only once it is
added through the app (#52), which writes its file and its row together. Files
copied into the folder by hand are not listed. When an image's file is removed
by hand, its row stays, and `GET /api/images/{iid}/file` answers `404
not_found`.

- The folder is named after the project, in these steps:
  1. Characters that some systems do not allow in file names
     (`/ \ : * ? " < > |` and control characters) become `-`.
  2. Leading and trailing dots and spaces are removed.
  3. The result is cut to 100 characters (Unicode code points), and step 2 runs
     again on the cut end.
  4. When nothing is left, or the part before the first dot is a name Windows
     reserves (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to `COM9`, `LPT1` to `LPT9`)
     in any letter case, as in `con` or `Nul.v2`, the folder is `project`.
- Aquarela never reuses a folder that already exists. When the name is taken
  on disk, by another project or by anything else, it adds ` 2`, ` 3` and so
  on, as in `Cats 2`. The suffix may take the name past 100 characters.
- Renaming a project keeps its folder, so `path` never changes.
- When the folder cannot be created, for example because the root is not
  writable, the server answers `500 storage_error` and no project is created.
- `DELETE` removes the project and moves its folder, with every file in it, to
  the operating system's trash, so it can be restored from there. When the
  move fails, for example where the system has no trash, the server answers
  `500 storage_error`, and the project and its folder stay as they were.
  When `AQUARELA_TRASH_DIR` is set, the folder is moved into that folder
  instead of the system's trash, with the same suffix rule on name clashes.
  Tests set it so they never touch the real trash. A
  project that an earlier version linked to a folder the user already had
  keeps that folder in place, since Aquarela did not make it.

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

`message` is for people and may change. Clients act on `code`:

| Status | Code               | When                                                  |
| ------ | ------------------ | ----------------------------------------------------- |
| 400    | `invalid_host`     | The `Host` header is not a name of this machine       |
| 404    | `not_found`        | The project, class, image or file does not exist      |
| 409    | `name_taken`       | Another project, or class in the project, has that name |
| 409    | `key_taken`        | Another class in the project uses that key            |
| 409    | `class_in_use`     | A class that some label uses cannot be deleted        |
| 409    | `version_conflict` | The annotations changed since the client read them    |
| 422    | `invalid_request`  | The body or a parameter is missing or not valid       |
| 500    | `storage_error`    | The project folder cannot be created or sent to the trash |

## Allowed hosts

The core listens on `127.0.0.1` and answers only requests whose `Host` header
is `localhost`, `127.0.0.1` or `[::1]`, with any port and in any letter case.
Any other host, or a request with no `Host` header, gets `400 invalid_host`, on
every path, the web app included. This stops a page on
another site from reading or changing local data through DNS rebinding.
Docker with `-p 8080:8080` keeps working because the browser sends `Host: localhost:8080`. Team mode will make the list
configurable.

The core sends no CORS headers, so a page on another origin cannot send the
JSON requests that change data.
