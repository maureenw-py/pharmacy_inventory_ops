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

export const todayISO = () => new Date().toLocaleDateString("en-CA");

const isBlank = (value) =>
  value === null || value === undefined || String(value).trim() === "";

export const validateProductName = (value) => {
  if (isBlank(value)) return "Name is required.";
  if (value.trim().length > 80) return "Name must be 80 characters or fewer.";
  return "";
};

export const validateStrength = (value) =>
  !isBlank(value) && value.trim().length > 30
    ? "Strength must be 30 characters or fewer."
    : "";

export const validateBarcode = (value) =>
  !isBlank(value) && value.trim().length > 120
    ? "Barcode must be 120 characters or fewer."
    : "";

export const validateSku = (value) =>
  !isBlank(value) && value.trim().length > 40
    ? "SKU must be 40 characters or fewer."
    : "";

export const validatePrice = (value) => {
  if (isBlank(value)) return "Price is required.";
  const number = Number(value);
  if (Number.isNaN(number) || number < 0) return "Enter a valid price.";
  return "";
};

export const validateReorderThreshold = (value) => {
  if (isBlank(value)) return "";
  const number = Number(value);
  if (!Number.isInteger(number) || number < 0) {
    return "Enter a whole number of 0 or more.";
  }
  return "";
};

export const validateBatchCode = (value) =>
  !isBlank(value) && value.trim().length > 80
    ? "Batch code must be 80 characters or fewer."
    : "";

export const validateInitialQty = (value) => {
  if (isBlank(value)) return "Quantity is required.";
  const number = Number(value);
  if (!Number.isInteger(number) || number < 1) {
    return "Enter a whole number of 1 or more.";
  }
  return "";
};

export const validateTotalCost = (value) => {
  if (isBlank(value)) return "Total cost is required.";
  const number = Number(value);
  if (Number.isNaN(number) || number < 0.01)
    return "Total cost must be at least 0.01.";
  return "";
};

export const validateExpiryDate = (value, tracksExpiry) => {
  if (tracksExpiry && isBlank(value)) {
    return "Expiry date is required for this product.";
  }
  if (!isBlank(value) && value < todayISO()) {
    return "Expiry date cannot be in the past.";
  }
  return "";
};

export const validateImage = (file) => {
  if (!file) return "";
  if (!file.type.startsWith("image/")) return "Please choose an image file.";
  return "";
};

const stripEmpty = (errors) =>
  Object.fromEntries(Object.entries(errors).filter(([, message]) => message));

const validateBatchFields = (values, tracksExpiry) => ({
  batch_code: validateBatchCode(values.batch_code),
  initial_qty: validateInitialQty(values.initial_qty),
  total_cost: validateTotalCost(values.total_cost),
  expiry_date: validateExpiryDate(values.expiry_date, tracksExpiry),
});

export const validateBatchForm = (values, tracksExpiry) =>
  stripEmpty(validateBatchFields(values, tracksExpiry));

export const validateProductForm = (values, image) => {
  const errors = {
    name: validateProductName(values.name),
    strength: validateStrength(values.strength),
    price: validatePrice(values.price),
    barcode: validateBarcode(values.barcode),
    sku: validateSku(values.sku),
    reorder_threshold: validateReorderThreshold(values.reorder_threshold),
    image: validateImage(image),
  };

  if (values.add_batch) {
    Object.assign(errors, validateBatchFields(values, values.tracks_expiry));
  }

  return stripEmpty(errors);
};
