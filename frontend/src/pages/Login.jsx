import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../components/Form";
import FormHeader from "../components/FormHeader";
import FormField from "../components/FormField";
import FormLink from "../components/FormLink";
import Button from "../components/Button";
import { validateField, validateForm } from "../util/validators";
import CSRFToken from "../components/CSRFToken";

const FIELD_ORDER = ["email", "password"];
const VALIDATION_OPTIONS = { checkLength: false };

function Login() {
  const navigate = useNavigate();

  const [values, setValues] = useState({ email: "", password: "" });
  const [errors, setErrors] = useState({ email: "", password: "" });
  const [formMessage, setFormMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const emailRef = useRef(null);
  const passwordRef = useRef(null);
  const messageTimer = useRef(null);
  const fieldRefs = { email: emailRef, password: passwordRef };

  // Clear pending timer on unmount
  useEffect(() => {
    return () => clearTimeout(messageTimer.current);
  }, []);

  const runValidation = (name, value) => {
    const error = validateField(name, value, values, VALIDATION_OPTIONS);
    setErrors((prev) => ({ ...prev, [name]: error }));
    return error;
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    // Only re-validate on input if the field already shows an error
    if (errors[name]) runValidation(name, value);
  };

  const handleBlur = (e) => {
    const { name, value } = e.target;
    runValidation(name, value);
  };

  const getCsrfToken = () =>
    document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

  const clearMessage = () => setFormMessage("");

  const handleSubmit = async (e) => {
    e.preventDefault();

    const { errors: formErrors, firstInvalid } = validateForm(
      FIELD_ORDER,
      values,
      VALIDATION_OPTIONS
    );
    setErrors(formErrors);

    if (firstInvalid) {
      fieldRefs[firstInvalid].current?.focus();
      return;
    }

    clearTimeout(messageTimer.current);
    setLoading(true);
    clearMessage();

    try {
      const response = await fetch("API URL", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrfToken(),
        },
        mode: "same-origin",
        body: JSON.stringify(values),
      });

      if (response.ok) {
        navigate("REACT ROUTE");
        return;
      }

      const data = await response.json();
      setFormMessage(data.message);
    } catch (error) {
      console.error(error.message);
      setFormMessage("Invalid login attempt. Please try again later.");
    } finally {
      setLoading(false);
      messageTimer.current = setTimeout(clearMessage, 5000);
    }
  };

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <FormHeader title="Login" />

      <fieldset id="fieldset" disabled={loading}>
        <FormField
          ref={emailRef}
          id="email"
          label="Email:"
          type="email"
          value={values.email}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.email}
          placeholder="e.g. janedoe@gmail.com"
          autoComplete="email"
          required
        />

        <FormField
          ref={passwordRef}
          id="password"
          label="Password:"
          type="password"
          value={values.password}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.password}
          placeholder="Please enter your password"
          autoComplete="current-password"
          required
        />

        <div className={`form-group${formMessage ? " has-error" : ""}`}>
          <div id="form-message" className="error-message" aria-live="polite">
            {formMessage}
          </div>
        </div>

        <Button
          id="submit-btn"
          type="submit"
          loading={loading}
          loadingText="Logging In..."
        >
          Log In
        </Button>
      </fieldset>

      <FormLink
        id="bottom-link"
        text="Forgot password?"
        linkText="Click here"
        to="REACT ROUTE"
      />
    </Form>
  );
}

export default Login;
