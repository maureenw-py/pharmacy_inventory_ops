export const RANGES = ["Daily", "Weekly", "Monthly"];

export const CARD_TARGETS = {
  lowStock: "restock",
  exp_soon: "exp_soon",
  expired: "expired",
};

export const compactNumber = new Intl.NumberFormat("en-NG", {
  notation: "compact",
  maximumFractionDigits: 1,
});
