import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import Form from "../components/Form";
import FormHeader from "../components/FormHeader";
import FormField from "../components/FormField";
import Button from "../components/Button";
import CSRFToken from "../components/CSRFToken";
import { validateEmail } from "../util/validators";

const getCsrfToken = () =>
  document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

function ForgotPassword() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState("");
  const [formMessage, setFormMessage] = useState("");
  const [messageType, setMessageType] = useState("error"); // "success" | "error"
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  const emailRef = useRef(null);
  const messageTimer = useRef(null);

  // Clear pending timer on unmount
  useEffect(() => {
    return () => clearTimeout(messageTimer.current);
  }, []);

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

  const handleChange = (e) => {
    const { value } = e.target;
    setEmail(value);
    // Only re-validate on input if the field already shows an error
    if (emailError) setEmailError(validateEmail(value));
    // Typing clears any lingering error message (not the success message)
    if (messageType === "error" && formMessage) {
      clearTimeout(messageTimer.current);
      clearMessage();
    }
  };

  const handleBlur = (e) => {
    setEmailError(validateEmail(e.target.value));
  };

  const handleReturn = () => {
    navigate("REACT ROUTE");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    const error = validateEmail(email);
    setEmailError(error);
    if (error) {
      emailRef.current?.focus();
      return;
    }

    clearTimeout(messageTimer.current);
    clearMessage();
    setLoading(true);

    try {
      const response = await fetch("API URL", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrfToken(),
        },
        mode: "same-origin",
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

      <div className="page-text">
        <p>No worries, we'll send you reset instructions.</p>
      </div>

      <fieldset id="fieldset" disabled={loading || sent}>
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

        <div className="two-buttons">
          <Button id="cancel-btn" type="button" onClick={handleReturn}>
            ← Return
          </Button>
          <Button
            id="submit-btn"
            type="submit"
            loading={loading}
            loadingText="Sending..."
          >
            {sent ? "Sent" : "Send Email"}
          </Button>
        </div>
      </fieldset>
    </Form>
  );
}

export default ForgotPassword;
