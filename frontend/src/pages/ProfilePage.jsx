import { useEffect, useState } from "react";
import { ArrowLeft, Check, MapPin, Save, ShieldCheck, UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { api, getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

const diets = [
  { value: "veg", label: "Vegetarian", emoji: "🌿" },
  { value: "nonveg", label: "Non-vegetarian", emoji: "🍗" },
  { value: "jain", label: "Jain", emoji: "🪷" },
  { value: "eggetarian", label: "Eggetarian", emoji: "🥚" },
];

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({
    name: "", diet: "veg", allergens: "", default_budget: 500,
    line1: "", city: "", postal_code: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    const address = user.profile?.addresses?.find((item) => item.is_default) || user.profile?.addresses?.[0] || {};
    setForm({
      name: user.name || "",
      diet: user.profile?.diet || "veg",
      allergens: (user.profile?.allergens || []).join(", "),
      default_budget: user.profile?.default_budget ?? 500,
      line1: address.line1 || "",
      city: address.city || "",
      postal_code: address.postal_code || "",
    });
  }, [user]);

  const update = (event) => setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  const save = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.patch("/users/me", {
        name: form.name,
        diet: form.diet,
        allergens: form.allergens.split(",").map((item) => item.trim()).filter(Boolean),
        default_budget: Number(form.default_budget),
        addresses: [{
          label: "Home",
          line1: form.line1,
          city: form.city,
          postal_code: form.postal_code,
          is_default: true,
        }],
      });
      await refreshUser();
      toast("Your preferences are saved.");
    } catch (requestError) {
      setError(getErrorMessage(requestError, "We couldn’t save your profile."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page-wrap profile-page">
      <Link to="/genie" className="back-link"><ArrowLeft size={16} /> Back to Genie</Link>
      <div className="page-heading"><span className="eyebrow">YOUR TWIGGY PROFILE</span><h1>A little more <em>you.</em></h1><p>Your preferences help Genie find food that feels just right.</p></div>
      <form className="profile-form card-surface" onSubmit={save}>
        <section className="profile-section">
          <div className="profile-section-title"><span className="profile-section-icon"><UserRound size={18} /></span><div><h2>The basics</h2><p>How should we personalize your experience?</p></div></div>
          <div className="profile-grid">
            <label className="field-label">Name<input className="text-input" name="name" required value={form.name} onChange={update} placeholder="Your name" /></label>
            <label className="field-label">Default food budget <span className="input-with-prefix"><span>₹</span><input className="text-input" type="number" min="0" name="default_budget" value={form.default_budget} onChange={update} /></span></label>
          </div>
        </section>
        <section className="profile-section">
          <div className="profile-section-title"><span className="profile-section-icon"><span>🌿</span></span><div><h2>Your food preferences</h2><p>We’ll use these every time you ask for a recommendation.</p></div></div>
          <fieldset className="diet-options"><legend className="field-label">I prefer</legend><div className="diet-grid">
            {diets.map((diet) => <label key={diet.value} className={`diet-option ${form.diet === diet.value ? "diet-selected" : ""}`}><input type="radio" name="diet" value={diet.value} checked={form.diet === diet.value} onChange={update} /><span className="diet-emoji">{diet.emoji}</span><span>{diet.label}</span>{form.diet === diet.value && <Check size={16} className="diet-option-check" />}</label>)}
          </div></fieldset>
          <label className="field-label profile-allergens">Allergens <span className="field-hint">Separate with commas. We’ll take these seriously.</span><input className="text-input" name="allergens" value={form.allergens} onChange={update} placeholder="e.g. peanuts, dairy, shellfish" /><span className="privacy-note"><ShieldCheck size={15} /> Genie checks dish information before adding it.</span></label>
        </section>
        <section className="profile-section profile-address">
          <div className="profile-section-title"><span className="profile-section-icon"><MapPin size={18} /></span><div><h2>Your delivery address</h2><p>We use your city to find nearby restaurants and estimate delivery.</p></div></div>
          <label className="field-label">Street address<input className="text-input" name="line1" value={form.line1} onChange={update} placeholder="Apartment, street, landmark" /></label>
          <div className="profile-grid"><label className="field-label">City<input className="text-input" name="city" value={form.city} onChange={update} placeholder="Bengaluru" /></label><label className="field-label">Postal code<input className="text-input" name="postal_code" value={form.postal_code} onChange={update} placeholder="560001" /></label></div>
        </section>
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="profile-actions"><span>Changes are private to your account.</span><button className="button button-primary" disabled={busy}>{busy ? <><span className="spinner spinner-light" /> Saving...</> : <><Save size={16} /> Save preferences</>}</button></div>
      </form>
    </div>
  );
}

