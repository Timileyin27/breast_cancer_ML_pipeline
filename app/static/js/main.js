// Small enhancements only: every page works without this file.

// Disable the submit button once a form is sent, so a double click can't
// send two sign-in codes. The label comes from data-submitting-text.
document.querySelectorAll("form[data-submitting-text]").forEach((form) => {
  form.addEventListener("submit", () => {
    const button = form.querySelector('button[type="submit"]');
    if (button) {
      button.disabled = true;
      button.textContent = form.dataset.submittingText;
    }
  });
});

// Keep the sign-in code field to digits only.
const codeInput = document.getElementById("code");
if (codeInput) {
  codeInput.addEventListener("input", () => {
    codeInput.value = codeInput.value.replace(/\D/g, "").slice(0, 6);
  });
}
