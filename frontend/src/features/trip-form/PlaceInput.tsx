import { MapPin, Loader2 } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { useGeocode } from "../../api/hooks";
import type { LocationInput, Place } from "../../api/types";

interface PlaceInputProps {
  label: string;
  placeholder: string;
  value: LocationInput | null;
  onChange: (place: LocationInput | null) => void;
  error?: string;
}

export function PlaceInput({ label, placeholder, value, onChange, error }: PlaceInputProps) {
  const inputId = useId();
  const [text, setText] = useState(value?.label ?? "");
  const [debounced, setDebounced] = useState("");
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setText(value?.label ?? "");
  }, [value?.label]);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(text), 250);
    return () => window.clearTimeout(timer);
  }, [text]);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const query = useGeocode(debounced, open && debounced.trim().length >= 3);

  function selectPlace(p: Place) {
    setText(p.label);
    onChange({ label: p.label, lat: p.lat, lon: p.lon });
    setOpen(false);
  }

  return (
    <div ref={containerRef} className="relative">
      <label htmlFor={inputId} className="mb-1 block text-xs font-semibold text-slate-700">
        {label}
      </label>
      <div className="relative">
        <MapPin
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
          aria-hidden="true"
        />
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          value={text}
          placeholder={placeholder}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            const next = e.target.value;
            setText(next);
            setOpen(true);
            if (value && next !== value.label) {
              onChange(null);
            }
          }}
          className={`w-full rounded-lg border bg-white py-2 pl-9 pr-8 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 ${
            error
              ? "border-red-400 focus:border-red-500 focus:ring-red-200"
              : "border-slate-300 focus:border-blue-500 focus:ring-blue-200"
          }`}
        />
        {query.isFetching && (
          <Loader2 className="absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 animate-spin text-slate-400" />
        )}
      </div>

      {open && text.trim().length >= 3 && (
        <ul
          role="listbox"
          className="absolute z-30 mt-1 max-h-52 w-full overflow-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg"
        >
          {query.isFetching || text.trim() !== debounced.trim() ? (
            <li className="flex items-center gap-2 px-3 py-2.5 text-xs text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" aria-hidden="true" />
              Searching locations...
            </li>
          ) : query.data && query.data.length > 0 ? (
            query.data.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={value?.label === p.label}
                  onClick={() => selectPlace(p)}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-slate-700 hover:bg-blue-50 hover:text-blue-900"
                >
                  <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                  <span className="truncate">{p.label}</span>
                </button>
              </li>
            ))
          ) : (
            <li className="px-3 py-2 text-xs text-slate-500">
              No matching US locations found.
            </li>
          )}
        </ul>
      )}

      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}
