import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../../components/form/Form";
import FormHeader from "../../components/form/FormHeader";
import FormField from "../../components/form/FormField";
import Button from "../../components/general/Button";
import CSRFToken from "../../components/misc/CSRFToken";
import FormLink from "../../components/form/FormLink";

import { validateField, validateForm } from "../../utils/validators";
import { API_URLS, ROUTES } from "../../config/urls";
import getCookie from "../../utils/getCookie";

const INITIAL_VALUES = { name: "", email: "", password: "", password2: "" };
const FIELD_ORDER = ["name", "email", "password", "password2"];

function Register() {
  const navigate = useNavigate();

  const [values, setValues] = useState(INITIAL_VALUES);
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const fieldRef = useRef({});

  const setFieldError = (field, error) =>
    setErrors((prev) => ({ ...prev, [field]: error }));

  const handleChange = (e) => {
    const { name, value } = e.target;
    const updated = { ...values, [name]: value };
    setValues(updated);

    if (errors[name]) {
      setFieldError(name, validateField(name, value, updated));
    }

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

    const { errors: newErrors, firstInvalid } = validateForm(
      FIELD_ORDER,
      values
    );
    setErrors(newErrors);

    if (firstInvalid) {
      fieldRef.current[firstInvalid]?.focus();
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(API_URLS.REGISTER, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        mode: "cors",
        body: JSON.stringify(values),
      });

      if (response.ok) {
        const result = await response.json();
        sessionStorage.setItem("pendingEmail", values.email);
        sessionStorage.setItem("verifyToken", result.token);
        navigate(ROUTES.VERIFY_EMAIL);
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

      <fieldset
        className="m-0 grid min-w-0 gap-0 border-0 p-0"
        disabled={loading}
      >
        <FormField
          ref={(el) => (fieldRef.current.name = el)}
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
          ref={(el) => (fieldRef.current.email = el)}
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
          ref={(el) => (fieldRef.current.password = el)}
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
          ref={(el) => (fieldRef.current.password2 = el)}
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

        <div
          className="min-h-5 text-center text-[0.875rem] font-semibold text-[#991b1b]"
          aria-live="polite"
        >
          {message}
        </div>

        <Button
          type="submit"
          loading={loading}
          loadingText="Registering..."
          fullWidth
        >
          Register
        </Button>
      </fieldset>

      <FormLink
        text="Already have an account?"
        linkText="Log in"
        to={ROUTES.LOGIN}
      />
    </Form>
  );
}

export default Register;
