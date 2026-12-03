import {
  Fragment,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useNavigate } from "react-router-dom";
import { PieChart, Pie } from "recharts";
import Sidebar from "../components/Sidebar";
import Header from "../components/Header";
import AxiosInstance from "../api/api";
import { API_URLS } from "../config/urls";
import Title from "../components/Title";
import { STAT_CARD } from "../config/styles";

const REACT_ROUTE_ADD_PRODUCT = "REACT_ROUTE";
const REACT_ROUTE_VIEW_PRODUCT = (id) => "REACT_ROUTE";
const REACT_ROUTE_EDIT_PRODUCT = (id) => "REACT_ROUTE";
const API_URL_DELETE_PRODUCT = (id) => "API_URL";
const API_URL_BULK_DELETE = "API_URL";
const API_URL_BULK_CATEGORY = "API_URL";
const API_URL_IMPORT = "API_URL";
const UPDATED_AT_FIELD = "enter updated-at field name here";

const PAGE_SIZE = 10;
const DONUT_COLORS = ["#0f766e", "#cbd5e1"];

const CATEGORIES = [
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

const CATEGORY_MAP = Object.fromEntries(CATEGORIES.map((c) => [c.value, c]));

const SORTS = [
  { value: "name", label: "Name (A–Z)" },
  { value: "qty_asc", label: "Quantity (low to high)" },
  { value: "qty_desc", label: "Quantity (high to low)" },
  { value: "expiry", label: "Expiry date (soonest)" },
  { value: "updated", label: "Recently updated" },
];

const comparators = {
  name: (a, b) => a.full_name.localeCompare(b.full_name),
  qty_asc: (a, b) => a.total_qty - b.total_qty,
  qty_desc: (a, b) => b.total_qty - a.total_qty,
  expiry: (a, b) => {
    if (!a.expiry_date && !b.expiry_date) return 0;
    if (!a.expiry_date) return 1;
    if (!b.expiry_date) return -1;
    return new Date(a.expiry_date) - new Date(b.expiry_date);
  },
  updated: (a, b) =>
    new Date(b[UPDATED_AT_FIELD] ?? 0) - new Date(a[UPDATED_AT_FIELD] ?? 0),
};

const currency = new Intl.NumberFormat("en-NG", {
  style: "currency",
  currency: "NGN",
  maximumFractionDigits: 2,
});

const formatDate = (value) =>
  value
    ? new Date(value).toLocaleDateString("en-GB", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      })
    : "—";

const isPharma = (product) => CATEGORY_MAP[product.category]?.pharma ?? false;

