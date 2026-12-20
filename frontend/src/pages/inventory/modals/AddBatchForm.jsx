import { useState } from "react";
import AxiosInstance from "../../../api/api";
import { API_URLS } from "../../../config/urls";
import { FOCUS_RING } from "../../../config/styles";
import FormHeader from "../../../components/form/FormHeader";
import BatchFields from "../../../components/misc/BatchFields";
import ProductPicker from "../../../components/misc/ProductPicker";
import { validateBatchForm } from "../../../utils/validators";
import { parseServerErrors } from "../../../utils/formErrors";
import { buildBatchPayload } from "./lib/batchPayload";

const INITIAL_VALUES = {
  batch_code: "",
  initial_qty: "",
  total_cost: "",
  received_date: "",
  expiry_date: "",
};

function AddBatchForm({ products, initialProduct, onClose, onSuccess }) {
  const [product, setProduct] = useState(initialProduct ?? null);
  const [values, setValues] = useState(INITIAL_VALUES);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const clearError = (name) => {
    setErrors((prev) => (prev[name] ? { ...prev, [name]: "" } : prev));
    setFormError("");
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    clearError(name);
  };

  const handleSelect = (selected) => {
    setProduct(selected);
    setValues((prev) => ({ ...prev, expiry_date: "" }));
    setErrors({});
    setFormError("");
  };

  const handleChangeProduct = () => {
    setProduct(null);
    setErrors({});
    setFormError("");
  };

  const applyServerErrors = (data) => {
    const { fieldErrors, formError: message } = parseServerErrors(
      data,
      (key) => key in INITIAL_VALUES,
      "Invalid batch data."
    );
    setErrors(fieldErrors);
    setFormError(message);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting || !product) return;

    const tracksExpiry = Boolean(product.tracks_expiry);
    const validationErrors = validateBatchForm(values, tracksExpiry);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length) return;

    setSubmitting(true);
    setFormError("");

    try {
      const response = await AxiosInstance.post(
        API_URLS.PLACEHOLDER_FOR_BATCH_CREATE(product.id),
        buildBatchPayload(values, tracksExpiry)
      );
      onSuccess?.(response.data);
      onClose?.();
    } catch (error) {
      const status = error.response?.status;
      const data = error.response?.data;

      if (status === 400 && data) {
        applyServerErrors(data);
      } else if (status === 409 && data) {
        setFormError(data.message);
      } else {
        setFormError("Something went wrong. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-h-[85vh] overflow-y-auto p-1">
      <form onSubmit={handleSubmit} noValidate className="grid gap-0">
        <FormHeader title="Add Batch" className="mb-4" />

        {product ? (
          <>
            <div className="mb-3 flex items-center justify-between gap-3 rounded-lg border-2 border-[#c5d6d8] p-3">
              <div>
                <p className="m-0 font-semibold text-[#0b3c41]">
                  {product.full_name}
                </p>
                <p className="m-0 text-[0.875rem] text-[#41585c]">
                  {product.sku}
                </p>
              </div>
              <button
                type="button"
                onClick={handleChangeProduct}
                disabled={submitting}
                className={`cursor-pointer font-semibold text-teal-700 hover:underline ${FOCUS_RING}`}
              >
                Change product
              </button>
            </div>

            <fieldset disabled={submitting} className="grid gap-0 border-0 p-0">
              <BatchFields
                values={values}
                errors={errors}
                onChange={handleChange}
                tracksExpiry={Boolean(product.tracks_expiry)}
              />
            </fieldset>
          </>
        ) : (
          <ProductPicker products={products} onSelect={handleSelect} />
        )}

        {formError && (
          <p
            role="alert"
            className="mb-3 rounded-lg border-2 border-[#991b1b] bg-[#fef2f2] p-2 text-[0.875rem] font-semibold text-[#991b1b]"
          >
            {formError}
          </p>
        )}

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#5b7a7e] bg-white px-4 font-semibold text-[#0b3c41] ${FOCUS_RING}`}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting || !product}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#0b5f58] bg-[#0b5f58] px-4 font-semibold text-white disabled:opacity-60 ${FOCUS_RING}`}
          >
            {submitting ? "Saving..." : "Add batch"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default AddBatchForm;
