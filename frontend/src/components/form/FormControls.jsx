import { FOCUS_RING } from "../../config/styles";

export const CONTROL_CLASSES =
  "min-h-9 w-full rounded-lg border-2 bg-white px-2 mt-1 mb-1";

export function SelectField({ id, label, value, onChange, options, error }) {
  const errorId = `${id}-error`;
  return (
    <div className="grid m-0">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      <select
        id={id}
        name={id}
        value={value}
        onChange={onChange}
        aria-describedby={errorId}
        aria-invalid={error ? "true" : "false"}
        className={`${CONTROL_CLASSES} ${
          error ? "border-[#991b1b]" : "border-[#5b7a7e]"
        } ${FOCUS_RING}`}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <span
        className="min-h-5 mb-1 text-[0.875rem] font-semibold text-[#991b1b]"
        id={errorId}
        aria-live="polite"
      >
        {error}
      </span>
    </div>
  );
}

export function CheckboxField({
  id,
  label,
  checked,
  onChange,
  disabled = false,
}) {
  return (
    <label
      htmlFor={id}
      className={`mb-2 flex items-center gap-2 font-semibold ${
        disabled ? "opacity-60" : "cursor-pointer"
      }`}
    >
      <input
        id={id}
        name={id}
        type="checkbox"
        checked={checked}
        onChange={onChange}
        disabled={disabled}
        className={`h-4 w-4 accent-[#0b5f58] ${FOCUS_RING}`}
      />
      {label}
    </label>
  );
}
