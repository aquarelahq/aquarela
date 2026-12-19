import { useEffect, useRef } from "react";
import { plural } from "./ClassRow";

type Props = { name: string; shapes: number; images: number; busy: boolean; error: string | null; onCancel: () => void; onConfirm: () => void };

export function DeleteDialog({ name, shapes, images, busy, error, onCancel, onConfirm }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const d = dialog.current;
    if (!d) return;
    if (!d.open) d.showModal();
    return () => d.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="modal"
      aria-labelledby="dc-title"
      aria-describedby="dc-body"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onCancel();
      }}
    >
      <div className="dialogbody">
        <h2 id="dc-title">Delete "{name}"?</h2>
        <p id="dc-body">
          {plural(shapes, "label", "labels")} in {plural(images, "image", "images")} {shapes === 1 ? "uses" : "use"} this class. Deleting it also deletes {shapes === 1 ? "that label" : "those labels"}. This cannot be undone.
        </p>
        {error && <p className="err" role="alert">{error}</p>}
        <div className="actions">
          <button type="button" className="btn" onClick={onCancel} disabled={busy}>Cancel</button>
          <button type="button" className="btn danger" onClick={onConfirm} disabled={busy}>Delete class and labels</button>
        </div>
      </div>
    </dialog>
  );
}
