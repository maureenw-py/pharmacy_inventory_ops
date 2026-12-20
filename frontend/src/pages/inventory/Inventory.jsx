import {
  Fragment,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useReducer,
} from "react";

import { Package } from "lucide-react";
import ConfirmModal from "../../components/general/ConfirmModal";

import { btnPrimary, btnSecondary, inputCls } from "./lib/styles";
import { isPharma, exportCsv } from "./lib/helpers";
import {
  comparators,
  PAGE_SIZE,
  CATEGORY_MAP,
  CATEGORY_ICONS,
  DONUT_COLORS,
  SORTS,
  SKELETON_ROWS,
  CATEGORIES,
} from "./lib/constants";

import { currency, formatDate } from "../../utils/format";
import { PieChart, Pie } from "recharts";

import AxiosInstance from "../../api/api";
import { API_URLS } from "../../config/urls";

import { STAT_CARD } from "../../config/styles";
import Modal from "../../components/general/Modal";

import AddProductForm from "./modals/AddProductForm";
import AddBatchForm from "./modals/AddBatchForm";
import ProductModalContent from "./modals/ProductModalContent";
import PageLayout from "../../components/general/PageLayout";
import Title from "../../components/general/Title";

const useInventory = () => {
  const merge = (state, patch) => ({
    ...state,
    ...(typeof patch === "function" ? patch(state) : patch),
  });

  const initialData = { products: [], loading: true, error: null };
  const initialUi = { notice: null, busy: false, confirm: null };
  const initialView = {
    search: "",
    category: "",
    priceMin: null,
    priceMax: null,
    sort: "name",
    page: 1,
  };

  const [data, updateData] = useReducer(merge, initialData);
  const [ui, updateUi] = useReducer(merge, initialUi);
  const [view, updateView] = useReducer(merge, initialView);

  const { products, loading, error } = data;
  const { notice, busy, confirm } = ui;
  const { search, category, priceMin, priceMax, sort, page } = view;

  const [selected, setSelected] = useState(() => new Set());
  const [expanded, setExpanded] = useState(() => new Set());

  const {
    setProducts,
    setNotice,
    setBusy,
    setConfirm,
    setSearch,
    setCategory,
    setPriceMin,
    setPriceMax,
    setSort,
    setPage,
    clearFilters,
  } = useMemo(() => {
    const setFilter = (key) => (value) => updateView({ [key]: value, page: 1 });

    return {
      setProducts: (fn) => updateData((s) => ({ products: fn(s.products) })),
      setNotice: (notice) => updateUi({ notice }),
      setBusy: (busy) => updateUi({ busy }),
      setConfirm: (confirm) => updateUi({ confirm }),
      setSearch: setFilter("search"),
      setCategory: setFilter("category"),
      setPriceMin: setFilter("priceMin"),
      setPriceMax: setFilter("priceMax"),
      setSort: setFilter("sort"),
      setPage: (next) =>
        updateView((v) => ({
          page: typeof next === "function" ? next(v.page) : next,
        })),
      clearFilters: () =>
        updateView({
          search: "",
          category: "",
          priceMin: null,
          priceMax: null,
          page: 1,
        }),
    };
  }, []);

  const fetchInventory = useCallback(async () => {
    updateData({ loading: true, error: null });
    try {
      const response = await AxiosInstance.get(API_URLS.INVENTORY_LIST);
      updateData({
        products: Array.isArray(response.data)
          ? response.data
          : response.data?.results ?? [],
      });
    } catch {
      updateData({ error: "Could not load inventory. Please try again." });
    } finally {
      updateData({ loading: false });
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
  const showPagination = !loading && !error && filtered.length > 0;

  const toggleInSet = (setter) => (id) =>
    setter((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const toggleRow = toggleInSet(setSelected);
  const toggleExpanded = toggleInSet(setExpanded);

  const toggleAllOnPage = () =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (allPageSelected) pageRows.forEach((p) => next.delete(p.id));
      else pageRows.forEach((p) => next.add(p.id));
      return next;
    });

  const clearSelection = () => setSelected(new Set());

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
        await AxiosInstance.delete(API_URLS.PRODUCT_DETAIL(confirm.product.id));
        removeFromState([confirm.product.id]);
        setNotice({ type: "success", text: "Product deleted." });
      } else {
        const ids = [...selected];
        await AxiosInstance.post(API_URLS.PRODUCT_BULK_DELETE, { ids });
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

  const handleBulkCategory = async (newCategory) => {
    if (!newCategory) return false;
    setBusy(true);
    try {
      const ids = [...selected];
      await AxiosInstance.post(API_URLS.PRODUCT_BULK_CATEGORY, {
        ids,
        category: newCategory,
      });
      const label = CATEGORY_MAP[newCategory].label;
      setProducts((prev) =>
        prev.map((p) =>
          selected.has(p.id)
            ? { ...p, category: newCategory, category_display: label }
            : p
        )
      );
      setSelected(new Set());
      setNotice({
        type: "success",
        text: `Updated category for ${ids.length} product(s).`,
      });
      return true;
    } catch {
      setNotice({
        type: "error",
        text: "Category update failed. Please try again.",
      });
      return false;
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
      await AxiosInstance.post(API_URLS.PRODUCT_IMPORT, formData, {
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

  return {
    products,
    loading,
    error,
    notice,
    setNotice,
    busy,
    confirm,
    setConfirm,
    fetchInventory,
    filtered,
    pageRows,
    expanded,
    toggleExpanded,
    filters: {
      search,
      setSearch,
      category,
      setCategory,
      sort,
      setSort,
      minSel,
      maxSel,
      maxPrice,
      setPriceMin,
      setPriceMax,
      hasFilters,
      clearFilters,
    },
    pagination: {
      currentPage,
      totalPages,
      rangeStart,
      rangeEnd,
      total: filtered.length,
      setPage,
      show: showPagination,
    },
    selection: {
      selected,
      allPageSelected,
      toggleRow,
      toggleAllOnPage,
      clearSelection,
    },
    handleDelete,
    handleBulkCategory,
    handleImport,
  };
};

const ProductIcon = ({ product }) => {
  const Icon = CATEGORY_ICONS[product.category] ?? Package;
  const imageUrl = product["image"];

  if (imageUrl) {
    return (
      <img
        src={imageUrl}
        alt={product.full_name}
        className="h-10 w-10 rounded-lg object-cover"
      />
    );
  }

  return (
    <div
      aria-hidden="true"
      className={`flex h-10 w-10 items-center justify-center rounded-lg ${
        isPharma(product)
          ? "bg-teal-700 text-white"
          : "bg-white text-teal-700 border border-teal-700"
      }`}
    >
      <Icon size={20} />
    </div>
  );
};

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
};

const StatCard = ({ label, value, pharmaText, otherText, pharma, other }) => (
  <div className={`justify-between ${STAT_CARD}`}>
    <div>
      <p className="text-sm text-[#41585c]">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-[#0f2a2e]">{value}</p>
      <div className="mt-2 space-y-0.5 text-xs text-[#6b8286]">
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

const StatsBar = ({ products }) => {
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

  return (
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
  );
};

const NoticeBanner = ({ notice, onDismiss }) => (
  <div
    className={`flex items-center justify-between rounded-lg px-4 py-3 text-sm ${
      notice.type === "success"
        ? "bg-teal-50 text-teal-800"
        : "bg-red-50 text-red-700"
    }`}
  >
    <span>{notice.text}</span>
    <button onClick={onDismiss} aria-label="Dismiss">
      ✕
    </button>
  </div>
);

const SearchFilterAndSortBar = ({
  hasFilters,
  sort,
  setSort,
  search,
  setSearch,
  category,
  setCategory,
  setPriceMin,
  minSel,
  maxSel,
  maxPrice,
  setPriceMax,
  clearFilters,
}) => (
  <div className="rounded-xl border-2 border-[#c5d6d8] bg-white p-4">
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
        <div className="flex justify-between text-xs text-[#41585c]">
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
);

const CSVImportAndBulk = ({
  selectedCount,
  filteredCount,
  busy,
  onImport,
  onExport,
  onBulkCategory,
  onBulkDelete,
  onClearSelection,
}) => {
  const fileInputRef = useRef(null);
  const [bulkCategory, setBulkCategory] = useState("");

  const applyBulkCategory = async () => {
    const ok = await onBulkCategory(bulkCategory);
    if (ok) setBulkCategory("");
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex flex-wrap items-center gap-3">
        {selectedCount > 0 && (
          <>
            <span className="text-sm font-medium text-[#41585c]">
              {selectedCount} selected
            </span>
            <select
              value={bulkCategory}
              onChange={(e) => setBulkCategory(e.target.value)}
              className="rounded-lg border-2 border-[#c5d6d8] bg-white px-3 py-2 text-sm"
            >
              <option value="">Change category to...</option>
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
            <button
              onClick={applyBulkCategory}
              disabled={!bulkCategory || busy}
              className={btnSecondary}
            >
              Apply
            </button>
            <button
              onClick={onBulkDelete}
              disabled={busy}
              className="rounded-lg border-2 border-red-300 bg-white px-4 py-2 text-sm font-medium whitespace-nowrap text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              Delete selected
            </button>
            <button
              onClick={onClearSelection}
              className="text-sm text-[#41585c] hover:text-[#0f2a2e]"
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
          onChange={onImport}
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
          onClick={onExport}
          disabled={filteredCount === 0}
          className={btnSecondary}
        >
          Export CSV
        </button>
      </div>
    </div>
  );
};

const InventoryRow = ({
  product: p,
  isSelected,
  isOpen,
  onToggleSelect,
  onToggleExpand,
  onAddBatch,
  onView,
  onEdit,
  onDelete,
}) => {
  const hasBatches = p.batches?.length > 0;

  return (
    <Fragment>
      <tr className={isSelected ? "bg-teal-50" : "hover:bg-[#f3f8f8]"}>
        <td className="px-4 py-3 text-right">
          <input
            type="checkbox"
            checked={isSelected}
            onChange={() => onToggleSelect(p.id)}
            aria-label={`Select ${p.full_name}`}
            className="h-4 w-4 accent-teal-700"
          />
        </td>
        <td className="w-14 px-4 py-3 align-middle text-center">
          <ProductIcon product={p} />
        </td>
        <td className="min-w-[14rem] px-4 py-3 align-middle text-left">
          <p className="font-medium text-[#0f2a2e] align-middle">
            {p.full_name}
          </p>
          <p className="text-xs text-[#41585c]">{p.sku}</p>
        </td>
        <td className="px-4 py-3 align-middle whitespace-nowrap text-center text-[#41585c]">
          {p.batch_code ? (
            p.batch_code
          ) : hasBatches ? (
            <button
              onClick={() => onToggleExpand(p.id)}
              className="text-teal-700 hover:underline align-middle"
            >
              {p.batch_count} batches {isOpen ? "▲" : "▼"}
            </button>
          ) : (
            "—"
          )}
        </td>
        <td className="px-4 py-3 align-middle whitespace-nowrap text-center text-[#41585c]">
          {p.category_display}
        </td>
        <td className="px-4 py-3 text-center align-middle whitespace-nowrap">
          <span className="font-medium text-[#0f2a2e]">{p.total_qty}</span>
          {p.is_low_stock && (
            <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
              Low
            </span>
          )}
        </td>
        <td className="px-4 py-3 text-center align-middle whitespace-nowrap text-[#41585c]">
          {currency.format(Number(p.price) || 0)}
        </td>
        <td className="px-4 py-3 text-center align-middle whitespace-nowrap text-[#41585c]">
          {p.reorder_threshold}
        </td>
        <td className="px-4 py-3 align-middle whitespace-nowrap text-left text-[#41585c]">
          {formatDate(p.expiry_date)}
          {p.expiring_soon && (
            <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700">
              Soon
            </span>
          )}
        </td>
        <td className="px-4 py-3 align-middle text-center">
          <div className="flex justify-center gap-3 text-sm whitespace-nowrap">
            <button onClick={() => onAddBatch(p)} className={btnPrimary}>
              Add batch
            </button>
            <button onClick={() => onView(p)} className={btnSecondary}>
              View
            </button>
            <button onClick={() => onEdit(p)} className={btnSecondary}>
              Edit
            </button>
            <button
              onClick={() => onDelete(p)}
              className="rounded-lg border-2 border-red-600 bg-white px-4 py-2 text-sm font-medium whitespace-nowrap text-red-600 hover:bg-[#f3f8f8] disabled:opacity-50"
            >
              Delete
            </button>
          </div>
        </td>
      </tr>
      {isOpen && hasBatches && (
        <tr className="bg-[#f3f8f8]">
          <td colSpan={10} className="px-10 py-3">
            <table className="w-full max-w-xl text-xs">
              <thead className="text-[#41585c]">
                <tr>
                  <th className="py-1 text-center font-medium">Batch</th>
                  <th className="py-1 text-center font-medium">Qty</th>
                  <th className="py-1 pl-6 text-left font-medium">Expiry</th>
                </tr>
              </thead>
              <tbody className="text-[#41585c] text-center">
                {p.batches.map((b) => (
                  <tr key={b.batch_code}>
                    <td className="py-1 text-center">{b.batch_code}</td>
                    <td className="py-1 text-center">{b.current_qty}</td>
                    <td className="py-1 pl-6 text-center">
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
};

const TableMessage = ({ title, text, actionLabel, onAction, primary }) => (
  <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
    {title && <p className="text-base font-medium text-[#0f2a2e]">{title}</p>}
    <p className="text-sm text-[#41585c]">{text}</p>
    <button onClick={onAction} className={primary ? btnPrimary : btnSecondary}>
      {actionLabel}
    </button>
  </div>
);

const InventoryTable = ({
  loading,
  error,
  isEmpty,
  noMatches,
  rows,
  selected,
  allPageSelected,
  expanded,
  onRetry,
  onAddProduct,
  onClearFilters,
  onToggleAll,
  onToggleRow,
  onToggleExpanded,
  onAddBatch,
  onView,
  onEdit,
  onDelete,
}) => {
  if (loading) {
    return (
      <div className="space-y-3 p-4">
        {SKELETON_ROWS.map((id) => (
          <div key={id} className="h-10 animate-pulse rounded bg-[#e6eeee]" />
        ))}
      </div>
    );
  }

  if (error) {
    return <TableMessage text={error} actionLabel="Retry" onAction={onRetry} />;
  }

  if (isEmpty) {
    return (
      <TableMessage
        title="No products yet"
        text="Add your first one to get started."
        actionLabel="Add Product"
        onAction={onAddProduct}
        primary
      />
    );
  }

  if (noMatches) {
    return (
      <TableMessage
        title="No matching products"
        text="Try a different search or adjust your filters."
        actionLabel="Clear filters"
        onAction={onClearFilters}
      />
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[1020px] wrap-normal text-left text-sm">
        <thead className="border-b-2 border-[#c5d6d8] bg-[#f3f8f8] text-xs tracking-wide whitespace-nowrap text-[#41585c] uppercase">
          <tr>
            <th className="w-10 px-4 py-3">
              <input
                type="checkbox"
                checked={allPageSelected}
                onChange={onToggleAll}
                aria-label="Select all products on this page"
                className="h-4 w-4 accent-teal-700"
              />
            </th>
            <th className="w-14 px-4 py-3">
              <span className="sr-only">Image</span>
            </th>
            <th className="min-w-[14rem] px-4 py-3">Product</th>
            <th className="px-4 py-3 text-center">Batch</th>
            <th className="px-4 py-3 text-center">Category</th>
            <th className="px-4 py-3 text-right">Quantity</th>
            <th className="px-4 py-3 text-right">Unit price</th>
            <th className="px-4 py-3 text-right">Reorder level</th>
            <th className="px-4 py-3 text-center">Expiry</th>
            <th className="px-4 py-3 text-center">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#e6eeee]">
          {rows.map((p) => (
            <InventoryRow
              key={p.id}
              product={p}
              isSelected={selected.has(p.id)}
              isOpen={expanded.has(p.id)}
              onToggleSelect={onToggleRow}
              onToggleExpand={onToggleExpanded}
              onAddBatch={onAddBatch}
              onView={onView}
              onEdit={onEdit}
              onDelete={onDelete}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
};

const PaginationControls = ({
  currentPage,
  totalPages,
  rangeStart,
  rangeEnd,
  total,
  onPageChange,
}) => (
  <div className="flex items-center justify-between border-t-2 border-[#c5d6d8] px-4 py-3 text-sm text-[#41585c]">
    <span>
      Showing {rangeStart}–{rangeEnd} of {total}
    </span>
    <div className="flex items-center gap-3">
      <button
        onClick={() => onPageChange(currentPage - 1)}
        disabled={currentPage === 1}
        className={btnSecondary}
      >
        Previous
      </button>
      <span className="whitespace-nowrap">
        Page {currentPage} of {totalPages}
      </span>
      <button
        onClick={() => onPageChange(currentPage + 1)}
        disabled={currentPage === totalPages}
        className={btnSecondary}
      >
        Next
      </button>
    </div>
  </div>
);

const Inventory = () => {
  const {
    products,
    loading,
    error,
    notice,
    setNotice,
    busy,
    confirm,
    setConfirm,
    fetchInventory,
    filtered,
    pageRows,
    expanded,
    toggleExpanded,
    filters,
    pagination,
    selection,
    handleDelete,
    handleBulkCategory,
    handleImport,
  } = useInventory();

  const [open, setOpen] = useState(false);
  const [batchTarget, setBatchTarget] = useState(null);
  const [productModal, setProductModal] = useState(null);

  const handleProductUpdated = async () => {
    setNotice({ type: "success", text: "Product updated." });
    await fetchInventory();
  };

  const handleBatchSuccess = async () => {
    setNotice({ type: "success", text: "Batch added." });
    await fetchInventory();
  };

  return (
    <>
      <PageLayout current="Inventory">
        <div className="flex items-center justify-between">
          <Title message="Inventory" />
          <div className="flex gap-3">
            <button onClick={() => setBatchTarget({})} className={btnSecondary}>
              Add Batch
            </button>
            <button onClick={() => setOpen(true)} className={btnPrimary}>
              Add Product
            </button>
          </div>
        </div>

        <StatsBar products={products} />

        {notice && (
          <NoticeBanner notice={notice} onDismiss={() => setNotice(null)} />
        )}

        <SearchFilterAndSortBar {...filters} />

        <CSVImportAndBulk
          selectedCount={selection.selected.size}
          filteredCount={filtered.length}
          busy={busy}
          onImport={handleImport}
          onExport={() => exportCsv(filtered)}
          onBulkCategory={handleBulkCategory}
          onBulkDelete={() => setConfirm({ type: "bulk" })}
          onClearSelection={selection.clearSelection}
        />

        <div className="overflow-hidden rounded-xl border-2 border-[#c5d6d8] bg-white">
          <InventoryTable
            loading={loading}
            error={error}
            isEmpty={products.length === 0}
            noMatches={filtered.length === 0}
            rows={pageRows}
            selected={selection.selected}
            allPageSelected={selection.allPageSelected}
            expanded={expanded}
            onRetry={fetchInventory}
            onAddProduct={() => setOpen(true)}
            onClearFilters={filters.clearFilters}
            onToggleAll={selection.toggleAllOnPage}
            onToggleRow={selection.toggleRow}
            onToggleExpanded={toggleExpanded}
            onAddBatch={(product) => setBatchTarget({ product })}
            onView={(product) => setProductModal({ mode: "view", product })}
            onEdit={(product) => setProductModal({ mode: "edit", product })}
            onDelete={(product) => setConfirm({ type: "single", product })}
          />
          {pagination.show && (
            <PaginationControls
              currentPage={pagination.currentPage}
              totalPages={pagination.totalPages}
              rangeStart={pagination.rangeStart}
              rangeEnd={pagination.rangeEnd}
              total={pagination.total}
              onPageChange={pagination.setPage}
            />
          )}
        </div>
      </PageLayout>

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
              : `Delete ${selection.selected.size} selected product(s)? They will be removed from inventory.`
          }
          confirmLabel="Delete"
          onConfirm={handleDelete}
          onCancel={() => setConfirm(null)}
          busy={busy}
          color="red"
        />
      )}

      {open && (
        <Modal isOpen={open} onClose={() => setOpen(false)}>
          <AddProductForm
            onClose={() => setOpen(false)}
            onSuccess={fetchInventory}
          />
        </Modal>
      )}
      {batchTarget && (
        <Modal isOpen onClose={() => setBatchTarget(null)}>
          <AddBatchForm
            products={products}
            initialProduct={batchTarget.product}
            onClose={() => setBatchTarget(null)}
            onSuccess={handleBatchSuccess}
          />
        </Modal>
      )}
      {productModal && (
        <Modal isOpen onClose={() => setProductModal(null)}>
          <ProductModalContent
            productId={productModal.product.id}
            initialMode={productModal.mode}
            onClose={() => setProductModal(null)}
            onUpdated={handleProductUpdated}
          />
        </Modal>
      )}
    </>
  );
};

export default Inventory;
