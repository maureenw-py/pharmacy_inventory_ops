import { currency, formatDate } from "../../../utils/format";
import FormHeader from "../../../components/form/FormHeader";
import { FOCUS_RING } from "../../../config/styles";

const Detail = ({ label, children }) => (
  <div>
    <dt className="text-xs font-semibold uppercase tracking-wide text-[#41585c]">
      {label}
    </dt>
    <dd className="m-0 text-sm text-[#0f2a2e]">
      {children === null || children === undefined || children === ""
        ? "—"
        : children}
    </dd>
  </div>
);

function ViewProductDetails({ product, onEdit, onClose }) {
  const batches = product.batches ?? [];

  return (
    <div className="max-h-[85vh] overflow-y-auto p-1">
      <FormHeader title="Product Details" className="mb-4" />

      <div className="mb-4 flex items-center gap-4">
        {product.image && (
          <img
            src={product.image}
            alt={product.full_name}
            className="h-20 w-20 rounded-lg border-2 border-[#c5d6d8] object-cover"
          />
        )}
        <div>
          <p className="m-0 text-lg font-bold text-[#0b3c41]">
            {product.full_name}
          </p>
          <p className="m-0 text-sm text-[#41585c]">
            {product.category_display}
          </p>
        </div>
      </div>

      <dl className="mb-4 grid gap-x-4 gap-y-3 sm:grid-cols-2">
        <Detail label="Price">
          {currency.format(Number(product.price) || 0)}
        </Detail>
        <Detail label="SKU">{product.sku}</Detail>
        <Detail label="Barcode">{product.barcode}</Detail>
        <Detail label="Strength">{product.strength}</Detail>
        <Detail label="Pharmaceutical">
          {product.is_pharma ? "Yes" : "No"}
        </Detail>
        <Detail label="Tracks expiry">
          {product.tracks_expiry ? "Yes" : "No"}
        </Detail>
        <Detail label="Total stock">
          {product.total_stock}
          {product.is_low_stock && (
            <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
              Low
            </span>
          )}
        </Detail>
        <Detail label="Reorder threshold">{product.reorder_threshold}</Detail>
        <Detail label="Nearest expiry">
          {formatDate(product.nearest_expiry)}
        </Detail>
      </dl>

      <div className="mb-4 rounded-lg border-2 border-[#c5d6d8] p-3">
        <h3 className="m-0 mb-2 text-lg font-bold text-[#0b3c41]">Batches</h3>
        {batches.length === 0 ? (
          <p className="m-0 text-sm text-[#41585c]">No batches.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-xs text-[#41585c]">
              <tr>
                <th className="py-1 text-left font-medium">Batch</th>
                <th className="py-1 text-right font-medium">Qty</th>
                <th className="py-1 pl-6 text-left font-medium">Expiry</th>
              </tr>
            </thead>
            <tbody className="text-[#41585c]">
              {batches.map((b) => (
                <tr key={b.batch_code}>
                  <td className="py-1">{b.batch_code}</td>
                  <td className="py-1 text-right">{b.initial_qty}</td>
                  <td className="py-1 pl-6">{formatDate(b.expiry_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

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
          onClick={onEdit}
          className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#0b5f58] bg-[#0b5f58] px-4 font-semibold text-white ${FOCUS_RING}`}
        >
          Edit
        </button>
      </div>
    </div>
  );
}

export default ViewProductDetails;
