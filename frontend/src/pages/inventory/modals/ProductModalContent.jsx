import { useState, useCallback, useEffect } from "react";
import AxiosInstance from "../../../api/api";
import { API_URLS } from "../../../config/urls";
import { FOCUS_RING } from "../../../config/styles";
import ViewProductDetails from "./ViewProductDetails";
import EditProductForm from "./EditProductForm";

function ProductModalContent({ productId, initialMode, onClose, onUpdated }) {
  const [mode, setMode] = useState(initialMode);
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await AxiosInstance.get(
        API_URLS.PRODUCT_DETAIL(productId)
      );
      setProduct(response.data);
    } catch {
      setError("Could not load product. Please try again.");
    } finally {
      setLoading(false);
    }
  }, [productId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSaved = () => {
    onUpdated?.();
    onClose();
  };

  if (loading) {
    return (
      <div className="space-y-3 p-1">
        {Array.from({ length: 5 }).map((_, i) => (
          <div key={i} className="h-10 animate-pulse rounded bg-[#e6eeee]" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="grid gap-4 p-1">
        <p
          role="alert"
          className="m-0 rounded-lg border-2 border-[#991b1b] bg-[#fef2f2] p-2 text-[0.875rem] font-semibold text-[#991b1b]"
        >
          {error}
        </p>
        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#5b7a7e] bg-white px-4 font-semibold text-[#0b3c41] ${FOCUS_RING}`}
          >
            Close
          </button>
          <button
            type="button"
            onClick={load}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#0b5f58] bg-[#0b5f58] px-4 font-semibold text-white ${FOCUS_RING}`}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (mode === "edit") {
    return (
      <EditProductForm
        product={product}
        onCancel={() => setMode("view")}
        onSaved={handleSaved}
      />
    );
  }

  return (
    <ViewProductDetails
      product={product}
      onEdit={() => setMode("edit")}
      onClose={onClose}
    />
  );
}

export default ProductModalContent;
