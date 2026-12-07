// Shows one of the two forms and scrolls to it; Cancel hides it again
const reportForm = document.getElementById("reportMistakeForm");
const addForm = document.getElementById("addStudyForm");

// Scrolls smoothly to just above the element, or to the top of the page
function scrollToElement(element) {
  const top = element ? element.getBoundingClientRect().top + window.scrollY - 20 : 0;
  window.scrollTo({ top, behavior: "smooth" });
}

function showForm(form, other) {
  other.style.display = "none";
  form.style.display = "block";
  scrollToElement(form);
}

document.getElementById("reportMistakeBtn").addEventListener("click", () => showForm(reportForm, addForm));
document.getElementById("addStudyBtn").addEventListener("click", () => showForm(addForm, reportForm));

document.querySelectorAll(".cancel-btn").forEach((button) => {
  button.addEventListener("click", () => {
    button.closest(".form-section").style.display = "none";
    scrollToElement(null);
  });
});
