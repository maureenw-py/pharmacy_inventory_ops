// pages/VerifyEmail.jsx
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../components/Form";
import FormHeader from "../components/FormHeader";
import Button from "../components/Button";
import CSRFToken from "../components/CSRFToken";
import { OTP_LENGTH, validateOtp } from "../util/validators";

// Placeholders
const VERIFY_EMAIL_API_URL = "API URL";
const RESEND_OTP_API_URL = "API URL";
const REGISTER_ROUTE = "REACT ROUTE";
const LOGIN_ROUTE = "REACT ROUTE";
const CHANGE_EMAIL_ROUTE = "REACT ROUTE";

const EXPIRY_SECONDS = 600;
const RESEND_COOLDOWN_SECONDS = 60;
const SUCCESS_REDIRECT_DELAY_MS = 2000;
const MESSAGE_CLEAR_DELAY_MS = 5000;

const emptyOtp = () => Array(OTP_LENGTH).fill("");

const formatTime = (totalSeconds) =>
  `${Math.floor(totalSeconds / 60)}:${String(totalSeconds % 60).padStart(
    2,
    "0"
  )}`;

function VerifyEmail() {
  const navigate = useNavigate();

  const email = sessionStorage.getItem("pendingEmail");
  const token = sessionStorage.getItem("verifyToken");

  const [otp, setOtp] = useState(emptyOtp);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);
  const [verified, setVerified] = useState(false);
  const [redirectingToChange, setRedirectingToChange] = useState(false);
  const [expirySeconds, setExpirySeconds] = useState(EXPIRY_SECONDS);
  const [resendSeconds, setResendSeconds] = useState(RESEND_COOLDOWN_SECONDS);

  const inputRefs = useRef([]);
  const clearTimer = useRef(null);
  const redirectTimer = useRef(null);

  const busy = verifying || resending || verified || redirectingToChange;
  const otpComplete = otp.every((digit) => digit !== "");

  // Redirect if there is no pending email
  useEffect(() => {
    if (!email) navigate(REGISTER_ROUTE, { replace: true });
  }, [email, navigate]);

  // Focus first input on mount
  useEffect(() => {
    inputRefs.current[0]?.focus();
  }, []);

  // OTP expiry countdown
  useEffect(() => {
    if (expirySeconds <= 0) return;
    const id = setTimeout(() => setExpirySeconds((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [expirySeconds]);

  // Resend cooldown countdown
  useEffect(() => {
    if (resendSeconds <= 0) return;
    const id = setTimeout(() => setResendSeconds((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [resendSeconds]);

  // Cleanup timers on unmount
  useEffect(() => {
    return () => {
      clearTimeout(clearTimer.current);
      clearTimeout(redirectTimer.current);
    };
  }, []);

  const clearMessages = () => {
    setError("");
    setSuccess("");
  };

  const scheduleClearMessages = () => {
    clearTimeout(clearTimer.current);
    clearTimer.current = setTimeout(clearMessages, MESSAGE_CLEAR_DELAY_MS);
  };

  const focusInput = (index) => {
    setTimeout(() => inputRefs.current[index]?.focus(), 0);
  };

  const getCsrfToken = () =>
    document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

  // Fill digits starting at an index (used for paste and autofill)
  const fillFrom = (startIndex, digits) => {
    const next = [...otp];
    for (let i = 0; i < digits.length && startIndex + i < OTP_LENGTH; i++) {
      next[startIndex + i] = digits[i];
    }
    setOtp(next);
    inputRefs.current[
      Math.min(startIndex + digits.length, OTP_LENGTH - 1)
    ]?.focus();
  };

  const handleChange = (e, index) => {
    clearMessages();
    const digits = e.target.value.replace(/\D/g, ""); // block non-numeric

    if (digits.length > 1) {
      // Autofill or multi-character input
      fillFrom(index, digits);
      return;
    }

    const next = [...otp];
    next[index] = digits; // "" or a single digit
    setOtp(next);

    if (digits && index < OTP_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (e, index) => {
    if (e.key === "Backspace" && otp[index] === "" && index > 0) {
      e.preventDefault();
      const next = [...otp];
      next[index - 1] = "";
      setOtp(next);
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === "ArrowLeft" && index > 0) {
      e.preventDefault();
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === "ArrowRight" && index < OTP_LENGTH - 1) {
      e.preventDefault();
      inputRefs.current[index + 1]?.focus();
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
      const response = await fetch(VERIFY_EMAIL_API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, otp: code }),
      });

      if (response.ok) {
        setVerified(true);
        setSuccess("Email verified successfully.");
        redirectTimer.current = setTimeout(() => {
          sessionStorage.clear();
          navigate(LOGIN_ROUTE);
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
      const response = await fetch(RESEND_OTP_API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrfToken(),
        },
        mode: "same-origin",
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
    navigate(CHANGE_EMAIL_ROUTE); // pendingEmail and verifyToken stay in sessionStorage
  };

  if (!email) return null;

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <div className="container">
        <header>
          <i className="bx bxs-check-shield"></i>
        </header>

        <FormHeader title="Verify Your Email" />

        <div className="page-text">
          <p>
            A verification code has been sent to <strong>{email}</strong>.
          </p>
          <br />
          <p>
            Please check your inbox and enter the verification code below to
            verify your email address.{" "}
            {expirySeconds > 0 ? (
              <>
                <span id="timer-sentence">The code will expire in</span>{" "}
                <strong id="timer">{formatTime(expirySeconds)}</strong>.
              </>
            ) : (
              <>
                <span id="timer-sentence">The code has</span>{" "}
                <strong id="timer">expired</strong>.
              </>
            )}
          </p>
        </div>

        <fieldset id="fieldset" disabled={busy}>
          <div className={`form-group${error ? " has-error" : ""}`}>
            <div className="input-field">
              {otp.map((digit, index) => (
                <input
                  key={index}
                  ref={(el) => (inputRefs.current[index] = el)}
                  type="text"
                  inputMode="numeric"
                  className="otp-input"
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
            <span id="otp-error" className="error-message" aria-live="polite">
              {error}
            </span>
            <span
              id="otp-success"
              className="success-message"
              aria-live="polite"
            >
              {success}
            </span>
          </div>

          <Button
            id="submit-btn"
            type="submit"
            className={otpComplete ? "active" : ""}
            loading={verifying}
            loadingText="Verifying..."
            disabled={verified}
          >
            Verify Email
          </Button>

          <div id="links-container">
            <p>
              <button
                type="button"
                id="resend-otp"
                className="link"
                onClick={handleResend}
                disabled={busy || resendSeconds > 0}
              >
                {resending ? "Resending..." : "Resend code"}
              </button>
              {resendSeconds > 0 && !resending && (
                <>
                  {" "}
                  <span id="resend-sentence" className="blue">
                    in
                  </span>{" "}
                  <span id="resend-timer" className="blue">
                    {formatTime(resendSeconds)}
                  </span>
                </>
              )}
            </p>
            <p>
              <button
                type="button"
                id="change-email"
                className="link"
                onClick={handleChangeEmail}
                disabled={busy}
              >
                {redirectingToChange ? "Redirecting..." : "Change email"}
              </button>
            </p>
          </div>
        </fieldset>
      </div>
    </Form>
  );
}

export default VerifyEmail;
