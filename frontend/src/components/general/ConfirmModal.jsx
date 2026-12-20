import { btnSecondary } from "../../pages/inventory/lib/styles";

const colorClasses = {
  red: "bg-red-600 hover:bg-red-700",
  green: "bg-green-600 hover:bg-green-700",
};

const ConfirmModal = ({
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
  busy,
  color,
}) => (
  <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
    <div className="w-full max-w-sm rounded-xl bg-white p-6 shadow-xl">
      <h3 className="text-2xl p-4 font-semibold text-[#0f2a2e] text-center capitalize">
        {title}
      </h3>
      <p className="mt-2 text-sm text-[#41585c]">{message}</p>
      <div className="mt-6 flex justify-between px-15">
        <button onClick={onCancel} disabled={busy} className={btnSecondary}>
          Cancel
        </button>
        <button
          onClick={onConfirm}
          disabled={busy}
          className={`rounded-lg px-4 py-2 text-sm font-medium text-white disabled:opacity-50 ${colorClasses[color]}`}
        >
          {busy ? "Working..." : confirmLabel}
        </button>
      </div>
    </div>
  </div>
);

export default ConfirmModal;
