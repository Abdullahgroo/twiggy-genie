import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, Eye, EyeOff, LockKeyhole, Mail, Sparkles, UserRound } from "lucide-react";
import { api, getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function AuthPage({ mode = "login" }) {
  const isRegister = mode === "register";
  const { token, acceptAuth } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (token) return <Navigate to="/genie" replace />;
  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }));

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const endpoint = isRegister ? "/auth/register" : "/auth/login";
      const payload = isRegister
        ? { ...form, profile: { diet: "veg", allergens: [], addresses: [], default_budget: 500 } }
        : { email: form.email, password: form.password };
      const { data } = await api.post(endpoint, payload);
      acceptAuth(data);
      toast(isRegister ? "Welcome to Twiggy Genie!" : "Welcome back!");
      navigate(location.state?.from || "/genie", { replace: true });
    } catch (requestError) {
      setError(getErrorMessage(requestError, "We couldn’t sign you in."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="auth-page">
      <div className="auth-decoration"><span className="auth-sprinkle sprinkle-a">✦</span><span className="auth-sprinkle sprinkle-b">✿</span><span className="auth-sprinkle sprinkle-c">✧</span><span className="auth-food">🥘</span></div>
      <div className="auth-card">
        <div className="auth-icon"><Sparkles size={23} /></div>
        <span className="eyebrow">{isRegister ? "YOUR TABLE IS WAITING" : "NICE TO SEE YOU AGAIN"}</span>
        <h1>{isRegister ? "Let’s get to know you." : "Welcome back."}</h1>
        <p>{isRegister ? "Create your account and tell us what you love to eat." : "Sign in to pick up right where you left off."}</p>
        <form onSubmit={submit} className="auth-form">
          {isRegister && <label className="field-label">Your name<div className="input-wrap"><UserRound size={17} /><input autoComplete="name" name="name" required value={form.name} onChange={update} placeholder="How should we call you?" /></div></label>}
          <label className="field-label">Email address<div className="input-wrap"><Mail size={17} /><input autoComplete="email" name="email" type="email" required value={form.email} onChange={update} placeholder="you@example.com" /></div></label>
          <label className="field-label">Password<div className="input-wrap"><LockKeyhole size={17} /><input autoComplete={isRegister ? "new-password" : "current-password"} name="password" type={showPassword ? "text" : "password"} minLength={isRegister ? 8 : undefined} required value={form.password} onChange={update} placeholder={isRegister ? "At least 8 characters" : "Your password"} /><button type="button" className="password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword(!showPassword)}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></div></label>
          {error && <div className="form-error" role="alert">{error}</div>}
          <button className="button button-primary auth-submit" disabled={busy}>{busy ? <><span className="spinner spinner-light" /> One moment...</> : <>{isRegister ? "Create my account" : "Sign in"} <ArrowRight size={17} /></>}</button>
        </form>
        <div className="auth-switch">{isRegister ? "Already have an account?" : "New to Twiggy Genie?"} <Link to={isRegister ? "/login" : "/register"}>{isRegister ? "Log in" : "Create an account"}</Link></div>
        <div className="auth-safe"><LockKeyhole size={13} /> Your details stay private and secure.</div>
      </div>
    </section>
  );
}

