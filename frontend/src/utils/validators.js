export const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const MIN_PASSWORD_LENGTH = 8;

export const OTP_LENGTH = 6;

export const validateName = (value) =>
  value.trim() === "" ? "Name is required" : "";

export const validateEmail = (value) => {
  if (value.trim() === "") return "Email address is required";
  if (!EMAIL_REGEX.test(value)) return "Please enter a valid email address.";
  return "";
};

// Pass { checkLength: false } for login (only checks that it's not empty)
export const validatePassword = (value, { checkLength = true } = {}) => {
  if (value === "") return "Password is required";
  if (checkLength && value.length < MIN_PASSWORD_LENGTH)
    return `Password must be at least ${MIN_PASSWORD_LENGTH} characters long.`;
  return "";
};

export const validateConfirmPassword = (value, password) => {
  if (value === "") return "Confirm password is required";
  if (value !== password) return "Passwords do not match.";
  return "";
};

export function validateField(field, value, allValues = {}, options = {}) {
  switch (field) {
    case "name":
      return validateName(value);
    case "email":
      return validateEmail(value);
    case "password":
      return validatePassword(value, options);
    case "password2":
      return validateConfirmPassword(value, allValues.password);
    default:
      return "";
  }
}

export const validateOtp = (value) =>
  value.length !== OTP_LENGTH || !/^\d+$/.test(value)
    ? "Please enter a six-digit code."
    : "";

// Validates every field in fieldOrder.
// Returns all errors plus the first invalid field (for focusing).
export function validateForm(fieldOrder, values, options = {}) {
  const errors = {};
  fieldOrder.forEach((field) => {
    errors[field] = validateField(field, values[field], values, options);
  });
  const firstInvalid = fieldOrder.find((field) => errors[field] !== "");
  return { errors, firstInvalid };
}
