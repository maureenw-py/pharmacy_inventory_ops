// pages/ChangeEmail.jsx
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../components/Form";
import FormHeader from "../components/FormHeader";
import FormField from "../components/FormField";
import Button from "../components/Button";
import CSRFToken from "../components/CSRFToken";
import { validateEmail } from "../util/validators";

// Placeholders
const CHANGE_EMAIL_API_URL = "API URL";
const REGISTER_ROUTE = "REACT ROUTE";
const VERIFY_EMAIL_ROUTE = "REACT ROUTE";

const SUCCESS_REDIRECT_DELAY_MS = 2000;
const ERROR_CLEAR_DELAY_MS = 5000;

function ChangeEmail() {
  const navigate = useNavigate();

  const oldEmail = sessionStorage.getItem("pendingEmail");
  const token = sessionStorage.getItem("verifyToken");

  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const emailRef = useRef(null);
  const clearTimer = useRef(null);
  const redirectTimer = useRef(null);

  const busy = loading || done || cancelling;

  // Redirect if there is no pending email
  useEffect(() => {
    if (!oldEmail) navigate(REGISTER_ROUTE, { replace: true });
  }, [oldEmail, navigate]);

  // Cleanup timers on unmount
  useEffect(() => {
    return () => {
      clearTimeout(clearTimer.current);
      clearTimeout(redirectTimer.current);
    };
  }, []);

  const getCsrfToken = () =>
    document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

  const handleChange = (e) => {
    setEmail(e.target.value);
    clearTimeout(clearTimer.current);
    setError("");
    setSuccess("");
  };

  const handleBlur = () => {
    // Don't flag an empty field just because the user tabbed past it after cancelling etc.
    setError(validateEmail(email));
  };

  const handleCancel = () => {
    if (busy) return;
    setCancelling(true);
    navigate(VERIFY_EMAIL_ROUTE); // sessionStorage left untouched
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    clearTimeout(clearTimer.current);
    setSuccess("");

    const validationError = validateEmail(email);
    if (validationError) {
      setError(validationError);
      emailRef.current?.focus();
      return;
    }

    setError("");
    setLoading(true);

    try {
      const response = await fetch(CHANGE_EMAIL_API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrfToken(),
        },
        mode: "same-origin",
        body: JSON.stringify({ email, token }),
      });

      if (response.ok) {
        sessionStorage.setItem("pendingEmail", email);
        setDone(true);
        setSuccess("Email updated successfully!");
        redirectTimer.current = setTimeout(() => {
          navigate(VERIFY_EMAIL_ROUTE);
        }, SUCCESS_REDIRECT_DELAY_MS);
      } else {
        const data = await response.json().catch(() => ({}));
        setError(data.message || "Failed to change email. Try again later.");
        clearTimer.current = setTimeout(
          () => setError(""),
          ERROR_CLEAR_DELAY_MS
        );
      }
    } catch (err) {
      console.error(err.message);
      setError("Failed to change email. Try again later.");
      clearTimer.current = setTimeout(() => setError(""), ERROR_CLEAR_DELAY_MS);
    } finally {
      setLoading(false);
    }
  };

  if (!oldEmail) return null;

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <div className="container">
        <FormHeader title="Confirm Email" />
        <p className="page-text">Please enter your email address.</p>

        <fieldset disabled={busy}>
          <FormField
            ref={emailRef}
            id="email"
            label="Email: *"
            type="email"
            value={email}
            onChange={handleChange}
            onBlur={handleBlur}
            error={error}
            placeholder="e.g. janedoe@gmail.com"
            autoComplete="email"
            required
          />
          <span
            className="success-message"
            id="email-success"
            aria-live="polite"
          >
            {success}
          </span>

          <div className="two-buttons">
            <Button id="cancel-btn" type="button" onClick={handleCancel}>
              Cancel
            </Button>
            <Button
              id="submit-btn"
              type="submit"
              loading={loading}
              loadingText="Confirming..."
            >
              Confirm
            </Button>
          </div>
        </fieldset>
      </div>
    </Form>
  );
}

export default ChangeEmail;
