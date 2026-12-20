import { CATEGORY_MAP } from "./constants";

export const isPharma = (product) =>
  CATEGORY_MAP[product.category]?.pharma ?? false;

export const csvEscape = (value) => {
  const s = value === null || value === undefined ? "" : String(value);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

export const exportCsv = (rows) => {
  const header = [
    "Name",
    "SKU",
    "Batch Number",
    "Category",
    "Quantity",
    "Unit Price",
    "Reorder Level",
    "Expiry Date",
  ];
  const lines = rows.map((p) => [
    p.full_name,
    p.sku,
    p.batch_code ?? (p.batch_count > 1 ? `${p.batch_count} batches` : ""),
    p.category_display,
    p.total_qty,
    p.price,
    p.reorder_threshold,
    p.expiry_date ?? "",
  ]);
  const csv = [header, ...lines]
    .map((row) => row.map(csvEscape).join(","))
    .join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "inventory.csv";
  link.click();
  URL.revokeObjectURL(url);
};
