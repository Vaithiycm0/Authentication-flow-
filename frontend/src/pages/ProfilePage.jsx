import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { getProfile, updateProfile } from "../services/apiClient";

export default function ProfilePage() {
  const { setUser, logout } = useAuth();
  const navigate = useNavigate();

  const [profileMeta, setProfileMeta] = useState(null);
  const [form, setForm] = useState({
    full_name: "",
    age: "",
    dob: "",
    phone: "",
    bio: "",
  });
  const [loadingProfile, setLoadingProfile] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState({ type: "", text: "" });

  useEffect(() => {
    let active = true;
    getProfile()
      .then((data) => {
        if (!active) return;
        setProfileMeta(data);
        setForm({
          full_name: data.full_name || "",
          age: data.profile?.age ?? "",
          dob: data.profile?.dob || "",
          phone: data.profile?.phone || "",
          bio: data.profile?.bio || "",
        });
      })
      .catch((err) => {
        if (!active) return;
        if (err.status === 401) {
          setUser(null);
          navigate("/login", { replace: true });
          return;
        }
        setStatusMsg({
          type: "danger",
          text: err.message || "Failed to load profile.",
        });
      })
      .finally(() => {
        if (active) setLoadingProfile(false);
      });

    return () => {
      active = false;
    };
  }, [navigate, setUser]);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    setStatusMsg({ type: "", text: "" });
  }

  async function handleSave(event) {
    event.preventDefault();
    if (form.full_name.trim().length < 2) {
      setStatusMsg({
        type: "danger",
        text: "Full name must be at least 2 characters.",
      });
      return;
    }

    setSaving(true);
    setStatusMsg({ type: "", text: "" });
    try {
      const updated = await updateProfile({
        full_name: form.full_name.trim(),
        age: form.age === "" ? null : Number(form.age),
        dob: form.dob.trim() || null,
        phone: form.phone.trim() || null,
        bio: form.bio.trim() || null,
      });
      setProfileMeta(updated);
      setUser((prev) =>
        prev ? { ...prev, full_name: updated.full_name } : prev
      );
      setStatusMsg({
        type: "success",
        text: "Profile updated successfully.",
      });
    } catch (err) {
      if (err.status === 401) {
        setUser(null);
        navigate("/login", { replace: true });
        return;
      }
      setStatusMsg({
        type: "danger",
        text: err.message || "Could not update profile.",
      });
    } finally {
      setSaving(false);
    }
  }

  async function handleLogout() {
    await logout();
    navigate("/login", { replace: true });
  }

  if (loadingProfile) {
    return (
      <div className="d-flex justify-content-center align-items-center py-5">
        <div className="spinner-border text-primary" role="status">
          <span className="visually-hidden">Loading profile...</span>
        </div>
      </div>
    );
  }

  const initials = (profileMeta?.full_name || "U")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  return (
    <div className="container py-5 d-flex justify-content-center">
      <div className="card profile-card p-4 p-md-5">
        <div className="card-body p-0">
          <div className="d-flex flex-wrap align-items-center justify-content-between gap-3 pb-4 mb-4 border-bottom">
            <div className="d-flex align-items-center gap-3">
              <div className="avatar-badge">{initials}</div>
              <div>
                <h2 className="h4 fw-bold mb-0">{profileMeta?.full_name}</h2>
                <div className="text-muted small">{profileMeta?.email}</div>
              </div>
            </div>
            <button
              type="button"
              className="btn btn-outline-danger btn-sm"
              onClick={handleLogout}
            >
              Logout
            </button>
          </div>

          {statusMsg.text && (
            <div className={`alert alert-${statusMsg.type} py-2`} role="alert">
              {statusMsg.text}
            </div>
          )}

          <form onSubmit={handleSave}>
            <div className="row g-3">
              <div className="col-md-6">
                <label htmlFor="profileFullName" className="form-label">
                  Full Name
                </label>
                <input
                  id="profileFullName"
                  name="full_name"
                  type="text"
                  className="form-control"
                  value={form.full_name}
                  onChange={handleChange}
                  required
                />
              </div>

              <div className="col-md-6">
                <label htmlFor="profileEmail" className="form-label">
                  Email Address
                </label>
                <input
                  id="profileEmail"
                  type="email"
                  className="form-control bg-light"
                  value={profileMeta?.email || ""}
                  disabled
                  readOnly
                />
              </div>

              <div className="col-md-4">
                <label htmlFor="profileAge" className="form-label">
                  Age
                </label>
                <input
                  id="profileAge"
                  name="age"
                  type="number"
                  min="13"
                  max="120"
                  className="form-control"
                  value={form.age}
                  onChange={handleChange}
                  placeholder="25"
                />
              </div>

              <div className="col-md-4">
                <label htmlFor="profileDob" className="form-label">
                  Date of Birth
                </label>
                <input
                  id="profileDob"
                  name="dob"
                  type="date"
                  className="form-control"
                  value={form.dob}
                  onChange={handleChange}
                />
              </div>

              <div className="col-md-4">
                <label htmlFor="profilePhone" className="form-label">
                  Phone Number
                </label>
                <input
                  id="profilePhone"
                  name="phone"
                  type="tel"
                  className="form-control"
                  value={form.phone}
                  onChange={handleChange}
                  placeholder="+1-555-0100"
                />
              </div>

              <div className="col-12">
                <label htmlFor="profileBio" className="form-label">
                  Bio
                </label>
                <textarea
                  id="profileBio"
                  name="bio"
                  rows="3"
                  className="form-control"
                  value={form.bio}
                  onChange={handleChange}
                  placeholder="Tell us a little about yourself..."
                />
              </div>
            </div>

            <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mt-4 pt-3 border-top">
              <span className="text-muted small">
                Member since{" "}
                {profileMeta?.created_at
                  ? new Date(profileMeta.created_at).toLocaleDateString()
                  : "—"}
              </span>
              <button
                type="submit"
                className="btn btn-primary px-4 fw-semibold"
                disabled={saving}
              >
                {saving ? (
                  <>
                    <span
                      className="spinner-border spinner-border-sm me-2"
                      role="status"
                      aria-hidden="true"
                    />
                    Saving...
                  </>
                ) : (
                  "Save Profile"
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
