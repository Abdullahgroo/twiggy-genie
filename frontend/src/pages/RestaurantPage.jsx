import { useEffect, useState } from "react";
import { ArrowLeft, Flame, Leaf, Plus, ShieldAlert, Star } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api, getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";

export default function RestaurantPage() {
  const { restaurantId } = useParams();
  const toast = useToast();
  const [menu, setMenu] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState("");

  useEffect(() => {
    let active = true;
    api.get(`/restaurants/${restaurantId}/menu`)
      .then(({ data }) => { if (active) setMenu(data); })
      .catch((requestError) => { if (active) setError(getErrorMessage(requestError, "We couldn’t load this menu.")); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [restaurantId]);

  const add = async (dish) => {
    setAdding(dish.id);
    try {
      await api.post("/cart/items", { dish_id: dish.id, quantity: 1 });
      toast(`${dish.name} added to your cart.`);
    } catch (requestError) {
      toast(getErrorMessage(requestError, "We couldn’t add this dish."), "error");
    } finally {
      setAdding("");
    }
  };

  if (loading) return <div className="page-loading"><span className="spinner" />Bringing up the menu...</div>;
  if (error || !menu) return <div className="page-wrap"><div className="inline-error" role="alert">{error || "Restaurant not found."}<Link to="/restaurants">Back to discovery</Link></div></div>;
  const restaurant = menu.restaurant;
  const categories = [...new Set(menu.dishes.map((dish) => dish.veg_type === "nonveg" ? "Non-vegetarian" : dish.veg_type === "egg" ? "Contains egg" : "Vegetarian"))];

  return (
    <div className="page-wrap menu-page">
      <Link to="/restaurants" className="back-link"><ArrowLeft size={16} /> All restaurants</Link>
      <section className="menu-hero"><span className="menu-hero-food">🍛</span><div className="menu-hero-copy"><span className="eyebrow">{restaurant.cuisine} KITCHEN</span><h1>{restaurant.name}</h1><p>{restaurant.description}</p><div className="menu-hero-meta"><span><Star size={15} fill="currentColor" />{Number(restaurant.rating).toFixed(1)}</span><span>{restaurant.city}</span><span>{restaurant.is_open ? "Open now" : "Closed"}</span><span>₹{"₹".repeat(Math.max(0, restaurant.price_band - 1))}</span></div></div></section>
      <div className="menu-intro"><div><h2>Made with care, chosen by you.</h2><p>Dietary and allergen details come from the menu data. Let us know what matters in your profile.</p></div><Link className="text-link" to="/profile">Your preferences <ArrowLeft size={15} className="arrow-rotated" /></Link></div>
      {menu.allergen_safety_notice && <div className="inline-error" role="status">{menu.allergen_safety_notice}</div>}
      <div className="menu-categories">{categories.map((category) => <a key={category} href={`#${category.replace(/\W+/g, "-").toLowerCase()}`}>{category}</a>)}</div>
      {categories.map((category) => {
        const categoryDishes = menu.dishes.filter((dish) => (dish.veg_type === "nonveg" ? "Non-vegetarian" : dish.veg_type === "egg" ? "Contains egg" : "Vegetarian") === category);
        return <section className="menu-category" id={category.replace(/\W+/g, "-").toLowerCase()} key={category}><div className="category-heading"><h2>{category}</h2><span>{categoryDishes.length} dishes</span></div><div className="dish-grid">{categoryDishes.map((dish, index) => <article className="dish-card" key={dish.id}><div className={`dish-art dish-art-${index % 5}`}><span>{dish.name.toLowerCase().includes("dosa") ? "🥞" : dish.name.toLowerCase().includes("chicken") ? "🍗" : dish.name.toLowerCase().includes("rice") ? "🍚" : "🥘"}</span><span className="dish-rating"><Star size={12} fill="currentColor" />{Number(dish.rating).toFixed(1)}</span></div><div className="dish-info"><div className="dish-title"><h3>{dish.name}</h3><span>₹{dish.price}</span></div><div className="dish-attributes"><span className={dish.veg_type === "veg" ? "veg-tag" : "egg-tag"}>{dish.veg_type === "veg" ? <Leaf size={12} /> : <span className="dot-tag" />} {dish.veg_type}</span>{dish.jain_friendly && <span className="jain-tag">Jain-friendly</span>}{dish.spice_level > 0 && <span className="spice-tag"><Flame size={12} />{dish.spice_level}/5</span>}</div>{dish.allergens?.length > 0 && <span className="allergen-line"><ShieldAlert size={12} /> Contains {dish.allergens.join(", ")}</span>}<button disabled={!restaurant.is_open || adding === dish.id} className="add-dish-button" onClick={() => add(dish)}>{adding === dish.id ? <span className="spinner" /> : <><Plus size={16} /> Add</>}</button></div></article>)}</div></section>;
      })}
    </div>
  );
}

