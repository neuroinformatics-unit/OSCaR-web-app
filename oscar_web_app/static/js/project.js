document.addEventListener("click", (e) => {
    const addButton = e.target.closest(".add-form");
    if (addButton) addForm(addButton.closest(".formset"));

    const removeButton = e.target.closest(".remove-form");
    if (removeButton) removeForm(removeButton);
});

// Add a new, empty form to the formset
function addForm(formset) {
    const formsContainer = formset.querySelector(".formset-forms");
    const totalForms = formset.querySelector("input[name$='-TOTAL_FORMS']");
    const emptyTemplate = formset.querySelector(".empty-form")

    const nForms = Number(totalForms.value);
    const emptyForm = emptyTemplate.content.cloneNode(true);

    // Replace __prefix__ with the current form number
    emptyForm.querySelectorAll("*").forEach(el => {
    for (const attr of el.attributes) {
        attr.value = attr.value.replace(/__prefix__/g, nForms);
        }
    });

    formsContainer.append(emptyForm);
    totalForms.value = nForms + 1;
}

// Mark a form row for deletion, and hide it from the user
function removeForm(button) {
    const row = button.closest(".row")
    const deleteCheckbox = row.querySelector("input[name$='-DELETE']")
    if (deleteCheckbox) {
        deleteCheckbox.checked = true;
        row.classList.add("deleted");
    }
}
