import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../components/Form";
import FormHeader from "../components/FormHeader";
import FormField from "../components/FormField";
import Button from "../components/Button";
import FormLink from "../components/FormLink";
import CSRFToken from "../components/CSRFToken";
import { validateField, validateForm } from "../utils/validators";

const REGISTER_URL = "API URL";
const VERIFY_EMAIL_ROUTE = "REACT ROUTES";
const LOGIN_ROUTE = "REACT ROUTES";

const INITIAL_VALUES = { name: "", email: "", password: "", password2: "" };
const FIELD_ORDER = ["name", "email", "password", "password2"];

function Register() {
  const navigate = useNavigate();

  const [values, setValues] = useState(INITIAL_VALUES);
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const fieldRefs = useRef({});

  const setFieldError = (field, error) =>
    setErrors((prev) => ({ ...prev, [field]: error }));

  const handleChange = (e) => {
    const { name, value } = e.target;
    const updated = { ...values, [name]: value };
    setValues(updated);

    // Only re-validate on typing if the field already shows an error
    if (errors[name]) {
      setFieldError(name, validateField(name, value, updated));
    }

    // Keep the confirm field in sync when the password changes
    if (name === "password" && updated.password2 !== "") {
      setFieldError(
        "password2",
        validateField("password2", updated.password2, updated)
      );
    }
  };

  const handleBlur = (e) => {
    const { name, value } = e.target;
    setFieldError(name, validateField(name, value, values));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setMessage("");

    const csrfToken = event.currentTarget.elements.csrfmiddlewaretoken.value;

    const { errors: newErrors, firstInvalid } = validateForm(
      FIELD_ORDER,
      values
    );
    setErrors(newErrors);

    if (firstInvalid) {
      fieldRefs.current[firstInvalid]?.focus();
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(REGISTER_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken,
        },
        mode: "same-origin",
        body: JSON.stringify(values),
      });

      if (response.ok) {
        const result = await response.json();
        sessionStorage.setItem("pendingEmail", values.email);
        sessionStorage.setItem("verifyToken", result.token);
        navigate(VERIFY_EMAIL_ROUTE);
      } else {
        const data = await response.json();
        setMessage(data.message || "Something went wrong. Try again later");
      }
    } catch (error) {
      console.error(error.message);
      setMessage("Something went wrong. Try again later");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <FormHeader title="Register" />

      <fieldset id="fieldset" disabled={loading}>
        <FormField
          ref={(el) => (fieldRefs.current.name = el)}
          id="name"
          label="Name: *"
          type="text"
          value={values.name}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.name}
          placeholder="e.g. Jane"
          autoComplete="name"
          required
        />

        <FormField
          ref={(el) => (fieldRefs.current.email = el)}
          id="email"
          label="Email: *"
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
          ref={(el) => (fieldRefs.current.password = el)}
          id="password"
          label="Password: *"
          type="password"
          value={values.password}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.password}
          placeholder="Must be at least 8 characters long"
          autoComplete="new-password"
          minLength={8}
          required
        />

        <FormField
          ref={(el) => (fieldRefs.current.password2 = el)}
          id="password2"
          label="Confirm Password: *"
          type="password"
          value={values.password2}
          onChange={handleChange}
          onBlur={handleBlur}
          error={errors.password2}
          placeholder="Must match the password entered above"
          autoComplete="new-password"
          minLength={8}
          required
        />

        <div id="form-message" aria-live="polite">
          {message}
        </div>

        <Button
          id="submitBtn"
          type="submit"
          loading={loading}
          loadingText="Registering..."
        >
          Register
        </Button>
      </fieldset>

      <FormLink
        id="login-link"
        text="Already have an account?"
        linkText="Log in"
        to={LOGIN_ROUTE}
      />
    </Form>
  );
}

export default Register;
