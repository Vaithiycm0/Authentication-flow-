import $ from "jquery";

function extractErrorMessage(jqXHR) {
  const payload = jqXHR?.responseJSON;
  if (payload?.detail) {
    if (Array.isArray(payload.detail)) {
      return payload.detail
        .map((err) => err?.msg || "Validation error")
        .join(" ");
    }
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
  }
  if (jqXHR?.status === 0) {
    return "Unable to reach the server. Please check your connection.";
  }
  return jqXHR?.statusText || "An unexpected request error occurred.";
}

function ajaxRequest(method, path, data = null) {
  return new Promise((resolve, reject) => {
    const options = {
      url: path,
      method,
      dataType: "json",
      xhrFields: {
        withCredentials: true,
      },
      success: (response) => resolve(response),
      error: (jqXHR) => {
        const error = new Error(extractErrorMessage(jqXHR));
        error.status = jqXHR?.status || 500;
        reject(error);
      },
    };

    if (data !== null) {
      options.contentType = "application/json";
      options.data = JSON.stringify(data);
    }

    $.ajax(options);
  });
}

export function registerUser(payload) {
  return ajaxRequest("POST", "/api/auth/register", payload);
}

export function loginUser(payload) {
  return ajaxRequest("POST", "/api/auth/login", payload);
}

export function logoutUser() {
  return ajaxRequest("POST", "/api/auth/logout");
}

export function getCurrentUser() {
  return ajaxRequest("GET", "/api/auth/me");
}

export function getProfile() {
  return ajaxRequest("GET", "/api/profile");
}

export function updateProfile(payload) {
  return ajaxRequest("PUT", "/api/profile", payload);
}