const csvEscape = (value) => {
  const s = value === null || value === undefined ? "" : String(value);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

const exportCsv = (rows) => {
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

const btnPrimary =
  "rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50";
const btnSecondary =
  "rounded-lg border-2 border-[#c5d6d8]-300 bg-white px-4 py-2 text-sm font-medium text-[#41585c]-700 hover:bg-slate-50 disabled:opacity-50";
const inputCls =
  "w-full rounded-lg border-2 border-[#c5d6d8] bg-white px-3 py-2 text-sm text-[#41585c]-900 focus:border-teal-700 focus:outline-none";

const Donut = ({ pharma, other }) => {
  const empty = pharma + other === 0;
  const data = [
    { name: "Pharmaceutical", value: pharma },
    { name: "Non-pharmaceutical", value: other },
  ];
  return (
    <PieChart width={72} height={72}>
      <Pie
        data={
          empty
            ? [{ name: "None", value: 1, fill: "#e2e8f0" }]
            : data.map((d, i) => ({ ...d, fill: DONUT_COLORS[i] }))
        }
        dataKey="value"
        innerRadius={22}
        outerRadius={34}
        startAngle={90}
        endAngle={-270}
        stroke="none"
        isAnimationActive={false}
      />
    </PieChart>
  );
  justify - between;
};

const StatCard = ({ label, value, pharmaText, otherText, pharma, other }) => (
  <div className={`justify-between ${STAT_CARD}`}>
    <div>
      <p className="text-sm text-[#41585c]">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-[#41585c]-900">{value}</p>
      <div className="mt-2 space-y-0.5 text-xs text-[#41585c]-500">
        <p>
          <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-teal-700" />
          Pharmaceutical: {pharmaText}
        </p>
        <p>
          <span className="mr-1.5 inline-block h-2 w-2 rounded-full bg-slate-300" />
          Non-pharmaceutical: {otherText}
        </p>
      </div>
    </div>
    <Donut pharma={pharma} other={other} />
  </div>
);

const ConfirmModal = ({
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
  busy,
}) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
    <div className="w-full max-w-sm rounded-xl bg-white p-6 shadow-xl">
      <h3 className="text-lg font-semibold text-[#41585c]-900">{title}</h3>
      <p className="mt-2 text-sm text-[#41585c]-600">{message}</p>
      <div className="mt-6 flex justify-end gap-3">
        <button onClick={onCancel} disabled={busy} className={btnSecondary}>
          Cancel
        </button>
        <button
          onClick={onConfirm}
          disabled={busy}
          className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
        >
          {busy ? "Working..." : confirmLabel}
        </button>
      </div>
    </div>
  </div>
);

const Inventory = () => {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [priceMin, setPriceMin] = useState(null);
  const [priceMax, setPriceMax] = useState(null);
  const [sort, setSort] = useState("name");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState(new Set());
  const [expanded, setExpanded] = useState(new Set());
  const [confirm, setConfirm] = useState(null);
  const [busy, setBusy] = useState(false);
  const [bulkCategory, setBulkCategory] = useState("");
  const [notice, setNotice] = useState(null);

  const fetchInventory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await AxiosInstance.get(API_URLS.INVENTORY_LIST);
      const data = Array.isArray(response.data)
        ? response.data
        : response.data?.results ?? [];
      setProducts(data);
    } catch {
      setError("Could not load inventory. Please try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchInventory();
  }, [fetchInventory]);

  const maxPrice = useMemo(
    () =>
      Math.ceil(
        products.reduce((m, p) => Math.max(m, Number(p.price) || 0), 0)
      ),
    [products]
  );

  const minSel = priceMin ?? 0;
  const maxSel = priceMax ?? maxPrice;
  const priceFiltered = minSel > 0 || maxSel < maxPrice;
  const hasFilters = Boolean(search || category || priceFiltered);

  const stats = useMemo(() => {
    let pharmaCount = 0;
    let otherCount = 0;
    let pharmaValue = 0;
    let otherValue = 0;
    products.forEach((p) => {
      const value = (Number(p.price) || 0) * (p.total_qty || 0);
      if (isPharma(p)) {
        pharmaCount += 1;
        pharmaValue += value;
      } else {
        otherCount += 1;
        otherValue += value;
      }
    });
    return { pharmaCount, otherCount, pharmaValue, otherValue };
  }, [products]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products
      .filter((p) => {
        if (
          q &&
          !(
            p.full_name?.toLowerCase().includes(q) ||
            p.sku?.toLowerCase().includes(q)
          )
        ) {
          return false;
        }
        if (category && p.category !== category) return false;
        const price = Number(p.price);
        if (price < minSel || price > maxSel) return false;
        return true;
      })
      .sort(comparators[sort]);
  }, [products, search, category, minSel, maxSel, sort]);

  useEffect(() => {
    setPage(1);
  }, [search, category, priceMin, priceMax, sort]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRows = filtered.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE
  );
  const rangeStart =
    filtered.length === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
  const rangeEnd = Math.min(currentPage * PAGE_SIZE, filtered.length);
  const allPageSelected =
    pageRows.length > 0 && pageRows.every((p) => selected.has(p.id));

  const clearFilters = () => {
    setSearch("");
    setCategory("");
    setPriceMin(null);
    setPriceMax(null);
  };

  const toggleRow = (id) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const toggleAllOnPage = () =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (allPageSelected) pageRows.forEach((p) => next.delete(p.id));
      else pageRows.forEach((p) => next.add(p.id));
      return next;
    });

  const toggleExpanded = (id) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const removeFromState = (ids) => {
    const idSet = new Set(ids);
    setProducts((prev) => prev.filter((p) => !idSet.has(p.id)));
    setSelected((prev) => {
      const next = new Set(prev);
      ids.forEach((id) => next.delete(id));
      return next;
    });
  };

  const handleDelete = async () => {
    setBusy(true);
    try {
      if (confirm.type === "single") {
        await AxiosInstance.delete(API_URL_DELETE_PRODUCT(confirm.product.id));
        removeFromState([confirm.product.id]);
        setNotice({ type: "success", text: "Product deleted." });
      } else {
        const ids = [...selected];
        await AxiosInstance.post(API_URL_BULK_DELETE, { ids });
        removeFromState(ids);
        setNotice({
          type: "success",
          text: `Deleted ${ids.length} product(s).`,
        });
      }
    } catch {
      setNotice({ type: "error", text: "Delete failed. Please try again." });
    } finally {
      setConfirm(null);
      setBusy(false);
    }
  };

  const handleBulkCategory = async () => {
    if (!bulkCategory) return;
    setBusy(true);
    try {
      const ids = [...selected];
      await AxiosInstance.post(API_URL_BULK_CATEGORY, {
        ids,
        category: bulkCategory,
      });
      const label = CATEGORY_MAP[bulkCategory].label;
      setProducts((prev) =>
        prev.map((p) =>
          selected.has(p.id)
            ? { ...p, category: bulkCategory, category_display: label }
            : p
        )
      );
      setSelected(new Set());
      setBulkCategory("");
      setNotice({
        type: "success",
        text: `Updated category for ${ids.length} product(s).`,
      });
    } catch {
      setNotice({
        type: "error",
        text: "Category update failed. Please try again.",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleImport = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    setBusy(true);
    try {
      await AxiosInstance.post(API_URL_IMPORT, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setNotice({ type: "success", text: "Import complete." });
      await fetchInventory();
    } catch {
      setNotice({
        type: "error",
        text: "Import failed. Check your CSV and try again.",
      });
    } finally {
      setBusy(false);
    }
  };

  const renderBody = () => {
    if (loading) {
      return (
        <div className="space-y-3 p-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-10 animate-pulse rounded bg-slate-100" />
          ))}
        </div>
      );
    }

    if (error) {
      return (
        <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
          <p className="text-sm text-[#41585c]-600">{error}</p>
          <button onClick={fetchInventory} className={btnSecondary}>
            Retry
          </button>
        </div>
      );
    }

    if (products.length === 0) {
      return (
        <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
          <p className="text-base font-medium text-[#41585c]-900">
            No products yet
          </p>
          <p className="text-sm text-[#41585c]-500">
            Add your first one to get started.
          </p>
          <button
            onClick={() => navigate(REACT_ROUTE_ADD_PRODUCT)}
            className={btnPrimary}
          >
            Add Product
          </button>
        </div>
      );
    }

    if (filtered.length === 0) {
      return (
        <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
          <p className="text-base font-medium text-[#41585c]-900">
            No matching products
          </p>
          <p className="text-sm text-[#41585c]-500">
            Try a different search or adjust your filters.
          </p>
          <button onClick={clearFilters} className={btnSecondary}>
            Clear filters
          </button>
        </div>
      );
    }

    return (
      <div className="overflow-x-auto">
        <table className="w-full min-w-[960px] text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-[#41585c]-500">
            <tr>
              <th className="w-10 px-4 py-3">
                <input
                  type="checkbox"
                  checked={allPageSelected}
                  onChange={toggleAllOnPage}
                  aria-label="Select all products on this page"
                  className="h-4 w-4 accent-teal-700"
                />
              </th>
              <th className="px-4 py-3">Product</th>
              <th className="px-4 py-3">Batch</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3 text-right">Quantity</th>
              <th className="px-4 py-3 text-right">Unit price</th>
              <th className="px-4 py-3 text-right">Reorder level</th>
              <th className="px-4 py-3">Expiry</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {pageRows.map((p) => {
              const hasBatches = p.batches?.length > 0;
              const isOpen = expanded.has(p.id);
              return (
                <Fragment key={p.id}>
                  <tr
                    className={
                      selected.has(p.id) ? "bg-teal-50" : "hover:bg-slate-50"
                    }
                  >
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selected.has(p.id)}
                        onChange={() => toggleRow(p.id)}
                        aria-label={`Select ${p.full_name}`}
                        className="h-4 w-4 accent-teal-700"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#41585c]-900">
                        {p.full_name}
                      </p>
                      <p className="text-xs text-[#41585c]-500">{p.sku}</p>
                    </td>
                    <td className="px-4 py-3 text-[#41585c]-700">
                      {p.batch_code ? (
                        p.batch_code
                      ) : hasBatches ? (
                        <button
                          onClick={() => toggleExpanded(p.id)}
                          className="text-teal-700 hover:underline"
                        >
                          {p.batch_count} batches {isOpen ? "▲" : "▼"}
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-3 text-[#41585c]-700">
                      {p.category_display}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className="font-medium text-[#41585c]-900">
                        {p.total_qty}
                      </span>
                      {p.is_low_stock && (
                        <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                          Low
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right text-[#41585c]-700">
                      {currency.format(Number(p.price) || 0)}
                    </td>
                    <td className="px-4 py-3 text-right text-[#41585c]-700">
                      {p.reorder_threshold}
                    </td>
                    <td className="px-4 py-3 text-[#41585c]-700">
                      {formatDate(p.expiry_date)}
                      {p.expiring_soon && (
                        <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700">
                          Soon
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-3 text-sm">
                        <button
                          onClick={() =>
                            navigate(REACT_ROUTE_VIEW_PRODUCT(p.id))
                          }
                          className="text-[#41585c]-600 hover:text-teal-700"
                        >
                          View
                        </button>
                        <button
                          onClick={() =>
                            navigate(REACT_ROUTE_EDIT_PRODUCT(p.id))
                          }
                          className="text-[#41585c]-600 hover:text-teal-700"
                        >
                          Edit
                        </button>
                        <button
                          onClick={() =>
                            setConfirm({ type: "single", product: p })
                          }
                          className="text-red-600 hover:text-red-700"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                  {isOpen && hasBatches && (
                    <tr className="bg-slate-50">
                      <td colSpan={9} className="px-10 py-3">
                        <table className="w-full max-w-xl text-xs">
                          <thead className="text-[#41585c]-500">
                            <tr>
                              <th className="py-1 text-left font-medium">
                                Batch
                              </th>
                              <th className="py-1 text-right font-medium">
                                Qty
                              </th>
                              <th className="py-1 pl-6 text-left font-medium">
                                Expiry
                              </th>
                            </tr>
                          </thead>
                          <tbody className="text-[#41585c]-700">
                            {p.batches.map((b) => (
                              <tr key={b.batch_code}>
                                <td className="py-1">{b.batch_code}</td>
                                <td className="py-1 text-right">
                                  {b.current_qty}
                                </td>
                                <td className="py-1 pl-6">
                                  {formatDate(b.expiry_date)}
                                  {b.expiring_soon && (
                                    <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 font-medium text-red-700">
                                      Soon
                                    </span>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    );
  };

  const showPagination = !loading && !error && filtered.length > 0;

  return (
    <div className="grid min-h-[calc(100vh)] w-full grid-cols-[12rem_1fr] grid-rows-[auto_1fr] overflow-hidden bg-[#f3f8f8] leading-normal wrap-anywhere text-[#0f2a2e]">
      <Header />
      <Sidebar current="Inventory" />
      <main className="flex-1 space-y-6 p-6">
        <div className="flex items-center justify-between">
          <Title message="Inventory" />
          <button
            onClick={() => navigate(REACT_ROUTE_ADD_PRODUCT)}
            className={btnPrimary}
          >
            Add Product
          </button>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <StatCard
            label="Total products"
            value={products.length}
            pharmaText={stats.pharmaCount}
            otherText={stats.otherCount}
            pharma={stats.pharmaCount}
            other={stats.otherCount}
          />
          <StatCard
            label="Total value of products"
            value={currency.format(stats.pharmaValue + stats.otherValue)}
            pharmaText={currency.format(stats.pharmaValue)}
            otherText={currency.format(stats.otherValue)}
            pharma={stats.pharmaValue}
            other={stats.otherValue}
          />
        </div>

        {notice && (
          <div
            className={`flex items-center justify-between rounded-lg px-4 py-3 text-sm ${
              notice.type === "success"
                ? "bg-teal-50 text-teal-800"
                : "bg-red-50 text-red-700"
            }`}
          >
            <span>{notice.text}</span>
            <button onClick={() => setNotice(null)} aria-label="Dismiss">
              ✕
            </button>
          </div>
        )}

        <div className="rounded-xl border-2 border-[#c5d6d8]-200 bg-white p-4">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name or SKU"
              className={inputCls}
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className={inputCls}
            >
              <option value="">All categories</option>
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className={inputCls}
            >
              {SORTS.map((s) => (
                <option key={s.value} value={s.value}>
                  Sort: {s.label}
                </option>
              ))}
            </select>
            <div>
              <div className="flex justify-between text-xs text-[#41585c]-500">
                <span>Price range</span>
                <span>
                  {currency.format(minSel)} – {currency.format(maxSel)}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={maxPrice}
                step={1}
                value={minSel}
                disabled={maxPrice === 0}
                onChange={(e) =>
                  setPriceMin(Math.min(Number(e.target.value), maxSel))
                }
                aria-label="Minimum price"
                className="w-full accent-teal-700"
              />
              <input
                type="range"
                min={0}
                max={maxPrice}
                step={1}
                value={maxSel}
                disabled={maxPrice === 0}
                onChange={(e) =>
                  setPriceMax(Math.max(Number(e.target.value), minSel))
                }
                aria-label="Maximum price"
                className="w-full accent-teal-700"
              />
            </div>
          </div>
          <div className="mt-3 flex justify-end">
            <button
              onClick={clearFilters}
              disabled={!hasFilters}
              className={btnSecondary}
            >
              Clear filters
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            {selected.size > 0 && (
              <>
                <span className="text-sm font-medium text-[#41585c]-700">
                  {selected.size} selected
                </span>
                <select
                  value={bulkCategory}
                  onChange={(e) => setBulkCategory(e.target.value)}
                  className="rounded-lg border-2 border-[#c5d6d8]-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Change category to...</option>
                  {CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
                <button
                  onClick={handleBulkCategory}
                  disabled={!bulkCategory || busy}
                  className={btnSecondary}
                >
                  Apply
                </button>
                <button
                  onClick={() => setConfirm({ type: "bulk" })}
                  disabled={busy}
                  className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
                >
                  Delete selected
                </button>
                <button
                  onClick={() => setSelected(new Set())}
                  className="text-sm text-[#41585c]-500 hover:text-[#41585c]-700"
                >
                  Clear selection
                </button>
              </>
            )}
          </div>
          <div className="flex items-center gap-3">
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              onChange={handleImport}
              className="hidden"
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={busy}
              className={btnSecondary}
            >
              Import CSV
            </button>
            <button
              onClick={() => exportCsv(filtered)}
              disabled={filtered.length === 0}
              className={btnSecondary}
            >
              Export CSV
            </button>
          </div>
        </div>

        <div className="overflow-hidden rounded-xl border-2 border-[#c5d6d8]-200 bg-white">
          {renderBody()}
          {showPagination && (
            <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-sm text-[#41585c]-600">
              <span>
                Showing {rangeStart}–{rangeEnd} of {filtered.length}
              </span>
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setPage(currentPage - 1)}
                  disabled={currentPage === 1}
                  className={btnSecondary}
                >
                  Previous
                </button>
                <span>
                  Page {currentPage} of {totalPages}
                </span>
                <button
                  onClick={() => setPage(currentPage + 1)}
                  disabled={currentPage === totalPages}
                  className={btnSecondary}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      </main>

      {confirm && (
        <ConfirmModal
          title={
            confirm.type === "single"
              ? "Delete product"
              : "Delete selected products"
          }
          message={
            confirm.type === "single"
              ? `Delete "${confirm.product.full_name}"? It will be removed from inventory.`
              : `Delete ${selected.size} selected product(s)? They will be removed from inventory.`
          }
          confirmLabel="Delete"
          onConfirm={handleDelete}
          onCancel={() => setConfirm(null)}
          busy={busy}
        />
      )}
    </div>
  );
};

export default Inventory;
