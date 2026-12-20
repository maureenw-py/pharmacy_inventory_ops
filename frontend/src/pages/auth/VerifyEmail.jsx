import { useEffect, useRef, useState } from "react";
import { useNavigate, Navigate } from "react-router-dom";
import Form from "../../components/form/Form";
import FormHeader from "../../components/form/FormHeader";
import Button from "../../components/general/Button";
import CSRFToken from "../../components/misc/CSRFToken";
import { OTP_LENGTH, validateOtp } from "../../utils/validators";
import { FOCUS_RING } from "../../config/styles";
import { API_URLS, ROUTES } from "../../config/urls";
import getCookie from "../../utils/getCookie";

const EXPIRY_SECONDS = 600;
const RESEND_COOLDOWN_SECONDS = 60;
const SUCCESS_REDIRECT_DELAY_MS = 2000;
const MESSAGE_CLEAR_DELAY_MS = 5000;

const emptyOtp = () => Array(OTP_LENGTH).fill("");

const email = sessionStorage.getItem("pendingEmail");
const token = sessionStorage.getItem("verifyToken");

const formatTime = (totalSeconds) =>
  `${Math.floor(totalSeconds / 60)}:${String(totalSeconds % 60).padStart(
    2,
    "0"
  )}`;

function VerifyEmail() {
  const navigate = useNavigate();

  const [otp, setOtp] = useState(emptyOtp);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);
  const [verified, setVerified] = useState(false);
  const [redirectingToChange, setRedirectingToChange] = useState(false);
  const [expirySeconds, setExpirySeconds] = useState(EXPIRY_SECONDS);
  const [resendSeconds, setResendSeconds] = useState(RESEND_COOLDOWN_SECONDS);

  const inputRef = useRef([]);
  const clearTimerRef = useRef(null);
  const redirectTimerRef = useRef(null);

  const busy = verifying || resending || verified || redirectingToChange;
  const otpComplete = otp.every((digit) => digit !== "");

  useEffect(() => {
    inputRef.current[0]?.focus();
  }, []);

  useEffect(() => {
    if (expirySeconds <= 0) return;
    const id = setTimeout(() => setExpirySeconds((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [expirySeconds]);

  useEffect(() => {
    if (resendSeconds <= 0) return;
    const id = setTimeout(() => setResendSeconds((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [resendSeconds]);

  useEffect(() => {
    return () => {
      clearTimeout(clearTimerRef.current);
      clearTimeout(redirectTimerRef.current);
    };
  }, []);

  if (!email) return <Navigate to={ROUTES.REGISTER} replace />;

  const clearMessages = () => {
    setError("");
    setSuccess("");
  };

  const scheduleClearMessages = () => {
    clearTimeout(clearTimerRef.current);
    clearTimerRef.current = setTimeout(clearMessages, MESSAGE_CLEAR_DELAY_MS);
  };

  const focusInput = (index) => {
    setTimeout(() => inputRef.current[index]?.focus(), 0);
  };

  const fillFrom = (startIndex, digits) => {
    const next = [...otp];
    for (let i = 0; i < digits.length && startIndex + i < OTP_LENGTH; i++) {
      next[startIndex + i] = digits[i];
    }
    setOtp(next);
    inputRef.current[
      Math.min(startIndex + digits.length, OTP_LENGTH - 1)
    ]?.focus();
  };

  const handleChange = (e, index) => {
    clearMessages();
    const digits = e.target.value.replace(/\D/g, "");

    if (digits.length > 1) {
      fillFrom(index, digits);
      return;
    }

    const next = [...otp];
    next[index] = digits;
    setOtp(next);

    if (digits && index < OTP_LENGTH - 1) {
      inputRef.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (e, index) => {
    if (e.key === "Backspace" && otp[index] === "" && index > 0) {
      e.preventDefault();
      const next = [...otp];
      next[index - 1] = "";
      setOtp(next);
      inputRef.current[index - 1]?.focus();
    } else if (e.key === "ArrowLeft" && index > 0) {
      e.preventDefault();
      inputRef.current[index - 1]?.focus();
    } else if (e.key === "ArrowRight" && index < OTP_LENGTH - 1) {
      e.preventDefault();
      inputRef.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e, index) => {
    e.preventDefault();
    clearMessages();
    const digits = e.clipboardData.getData("text").replace(/\D/g, "");
    if (digits) fillFrom(index, digits);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    clearMessages();

    const code = otp.join("");
    const validationError = validateOtp(code);
    if (validationError) {
      setError(validationError);
      return;
    }

    setVerifying(true);
    try {
      const response = await fetch(API_URLS.VERIFY_EMAIL, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify({ email, otp: code }),
      });

      if (response.ok) {
        setVerified(true);
        setSuccess("Email verified successfully.");
        redirectTimerRef.current = setTimeout(() => {
          sessionStorage.clear();
          navigate(ROUTES.LOGIN);
        }, SUCCESS_REDIRECT_DELAY_MS);
      } else {
        const data = await response.json().catch(() => ({}));
        setError(data.message || "Something went wrong. Try again later.");
        focusInput(0);
      }
    } catch (err) {
      console.error(err.message);
      setError("Something went wrong. Try again later.");
      focusInput(0);
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    if (busy || resendSeconds > 0) return;

    clearMessages();
    setResending(true);
    try {
      const response = await fetch(API_URLS.RESEND_OTP, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        mode: "cors",
        body: JSON.stringify({ token }),
      });

      if (response.ok) {
        setOtp(emptyOtp());
        setExpirySeconds(EXPIRY_SECONDS);
        setResendSeconds(RESEND_COOLDOWN_SECONDS);
        setSuccess("A new OTP was sent successfully.");
      } else if (response.status === 429) {
        const retryAfter = Number(response.headers.get("Retry-After"));
        setResendSeconds(
          Number.isFinite(retryAfter) && retryAfter > 0
            ? Math.ceil(retryAfter)
            : 0
        );
        setError("It has not been up to a minute since the last OTP was sent.");
      } else {
        const data = await response.json().catch(() => ({}));
        setError(data.message || "Failed to resend OTP. Try again later.");
      }
    } catch (err) {
      console.error(err.message);
      setError("Failed to resend OTP. Try again later.");
    } finally {
      setResending(false);
      scheduleClearMessages();
      focusInput(0);
    }
  };

  const handleChangeEmail = () => {
    if (busy) return;
    clearMessages();
    setRedirectingToChange(true);
    navigate(ROUTES.CHANGE_EMAIL);
  };

  if (!email) return null;

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <FormHeader title="Verify Your Email" />

      <div className="grid gap-3 text-center text-[0.9375rem] text-[#41585c]">
        <p className="m-2">
          A verification code has been sent to <strong>{email}</strong>.
        </p>
        <p className="m-1 mb-4">
          Please check your inbox and enter the verification code below to
          verify your email address.{" "}
          {expirySeconds > 0 ? (
            <>
              <span>The code will expire in</span>{" "}
              <strong>{formatTime(expirySeconds)}</strong>.
            </>
          ) : (
            <>
              <span>The code has</span> <strong>expired</strong>.
            </>
          )}
        </p>
      </div>

      <fieldset className="m-0 grid min-w-0 gap-4 border-0 p-0" disabled={busy}>
        <div className="grid gap-1">
          <div className="flex justify-center gap-2">
            {otp.map((digit, index) => (
              <input
                // eslint-disable-next-line
                key={index}
                ref={(el) => (inputRef.current[index] = el)}
                type="text"
                inputMode="numeric"
                className={`h-11 w-full min-w-0 max-w-12 flex-1 rounded-lg border-2 bg-white p-0 text-center text-lg font-semibold ${
                  error ? "border-[#991b1b]" : "border-[#5b7a7e]"
                } ${FOCUS_RING}`}
                id={index === 0 ? "otp" : undefined}
                name={index === 0 ? "otp" : undefined}
                value={digit}
                onChange={(e) => handleChange(e, index)}
                onKeyDown={(e) => handleKeyDown(e, index)}
                onPaste={(e) => handlePaste(e, index)}
                onFocus={(e) => e.target.select()}
                autoComplete={index === 0 ? "one-time-code" : "off"}
                aria-label={`Digit ${index + 1} of ${OTP_LENGTH}`}
                aria-describedby="otp-error"
                aria-invalid={error ? "true" : "false"}
              />
            ))}
          </div>
          <span
            id="otp-error"
            className="min-h-5 text-center text-[0.875rem] font-semibold text-[#991b1b]"
            aria-live="polite"
          >
            {error}
          </span>
          <span
            className="text-center text-[0.875rem] font-semibold text-[#166534]"
            aria-live="polite"
          >
            {success}
          </span>
        </div>

        <Button
          type="submit"
          variant={otpComplete ? "solid" : "outline"}
          loading={verifying}
          loadingText="Verifying..."
          disabled={verified}
          fullWidth
        >
          Verify Email
        </Button>

        <div className="flex items-center justify-between gap-2 text-[0.9375rem] text-[#41585c]">
          <p className="m-0">
            <button
              type="button"
              className={`cursor-pointer border-0 bg-transparent p-0 font-semibold text-[#0b5f58] underline hover:text-[#0f766e] disabled:cursor-not-allowed disabled:no-underline disabled:opacity-60 ${FOCUS_RING}`}
              onClick={handleResend}
              disabled={busy || resendSeconds > 0}
            >
              {resending ? "Resending..." : "Resend code"}
            </button>
            {resendSeconds > 0 && !resending && (
              <>
                {" "}
                <span>in</span> <span>{formatTime(resendSeconds)}</span>
              </>
            )}
          </p>
          <p className="m-0">
            <button
              type="button"
              className={`cursor-pointer border-0 bg-transparent p-0 font-semibold text-[#0b5f58] underline hover:text-[#0f766e] disabled:cursor-not-allowed disabled:no-underline disabled:opacity-60 ${FOCUS_RING}`}
              onClick={handleChangeEmail}
              disabled={busy}
            >
              {redirectingToChange ? "Redirecting..." : "Change email"}
            </button>
          </p>
        </div>
      </fieldset>
    </Form>
  );
}

export default VerifyEmail;
