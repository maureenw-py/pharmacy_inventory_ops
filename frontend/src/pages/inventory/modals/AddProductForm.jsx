import { validateProductForm } from "../../../utils/validators";
import {
  CONTROL_CLASSES,
  SelectField,
  CheckboxField,
} from "../../../components/form/FormControls";
import { firstMessage, parseServerErrors } from "../../../utils/formErrors";
import { buildBatchPayload } from "./lib/batchPayload";
import BatchFields from "../../../components/misc/BatchFields";

import { useEffect, useMemo, useState } from "react";
import AxiosInstance from "../../../api/api";
import { API_URLS } from "../../../config/urls";
import FormField from "../../../components/form/FormField";
import FormHeader from "../../../components/form/FormHeader";
import { FOCUS_RING } from "../../../config/styles";
import BarcodeScanner from "../../../components/barcode/BarcodeScanner";

import { CATEGORIES } from "../lib/constants";
const INITIAL_VALUES = {
  name: "",
  strength: "",
  category: "other",
  price: "",
  barcode: "",
  sku: "",
  reorder_threshold: "",
  is_pharma: false,
  tracks_expiry: true,
  add_batch: false,
  batch_code: "",
  initial_qty: "",
  total_cost: "",
  received_date: "",
  expiry_date: "",
};

const buildPayload = (values) => {
  const payload = {
    name: values.name.trim(),
    strength: values.strength.trim(),
    category: values.category,
    price: values.price,
    barcode: values.barcode.trim() || null,
    sku: values.sku.trim() || null,
    is_pharma: values.is_pharma,
    tracks_expiry: values.tracks_expiry,
  };

  if (values.reorder_threshold !== "") {
    payload.reorder_threshold = Number(values.reorder_threshold);
  }

  if (values.add_batch) {
    payload.batch = buildBatchPayload(values, values.tracks_expiry);
  }
  if (values.received_date) {
    payload.batch.received_date = values.received_date;
  }

  return payload;
};

