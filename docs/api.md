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
added through the app (see [Adding images](#adding-images)), which writes its
file and its row together. Files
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
POST   /api/projects/{pid}/classes            Create  {name, color?, key?}
PATCH  /api/projects/{pid}/classes/{cid}      Update any of  {name, color, key, position}
DELETE /api/projects/{pid}/classes/{cid}      Delete (409 if any label uses it)
DELETE /api/projects/{pid}/classes/{cid}?with_labels=true   Delete it and its labels
```

A class:

```json
{"id": "01JA…", "name": "cat", "color": "#e86a92", "key": "1", "position": 0, "shapes": 34}
```

- `shapes` is read-only: how many saved shapes of every type use the class
  at the time of the request, so the panel can show a count per class. A new
  class has `0`.
  `PATCH` ignores a `shapes` field, as it ignores `id` and any unknown field,
  so a client can send back the object it read.

- `name` is trimmed and cannot be blank. It is unique in the project,
  ignoring letter case, so `cat` conflicts with an existing `Cat`
  (`409 name_taken`). The stored name keeps the case the user typed, and a
  class can be renamed to its own name with another letter case, while
  renaming it to exactly its current name answers `200` and changes nothing.
  A second create with a name already taken answers `409 name_taken`;
  concurrent creates are not part of the contract.
- `color` is a hex color like `#E86A92`, in any case. The server stores and
  returns it in lowercase. When `POST` leaves it out, the server picks the
  first color of this palette, in order, that no class of the project uses
  now, so a color freed by a delete or a recolor is free again:
  `#e86a92`, `#4f9dde`, `#f2a93b`, `#3fb68b`, `#9b6ad6`, `#e5533d`,
  `#2bb3c0`, `#c4b43a`, `#d35fb7`, `#7a8a99`.
  When all ten are in use, colors repeat on purpose: it picks the color at
  index `n % 10`, where `n` is the number of classes before the new one, so
  with ten classes the next one gets `#e86a92` again.
- `key` is the hotkey that selects the class, a digit from `1` to `9`, or
  `null` for none. It is unique in the project (`409 key_taken`).
  - In `POST`, a missing `key` gets the lowest digit no class uses now, so a
    freed digit is reused, or `null` when all nine are taken. An explicit
    `null` creates the class with no key.
  - In `PATCH`, a missing `key` leaves it as it is and `null` removes it. A
    key that another class uses answers `409 key_taken` and changes nothing;
    keys are never swapped.
- `POST` and `PATCH` validate the same way and answer `422 invalid_request`
  for a blank `name`, a `color` that is not `#` plus six hex digits (as in
  `#xyz`, `#fff` or `e86a92`), or a `key` other than `"1"` to `"9"` or
  `null`. `PATCH` stores `color` in lowercase too. A `null` `name` is treated
  as blank in `POST` and `PATCH`, and a `null` `color` is also
  `422 invalid_request` in both.
- A `PATCH` or `DELETE`, with or without `with_labels`, on a class that does
  not exist or belongs to another project answers `404 not_found`.
- So the client can create a class from a name alone, `{"name": "dog"}`, as
  when the user types a new class after drawing a box. Creating the class and
  saving the shape that uses it are two separate requests, with no
  transaction between them: the client creates the class first, then saves
  the annotations with its `id`.
- Positions are always `0` to `n - 1` with no gaps. A new class goes last.
  Setting `position` moves the class to that index and the others shift to
  make room. An index past the end moves it last, the current index changes
  nothing, and a negative or non-integer index answers `422 invalid_request`.
  Deleting a class shifts the ones after it up by one.
- `DELETE` of a class that some shape uses answers `409 class_in_use` and
  deletes nothing. The error adds `details` with how many shapes use it and
  in how many images, so the client can explain why. `shapes` counts the
  saved shapes of every type (box, polygon, point) with that `class_id`, and
  `images` counts the distinct images with at least one of them. A class with
  no saved shapes is deleted with `204`. Only `class_in_use` carries
  `details` for now. Tests seed shapes with `PUT /api/images/{iid}/annotations`.
  The error looks like this:

  ```json
  {"error": {"code": "class_in_use", "message": "…", "details": {"shapes": 34, "images": 12}}}
  ```

  After the user confirms, the client sends `DELETE …?with_labels=true`,
  which deletes the class and removes its shapes from every image in one
  transaction, and answers `204`. Each image that lost shapes gets its
  annotation `version` plus 1, so an editor still holding the old one gets
  `409 version_conflict` and reloads. Other images keep their version.
  Statuses never change, even when an image is left with no shapes.
  `with_labels` takes only `true` or `false`, the default; another value
  answers `422 invalid_request`. On a class no shape uses, both forms
  delete it the same way. Merging classes is not part of the API.

## Images

```
GET    /api/projects/{pid}/images?status=todo&cursor=…&limit=100&include=shapes
                                      {items: [{id, name, width, height, status}], next}
POST   /api/projects/{pid}/images     Add image files  (multipart/form-data, field files)
GET    /api/images/{iid}/file         The original file
GET    /api/images/{iid}/thumbnail    A small JPEG of the image, for the grid
PATCH  /api/images/{iid}              Change status  {status}
```

- `status` is one of `todo`, `in_progress`, `in_review`, `done`. New images
  start as `todo`. Without `status` the list returns every image.
- `name` is the file name inside the project folder.
- Images are listed in the order they were added, by `id`. The images of one
  request keep the order in which their files were sent.
- `limit` goes from 1 to 1000 and is 100 by default.
- `next` is the cursor for the following page, or `null` on the last page.
  Pass it back as `cursor` without changing it. Cursors stay fast with 100,000
  images.
- `PATCH` answers with the image. `file` answers `404 not_found` when the file
  is no longer on disk.
- `include` is optional. Its only value is `shapes`, in lowercase, given
  once. With it, every item also has `shapes`, the image's shapes exactly as
  `GET /api/images/{iid}/annotations` returns them, in the order they were
  saved, `[]` when it has none. Items carry no `version`; the canvas reads it
  from the annotations endpoint. `include` changes nothing else: the same
  items, order, `status` filter, `limit` and `next`, and a cursor from a
  request with `include` works without it and the other way around. The
  project page uses it to draw the boxes of a whole page of thumbnails in one
  request.
- An empty `include`, a repeated one, another letter case, a list such as
  `shapes,status` or any other value answers `422 invalid_request`, as do an
  invalid `status`, `limit` or `cursor`. They share one code, so their order
  does not matter. A missing project answers `404 not_found` before any of
  them.

### Thumbnails

`GET /api/images/{iid}/thumbnail` answers `200` with a JPEG
(`Content-Type: image/jpeg`) of the whole image, as the browser shows it.

- **Orientation.** It follows `width` and `height`, which already apply EXIF
  orientation (see [Size and orientation](#size-and-orientation)). A JPEG
  stored 400 by 200 with orientation 6 has `width` 200 and `height` 400, and
  its thumbnail is 192 by 384, turned 90 degrees clockwise; orientation 8
  turns it counterclockwise. A shape at `x * thumbnail width / width` lands
  on the same spot.
- **Size.** When the longer of `width` and `height` is over 384, both are
  multiplied by `384 / longer side` and rounded to the nearest integer, halves
  up, with a minimum of 1. Otherwise the size stays the same. So 1000 by 500
  gives 384 by 192, and 10000 by 3 gives 384 by 1. The size is exact.
- **Colors.** The JPEG is always 8-bit RGB, whatever the original: grayscale,
  palette, 16-bit and CMYK images are converted. A 16-bit value is divided
  by 256, so 32768 becomes 128. CMYK becomes RGB as red `(255 - C) * (255 - K) /
  255`, and likewise green from `M` and blue from `Y`, so `K` 255 is black. Transparent and partly
  transparent pixels are blended over white, so a channel `c` with opacity
  `a` (0 to 1) becomes `c * a + 255 * (1 - a)`. An animated WebP shows its
  first frame. JPEG is lossy, so tests compare the color of a plain area
  within 10 per channel.
- **Errors.** It answers `404 not_found` when the image does not exist or its
  file is no longer on disk, even if a thumbnail was made before. When the
  file is there but is not a readable image, it answers `404 not_found` too.
  Replacing or damaging a file by hand after its thumbnail was made is not
  covered: the answer may be the old thumbnail or `404`.
- **Caching.** An image's file never changes, so neither does its thumbnail.
  The response has `Cache-Control: private, max-age=31536000, immutable`,
  and the browser asks for each thumbnail once. That header is the only
  observable part of caching.
- **Where they are kept.** The core keeps each thumbnail it makes in its own
  cache, `~/.aquarela/cache/thumbnails/<project id>/`, or under
  `AQUARELA_CACHE_DIR` when set, never inside a project folder or any other
  folder of the user. Deleting a project removes its thumbnails; when that
  fails, the project is still deleted. When the cache cannot be written, the
  thumbnail is still sent. When and how thumbnails are made, kept and
  removed is not observable, and tests have no seam into it. Tests set
  `AQUARELA_CACHE_DIR` only so they never write into the real home folder.

### Adding images

`POST /api/projects/{pid}/images` takes a `multipart/form-data` body with one
or more parts named `files`, each holding one image file. It copies each
accepted file into the project folder and creates its row, so an image never
exists without its file. Each file is accepted or rejected on its own: one bad
file does not stop the others.

It answers `200`, even when every file was rejected, with the images it added
and the files it rejected, both in the order they were sent:

```json
{
  "added":  [{"id": "01JC…", "name": "dog.jpg", "width": 1920, "height": 1080, "status": "todo"}],
  "failed": [{"file": "notes.txt", "error": {"code": "unsupported_file", "message": "…"}}]
}
```

- Items of `added` have the shape of the image list, so the canvas can show
  them without another request. Every new image is `todo`, so the project's
  `todo` count goes up by the length of `added`.
- `file` in `failed` is the part's file name exactly as it was sent, before
  any cleaning, so the app can show the user which of their files failed. It
  is `""` when the part had no file name.
- The images added by one request get increasing `id`s in the order their
  files were sent, even within the same millisecond, so the list shows them
  in that order.
- The app sends a large drop, such as a few hundred images, as several
  requests one after another and shows progress between them. A failed
  request does not undo the earlier ones.

#### Limits

A request holds at most 100 files, and a file at most 100 MB (104,857,600
bytes). Tests lower them with `AQUARELA_MAX_UPLOAD_FILES` and
`AQUARELA_MAX_UPLOAD_BYTES`, read when the app starts. They are not meant for
users.

An image may have at most 178,956,970 pixels (width times height), so a
20,000 by 8,900 drone photo fits. The size is read from the file's header,
without decoding the pixels, so a file that claims more is rejected without
being unpacked.

#### Order of checks

The whole request is rejected, and nothing is added, by the first of these
that applies:

1. `400 invalid_host`, see [Allowed hosts](#allowed-hosts).
2. `403 invalid_origin`, see [Allowed hosts](#allowed-hosts).
3. `404 not_found` when the project does not exist.
4. `422 invalid_request` when the body is not `multipart/form-data`, has a
   part not named `files`, has no `files` part, or has more files than the
   limit.
5. `500 storage_error` when the project folder is missing or is not a folder.

Each file is then checked in order, and the first rule it breaks puts it in
`failed` with that code:

1. `file_too_large` when it is over the size limit.
2. `unsupported_file` when its name is empty after cleaning (see below), or
   it is not a readable image whose extension matches its format:
   - Formats: JPEG (`.jpg`, `.jpeg`), PNG (`.png`), WebP (`.webp`) and BMP
     (`.bmp`), with the extension in any letter case. The format is read from
     the bytes, never from the extension or the part's `Content-Type`.
   - Readable means the header gives a width and height of at least 1 pixel
     and at most the pixel limit, and the whole image decodes. An empty,
     truncated or damaged file is unsupported.
   - An animated WebP is accepted, and only its first frame is labeled.
3. `name_taken` when the cleaned name is already used, ignoring letter case,
   by an image of the project, by any file or folder in the project folder,
   or by an earlier file of the same request. This holds for every project,
   including those linked to a folder the user already had. Aquarela never
   overwrites or renames a file.
4. `storage_error` when the file cannot be written, for example because the
   disk is full.

#### Names

The image `name` is the part's file name, cleaned in this order:

1. Only the text after the last `/` or `\` is kept, so every image sits
   directly in the project folder, never in a subfolder.
2. It is converted to Unicode NFC, so the same name typed on macOS and on
   Linux is the same name.
3. `/ \ : * ? " < > |` and control characters become `-`.
4. Leading and trailing spaces and dots are removed.
5. The extension is the text after the last dot, so `scan.tar.jpg` has
   extension `jpg` and stem `scan.tar`. When the stem is longer than 100
   characters (Unicode code points), it is cut to 100 and its trailing
   spaces and dots are removed.
6. When the stem is empty, or the text before its first dot is a reserved
   Windows name (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to `COM9`, `LPT1` to
   `LPT9`) in any letter case, the stem becomes `image`.

A name with no dot after step 4, such as `""`, `.` or `photo`, has no valid
extension and is `unsupported_file`.

#### Size and orientation

The file is stored byte for byte, without being recompressed. `width` and
`height` are the size the browser shows. For a JPEG whose EXIF orientation is
5, 6, 7 or 8 (turned by 90 degrees) they are swapped from the stored pixels.
Orientations 1 to 4, missing or unreadable EXIF, and the other formats keep
the stored size. EXIF that cannot be read never rejects the file.

#### What is not observable

A file is written under a temporary name in the project folder and renamed
once complete, and its row is committed right after. When the row cannot be
saved, the file is removed and the file fails with `storage_error`. Two
requests adding the same name at once can never both succeed: one gets
`name_taken`. When the client disconnects mid-request, files already renamed
keep their rows, and nothing else is kept. Temporary names start with
`.aquarela-` and are never listed. Tests do not need to observe these steps
and have no seam into them; they are the builder's duty.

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

`message` is for people and may change. Clients act on `code`. Some codes
add a `details` object, described with the endpoint that answers them:

| Status | Code               | When                                                  |
| ------ | ------------------ | ----------------------------------------------------- |
| 400    | `invalid_host`     | The `Host` header is not a name of this machine       |
| 403    | `invalid_origin`   | A request that changes data comes from another site   |
| 404    | `not_found`        | The project, class, image or file does not exist      |
| 409    | `name_taken`       | Another project, or class in the project, has that name |
| —      | `name_taken`       | An added file has the name of an image or file of the project |
| —      | `unsupported_file` | An added file is not a supported image                |
| —      | `file_too_large`   | An added file is over 100 MB                          |
| 409    | `key_taken`        | Another class in the project uses that key            |
| 409    | `class_in_use`     | A class that some label uses cannot be deleted        |
| 409    | `version_conflict` | The annotations changed since the client read them    |
| 422    | `invalid_request`  | The body or a parameter is missing or not valid       |
| 500    | `storage_error`    | The project folder cannot be created, used or sent to the trash |

Codes with no status only appear inside `failed` when adding images, where an
added file can also fail with `storage_error`.

## Allowed hosts

The core listens on `127.0.0.1` and answers only requests whose `Host` header
is `localhost`, `127.0.0.1` or `[::1]`, with any port and in any letter case.
Any other host, or a request with no `Host` header, gets `400 invalid_host`, on
every path, the web app included. This stops a page on
another site from reading or changing local data through DNS rebinding.
Docker with `-p 8080:8080` keeps working because the browser sends `Host: localhost:8080`. Team mode will make the list
configurable.

The core sends no CORS headers, so a page on another origin cannot send the
JSON requests that change data. A browser does let any page send a
`multipart/form-data` form without asking, so the host check alone would let
another site add images. The origin check closes that:

- It applies to every `POST`, `PUT`, `PATCH` and `DELETE`, after the host
  check.
- A request with no `Origin` header passes, as scripts and tests send none.
- Otherwise the `Origin` must be exactly `http://` followed by the request's
  `Host` header, ignoring letter case. Anything else, including `https://…`,
  another port and `Origin: null`, gets `403 invalid_origin`.
- The Vite dev server on port 5173 proxies `/api` to the core without
  rewriting `Host`, so the core receives `Host: localhost:5173` and `Origin:
  http://localhost:5173`, which match. The proxy must keep `changeOrigin`
  off.
- Tests use `Host: localhost`, so the passing origin is `http://localhost`.
