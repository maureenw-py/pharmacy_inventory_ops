import { useEffect, useId, useRef, useState } from "react";
import { Html5Qrcode, Html5QrcodeSupportedFormats } from "html5-qrcode";

const FORMATS = [
  Html5QrcodeSupportedFormats.EAN_13,
  Html5QrcodeSupportedFormats.EAN_8,
  Html5QrcodeSupportedFormats.UPC_A,
  Html5QrcodeSupportedFormats.UPC_E,
  Html5QrcodeSupportedFormats.CODE_128,
  Html5QrcodeSupportedFormats.ITF,
];

const SCANNER_CONFIG = {
  fps: 10,
  qrbox: (width, height) => ({
    width: Math.floor(width * 0.85),
    height: Math.floor(height * 0.5),
  }),
};

const ERROR_MESSAGES = {
  insecure: "Camera access requires localhost or HTTPS.",
  denied:
    "Camera permission was denied. Allow camera access in your browser settings and retry.",
  none: "No camera was found on this device.",
  busy: "The camera is in use by another application or tab.",
  unknown: "Could not start the camera.",
};

const checkDigit = (body) => {
  let sum = 0;
  for (let i = 0; i < body.length; i++) {
    const digit = Number(body[body.length - 1 - i]);
    sum += digit * (i % 2 === 0 ? 3 : 1);
  }
  return (10 - (sum % 10)) % 10;
};

const isValidGtin = (code) =>
  /^\d+$/.test(code) &&
  code.length >= 8 &&
  checkDigit(code.slice(0, -1)) === Number(code[code.length - 1]);

const expandUpcE = (text) => {
  let numberSystem = "0";
  let body = text;
  let check = null;
  if (text.length === 8) {
    numberSystem = text[0];
    body = text.slice(1, 7);
    check = text[7];
  } else if (text.length !== 6) {
    return null;
  }
  const [d1, d2, d3, d4, d5, d6] = body;
  let expanded;
  if ("012".includes(d6)) expanded = `${d1}${d2}${d6}0000${d3}${d4}${d5}`;
  else if (d6 === "3") expanded = `${d1}${d2}${d3}00000${d4}${d5}`;
  else if (d6 === "4") expanded = `${d1}${d2}${d3}${d4}00000${d5}`;
  else expanded = `${d1}${d2}${d3}${d4}${d5}0000${d6}`;
  const withSystem = numberSystem + expanded;
  const computed = String(checkDigit(withSystem));
  if (check !== null && check !== computed) return null;
  return withSystem + computed;
};

const normalize = (text, formatName) => {
  if (!/^\d+$/.test(text)) return formatName === "CODE_128" ? text : null;
  if (formatName === "UPC_E") {
    const upcA = expandUpcE(text);
    return upcA ? "0" + upcA : null;
  }
  if (formatName === "ITF") {
    return text.length === 14 && isValidGtin(text) ? text : null;
  }
  if (!isValidGtin(text)) return null;
  if (text.length === 12) return "0" + text;
  return text;
};

const mapError = (err) => {
  const text = `${err?.name ?? ""} ${err?.message ?? err}`;
  if (/NotAllowed|Permission/i.test(text)) return "denied";
  if (/NotFound|no camera|device not found/i.test(text)) return "none";
  if (/NotReadable|TrackStart|in use/i.test(text)) return "busy";
  return "unknown";
};

const getPreferredCamera = async () => {
  const cameras = await Html5Qrcode.getCameras();

  if (!cameras || cameras.length === 0) {
    throw new Error("No camera found");
  }

  return (
    cameras.find((camera) => /back|rear|environment/i.test(camera.label)) ||
    cameras[0]
  );
};

const startScanner = async (scanner, onDecode, isCancelled) => {
  const camera = await getPreferredCamera();

  if (isCancelled()) return;

  await scanner.start(camera.id, SCANNER_CONFIG, onDecode, () => {});
};

