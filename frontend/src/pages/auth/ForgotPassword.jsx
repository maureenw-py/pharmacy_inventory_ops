import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";

import Form from "../../components/form/Form";
import FormHeader from "../../components/form/FormHeader";
import FormField from "../../components/form/FormField";
import Button from "../../components/general/Button";
import CSRFToken from "../../components/misc/CSRFToken";

import { validateEmail } from "../../utils/validators";
import { API_URLS, ROUTES } from "../../config/urls";
import getCookie from "../../utils/getCookie";

function ForgotPassword() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState("");
  const [formMessage, setFormMessage] = useState("");
  const [messageType, setMessageType] = useState("error");
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  const emailRef = useRef(null);
  const messageTimerRef = useRef(null);

  useEffect(() => {
    return () => clearTimeout(messageTimerRef.current);
  }, []);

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

  const handleChange = (e) => {
    const { value } = e.target;
    setEmail(value);
    if (emailError) setEmailError(validateEmail(value));
    if (messageType === "error" && formMessage) {
      clearTimeout(messageTimerRef.current);
      clearMessage();
    }
  };

  const handleBlur = (e) => {
    setEmailError(validateEmail(e.target.value));
  };

  const handleReturn = () => {
    navigate(ROUTES.LOGIN);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const error = validateEmail(email);
    setEmailError(error);
    if (error) {
      emailRef.current?.focus();
      return;
    }

    clearTimeout(messageTimerRef.current);
    clearMessage();
    setLoading(true);

    try {
      const response = await fetch(API_URLS.FORGOT_PASSWORD, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify({ email }),
      });

      if (response.ok) {
        setSent(true);
        setMessageType("success");
        setFormMessage(
          "Reset instructions have been sent successfully! Check your email."
        );
      } else {
        const data = await response.json();
        showError(data.message);
      }
    } catch (err) {
      console.error(err.message);
      showError("Something went wrong. Please try again later.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Form onSubmit={handleSubmit}>
      <CSRFToken />
      <FormHeader title="Forgot Password?" />

      <p className="m-0 text-center text-[0.9375rem] text-[#41585c]">
        No worries, we'll send you reset instructions.
      </p>

      <fieldset
        className="m-0 grid min-w-0 gap-4 border-0 p-0"
        disabled={loading || sent}
      >
        <FormField
          ref={emailRef}
          id="email"
          label="Email:"
          type="email"
          value={email}
          onChange={handleChange}
          onBlur={handleBlur}
          error={emailError}
          placeholder="Please enter your email address"
          autoComplete="email"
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

        <div className="grid grid-cols-2 gap-3">
          <Button
            type="button"
            variant="outline"
            onClick={handleReturn}
            fullWidth
          >
            ← Return
          </Button>
          <Button
            type="submit"
            variant="solid"
            loading={loading}
            loadingText="Sending..."
            fullWidth
          >
            {sent ? "Sent" : "Send Email"}
          </Button>
        </div>
      </fieldset>
    </Form>
  );
}

export default ForgotPassword;
