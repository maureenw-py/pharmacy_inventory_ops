import { useMemo, useState } from "react";
import BarcodeLookup from "../barcode/BarcodeLookup";
import { CONTROL_CLASSES } from "../form/FormControls";
import { FOCUS_RING } from "../../config/styles";

const MAX_RESULTS = 6;

function ProductPicker({ products, onSelect }) {
  const [query, setQuery] = useState("");
  const trimmed = query.trim().toLowerCase();

  const results = useMemo(() => {
    if (!trimmed) return [];
    return products
      .filter(
        (p) =>
          p.full_name?.toLowerCase().includes(trimmed) ||
          p.sku?.toLowerCase().includes(trimmed)
      )
      .slice(0, MAX_RESULTS);
  }, [products, trimmed]);

  return (
    <div className="grid gap-2">
      <BarcodeLookup onFound={onSelect} />

      <label htmlFor="product-search" className="font-semibold">
        Or search for a product
      </label>
      <input
        id="product-search"
        type="text"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Name or SKU"
        className={`${CONTROL_CLASSES} border-[#5b7a7e] ${FOCUS_RING}`}
      />

      {trimmed && results.length === 0 && (
        <p className="m-0 text-[0.875rem] text-[#41585c]">
          No matching products.
        </p>
      )}

      <ul className="m-0 mb-2 grid list-none gap-1 p-0">
        {results.map((p) => (
          <li key={p.id}>
            <button
              type="button"
              onClick={() => onSelect(p)}
              className={`flex w-full cursor-pointer items-center justify-between rounded-lg border-2 border-[#c5d6d8] bg-white px-3 py-2 text-left hover:bg-[#f3f8f8] ${FOCUS_RING}`}
            >
              <span className="font-semibold text-[#0b3c41]">
                {p.full_name}
              </span>
              <span className="text-[0.875rem] text-[#41585c]">{p.sku}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default ProductPicker;
