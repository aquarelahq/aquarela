import { useEffect, useId, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import type { LabelClass } from "./types";

export type Choice = { kind: "existing"; id: string } | { kind: "new"; name: string };

type Option = { key: string; choice: Choice; label: string; color: string | null; hotkey: string };

type Props = {
  classes: LabelClass[];
  initial: string;
  style: CSSProperties;
  busy: boolean;
  focus: boolean;
  onChoose: (choice: Choice) => void;
  onCancel: () => void;
};

const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

export function ClassPicker({ classes, initial, style, busy, focus, onChoose, onCancel }: Props) {
  const preset = classes.find((c) => c.id === initial)?.name ?? "";
  const [text, setText] = useState(preset);
  const [touched, setTouched] = useState(false);
  const [active, setActive] = useState<number | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!focus) return;
    input.current?.focus();
    input.current?.select();
  }, [focus]);

  const name = text.trim();
  const options = useMemo(() => {
    const shown = touched && name ? classes.filter((c) => c.name.toLowerCase().includes(name.toLowerCase())) : classes;
    const ordered = [...shown].sort((a, b) => Number(same(b.name, name)) - Number(same(a.name, name)));
    const list: Option[] = ordered.map((c) => ({
      key: c.id,
      choice: { kind: "existing", id: c.id },
      label: c.name,
      color: c.color,
      hotkey: c.key,
    }));
    if (touched && name && !classes.some((c) => same(c.name, name))) {
      list.push({ key: "new", choice: { kind: "new", name }, label: `Create "${name}"`, color: null, hotkey: "" });
    }
    return list;
  }, [classes, name, touched]);

  const fallback = touched ? 0 : Math.max(0, options.findIndex((o) => o.key === initial));
  const at = Math.min(active ?? fallback, Math.max(0, options.length - 1));

  const change = (value: string) => {
    setText(value);
    setTouched(true);
    setActive(null);
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    e.stopPropagation();
    if (e.key === "Escape") {
      e.preventDefault();
      onCancel();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const pick = options[at];
      if (busy || !pick) return;
      onChoose(pick.choice);
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((at + step + options.length) % Math.max(1, options.length));
    }
  };

  return (
    <div className="picker" style={style} onMouseDown={(e) => e.stopPropagation()}>
      <input
        ref={input}
        type="text"
        role="combobox"
        aria-label="Class"
        aria-expanded="true"
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={options[at] ? `${listId}-${at}` : undefined}
        placeholder="Type a class name"
        autoComplete="off"
        spellCheck={false}
        value={text}
        disabled={busy}
        onChange={(e) => change(e.target.value)}
        onKeyDown={onKey}
      />
      {options.length > 0 && (
        <ul id={listId} role="listbox" aria-label="Classes">
          {options.map((o, i) => (
            <li
              key={o.key}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === at}
              className={i === at ? "on" : undefined}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(i)}
              onClick={() => !busy && onChoose(o.choice)}
            >
              {o.color ? <span className="dot" style={{ background: o.color }} /> : <span className="plus" aria-hidden="true">+</span>}
              <span className="nm">{o.label}</span>
              {o.hotkey && <kbd>{o.hotkey}</kbd>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
