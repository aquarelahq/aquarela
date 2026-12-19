import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import type { LabelClass } from "../canvas/types";

export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

type RowProps = {
  cls: LabelClass;
  onRename: (name: string) => Promise<string | null>;
};

export function ClassRow({ cls, onRename }: RowProps) {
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
    <tr>
      <td><span className="swatch" style={{ background: cls.color }} role="img" aria-label={`Color of ${cls.name}, ${cls.color}`} /></td>
      <th scope="row" className="cname">
        {editing ? (
          <input ref={field} type="text" aria-label={`Name of ${cls.name}`} aria-invalid={problem !== null} value={text} autoComplete="off" onChange={(e) => { setText(e.target.value); setProblem(null); }} onKeyDown={onFieldKey} onBlur={() => void commit()} />
        ) : (
          <button type="button" className="rename" title="Rename" onClick={open}>{cls.name}</button>
        )}
        {problem && <p className="err" role="alert">{problem}</p>}
      </th>
      <td className="count">{plural(cls.shapes, "label", "labels")}</td>
    </tr>
  );
}
