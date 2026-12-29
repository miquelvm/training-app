// Minus and plus buttons around a number input.
document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-step-by]");
  if (!button) return;
  const input = button.parentElement.querySelector("input");
  const step = Number(input.dataset.step) || 1;
  const lowest = input.min === "" ? -Infinity : Number(input.min);
  const highest = input.max === "" ? Infinity : Number(input.max);
  const value = Number(input.value) + step * Number(button.dataset.stepBy);
  // Loads have at most two decimals.
  input.value = Math.round(Math.min(highest, Math.max(lowest, value)) * 100) / 100;
  input.dispatchEvent(new Event("change", { bubbles: true }));
});
