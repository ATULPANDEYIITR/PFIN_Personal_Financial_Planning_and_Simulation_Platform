function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = String(text);
  return element;
}

function appendCell(row, value) {
  row.append(node("td", "", value === null || value === undefined || value === "" ? "—" : value));
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "—" : new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function initializeCaseWorkspace(user, api) {
  const root = document.querySelector("#case-workspace");
  if (!root || root.dataset.initialized === "true") return;
  root.dataset.initialized = "true";

  const admin = user.role === "admin";
  const investigator = user.role === "investigator";
  const viewer = user.role === "viewer";
  const createPanel = document.querySelector("#case-create-panel");
  const createForm = document.querySelector("#case-create-form");
  const createMessage = document.querySelector("#case-create-message");
  const listBody = document.querySelector("#case-list");
  const listMessage = document.querySelector("#case-list-message");
  const detail = document.querySelector("#case-detail");
  const detailEmpty = document.querySelector("#case-detail-empty");
  const detailForm = document.querySelector("#case-detail-form");
  const detailMessage = document.querySelector("#case-detail-message");
  const eventsList = document.querySelector("#case-events");
  const userPanel = document.querySelector("#user-admin-panel");
  const userForm = document.querySelector("#user-create-form");
  const userList = document.querySelector("#user-list");
  const userMessage = document.querySelector("#user-admin-message");
  const assigneeLabel = document.querySelector("#case-assignee-label");
  const detailAssigneeLabel = document.querySelector("#detail-assignee-label");
  const pageSize = 20;

  let page = 1;
  let total = 0;
  let selectedCase = null;
  let users = [];
  let currentFilters = {};

  createPanel.hidden = viewer;
  assigneeLabel.hidden = !admin;
  detailAssigneeLabel.hidden = !admin;
  userPanel.hidden = !admin;

  const message = (element, value, kind = "info") => {
    element.textContent = value;
    element.dataset.kind = kind;
  };

  const loadUsers = async () => {
    if (!admin) return;
    try {
      const result = await api("/api/v1/users");
      users = result.items || [];
      for (const selector of ["#case-assignee", "#detail-assignee"]) {
        const select = document.querySelector(selector);
        const selected = select.value;
        select.replaceChildren(new Option("Unassigned", ""));
        for (const account of users.filter((item) => item.is_active && ["admin", "investigator"].includes(item.role))) {
          select.add(new Option(account.display_name + " · " + account.role, account.id));
        }
        if (selected) select.value = selected;
      }
      renderUsers();
    } catch (error) {
      message(userMessage, error.message || "Users could not be loaded.", "error");
    }
  };

  const renderUsers = () => {
    if (!admin) return;
    userList.replaceChildren();
    for (const account of users) {
      const row = node("tr");
      appendCell(row, account.display_name);
      appendCell(row, account.email);

      const roleCell = node("td");
      const roleSelect = node("select");
      roleSelect.setAttribute("aria-label", "Role for " + account.display_name);
      for (const [value, label] of [["admin", "Administrator"], ["investigator", "Investigator"], ["viewer", "Viewer"]]) {
        roleSelect.add(new Option(label, value));
      }
      roleSelect.value = account.role;
      roleCell.append(roleSelect);
      const saveRole = node("button", "button button-quiet compact-button", "Save role");
      saveRole.type = "button";
      saveRole.addEventListener("click", async () => {
        saveRole.disabled = true;
        try {
          const updated = await api("/api/v1/users/" + account.id, {
            method: "PATCH",
            body: { role: roleSelect.value },
          });
          Object.assign(account, updated);
          message(userMessage, "Role updated for " + account.display_name + ".", "success");
          await loadUsers();
        } catch (error) {
          message(userMessage, error.message || "Role update failed.", "error");
        } finally {
          saveRole.disabled = false;
        }
      });
      roleCell.append(saveRole);
      row.append(roleCell);

      const statusCell = node("td", "", account.is_active ? "Active" : "Inactive");
      row.append(statusCell);
      const actionCell = node("td");
      const toggle = node("button", "button button-quiet compact-button", account.is_active ? "Deactivate" : "Activate");
      toggle.type = "button";
      toggle.addEventListener("click", async () => {
        toggle.disabled = true;
        try {
          await api("/api/v1/users/" + account.id, {
            method: "PATCH",
            body: { is_active: !account.is_active },
          });
          message(userMessage, "Account status updated.", "success");
          await loadUsers();
        } catch (error) {
          message(userMessage, error.message || "Account status could not be changed.", "error");
        } finally {
          toggle.disabled = false;
        }
      });
      actionCell.append(toggle);

      const resetInput = node("input");
      resetInput.type = "password";
      resetInput.minLength = 12;
      resetInput.maxLength = 128;
      resetInput.autocomplete = "new-password";
      resetInput.placeholder = "New temporary password";
      resetInput.setAttribute("aria-label", "Temporary password for " + account.display_name);
      const reset = node("button", "button button-quiet compact-button", "Reset");
      reset.type = "button";
      reset.addEventListener("click", async () => {
        if (resetInput.value.length < 12) {
          message(userMessage, "Use a temporary password with at least 12 characters.", "error");
          return;
        }
        reset.disabled = true;
        try {
          await api("/api/v1/users/" + account.id + "/reset-password", {
            method: "POST",
            body: { temporary_password: resetInput.value },
          });
          resetInput.value = "";
          message(userMessage, "Password reset. The user must change it at next sign-in.", "success");
        } catch (error) {
          message(userMessage, error.message || "Password reset failed.", "error");
        } finally {
          reset.disabled = false;
        }
      });
      actionCell.append(resetInput, reset);
      row.append(actionCell);
      userList.append(row);
    }
  };

  const renderCases = (items) => {
    listBody.replaceChildren();
    for (const item of items) {
      const row = node("tr");
      const caseCell = node("td");
      caseCell.append(
        node("strong", "case-number", item.case_number),
        node("span", "case-title", item.title),
      );
      row.append(caseCell);
      appendCell(row, item.status.replaceAll("_", " "));
      appendCell(row, item.priority);
      appendCell(row, item.assigned_to_name);
      appendCell(row, formatDate(item.updated_at));
      const openCell = node("td");
      const open = node("button", "button button-quiet compact-button", "Open");
      open.type = "button";
      open.addEventListener("click", () => openCase(item.id));
      openCell.append(open);
      row.append(openCell);
      listBody.append(row);
    }
    document.querySelector("#case-count").textContent = total + (total === 1 ? " case" : " cases");
    document.querySelector("#case-page-label").textContent = "Page " + page;
    document.querySelector("#case-prev").disabled = page <= 1;
    document.querySelector("#case-next").disabled = page * pageSize >= total;
  };

  const loadCases = async () => {
    const parameters = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
      sort_by: "updated_at",
      sort_order: "desc",
      ...currentFilters,
    });
    message(listMessage, "Loading case register…");
    try {
      const result = await api("/api/v1/cases?" + parameters.toString());
      total = result.total;
      renderCases(result.items);
      message(listMessage, result.items.length ? "Showing authorized case records." : "No cases match these filters.");
    } catch (error) {
      message(listMessage, error.message || "Case records could not be loaded.", "error");
    }
  };

  const loadEvents = async (caseId) => {
    eventsList.replaceChildren();
    try {
      const result = await api("/api/v1/cases/" + caseId + "/events");
      if (!result.items.length) {
        eventsList.append(node("li", "", "No recorded activity."));
        return;
      }
      for (const event of result.items) {
        const item = node("li");
        item.append(
          node("strong", "", event.action.replaceAll(".", " ")),
          node("span", "event-meta", event.actor_name + " · " + formatDate(event.created_at)),
        );
        eventsList.append(item);
      }
    } catch (error) {
      eventsList.append(node("li", "", error.message || "Activity history could not be loaded."));
    }
  };

  const openCase = async (caseId) => {
    try {
      const item = await api("/api/v1/cases/" + caseId);
      selectedCase = item;
      detail.hidden = false;
      detailEmpty.hidden = true;
      document.querySelector("#case-detail-title").textContent = item.title;
      document.querySelector("#case-detail-number").textContent = item.case_number;
      document.querySelector("#detail-title").value = item.title;
      document.querySelector("#detail-summary").value = item.summary || "";
      document.querySelector("#detail-description").value = item.description || "";
      document.querySelector("#detail-status").value = item.status;
      document.querySelector("#detail-priority").value = item.priority;
      if (admin) document.querySelector("#detail-assignee").value = item.assigned_to || "";
      const canEdit = admin || (investigator && (item.created_by === user.id || item.assigned_to === user.id));
      for (const input of detailForm.querySelectorAll("input, textarea, select")) {
        input.disabled = !canEdit || (input.id === "detail-assignee" && !admin);
      }
      document.querySelector("#detail-update-button").hidden = !canEdit;
      message(detailMessage, canEdit ? "You may update this case within your role permissions." : "Read-only case view.");
      await loadEvents(caseId);
    } catch (error) {
      message(listMessage, error.message || "Case detail could not be loaded.", "error");
    }
  };

  document.querySelector("#case-search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    page = 1;
    currentFilters = {};
    const q = document.querySelector("#case-search").value.trim();
    const caseStatus = document.querySelector("#case-status-filter").value;
    const priority = document.querySelector("#case-priority-filter").value;
    if (q) currentFilters.q = q;
    if (caseStatus) currentFilters.status = caseStatus;
    if (priority) currentFilters.priority = priority;
    loadCases();
  });

  document.querySelector("#case-prev").addEventListener("click", () => {
    if (page > 1) {
      page -= 1;
      loadCases();
    }
  });
  document.querySelector("#case-next").addEventListener("click", () => {
    if (page * pageSize < total) {
      page += 1;
      loadCases();
    }
  });

  createForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = createForm.querySelector('button[type="submit"]');
    submit.disabled = true;
    try {
      const body = {
        title: document.querySelector("#case-title").value,
        summary: document.querySelector("#case-summary").value,
        description: document.querySelector("#case-description").value,
        priority: document.querySelector("#case-priority").value,
      };
      if (admin && document.querySelector("#case-assignee").value) {
        body.assigned_to = document.querySelector("#case-assignee").value;
      }
      const created = await api("/api/v1/cases", { method: "POST", body });
      createForm.reset();
      message(createMessage, "Created " + created.case_number + ".", "success");
      page = 1;
      await loadCases();
      await openCase(created.id);
    } catch (error) {
      message(createMessage, error.message || "Case could not be created.", "error");
    } finally {
      submit.disabled = false;
    }
  });

  detailForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!selectedCase) return;
    const submit = document.querySelector("#detail-update-button");
    submit.disabled = true;
    try {
      const body = {
        title: document.querySelector("#detail-title").value,
        summary: document.querySelector("#detail-summary").value,
        description: document.querySelector("#detail-description").value,
        status: document.querySelector("#detail-status").value,
        priority: document.querySelector("#detail-priority").value,
      };
      if (admin) {
        body.assigned_to = document.querySelector("#detail-assignee").value || null;
      }
      const updated = await api("/api/v1/cases/" + selectedCase.id, { method: "PATCH", body });
      message(detailMessage, "Case changes saved.", "success");
      await loadCases();
      await openCase(updated.id);
    } catch (error) {
      message(detailMessage, error.message || "Case changes could not be saved.", "error");
    } finally {
      submit.disabled = false;
    }
  });

  if (admin) {
    userForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const submit = userForm.querySelector('button[type="submit"]');
      submit.disabled = true;
      try {
        const created = await api("/api/v1/users", {
          method: "POST",
          body: {
            email: document.querySelector("#user-email").value,
            display_name: document.querySelector("#user-display-name").value,
            password: document.querySelector("#user-temporary-password").value,
            role: document.querySelector("#user-role").value,
          },
        });
        userForm.reset();
        message(userMessage, "Created " + created.email + ". The user must change the temporary password.", "success");
        await loadUsers();
      } catch (error) {
        message(userMessage, error.message || "User could not be created.", "error");
      } finally {
        submit.disabled = false;
      }
    });
    loadUsers();
  }

  document.querySelector("#show-cases").addEventListener("click", loadCases);
  window.addEventListener("pfin:cases-visible", loadCases);
  loadCases();
}
