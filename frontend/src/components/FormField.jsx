import { forwardRef, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { FOCUS_RING } from "../config/styles";

const FormField = forwardRef(function FormField(
  {
    id,
    label,
    type = "text",
    name,
    value,
    onChange,
    onBlur,
    error = "",
    placeholder,
    autoComplete,
    required = false,
    minLength,
    ...rest
  },
  ref
) {
  const [showPassword, setShowPassword] = useState(false);

  const isPassword = type === "password";
  const inputType = isPassword && showPassword ? "text" : type;
  const errorId = `${id}-error`;

  const toggleVisibility = () => setShowPassword((prev) => !prev);

  const ToggleIcon = showPassword ? Eye : EyeOff;

  return (
    <div className="grid m-0">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>

      <div className="relative">
        <input
          ref={ref}
          type={inputType}
          id={id}
          name={name || id}
          value={value}
          onChange={onChange}
          onBlur={onBlur}
          placeholder={placeholder}
          autoComplete={autoComplete}
          required={required}
          minLength={minLength}
          aria-describedby={errorId}
          aria-invalid={error ? "true" : "false"}
          className={`min-h-9 w-full rounded-lg border-2 bg-white px-2 mt-1 mb-1 placeholder:text-[#6b7280] ${
            isPassword ? "pr-12" : ""
          } ${error ? "border-[#991b1b]" : "border-[#5b7a7e]"} ${FOCUS_RING}`}
          {...rest}
        />

        {isPassword && (
          <button
            type="button"
            aria-label={showPassword ? "Hide password" : "Show password"}
            onClick={toggleVisibility}
            className={`absolute inset-y-0 right-0 grid w-11 cursor-pointer place-items-center rounded-r-lg border-0 bg-transparent p-0 text-[#41585c] hover:text-[#0b5f58] ${FOCUS_RING}`}
          >
            <ToggleIcon aria-hidden="true" focusable="false" size={20} />
          </button>
        )}
      </div>

      <span
        className="min-h-5 mb-1 text-[0.875rem] font-semibold text-[#991b1b]"
        id={errorId}
        aria-live="polite"
      >
        {error}
      </span>
    </div>
  );
});

export default FormField;
