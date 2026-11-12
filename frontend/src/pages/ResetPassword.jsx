import { useState, useRef, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Form from "../components/Form";
import FormHeader from "../components/FormHeader";
import FormField from "../components/FormField";
import Button from "../components/Button";
import CSRFToken from "../components/CSRFToken";
import { validateField, validateForm } from "../util/validators";

const FIELD_ORDER = ["password", "password2"];

const getCsrfToken = () =>
  document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

function ResetPassword() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [values, setValues] = useState({ password: "", password2: "" });
  const [errors, setErrors] = useState({ password: "", password2: "" });
  const [formMessage, setFormMessage] = useState("");
  const [messageType, setMessageType] = useState("error"); // "success" | "error"
  const [validating, setValidating] = useState(true);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const passwordRef = useRef(null);
  const password2Ref = useRef(null);
  const fieldRefs = { password: passwordRef, password2: password2Ref };

  const credentials = useRef({ uid: "", token: "" });
  const hasCheckedToken = useRef(false);
  const messageTimer = useRef(null);
  const redirectTimer = useRef(null);

  // Clear pending timers on unmount
  useEffect(() => {
    return () => {
      clearTimeout(messageTimer.current);
      clearTimeout(redirectTimer.current);
    };
  }, []);

  // Validate uid/token once on mount, then strip them from the URL
  useEffect(() => {
    if (hasCheckedToken.current) return;
    hasCheckedToken.current = true;

    const uid = searchParams.get("uid") || "";
    const token = searchParams.get("token") || "";
    credentials.current = { uid, token };

    // Remove uid and token from the address bar
    navigate("REACT ROUTE", { replace: true });

    const failAndRedirect = (message) => {
      setMessageType("error");
      setFormMessage(`${message} Redirecting...`);
      redirectTimer.current = setTimeout(() => navigate("REACT ROUTE"), 5000);
    };

    const checkToken = async () => {
      if (!uid || !token) {
        failAndRedirect("Invalid or missing reset link.");
        return;
      }

      try {
        const response = await fetch("API URL", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken(),
          },
          mode: "same-origin",
          body: JSON.stringify({ uid, token }),
        });

        if (response.ok) {
          setValidating(false);
        } else {
          const data = await response.json();
          failAndRedirect(data.message);
        }
      } catch (error) {
        console.error(error.message);
        failAndRedirect("Invalid attempt.");
      }
    };

    checkToken();
  }, [navigate, searchParams]);

  const clearMessage = () => {
    setFormMessage("");
    setMessageType("error");
  };

  const showError = (message) => {
    clearTimeout(messageTimer.current);
    setMessageType("error");
    setFormMessage(message);
    messageTimer.current = setTimeout(clearMessage, 5000);
  };

  const runValidation = (name, value, allValues) => {
    const error = validateField(name, value, allValues);
    setErrors((prev) => ({ ...prev, [name]: error }));
    return error;
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    const nextValues = { ...values, [name]: value };
    setValues(nextValues);

    // Only re-validate on input if the field already shows an error
    if (errors[name]) runValidation(name, value, nextValues);

    // Typing in password re-validates confirm password if it has a value
    if (name === "password" && nextValues.password2 !== "") {
      runValidation("password2", nextValues.password2, nextValues);
    }
  };

  const handleBlur = (e) => {
    const { name, value } = e.target;
    runValidation(name, value, values);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const { errors: formErrors, firstInvalid } = validateForm(
      FIELD_ORDER,
      values
    );
    setErrors(formErrors);

    if (firstInvalid) {
      fieldRefs[firstInvalid].current?.focus();
      return;
    }

    clearTimeout(messageTimer.current);
    clearMessage();
    setLoading(true);

    let succeeded = false;

    try {
      const response = await fetch("API URL", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrfToken(),
        },
        mode: "same-origin",
        body: JSON.stringify({
          uid: credentials.current.uid,
          token: credentials.current.token,
          password: values.password,
          password2: values.password2,
        }),
      });

      if (response.ok) {
        succeeded = true;
        setDone(true);
        setMessageType("success");
        setFormMessage("Password changed successfully!");
        redirectTimer.current = setTimeout(() => navigate("REACT ROUTE"), 2000);
      } else {
        const data = await response.json();
        showError(data.message);
      }
    } catch (error) {
      console.error(error.message);
      showError("Invalid attempt. Please try again later.");
    } finally {
      if (!succeeded) setLoading(false);
    }
  };

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <FormHeader title="Reset Password" />

      <div className="page-text">
        <p>Please enter a new password.</p>
      </div>

      <fieldset id="fieldset" disabled={validating || loading || done}>
        <FormField
          ref={passwordRef}
          id="password"
          label="New Password:"
          type="password"
          value={values.password}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.password}
          placeholder="Must be at least 8 characters"
          autoComplete="new-password"
          required
        />

        <FormField
          ref={password2Ref}
          id="password2"
          label="Confirm Password:"
          type="password"
          value={values.password2}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.password2}
          placeholder="Must match the password entered above"
          autoComplete="new-password"
          required
        />

        <div
          className={`form-group${
            formMessage && messageType === "error" ? " has-error" : ""
          }`}
        >
          <div
            id="form-message"
            className={messageType === "error" ? "error-message" : ""}
            aria-live="polite"
          >
            {formMessage}
          </div>
        </div>

        <Button
          id="submit-btn"
          type="submit"
          loading={loading}
          loadingText="Resetting..."
        >
          Reset
        </Button>
      </fieldset>
    </Form>
  );
}

export default ResetPassword;
