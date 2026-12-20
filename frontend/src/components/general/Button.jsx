import { BTN_BASE, BTN_VARIANTS } from "../../config/styles";

function Button({
  children,
  variant = "solid",
  type = "submit",
  disabled = false,
  loading = false,
  loadingText,
  onClick,
  id,
  fullWidth = false,
  className = "",
  ...props
}) {
  return (
    <button
      type={type}
      id={id}
      className={`${BTN_BASE} ${BTN_VARIANTS[variant]} ${
        fullWidth ? "w-full" : ""
      } disabled:cursor-not-allowed disabled:opacity-60 ${className}`}
      disabled={disabled || loading}
      onClick={onClick}
      {...props}
    >
      {loading && loadingText ? loadingText : children}
    </button>
  );
}

export default Button;
