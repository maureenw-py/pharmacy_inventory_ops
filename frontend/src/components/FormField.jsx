import { forwardRef, useState } from "react";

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

  const handleToggleKeyDown = (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      toggleVisibility();
    }
  };

  return (
    <div className={`form-group${error ? " has-error" : ""}`}>
      <label htmlFor={id}>{label}</label>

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
        {...rest}
      />

      {isPassword && (
        <i
          className={`far fa-eye${
            showPassword ? "" : " fa-eye-slash"
          } password-toggle`}
          role="button"
          tabIndex={0}
          aria-label={showPassword ? "Hide password" : "Show password"}
          onClick={toggleVisibility}
          onKeyDown={handleToggleKeyDown}
        ></i>
      )}

      <span className="error-message" id={errorId} aria-live="polite">
        {error}
      </span>
    </div>
  );
});

export default FormField;
