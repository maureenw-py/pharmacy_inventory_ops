export const firstMessage = (value) => {
  if (Array.isArray(value)) return firstMessage(value[0]);
  if (value && typeof value === "object")
    return firstMessage(Object.values(value)[0]);
  return value;
};

export const flattenErrors = (errors) => {
  const flat = {};
  Object.entries(errors).forEach(([key, value]) => {
    if (
      key === "batch" &&
      value &&
      typeof value === "object" &&
      !Array.isArray(value)
    ) {
      Object.entries(value).forEach(([batchKey, message]) => {
        flat[batchKey] = firstMessage(message);
      });
    } else {
      flat[key] = firstMessage(value);
    }
  });
  return flat;
};

export const parseServerErrors = (data, isFieldKey, fallbackMessage) => {
  const flat = flattenErrors(data.errors || {});
  const fieldErrors = {};
  const leftovers = [];

  Object.entries(flat).forEach(([key, message]) => {
    if (isFieldKey(key)) {
      fieldErrors[key] = message;
    } else if (message) {
      leftovers.push(message);
    }
  });

  return {
    fieldErrors,
    formError: leftovers.length
      ? leftovers.join(" ")
      : data.message || fallbackMessage,
  };
};
