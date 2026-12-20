import {
  Apple,
  Baby,
  Droplets,
  Leaf,
  Package,
  Pill,
  SprayCan,
  Stethoscope,
  Tablets,
} from "lucide-react";

export const PAGE_SIZE = 10;
export const DONUT_COLORS = ["#0f766e", "#cbd5e1"];
export const SKELETON_ROWS = Array.from(
  { length: 6 },
  (_, i) => `skeleton-${i}`
);

export const CATEGORIES = [
  { value: "prescription", label: "Prescription Medicines", pharma: true },
  { value: "otc", label: "Over-the-Counter Medicines", pharma: true },
  {
    value: "vitamins_supplements",
    label: "Vitamins & Supplements",
    pharma: false,
  },
  {
    value: "personal_care_hygiene",
    label: "Personal Care & Hygiene",
    pharma: false,
  },
  { value: "baby_mother_care", label: "Baby & Mother Care", pharma: false },
  {
    value: "medical_supplies_devices",
    label: "Medical Supplies & Devices",
    pharma: true,
  },
  { value: "food_beverages", label: "Food & Beverages", pharma: false },
  { value: "household_cleaning", label: "Household & Cleaning", pharma: false },
  { value: "other", label: "Other", pharma: false },
];

export const CATEGORY_ICONS = {
  prescription: Pill,
  otc: Tablets,
  vitamins_supplements: Leaf,
  personal_care_hygiene: Droplets,
  baby_mother_care: Baby,
  medical_supplies_devices: Stethoscope,
  food_beverages: Apple,
  household_cleaning: SprayCan,
  other: Package,
};

export const CATEGORY_MAP = Object.fromEntries(
  CATEGORIES.map((c) => [c.value, c])
);

export const SORTS = [
  { value: "name", label: "Name (A–Z)" },
  { value: "qty_asc", label: "Quantity (low to high)" },
  { value: "qty_desc", label: "Quantity (high to low)" },
  { value: "expiry", label: "Expiry date (soonest)" },
];

export const comparators = {
  name: (a, b) => a.full_name.localeCompare(b.full_name),
  qty_asc: (a, b) => a.total_qty - b.total_qty,
  qty_desc: (a, b) => b.total_qty - a.total_qty,
  expiry: (a, b) => {
    if (!a.expiry_date && !b.expiry_date) return 0;
    if (!a.expiry_date) return 1;
    if (!b.expiry_date) return -1;
    return new Date(a.expiry_date) - new Date(b.expiry_date);
  },
};
