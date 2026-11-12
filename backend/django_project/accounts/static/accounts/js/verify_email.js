const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;
const token = sessionStorage.getItem("verifyToken");
const email = sessionStorage.getItem("pendingEmail");
const inputs = document.querySelectorAll(".otp-input"),
  button = document.querySelector("button");
const resendLink = document.querySelector("#resend-otp");
const changeEmailLink = document.querySelector("#change-email");
const form = document.querySelector("#form");
const errorMessage = document.querySelector("#otp-error");
const successMessage = document.querySelector("#otp-success");
const fieldset = document.querySelector("#fieldset");
const submitBtn = document.querySelector("#submit-btn");
const otpTimer = document.getElementById("timer");
const resendTimerDisplay = document.getElementById("resend-timer");
const timerSentence = document.getElementById("timer-sentence");
const resendSentence = document.getElementById("resend-sentence");
let timer;
let resendTimer;

if (!email) {
  window.location.href = "/api/accounts/pages/register/";
} else {
  document.getElementById("user-email").textContent = email;
}

function expiryCountdown() {
  clearInterval(timer);
  timerSentence.textContent = "The code will expire in";
  otpTimer.textContent = "10:00";

  let min = 10;
  let sec = 0;

  timer = setInterval(function () {
    sec--;

    if (sec < 0 && min > 0) {
      min--;
      sec = 59;
    } else if (sec < 0 && min === 0) {
      clearInterval(timer);
      otpTimer.textContent = "expired";
      timerSentence.textContent = "The code has";
      return;
    }

    if (sec < 10) {
      otpTimer.textContent = `${min}:0${sec}`;
    } else {
      otpTimer.textContent = `${min}:${sec}`;
    }
  }, 1000);
}

function resendCountdown() {
  clearInterval(resendTimer);
  resendSentence.textContent = "in ";
  resendTimerDisplay.textContent = "1:00";

  let min = 1;
  let sec = 0;

  resendTimer = setInterval(function () {
    sec--;

    if (sec < 0 && min > 0) {
      min--;
      sec = 59;
    } else if (sec < 0 && min === 0) {
      clearInterval(resendTimer);
      resendTimerDisplay.textContent = "";
      resendSentence.textContent = "";
      return;
    }

    if (sec < 10) {
      resendTimerDisplay.textContent = `${min}:0${sec}`;
    } else {
      resendTimerDisplay.textContent = `${min}:${sec}`;
    }
  }, 1000);
}

inputs.forEach((input, index1) => {
  let wasEmpty = false;

  input.addEventListener("input", clearMessages);

  input.addEventListener("keydown", (e) => {
    wasEmpty = input.value === "";
  });

  input.addEventListener("keyup", (e) => {
    const currentInput = input,
      nextInput = input.nextElementSibling,
      prevInput = input.previousElementSibling;

    if (currentInput.value.length > 1) {
      currentInput.value = "";
      return;
    }

    if (
      nextInput &&
      nextInput.hasAttribute("disabled") &&
      currentInput.value !== ""
    ) {
      nextInput.removeAttribute("disabled");
      nextInput.focus();
    }

    if (e.key === "Backspace" && wasEmpty && prevInput) {
      inputs.forEach((input, index2) => {
        if (index1 <= index2) {
          input.setAttribute("disabled", true);
          input.value = "";
        }
      });
      prevInput.focus();
    }

    if (!inputs[5].disabled && inputs[5].value !== "") {
      button.classList.add("active");
      return;
    }
    button.classList.remove("active");
  });
});

function disableForm() {
  resendLink.disabled = true;
  changeEmailLink.disabled = true;
  fieldset.disabled = true;
}

function clearMessages() {
  errorMessage.textContent = "";
  successMessage.textContent = "";
  errorMessage.parentElement.classList.remove("has-error");
}

async function resendOTP() {
  disableForm();
  clearMessages();
  resendLink.textContent = "Resending...";
  resendTimerDisplay.textContent = "";
  resendSentence.textContent = "";
  const url = "/api/accounts/resend-otp/";

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ token }),
    });

    if (response.ok) {
      form.reset();
      expiryCountdown();
      resendCountdown();
      setTimeout(() => {
        resendLink.disabled = false;
      }, 60000);
      successMessage.textContent = "A new OTP was sent successfully.";
    } else {
      const errors = await response.json();
      errorMessage.parentElement.classList.add("has-error");

      if (response.status === 429) {
        errorMessage.textContent =
          "It has not been up to a minute since the last OTP was sent.";
        const retryAfter = response.headers.get("Retry-After");
        const secs = Number(retryAfter);

        if (!retryAfter || isNaN(retryAfter)) {
          resendLink.disabled = false;
        } else {
          setTimeout(() => {
            resendLink.disabled = false;
          }, secs * 1000);
        }
      } else {
        errorMessage.textContent = errors.message;
        resendLink.disabled = false;
      }

      if (!errors.detail && !errors.message) {
        errorMessage.textContent = "Failed to resend OTP. Try again later.";
      }
    }
  } catch (error) {
    console.error(error.message);
    if (errorMessage.textContent === "") {
      errorMessage.textContent = "Failed to resend OTP. Try again later.";
      errorMessage.parentElement.classList.add("has-error");
    }
    resendLink.disabled = false;
  } finally {
    resendLink.textContent = "Resend code";
    resendSentence.textContent = "in ";
    setTimeout(clearMessages, 5000);
    fieldset.disabled = false;
    changeEmailLink.disabled = false;
  }
}

function changeEmail() {
  disableForm();
  clearMessages();
  changeEmailLink.textContent = "Redirecting...";
  window.location.href = "/api/accounts/pages/change-email/";
}

function valid(otp) {
  clearMessages();
  if (otp.length !== 6) {
    errorMessage.textContent = "Please enter a six-digit code.";
    errorMessage.parentElement.classList.add("has-error");
    return false;
  } else return true;
}

form.addEventListener("submit", async function (e) {
  e.preventDefault();
  const otp = [...inputs].map((input) => input.value).join("");
  console.log(otp);
  console.log(token);
  if (!valid(otp)) return;
  disableForm();
  clearMessages();
  submitBtn.textContent = "Verifying...";
  const url = "/api/accounts/verify-email/";

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, otp }),
    });

    if (response.ok) {
      successMessage.textContent = "Email verified successfully.";
      sessionStorage.clear();
      window.location.href = "/api/accounts/pages/login/";
    } else {
      const errors = await response.json();
      errorMessage.textContent = errors.message;
      errorMessage.parentElement.classList.add("has-error");
    }
  } catch (error) {
    console.error(error.message);
    if (
      errorMessage.textContent === "" ||
      errorMessage.textContent === "This field is required."
    ) {
      errorMessage.textContent = "Something went wrong. Try again later"; //{"message":"This field is required."}
    }
  } finally {
    fieldset.disabled = false;
    changeEmailLink.disabled = false;
    resendLink.disabled = false;
    submitBtn.textContent = "Verify";
  }
});

resendLink.addEventListener("click", resendOTP);
changeEmailLink.addEventListener("click", changeEmail);
document.addEventListener("DOMContentLoaded", () => inputs[0].focus());
document.addEventListener("DOMContentLoaded", expiryCountdown);
document.addEventListener("DOMContentLoaded", resendCountdown);