function AddProductForm({ onClose, onSuccess }) {
  const [values, setValues] = useState(INITIAL_VALUES);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [pharmaTouched, setPharmaTouched] = useState(false);
  const [image, setImage] = useState(null);
  const [createdProduct, setCreatedProduct] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [duplicateName, setDuplicateName] = useState("");

  const preview = useMemo(
    () => (image ? URL.createObjectURL(image) : null),
    [image]
  );

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  const clearError = (name) => {
    setErrors((prev) => (prev[name] ? { ...prev, [name]: "" } : prev));
    setFormError("");
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    clearError(name);
    if (name === "barcode") setDuplicateName("");
  };

  const handleScan = async (code) => {
    setValues((prev) => ({ ...prev, barcode: code }));
    clearError("barcode");
    setDuplicateName("");

    try {
      const response = await AxiosInstance.get(
        API_URLS.PRODUCT_BARCODE_LOOKUP,
        { params: { code } }
      );
      setDuplicateName(response.data.full_name || "an existing product");
    } catch (err) {
      console.log(err);
    } finally {
      setScanning(false);
    }
  };

  const handleCategoryChange = (event) => {
    const category = event.target.value;
    const pharma =
      CATEGORIES.find((item) => item.value === category)?.pharma ?? false;
    setValues((prev) => ({
      ...prev,
      category,
      is_pharma: pharmaTouched ? prev.is_pharma : pharma,
    }));
  };

  const handlePharmaChange = (event) => {
    setPharmaTouched(true);
    setValues((prev) => ({ ...prev, is_pharma: event.target.checked }));
  };

  const handleTracksExpiryChange = (event) => {
    const checked = event.target.checked;
    setValues((prev) => ({
      ...prev,
      tracks_expiry: checked,
      expiry_date: checked ? prev.expiry_date : "",
    }));
    clearError("expiry_date");
  };

  const handleAddBatchChange = (event) => {
    setValues((prev) => ({ ...prev, add_batch: event.target.checked }));
  };

  const handleImageChange = (event) => {
    setImage(event.target.files?.[0] || null);
    clearError("image");
  };

  const applyServerErrors = (data) => {
    const { fieldErrors, formError: message } = parseServerErrors(
      data,
      (key) => key in INITIAL_VALUES || key === "image",
      "Invalid product data."
    );
    setErrors(fieldErrors);
    setFormError(message);
  };

  const createProduct = async () => {
    try {
      const response = await AxiosInstance.post(
        API_URLS.PRODUCT_CREATE,
        buildPayload(values)
      );
      setCreatedProduct(response.data);
      onSuccess?.(response.data);
      return response.data;
    } catch (error) {
      const status = error.response?.status;
      const data = error.response?.data;

      if (status === 400 && data) {
        applyServerErrors(data);
      } else if (status === 409 && data) {
        if (data.field && data.field in INITIAL_VALUES) {
          setErrors({ [data.field]: data.message });
        } else {
          setFormError(data.message);
        }
      } else {
        setFormError("Something went wrong. Please try again.");
      }
      return null;
    }
  };

  const uploadImage = async (product) => {
    try {
      const formData = new FormData();
      formData.append("image", image);
      await AxiosInstance.post(API_URLS.PRODUCT_IMAGE(product.id), formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return true;
    } catch (error) {
      const imageErrors = error.response?.data?.errors?.image;
      setFormError(
        `Product created, but the image upload failed${
          imageErrors ? `: ${firstMessage(imageErrors)}` : "."
        } Choose an image and retry, or close.`
      );
      return false;
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setScanning(false);
    setSubmitting(true);
    setFormError("");

    try {
      let product = createdProduct;

      if (!product) {
        const validationErrors = validateProductForm(values, image);
        setErrors(validationErrors);
        if (Object.keys(validationErrors).length) return;

        product = await createProduct();
        if (!product) return;
      } else if (image) {
        const imageErrors = validateProductForm(INITIAL_VALUES, image);
        if (imageErrors.image) {
          setErrors({ image: imageErrors.image });
          return;
        }
      }

      if (image) {
        const uploaded = await uploadImage(product);
        if (!uploaded) return;
      }

      onClose?.();
    } finally {
      setSubmitting(false);
    }
  };

  const locked = Boolean(createdProduct);

  return (
    <div className="max-h-[85vh] overflow-y-auto p-1">
      <form onSubmit={handleSubmit} noValidate className="grid gap-0">
        <FormHeader title="Add Product" className="mb-4" />

        <fieldset
          disabled={locked || submitting}
          className="grid gap-0 border-0 p-0"
        >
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

          <div className="mb-2 grid gap-2">
            <button
              type="button"
              onClick={() => setScanning((prev) => !prev)}
              className={`min-h-9 w-fit cursor-pointer rounded-lg border-2 border-[#5b7a7e] bg-white px-3 font-semibold text-[#0b3c41] ${FOCUS_RING}`}
            >
              {scanning ? "Close scanner" : "Scan barcode"}
            </button>

            {scanning && <BarcodeScanner onScan={handleScan} />}

            {duplicateName && (
              <p
                role="status"
                className="m-0 rounded-lg border-2 border-[#b45309] bg-[#fffbeb] p-2 text-[0.875rem] font-semibold text-[#92400e]"
              >
                A product named "{duplicateName}" already uses this barcode.
                Submitting will likely be rejected.
              </p>
            )}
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
            <CheckboxField
              id="add_batch"
              label="Add first batch"
              checked={values.add_batch}
              onChange={handleAddBatchChange}
            />
          </div>

          {values.add_batch && (
            <div className="mb-2 rounded-lg border-2 border-[#c5d6d8] p-3">
              <h3 className="m-0 mb-2 text-lg font-bold text-[#0b3c41]">
                First Batch
              </h3>
              <BatchFields
                values={values}
                errors={errors}
                onChange={handleChange}
                tracksExpiry={values.tracks_expiry}
              />
            </div>
          )}
        </fieldset>

        <div className="mb-2 grid">
          <label htmlFor="image" className="font-semibold">
            Product Image
          </label>
          <input
            id="image"
            name="image"
            type="file"
            accept="image/*"
            onChange={handleImageChange}
            disabled={submitting}
            aria-describedby="image-error"
            aria-invalid={errors.image ? "true" : "false"}
            className={`${CONTROL_CLASSES} py-1 ${
              errors.image ? "border-[#991b1b]" : "border-[#5b7a7e]"
            } ${FOCUS_RING}`}
          />
          <span
            className="min-h-5 mb-1 text-[0.875rem] font-semibold text-[#991b1b]"
            id="image-error"
            aria-live="polite"
          >
            {errors.image}
          </span>
          {preview && (
            <img
              src={preview}
              alt="Selected product preview"
              className="h-24 w-24 rounded-lg border-2 border-[#c5d6d8] object-cover"
            />
          )}
        </div>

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
            {locked ? "Close" : "Cancel"}
          </button>
          <button
            type="submit"
            disabled={submitting}
            className={`min-h-10 cursor-pointer rounded-lg border-2 border-[#0b5f58] bg-[#0b5f58] px-4 font-semibold text-white disabled:opacity-60 ${FOCUS_RING}`}
          >
            {submitting
              ? "Saving..."
              : locked
              ? "Retry image upload"
              : "Add product"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default AddProductForm;
