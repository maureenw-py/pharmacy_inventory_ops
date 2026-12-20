import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../../components/form/Form";
import FormHeader from "../../components/form/FormHeader";
import FormField from "../../components/form/FormField";
import Button from "../../components/general/Button";
import CSRFToken from "../../components/misc/CSRFToken";
import FormLink from "../../components/form/FormLink";
import { API_URLS, ROUTES } from "../../config/urls";
import { validateField, validateForm } from "../../utils/validators";
import getCookie from "../../utils/getCookie";
import { notify } from "../../components/general/Toast";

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
  const messageTimerRef = useRef(null);
  const fieldRefs = { email: emailRef, password: passwordRef };

  useEffect(() => {
    if (sessionStorage.getItem("logoutSuccess")) {
      sessionStorage.removeItem("logoutSuccess");
      notify.success("You've been logged out.");
    }
  }, []);

  useEffect(() => {
    return () => clearTimeout(messageTimerRef.current);
  }, []);

  const runValidation = (name, value) => {
    const error = validateField(name, value, values, VALIDATION_OPTIONS);
    setErrors((prev) => ({ ...prev, [name]: error }));
    return error;
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setValues((prev) => ({ ...prev, [name]: value }));
    if (errors[name]) runValidation(name, value);
  };

  const handleBlur = (e) => {
    const { name, value } = e.target;
    runValidation(name, value);
  };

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

    clearTimeout(messageTimerRef.current);
    setLoading(true);
    clearMessage();

    try {
      const response = await fetch(API_URLS.LOGIN, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify(values),
      });

      if (response.ok) {
        const results = await response.json();
        localStorage.setItem("access", results.tokens.access);
        localStorage.setItem("refresh", results.tokens.refresh);
        navigate(ROUTES.MANAGER_DASH);
        return;
      }

      const data = await response.json();
      setFormMessage(data.message);
    } catch (error) {
      console.error(error.message);
      setFormMessage("Invalid login attempt. Please try again later.");
    } finally {
      setLoading(false);
      messageTimerRef.current = setTimeout(clearMessage, 5000);
    }
  };

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <FormHeader title="Login" />

      <fieldset id="fieldset" disabled={loading} className="grid min-w-0 gap-1">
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

        <div className="min-h-4">
          <div
            id="form-message"
            className="text-[0.875rem] font-semibold text-[#991b1b]"
            aria-live="polite"
          >
            {formMessage}
          </div>
        </div>

        <Button
          id="submit-btn"
          type="submit"
          fullWidth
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
        to={ROUTES.FORGOT_PASSWORD}
      />
    </Form>
  );
}

export default Login;
