import { useState } from "react";
import AxiosInstance from "../../api/api";
import { API_URLS } from "../../config/urls";
import { FOCUS_RING } from "../../config/styles";
import BarcodeScanner from "./BarcodeScanner";

function BarcodeLookup({ onFound, disabled = false }) {
  const [scanning, setScanning] = useState(false);
  const [message, setMessage] = useState("");

  const handleScan = async (code) => {
    setScanning(false);
    setMessage("");
    try {
      const response = await AxiosInstance.get(
        API_URLS.PRODUCT_BARCODE_LOOKUP,
        { params: { code } }
      );
      onFound(response.data);
    } catch (error) {
      setMessage(
        error.response?.status === 404
          ? "No product found for this barcode."
          : "Barcode lookup failed. Please try again."
      );
    }
  };

  return (
    <div className="mb-2 grid gap-2">
      <button
        type="button"
        disabled={disabled}
        onClick={() => {
          setMessage("");
          setScanning((prev) => !prev);
        }}
        className={`min-h-9 w-fit cursor-pointer rounded-lg border-2 border-[#5b7a7e] bg-white px-3 font-semibold text-[#0b3c41] disabled:opacity-60 ${FOCUS_RING}`}
      >
        {scanning ? "Close scanner" : "Scan barcode"}
      </button>

      {scanning && <BarcodeScanner onScan={handleScan} />}

      {message && (
        <p
          role="status"
          className="m-0 rounded-lg border-2 border-[#b45309] bg-[#fffbeb] p-2 text-[0.875rem] font-semibold text-[#92400e]"
        >
          {message}
        </p>
      )}
    </div>
  );
}

export default BarcodeLookup;
