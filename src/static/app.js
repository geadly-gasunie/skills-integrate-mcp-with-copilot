document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupContainer = document.getElementById("signup-container");
  const signupForm = document.getElementById("signup-form");
  const messageDiv = document.getElementById("message");
  const loginButton = document.getElementById("login-button");
  const teacherStatus = document.getElementById("teacher-status");
  const logoutButton = document.getElementById("logout-button");
  const loginDialog = document.getElementById("login-dialog");
  const loginForm = document.getElementById("login-form");
  const loginMessage = document.getElementById("login-message");
  let isTeacher = false;

  function showMessage(element, message, type) {
    element.textContent = message;
    element.classList.remove("hidden", "success", "error", "info");
    element.classList.add(type);
  }

  function renderTeacherControls(username) {
    isTeacher = Boolean(username);
    loginButton.classList.toggle("hidden", isTeacher);
    teacherStatus.classList.toggle("hidden", !isTeacher);
    logoutButton.classList.toggle("hidden", !isTeacher);
    signupContainer.hidden = !isTeacher;
    teacherStatus.textContent = isTeacher ? `Logged in: ${username}` : "";
  }

  async function loadTeacherSession() {
    try {
      const response = await fetch("/auth/me");
      if (!response.ok) {
        throw new Error("Unable to check teacher login status");
      }
      const session = await response.json();
      renderTeacherControls(session.authenticated ? session.username : null);
    } catch (error) {
      renderTeacherControls(null);
      console.error("Error checking teacher session:", error);
    }
  }

  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) {
        throw new Error("Unable to load activities");
      }
      const activities = await response.json();

      activitiesList.replaceChildren();
      activitySelect.length = 1;

      Object.entries(activities).forEach(([name, details]) => {
        const activityCard = document.createElement("div");
        activityCard.className = "activity-card";

        const title = document.createElement("h4");
        title.textContent = name;
        activityCard.appendChild(title);

        const description = document.createElement("p");
        description.textContent = details.description;
        activityCard.appendChild(description);

        const schedule = document.createElement("p");
        const scheduleLabel = document.createElement("strong");
        scheduleLabel.textContent = "Schedule: ";
        schedule.append(scheduleLabel, document.createTextNode(details.schedule));
        activityCard.appendChild(schedule);

        const availability = document.createElement("p");
        const availabilityLabel = document.createElement("strong");
        availabilityLabel.textContent = "Availability: ";
        availability.append(
          availabilityLabel,
          document.createTextNode(
            `${details.max_participants - details.participants.length} spots left`
          )
        );
        activityCard.appendChild(availability);

        if (details.participants.length > 0) {
          const participantsContainer = document.createElement("div");
          participantsContainer.className = "participants-container";
          const participantsSection = document.createElement("div");
          participantsSection.className = "participants-section";
          const participantsHeading = document.createElement("h5");
          participantsHeading.textContent = "Participants:";
          const participantsList = document.createElement("ul");
          participantsList.className = "participants-list";

          details.participants.forEach((email) => {
            const participant = document.createElement("li");
            const participantEmail = document.createElement("span");
            participantEmail.className = "participant-email";
            participantEmail.textContent = email;
            participant.appendChild(participantEmail);

            if (isTeacher) {
              const removeButton = document.createElement("button");
              removeButton.className = "delete-btn";
              removeButton.type = "button";
              removeButton.textContent = "Remove";
              removeButton.dataset.activity = name;
              removeButton.dataset.email = email;
              removeButton.addEventListener("click", handleUnregister);
              participant.appendChild(removeButton);
            }

            participantsList.appendChild(participant);
          });

          participantsSection.append(participantsHeading, participantsList);
          participantsContainer.appendChild(participantsSection);
          activityCard.appendChild(participantsContainer);
        } else {
          const noParticipants = document.createElement("p");
          const note = document.createElement("em");
          note.textContent = "No participants yet";
          noParticipants.appendChild(note);
          activityCard.appendChild(noParticipants);
        }

        activitiesList.appendChild(activityCard);

        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        activitySelect.appendChild(option);
      });
    } catch (error) {
      activitiesList.textContent =
        "Failed to load activities. Please try again later.";
      console.error("Error fetching activities:", error);
    }
  }

  async function handleUnregister(event) {
    const button = event.currentTarget;
    const { activity, email } = button.dataset;
    button.disabled = true;

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        { method: "DELETE" }
      );
      const result = await response.json();

      if (!response.ok) {
        showMessage(messageDiv, result.detail || "An error occurred", "error");
        return;
      }

      showMessage(messageDiv, result.message, "success");
      await fetchActivities();
    } catch (error) {
      showMessage(
        messageDiv,
        "Failed to unregister. Please try again.",
        "error"
      );
      console.error("Error unregistering:", error);
    } finally {
      button.disabled = false;
    }
  }

  loginButton.addEventListener("click", () => {
    loginMessage.classList.add("hidden");
    loginDialog.showModal();
  });

  document.getElementById("cancel-login").addEventListener("click", () => {
    loginDialog.close();
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const formData = new FormData(loginForm);

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: formData.get("username"),
          password: formData.get("password"),
        }),
      });
      const result = await response.json();

      if (!response.ok) {
        showMessage(loginMessage, result.detail || "Unable to log in", "error");
        return;
      }

      loginForm.reset();
      loginDialog.close();
      await loadTeacherSession();
      await fetchActivities();
    } catch (error) {
      showMessage(
        loginMessage,
        "Login failed. Please try again.",
        "error"
      );
      console.error("Error logging in:", error);
    }
  });

  logoutButton.addEventListener("click", async () => {
    try {
      const response = await fetch("/auth/logout", { method: "POST" });
      if (!response.ok) {
        throw new Error("Unable to log out");
      }
      renderTeacherControls(null);
      await fetchActivities();
      messageDiv.classList.add("hidden");
    } catch (error) {
      showMessage(messageDiv, "Logout failed. Please try again.", "error");
      console.error("Error logging out:", error);
    }
  });

  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = document.getElementById("email").value;
    const activity = activitySelect.value;

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        { method: "POST" }
      );
      const result = await response.json();

      if (!response.ok) {
        showMessage(messageDiv, result.detail || "An error occurred", "error");
        return;
      }

      showMessage(messageDiv, result.message, "success");
      signupForm.reset();
      await fetchActivities();
    } catch (error) {
      showMessage(
        messageDiv,
        "Failed to sign up. Please try again.",
        "error"
      );
      console.error("Error signing up:", error);
    }
  });

  async function initialize() {
    await loadTeacherSession();
    await fetchActivities();
  }

  initialize();
});
