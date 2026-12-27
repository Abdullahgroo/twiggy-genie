import { useEffect, useState } from "react";
import { ArrowRight, Clock3, MapPin, Search, SlidersHorizontal, Star } from "lucide-react";
import { Link } from "react-router-dom";
import { api, getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";

const emojiForCuisine = (cuisine = "") => {
  const name = cuisine.toLowerCase();
  if (name.includes("biryani")) return "🍛";
  if (name.includes("south") || name.includes("dosa")) return "🥞";
  if (name.includes("chinese")) return "🥡";
  if (name.includes("street")) return "🌮";
  if (name.includes("dessert")) return "🍮";
  return "🍲";
};

export default function RestaurantsPage() {
  const { user } = useAuth();
  const [restaurants, setRestaurants] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [diet, setDiet] = useState(user?.profile?.diet || "");

  useEffect(() => { setDiet(user?.profile?.diet || ""); }, [user]);
  useEffect(() => {
    let active = true;
    setLoading(true);
    api.get("/restaurants", { params: { city: user?.profile?.addresses?.find((a) => a.is_default)?.city || undefined, diet: diet || undefined } })
      .then(({ data }) => { if (active) setRestaurants(data); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError, "We couldn’t load restaurants.")); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [user, diet]);

  const shown = restaurants.filter((restaurant) => `${restaurant.name} ${restaurant.cuisine} ${restaurant.city}`.toLowerCase().includes(search.toLowerCase()));
  return (
    <div className="page-wrap discovery-page">
      <div className="discovery-hero"><div><span className="eyebrow">A GOOD MEAL IS CLOSER THAN YOU THINK</span><h1>Find your next <em>favorite.</em></h1><p>Explore local kitchens, made easier with Twiggy Genie.</p></div><div className="discovery-illustration">🍽️<span>✦</span></div></div>
      <div className="discovery-tools">
        <label className="search-field"><Search size={18} /><input aria-label="Search restaurants" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search restaurants or cuisines" /><kbd>⌘ K</kbd></label>
        <label className="select-filter"><SlidersHorizontal size={16} /><span className="sr-only">Diet preference filter</span><select value={diet} onChange={(event) => setDiet(event.target.value)}><option value="">All menus</option><option value="veg">Vegetarian</option><option value="jain">Jain-friendly</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label>
      </div>
      <div className="listing-heading"><div><h2>Restaurants near you</h2><p>{loading ? "Finding the good stuff..." : `${shown.length} kitchens to explore`}</p></div><span className="location-pill"><MapPin size={14} />{user?.profile?.addresses?.find((a) => a.is_default)?.city || "Your city"}</span></div>
      {error && <div className="inline-error" role="alert">{error}<button onClick={() => window.location.reload()}>Retry</button></div>}
      {loading ? <div className="restaurant-grid">{[1, 2, 3, 4, 5, 6].map((item) => <div key={item} className="restaurant-skeleton" />)}</div> :
        shown.length ? <div className="restaurant-grid">{shown.map((restaurant, index) => <Link to={`/restaurants/${restaurant.id}`} key={restaurant.id} className="restaurant-card">
          <div className={`restaurant-art restaurant-art-${index % 5}`}><span className="restaurant-food">{emojiForCuisine(restaurant.cuisine)}</span><span className={`open-label ${restaurant.is_open ? "open-now" : "closed-now"}`}>{restaurant.is_open ? "Open now" : "Closed"}</span><span className="art-spark">✦</span></div>
          <div className="restaurant-card-copy"><div className="restaurant-title-row"><h3>{restaurant.name}</h3><span className="rating"><Star size={14} fill="currentColor" />{Number(restaurant.rating).toFixed(1)}</span></div><p>{restaurant.cuisine} <span>·</span> {restaurant.price_band ? "₹".repeat(Math.min(restaurant.price_band, 4)) : "Value"}</p><div className="restaurant-meta"><span><Clock3 size={14} />{restaurant.eta_minutes} min</span><span><MapPin size={14} />{restaurant.city}</span></div><span className="restaurant-visit">See menu <ArrowRight size={15} /></span></div>
        </Link>)}</div> :
        <div className="empty-state"><span>🍽️</span><h3>No matching places just yet</h3><p>Try a different search, or adjust your food preference.</p><button className="button button-secondary" onClick={() => { setSearch(""); setDiet(""); }}>Clear filters</button></div>}
    </div>
  );
}

