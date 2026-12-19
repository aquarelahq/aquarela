import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type Ref } from "react";
import type { LabelClass } from "../canvas/types";

export const PALETTE = ["#e86a92", "#4f9dde", "#f2a93b", "#3fb68b", "#9b6ad6", "#e5533d", "#2bb3c0", "#c4b43a", "#d35fb7", "#7a8a99"];
const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9"];
const HEX = /^#?[0-9a-f]{6}$/i;

export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function useDismiss(open: boolean, close: () => void, scope: Ref<HTMLElement>) {
  useEffect(() => {
    if (!open) return;
    const away = (e: globalThis.PointerEvent) => {
      const el = typeof scope === "object" ? scope?.current : null;
      if (el && !el.contains(e.target as Node)) close();
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open, close, scope]);
}

function Swatch({ cls, onPick }: { cls: LabelClass; onPick: (color: string) => void }) {
  const [open, setOpen] = useState(false);
  const [hex, setHex] = useState("");
  const [bad, setBad] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = () => setOpen(false);
  useDismiss(open, close, wrap);

  const choose = (color: string) => {
    close();
    trigger.current?.focus();
    if (color.toLowerCase() !== cls.color.toLowerCase()) onPick(color.toLowerCase());
  };
  const submitHex = () => {
    if (!HEX.test(hex.trim())) return setBad(true);
    choose(hex.trim().startsWith("#") ? hex.trim() : `#${hex.trim()}`);
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key !== "Escape") return;
    e.stopPropagation();
    close();
    trigger.current?.focus();
  };

  return (
    <div className="swatchwrap" ref={wrap} onKeyDown={onKey}>
      <button
        ref={trigger}
        type="button"
        className="swatch"
        style={{ background: cls.color }}
        aria-label={`Color of ${cls.name}, ${cls.color}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => { setHex(cls.color); setBad(false); setOpen(!open); }}
      />
      {open && (
        <div className="popover" role="dialog" aria-label={`Color of ${cls.name}`}>
          <div className="palette">
            {PALETTE.map((c) => (
              <button key={c} type="button" className="swatch" style={{ background: c }} aria-label={c} aria-pressed={c === cls.color} onClick={() => choose(c)} />
            ))}
          </div>
          <form onSubmit={(e) => { e.preventDefault(); submitHex(); }}>
            <input type="text" aria-label="Hex color" aria-invalid={bad} spellCheck={false} autoComplete="off" value={hex} onChange={(e) => { setHex(e.target.value); setBad(false); }} />
          </form>
          {bad && <p className="err" role="alert">Use a hex color like #e86a92.</p>}
        </div>
      )}
    </div>
  );
}

type MenuProps = { cls: LabelClass; first: boolean; last: boolean; onMove: (d: number) => void; onDelete: () => void };

function RowMenu({ cls, first, last, onMove, onDelete }: MenuProps) {
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const close = () => setOpen(false);
  useDismiss(open, close, wrap);

  useEffect(() => {
    if (open) wrap.current?.querySelector<HTMLElement>('[role="menuitem"]:not(:disabled)')?.focus();
  }, [open]);

  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      close();
      trigger.current?.focus();
    }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const items = [...(wrap.current?.querySelectorAll<HTMLElement>('[role="menuitem"]:not(:disabled)') ?? [])];
      const at = items.indexOf(document.activeElement as HTMLElement);
      items[(at + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus();
    }
  };
  const run = (fn: () => void) => () => { close(); trigger.current?.focus(); fn(); };

  return (
    <div className="menuwrap" ref={wrap} onKeyDown={onKey}>
      <button ref={trigger} type="button" className="iconbtn" aria-label={`Actions for ${cls.name}`} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" /></svg>
      </button>
      {open && (
        <div className="menu" role="menu" aria-label={`Actions for ${cls.name}`}>
          <button type="button" role="menuitem" disabled={first} onClick={run(() => onMove(-1))}>Move up</button>
          <button type="button" role="menuitem" disabled={last} onClick={run(() => onMove(1))}>Move down</button>
          <button type="button" role="menuitem" className="danger" onClick={run(onDelete)}>Delete</button>
        </div>
      )}
    </div>
  );
}

type RowProps = {
  cls: LabelClass;
  all: LabelClass[];
  index: number;
  error: string | null;
  dragging: boolean;
  rowRef: (el: HTMLTableRowElement | null) => void;
  onRename: (name: string) => Promise<string | null>;
  onColor: (color: string) => void;
  onKey: (key: string | null) => void;
  onMove: (delta: number) => void;
  onDelete: () => void;
  onGrab: (e: PointerEvent) => void;
};

export function ClassRow({ cls, all, index, error, dragging, rowRef, onRename, onColor, onKey, onMove, onDelete, onGrab }: RowProps) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(cls.name);
  const [problem, setProblem] = useState<string | null>(null);
  const settled = useRef(false);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (editing) field.current?.select();
  }, [editing]);

  const open = () => { settled.current = false; setText(cls.name); setProblem(null); setEditing(true); };
  const cancel = () => { settled.current = true; setProblem(null); setEditing(false); };
  const commit = async () => {
    if (settled.current) return;
    const failure = await onRename(text);
    if (settled.current) return;
    if (failure) return setProblem(failure);
    settled.current = true;
    setEditing(false);
  };
  const onFieldKey = (e: KeyboardEvent) => {
    if (e.key === "Enter") { e.preventDefault(); void commit(); }
    if (e.key === "Escape") { e.stopPropagation(); cancel(); }
  };

  return (
    <tr ref={rowRef} className={dragging ? "lifted" : undefined}>
      <td className="grab"><span className="handle" aria-hidden="true" title="Drag to reorder" onPointerDown={onGrab}><svg viewBox="0 0 24 24" fill="currentColor"><circle cx="9" cy="6" r="1.6" /><circle cx="15" cy="6" r="1.6" /><circle cx="9" cy="12" r="1.6" /><circle cx="15" cy="12" r="1.6" /><circle cx="9" cy="18" r="1.6" /><circle cx="15" cy="18" r="1.6" /></svg></span></td>
      <td><Swatch cls={cls} onPick={onColor} /></td>
      <th scope="row" className="cname">
        {editing ? (
          <input ref={field} type="text" aria-label={`Name of ${cls.name}`} aria-invalid={problem !== null} value={text} autoComplete="off" onChange={(e) => { setText(e.target.value); setProblem(null); }} onKeyDown={onFieldKey} onBlur={() => void commit()} />
        ) : (
          <button type="button" className="rename" title="Rename" onClick={open}>{cls.name}</button>
        )}
        {(problem ?? error) && <p className="err" role="alert">{problem ?? error}</p>}
      </th>
      <td>
        <select aria-label={`Hotkey of ${cls.name}`} value={cls.key} onChange={(e) => onKey(e.target.value || null)}>
          <option value="">None</option>
          {KEYS.map((k) => {
            const owner = all.find((c) => c.key === k && c.id !== cls.id);
            return <option key={k} value={k} disabled={owner !== undefined}>{owner ? `${k} (${owner.name})` : k}</option>;
          })}
        </select>
      </td>
      <td className="count">{plural(cls.shapes, "label", "labels")}</td>
      <td className="more"><RowMenu cls={cls} first={index === 0} last={index === all.length - 1} onMove={onMove} onDelete={onDelete} /></td>
    </tr>
  );
}
