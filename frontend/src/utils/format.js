export const currency = new Intl.NumberFormat("en-NG", {
  style: "currency",
  currency: "NGN",
  maximumFractionDigits: 2,
});

export const formatDate = (value) =>
  value
    ? new Date(value).toLocaleDateString("en-GB", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      })
    : "—";

export const naira = new Intl.NumberFormat("en-NG", {
  style: "currency",
  currency: "NGN",
  minimumFractionDigits: 0,
});

export const formatNaira = (value) => naira.format(Number(value));

export const formatDateTick = (iso, range) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(
    "en-GB",
    range === "Monthly"
      ? { month: "short", year: "2-digit" }
      : { day: "numeric", month: "short" }
  );
