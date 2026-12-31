// Set rows, tallies and focus on the log page.

let editedInput = null;
let previousValue = "";

document.addEventListener("focusin", ({ target }) => {
  editedInput = target.matches("[data-fill]") ? target : null;
  previousValue = target.value;
});

// Runs before the form is saved, so the filled sets are saved with it.
document.addEventListener(
  "change",
  ({ target }) => {
    // A value typed in an empty set also fills the later sets that are still empty.
    // A new load also replaces the same load in the later sets.
    if (target === editedInput && target.value !== "") {
      const isLoad = target.dataset.fill.startsWith("load_kg");
      if (previousValue === "" || isLoad) {
        const same = [...target.form.querySelectorAll(`[data-fill="${target.dataset.fill}"]`)];
        for (const input of same.slice(same.indexOf(target) + 1)) {
          if (input.value === previousValue) input.value = target.value;
        }
      }
      previousValue = target.value;
    }
    const count = target.parentElement?.querySelector("[data-count]");
    if (count) count.textContent = target.value || 0;
  },
  true,
);

// A pressed button may be gone after the update. Then continue from the row.
document.addEventListener("htmx:afterSettle", ({ detail }) => {
  if (document.activeElement === document.body) {
    detail.target.querySelector(":scope > details > summary")?.focus({ preventScroll: true });
  }
});
