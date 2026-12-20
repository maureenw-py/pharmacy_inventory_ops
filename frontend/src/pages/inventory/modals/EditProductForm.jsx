import { CATEGORIES } from "../lib/constants";
import { validateProductForm } from "../../../utils/validators";
import {
  SelectField,
  CheckboxField,
} from "../../../components/form/FormControls";
import { parseServerErrors } from "../../../utils/formErrors";

import { useState } from "react";
import AxiosInstance from "../../../api/api";
import { API_URLS } from "../../../config/urls";
import FormField from "../../../components/form/FormField";
import FormHeader from "../../../components/form/FormHeader";
import { FOCUS_RING } from "../../../config/styles";

const pharmaDefault = (category) =>
  CATEGORIES.find((item) => item.value === category)?.pharma ?? false;

const toFormValues = (product) => ({
  name: product.name ?? "",
  strength: product.strength ?? "",
  category: product.category,
  price: product.price ?? "",
  barcode: product.barcode ?? "",
  sku: product.sku ?? "",
  reorder_threshold: product.reorder_threshold ?? "",
  is_pharma: product.is_pharma,
  tracks_expiry: product.tracks_expiry,
  add_batch: false,
});

const normalize = (values) => ({
  name: values.name.trim(),
  strength: values.strength.trim(),
  category: values.category,
  price: Number(values.price),
  barcode: values.barcode.trim() || null,
  sku: values.sku.trim() || null,
  reorder_threshold:
    values.reorder_threshold === "" ? null : Number(values.reorder_threshold),
  is_pharma: values.is_pharma,
  tracks_expiry: values.tracks_expiry,
});

const buildChanges = (initial, current) => {
  const before = normalize(initial);
  const after = normalize(current);
  return Object.keys(after).reduce((changes, key) => {
    if (after[key] === before[key]) return changes;
    if (key === "reorder_threshold" && after[key] === null) return changes;
    changes[key] = after[key];
    return changes;
  }, {});
};

function EditProductForm({ product, onCancel, onSaved }) {
  const [initialValues] = useState(() => toFormValues(product));
  const [values, setValues] = useState(initialValues);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [pharmaTouched, setPharmaTouched] = useState(
    product.is_pharma !== pharmaDefault(product.category)
  );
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

  const handleCategoryChange = (event) => {
    const category = event.target.value;
    setValues((prev) => ({
      ...prev,
      category,
      is_pharma: pharmaTouched ? prev.is_pharma : pharmaDefault(category),
    }));
    clearError("category");
  };

  const handlePharmaChange = (event) => {
    setPharmaTouched(true);
    setValues((prev) => ({ ...prev, is_pharma: event.target.checked }));
  };

  const handleTracksExpiryChange = (event) => {
    setValues((prev) => ({ ...prev, tracks_expiry: event.target.checked }));
    clearError("tracks_expiry");
  };

  const applyServerErrors = (data) => {
    const { fieldErrors, formError: message } = parseServerErrors(
      data,
      (key) => key in initialValues,
      "Invalid product data."
    );
    setErrors(fieldErrors);
    setFormError(message);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setFormError("");

    try {
      const validationErrors = validateProductForm(values, null);
      setErrors(validationErrors);
      if (Object.keys(validationErrors).length) return;

      const changes = buildChanges(initialValues, values);
      if (Object.keys(changes).length === 0) {
        setFormError("No changes to save.");
        return;
      }

      const response = await AxiosInstance.patch(
        API_URLS.PRODUCT_DETAIL(product.id),
        changes
      );
      onSaved?.(response.data);
    } catch (error) {
      const status = error.response?.status;
      const data = error.response?.data;

      if (status === 400 && data) {
        applyServerErrors(data);
      } else if (status === 409 && data) {
        if (data.field && data.field in initialValues) {
          setErrors({ [data.field]: data.message });
        } else {
          setFormError(data.message);
        }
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
        <FormHeader title="Edit Product" className="mb-4" />

        <fieldset disabled={submitting} className="grid gap-0 border-0 p-0">
          <FormField
            id="name"
            label="Name"
            value={values.name}
            onChange={handleChange}
            error={errors.name}
            required
            maxLength={80}
          />

          <div className="grid gap-x-3 sm:grid-cols-2">
            <FormField
              id="strength"
              label="Strength"
              value={values.strength}
              onChange={handleChange}
              error={errors.strength}
              maxLength={30}
            />
            <FormField
              id="price"
              label="Price"
              type="number"
              value={values.price}
              onChange={handleChange}
              error={errors.price}
              required
              min="0"
              step="0.01"
            />
          </div>

          <SelectField
            id="category"
            label="Category"
            value={values.category}
            onChange={handleCategoryChange}
            options={CATEGORIES}
            error={errors.category}
          />

          <div className="grid gap-x-3 sm:grid-cols-2">
            <FormField
              id="barcode"
              label="Barcode"
              value={values.barcode}
              onChange={handleChange}
              error={errors.barcode}
              maxLength={120}
            />
            <FormField
              id="sku"
              label="SKU"
              value={values.sku}
              onChange={handleChange}
              error={errors.sku}
              maxLength={40}
            />
          </div>

          <FormField
            id="reorder_threshold"
            label="Reorder Threshold"
            type="number"
            value={values.reorder_threshold}
            onChange={handleChange}
            error={errors.reorder_threshold}
            min="0"
            step="1"
          />

          <div className="mb-2 grid gap-1">
            <CheckboxField
              id="is_pharma"
              label="Pharmaceutical product"
              checked={values.is_pharma}
              onChange={handlePharmaChange}
            />
            <CheckboxField
              id="tracks_expiry"
              label="Tracks expiry"
              checked={values.tracks_expiry}
              onChange={handleTracksExpiryChange}
            />
            {errors.tracks_expiry && (
              <p
                role="alert"
                className="m-0 text-[0.875rem] font-semibold text-[#991b1b]"
              >
                {errors.tracks_expiry}
              </p>
            )}
            {values.tracks_expiry !== product.tracks_expiry && (
              <p
                role="status"
                className="m-0 rounded-lg border-2 border-[#b45309] bg-[#fffbeb] p-2 text-[0.875rem] font-semibold text-[#92400e]"
              >
                Saving will be rejected if any active batch conflicts with this
                change.
              </p>
            )}
          </div>
        </fieldset>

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
            onClick={onCancel}
            disabled={submitting}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#5b7a7e] bg-white px-4 font-semibold text-[#0b3c41] ${FOCUS_RING}`}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#0b5f58] bg-[#0b5f58] px-4 font-semibold text-white disabled:opacity-60 ${FOCUS_RING}`}
          >
            {submitting ? "Saving..." : "Save changes"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default EditProductForm;
