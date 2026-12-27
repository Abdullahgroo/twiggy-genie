import { ArrowDown, ArrowRight, BadgeCheck, Bot, Check, Clock3, Leaf, MapPin, Sparkles, UtensilsCrossed } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const foodOptions = [
  { emoji: "🥗", name: "Your kind of good", detail: "Diet & allergen aware", color: "mint" },
  { emoji: "🌶️", name: "Crave something spicy?", detail: "We’ll find your heat", color: "peach" },
  { emoji: "🧡", name: "Jain-friendly picks", detail: "Thoughtful by default", color: "lavender" },
];

export default function LandingPage() {
  const { token } = useAuth();
  return (
    <div className="landing-page">
      <section className="hero-section">
        <div className="hero-copy">
          <div className="eyebrow"><Sparkles size={15} /> YOUR FOOD, YOUR WAY</div>
          <h1>A little magic.<br /><span>A lot of good food.</span></h1>
          <p className="hero-description">Meet your food-ordering genie. Tell us what you’re craving, and we’ll find something lovely that fits your life.</p>
          <div className="hero-actions">
            <Link to={token ? "/genie" : "/register"} className="button button-primary button-large">Ask the Genie <ArrowRight size={18} /></Link>
            <Link to="/restaurants" className="button button-quiet button-large">Explore restaurants <ArrowDown size={17} /></Link>
          </div>
          <div className="hero-trust"><span className="trust-avatars"><i>🍛</i><i>🥘</i><i>🥙</i></span><span><b>Food that feels right</b><small>Made around your preferences</small></span><BadgeCheck className="trust-check" size={20} /></div>
        </div>
        <div className="hero-art" aria-label="Illustration of an Indian meal">
          <div className="hero-orbit orbit-one" /><div className="hero-orbit orbit-two" />
          <div className="food-circle"><div className="food-plate"><span className="food-emoji">🍲</span><span className="food-garnish">🌿</span></div></div>
          <div className="floating-card card-spice"><span>🌶️</span><div><b>Your spice level</b><small>Just the right kick</small></div><span className="card-stars">✦✦✦</span></div>
          <div className="floating-card card-diet"><span className="diet-leaf"><Leaf size={17} /></span><div><b>Veg-friendly</b><small>Preferences respected</small></div><Check className="diet-check" size={17} /></div>
          <div className="hero-art-label"><MapPin size={14} /> GOOD FOOD, CLOSE BY</div>
        </div>
      </section>

      <section className="intro-strip">
        <div><span className="strip-icon"><Bot size={19} /></span><span><b>Your cravings, understood</b><small>Just tell Genie what sounds good.</small></span></div>
        <div><span className="strip-icon"><Leaf size={19} /></span><span><b>Made for your preferences</b><small>Diet and allergens are not an afterthought.</small></span></div>
        <div><span className="strip-icon"><Clock3 size={19} /></span><span><b>Always your call</b><small>We’ll preview it. You decide.</small></span></div>
      </section>

      <section className="discovery-section section-wrap">
        <div className="section-heading">
          <div><span className="eyebrow">A BETTER WAY TO ORDER</span><h2>Food that gets <em>you.</em></h2></div>
          <Link to={token ? "/genie" : "/register"} className="text-link">Find my next meal <ArrowRight size={16} /></Link>
        </div>
        <div className="feature-cards">
          {foodOptions.map((item, index) => (
            <article key={item.name} className={`feature-card feature-${item.color}`}>
              <span className="feature-number">0{index + 1}</span><span className="feature-emoji">{item.emoji}</span>
              <h3>{item.name}</h3><p>{item.detail}</p><Link to={token ? "/genie" : "/register"} aria-label={`Explore ${item.name}`}><ArrowRight size={17} /></Link>
            </article>
          ))}
        </div>
      </section>

      <section className="genie-banner section-wrap">
        <div className="banner-spark"><Sparkles size={24} /></div>
        <div><span className="eyebrow">A GENIE THAT LISTENS</span><h2>“Something spicy, under ₹300, no peanuts.”</h2><p>Natural language in. Good food out. You stay in charge at every step.</p></div>
        <Link className="button button-light" to={token ? "/genie" : "/register"}>Let’s find it <ArrowRight size={17} /></Link>
        <span className="banner-doodle" aria-hidden="true">✦</span>
      </section>
    </div>
  );
}

