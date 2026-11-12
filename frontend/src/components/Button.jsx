function Button({
  children,
  type = "submit",
  disabled = false,
  loading = false,
  loadingText,
  onClick,
  id,
  className = "",
}) {
  return (
    <button
      type={type}
      id={id}
      className={className}
      disabled={disabled || loading}
      onClick={onClick}
    >
      {loading && loadingText ? loadingText : children}
    </button>
  );
}

export default Button;
