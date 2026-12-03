import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../../components/Form";
import FormHeader from "../../components/FormHeader";
import FormField from "../../components/FormField";
import Button from "../../components/Button";
import CSRFToken from "../../components/CSRFToken";
import { validateEmail } from "../../utils/validators";
import { API_URLS, ROUTES } from "../../config/urls";
import getCookie from "../../utils/getCookie";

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

  useEffect(() => {
    if (!oldEmail) navigate(ROUTES.REGISTER, { replace: true });
  }, [oldEmail, navigate]);

  useEffect(() => {
    return () => {
      clearTimeout(clearTimer.current);
      clearTimeout(redirectTimer.current);
    };
  }, []);

  const handleChange = (e) => {
    setEmail(e.target.value);
    clearTimeout(clearTimer.current);
    setError("");
    setSuccess("");
  };

  const handleBlur = () => {
    setError(validateEmail(email));
  };

  const handleCancel = () => {
    if (busy) return;
    setCancelling(true);
    navigate(ROUTES.VERIFY_EMAIL);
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
      const response = await fetch(API_URLS.CHANGE_EMAIL, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify({ email, token }),
      });

      if (response.ok) {
        sessionStorage.setItem("pendingEmail", email);
        setDone(true);
        setSuccess("Email updated successfully!");
        redirectTimer.current = setTimeout(() => {
          navigate(ROUTES.VERIFY_EMAIL);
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
      <FormHeader title="Confirm Email" />
      <p className="m-0 text-center text-[0.9375rem] text-[#41585c]">
        Please enter your email address.
      </p>

      <fieldset className="m-0 grid min-w-0 gap-4 border-0 p-0" disabled={busy}>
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
          className="text-center text-[0.875rem] font-semibold text-[#166534]"
          aria-live="polite"
        >
          {success}
        </span>

        <div className="grid grid-cols-2 gap-3">
          <Button
            type="button"
            variant="outline"
            onClick={handleCancel}
            fullWidth
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="solid"
            loading={loading}
            loadingText="Confirming..."
            fullWidth
          >
            Confirm
          </Button>
        </div>
      </fieldset>
    </Form>
  );
}

export default ChangeEmail;
