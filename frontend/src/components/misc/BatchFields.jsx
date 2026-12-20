import FormField from "../form/FormField";
import { todayISO } from "../../utils/validators";

function BatchFields({ values, errors, onChange, tracksExpiry }) {
  return (
    <>
      <FormField
        id="batch_code"
        label="Batch Code"
        value={values.batch_code}
        onChange={onChange}
        error={errors.batch_code}
        maxLength={80}
      />

      <div className="grid gap-x-3 sm:grid-cols-2">
        <FormField
          id="initial_qty"
          label="Quantity"
          type="number"
          value={values.initial_qty}
          onChange={onChange}
          error={errors.initial_qty}
          required
          min="1"
          step="1"
        />
        <FormField
          id="total_cost"
          label="Total Cost"
          type="number"
          value={values.total_cost}
          onChange={onChange}
          error={errors.total_cost}
          required
          min="0.01"
          step="0.01"
        />
      </div>

      <div className="grid gap-x-3 sm:grid-cols-2">
        <FormField
          id="received_date"
          label="Received Date"
          type="date"
          value={values.received_date}
          onChange={onChange}
          error={errors.received_date}
        />
        <FormField
          id="expiry_date"
          label="Expiry Date"
          type="date"
          value={values.expiry_date}
          onChange={onChange}
          error={errors.expiry_date}
          required={tracksExpiry}
          disabled={!tracksExpiry}
          min={todayISO()}
        />
      </div>
    </>
  );
}

export default BatchFields;