const cleanupScanner = async (scanner) => {
  try {
    if (scanner.isScanning) await scanner.stop();
  } catch (err) {
    console.error("Failed to stop scanner:", err);
  }

  try {
    scanner.clear();
  } catch (err) {
    console.error("Failed to clear scanner:", err);
  }
};

const createDecodeHandler = ({
  busyRef,
  lastRef,
  cooldownRef,
  onScanRef,
  setProcessing,
  isCancelled,
}) => {
  return async (text, result) => {
    if (busyRef.current) return;

    const formatName = result?.result?.format?.formatName;
    const code = normalize(text, formatName);

    if (!code) return;

    const now = Date.now();
    const last = lastRef.current;

    if (code === last.code && now - last.time < cooldownRef.current) {
      lastRef.current = { code, time: now };
      return;
    }

    busyRef.current = true;
    lastRef.current = { code, time: now };
    setProcessing(true);

    try {
      await onScanRef.current(code);
    } catch (err) {
      console.error(err);
    } finally {
      busyRef.current = false;
      lastRef.current = { code, time: Date.now() };

      if (!isCancelled()) setProcessing(false);
    }
  };
};

export default function BarcodeScanner({
  onScan,
  cooldownMs = 1500,
  className = "",
}) {
  const elementId = "scanner-" + useId().replace(/:/g, "");
  const [scannerState, setScannerState] = useState({
    status: "starting",
    errorType: null,
  });
  const [processing, setProcessing] = useState(false);
  const [attempt, setAttempt] = useState(0);

  const { status, errorType } = scannerState;

  const onScanRef = useRef(onScan);
  const cooldownRef = useRef(cooldownMs);
  const busyRef = useRef(false);
  const lastRef = useRef({ code: null, time: 0 });

  useEffect(() => {
    onScanRef.current = onScan;
    cooldownRef.current = cooldownMs;
  }, [onScan, cooldownMs]);

  useEffect(() => {
    if (!window.isSecureContext) {
      // eslint-disable-next-line
      setScannerState({
        status: "insecure",
        errorType: "insecure",
      });
      return;
    }

    let cancelled = false;

    const scanner = new Html5Qrcode(elementId, {
      formatsToSupport: FORMATS,
      verbose: false,
      experimentalFeatures: { useBarCodeDetectorIfSupported: true },
    });

    const handleDecode = createDecodeHandler({
      busyRef,
      lastRef,
      cooldownRef,
      onScanRef,
      setProcessing,
      isCancelled: () => cancelled,
    });

    const start = async () => {
      try {
        await startScanner(scanner, handleDecode, () => cancelled);

        if (!cancelled) {
          setScannerState({ status: "ready", errorType: null });
        }
      } catch (err) {
        if (!cancelled) {
          setScannerState({
            status: "error",
            errorType: mapError(err),
          });
        }
      }
    };

    const startPromise = start();

    return () => {
      cancelled = true;

      startPromise.then(
        () => cleanupScanner(scanner),
        () => cleanupScanner(scanner)
      );
    };
  }, [elementId, attempt]);

  const handleRetry = () => {
    setScannerState({ status: "starting", errorType: null });
    setAttempt((prev) => prev + 1);
  };

  return (
    <div className={`w-full max-w-md ${className}`}>
      <div className="relative overflow-hidden rounded-lg bg-black">
        <div
          id={elementId}
          className={
            status === "error" || status === "insecure" ? "hidden" : "w-full"
          }
        />

        {status === "starting" && (
          <div className="absolute inset-0 flex items-center justify-center text-sm text-gray-300">
            Starting camera...
          </div>
        )}

        {processing && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/60 text-sm font-medium text-white">
            Processing...
          </div>
        )}
      </div>

      {(status === "error" || status === "insecure") && (
        <div className="mt-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <p>{ERROR_MESSAGES[errorType]}</p>
          {errorType !== "insecure" && (
            <button
              type="button"
              onClick={handleRetry}
              className="mt-3 rounded bg-red-600 px-3 py-1.5 text-white hover:bg-red-700"
            >
              Retry
            </button>
          )}
        </div>
      )}
    </div>
  );
}
