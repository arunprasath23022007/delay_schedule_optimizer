// Show or hide the login password.
const togglePassword = document.getElementById("togglePassword");

if (togglePassword) {
    togglePassword.addEventListener("click", function () {
        const password = document.getElementById("password");

        if (password.type === "password") {
            password.type = "text";
            this.textContent = "Hide";
        } else {
            password.type = "password";
            this.textContent = "Show";
        }
    });
}


// Show or hide the task form.
const addTaskButton = document.getElementById("addTaskButton");
const taskForm = document.getElementById("taskForm");

if (addTaskButton && taskForm) {
    addTaskButton.addEventListener("click", function () {
        taskForm.classList.toggle("hidden");

        if (!taskForm.classList.contains("hidden")) {
            document.getElementById("taskName").focus();
        }
    });
}