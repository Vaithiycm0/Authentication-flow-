import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { loginUser } from "../services/apiClient";

export default function LoginPage() {
  const { user, loading, setUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const successNotice = location.state?.successMessage || "";

  const [form, setForm] = useState({ email: "", password: "" });
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) {
    return <Navigate to="/profile" replace />;
  }

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    setServerError("");
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!form.email.trim() || !form.password) {
      setServerError("Please enter both email and password.");
      return;
    }

    setSubmitting(true);
    setServerError("");
    try {
      const response = await loginUser({
        email: form.email.trim().toLowerCase(),
        password: form.password,
      });
      setUser(response.user);
      navigate("/profile", { replace: true });
    } catch (err) {
      setServerError(err.message || "Invalid email or password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="container py-5 d-flex justify-content-center">
      <div className="card auth-card p-4 p-md-5">
        <div className="card-body p-0">
          <h2 className="h4 fw-bold mb-1">Welcome Back</h2>
          <p className="text-muted small mb-4">
            Sign in with your registered credentials.
          </p>

          {successNotice && (
            <div className="alert alert-success py-2" role="alert">
              {successNotice}
            </div>
          )}

          {serverError && (
            <div className="alert alert-danger py-2" role="alert">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate>
            <div className="mb-3">
              <label htmlFor="loginEmail" className="form-label">
                Email Address
              </label>
              <input
                id="loginEmail"
                name="email"
                type="email"
                className="form-control"
                value={form.email}
                onChange={handleChange}
                placeholder="alice@example.com"
                required
              />
            </div>

            <div className="mb-4">
              <label htmlFor="loginPassword" className="form-label">
                Password
              </label>
              <input
                id="loginPassword"
                name="password"
                type="password"
                className="form-control"
                value={form.password}
                onChange={handleChange}
                placeholder="Enter your password"
                required
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary w-100 py-2 fw-semibold"
              disabled={submitting}
            >
              {submitting ? (
                <>
                  <span
                    className="spinner-border spinner-border-sm me-2"
                    role="status"
                    aria-hidden="true"
                  />
                  Signing In...
                </>
              ) : (
                "Sign In"
              )}
            </button>
          </form>

          <p className="text-center text-muted small mt-4 mb-0">
            New here?{" "}
            <Link to="/register" className="text-decoration-none fw-semibold">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
