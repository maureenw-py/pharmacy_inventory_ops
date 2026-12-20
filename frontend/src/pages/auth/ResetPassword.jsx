import { useState, useRef, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Form from "../../components/form/Form";
import FormHeader from "../../components/form/FormHeader";
import FormField from "../../components/form/FormField";
import Button from "../../components/general/Button";
import CSRFToken from "../../components/misc/CSRFToken";
import { validateField, validateForm } from "../../utils/validators";
import { API_URLS, ROUTES } from "../../config/urls";
import getCookie from "../../utils/getCookie";

const FIELD_ORDER = ["password", "password2"];

function ResetPassword() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [values, setValues] = useState({ password: "", password2: "" });
  const [errors, setErrors] = useState({ password: "", password2: "" });
  const [formMessage, setFormMessage] = useState("");
  const [messageType, setMessageType] = useState("error");
  const [validating, setValidating] = useState(true);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const passwordRef = useRef(null);
  const password2Ref = useRef(null);
  const fieldRefs = { password: passwordRef, password2: password2Ref };

  const credentialsRef = useRef({ uid: "", token: "" });
  const hasCheckedTokenRef = useRef(false);
  const messageTimerRef = useRef(null);
  const redirectTimerRef = useRef(null);

  useEffect(() => {
    return () => {
      clearTimeout(messageTimerRef.current);
      clearTimeout(redirectTimerRef.current);
    };
  }, []);

  useEffect(() => {
    if (hasCheckedTokenRef.current) return;
    hasCheckedTokenRef.current = true;

    const uid = searchParams.get("uid") || "";
    const token = searchParams.get("token") || "";
    credentialsRef.current = { uid, token };
    navigate(ROUTES.RESET_PASSWORD, { replace: true });

    const failAndRedirect = (message) => {
      setMessageType("error");
      setFormMessage(`${message} Redirecting...`);
      redirectTimerRef.current = setTimeout(() => navigate(ROUTES.LOGIN), 5000);
    };

    const checkToken = async () => {
      if (!uid || !token) {
        failAndRedirect("Invalid or missing reset link.");
        return;
      }

      try {
        const response = await fetch(API_URLS.VALIDATE_RESET_TOKEN, {
          method: "POST",
          credentialsRef: "include",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCookie("csrftoken"),
          },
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
    clearTimeout(messageTimerRef.current);
    setMessageType("error");
    setFormMessage(message);
    messageTimerRef.current = setTimeout(clearMessage, 5000);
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

    if (errors[name]) runValidation(name, value, nextValues);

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

    clearTimeout(messageTimerRef.current);
    clearMessage();
    setLoading(true);

    let succeeded = false;

    try {
      const response = await fetch(API_URLS.RESET_PASSWORD, {
        method: "POST",
        credentialsRef: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify({
          uid: credentialsRef.current.uid,
          token: credentialsRef.current.token,
          password: values.password,
          password2: values.password2,
        }),
      });

      if (response.ok) {
        succeeded = true;
        setDone(true);
        setMessageType("success");
        setFormMessage("Password changed successfully!");
        redirectTimerRef.current = setTimeout(
          () => navigate(ROUTES.LOGIN),
          2000
        );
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

      <p className="m-0 text-center text-[0.9375rem] text-[#41585c]">
        Please enter a new password.
      </p>

      <fieldset
        className="m-0 grid min-w-0 gap-4 border-0 p-0"
        disabled={validating || loading || done}
      >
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
          className={`min-h-5 text-center text-[0.875rem] font-semibold ${
            messageType === "error" ? "text-[#991b1b]" : "text-[#166534]"
          }`}
          aria-live="polite"
        >
          {formMessage}
        </div>

        <Button
          type="submit"
          loading={loading}
          loadingText="Resetting..."
          fullWidth
        >
          Reset
        </Button>
      </fieldset>
    </Form>
  );
}

export default ResetPassword;
