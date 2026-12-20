export const buildBatchPayload = (values, tracksExpiry) => {
  const payload = {
    batch_code: values.batch_code.trim(),
    initial_qty: Number(values.initial_qty),
    total_cost: values.total_cost,
    expiry_date: tracksExpiry ? values.expiry_date : null,
  };
  if (values.received_date) {
    payload.received_date = values.received_date;
  }
  return payload;
};
