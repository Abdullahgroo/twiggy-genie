import { useCallback, useEffect, useState } from "react";
import { ArrowRight, Minus, Plus, ShieldCheck, ShoppingBag, Trash2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { api, getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";

export default function CartPage() {
  const [cart, setCart] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyItem, setBusyItem] = useState("");
  const [error, setError] = useState("");
  const [checkoutPreview, setCheckoutPreview] = useState(null);
  const [needsHighValueConfirmation, setNeedsHighValueConfirmation] = useState(false);
  const [placing, setPlacing] = useState(false);
  const toast = useToast();
  const navigate = useNavigate();

  const refresh = useCallback(async () => {
    const { data } = await api.get("/cart");
    setCart(data);
  }, []);
  useEffect(() => {
    refresh().catch((requestError) => setError(getErrorMessage(requestError, "We couldn’t load your cart."))).finally(() => setLoading(false));
  }, [refresh]);

  const updateQuantity = async (item, quantity) => {
    if (quantity < 1) return removeItem(item);
    setBusyItem(item.dish_id);
    try {
      const { data } = await api.patch(`/cart/items/${item.dish_id}`, { quantity });
      setCart(data);
    } catch (requestError) {
      toast(getErrorMessage(requestError, "We couldn’t update your cart."), "error");
    } finally {
      setBusyItem("");
    }
  };
  const removeItem = async (item) => {
    setBusyItem(item.dish_id);
    try {
      const { data } = await api.delete(`/cart/items/${item.dish_id}`);
      setCart(data);
      toast(`${item.name} removed from your cart.`, "info");
    } catch (requestError) {
      toast(getErrorMessage(requestError), "error");
    } finally {
      setBusyItem("");
    }
  };
  const checkout = async (additionalConfirmation = false) => {
    try {
      const { data } = await api.post(
        "/orders/preview",
        null,
        { params: additionalConfirmation ? { additional_confirmation: true } : undefined },
      );
      setCheckoutPreview(data);
      setNeedsHighValueConfirmation(false);
    } catch (requestError) {
      if (requestError.response?.data?.detail?.includes("₹2000")) {
        setNeedsHighValueConfirmation(true);
        return;
      }
      toast(getErrorMessage(requestError, "We couldn’t prepare checkout."), "error");
    }
  };
  const placeOrder = async () => {
    if (!checkoutPreview?.confirmation_id) return;
    setPlacing(true);
    try {
      const { data } = await api.post("/orders", { confirmation_id: checkoutPreview.confirmation_id });
      toast("Your order is confirmed. We’re on it!");
      navigate(`/orders/${data.id}`);
    } catch (requestError) {
      toast(getErrorMessage(requestError, "Your order wasn’t placed. Please review your cart and try again."), "error");
      setCheckoutPreview(null);
    } finally {
      setPlacing(false);
    }
  };

  if (loading) return <div className="page-loading"><span className="spinner" />Getting your cart...</div>;
  return (
    <div className="page-wrap cart-page">
      <div className="page-heading"><span className="eyebrow">YOUR GOOD FOOD, GATHERED</span><h1>Your <em>cart.</em></h1><p>Everything looks good? Take a moment to review before you order.</p></div>
      {error && <div className="inline-error" role="alert">{error}<button onClick={() => refresh().catch((e) => setError(getErrorMessage(e)))}>Try again</button></div>}
      {!cart?.items?.length ? <div className="empty-state cart-empty"><span><ShoppingBag size={36} /></span><h2>Your cart’s feeling a little lonely.</h2><p>Find something delicious and we’ll save it here.</p><Link className="button button-primary" to="/restaurants">Explore restaurants <ArrowRight size={17} /></Link></div> :
        <div className="cart-layout"><section className="cart-items card-surface"><div className="cart-items-heading"><div><h2>Cart items</h2><p>{cart.items.length} delicious {cart.items.length === 1 ? "thing" : "things"}</p></div><Link to="/restaurants">Add more</Link></div>
          {cart.items.map((item) => <article className="cart-item" key={item.dish_id}><div className="cart-item-art">🍲</div><div className="cart-item-copy"><h3>{item.name}</h3><span>₹{item.unit_price} each</span></div><div className="quantity-control"><button aria-label={`Decrease ${item.name} quantity`} disabled={busyItem === item.dish_id} onClick={() => updateQuantity(item, item.quantity - 1)}><Minus size={14} /></button><span>{item.quantity}</span><button aria-label={`Increase ${item.name} quantity`} disabled={busyItem === item.dish_id} onClick={() => updateQuantity(item, item.quantity + 1)}><Plus size={14} /></button></div><b className="item-total">₹{item.line_total}</b><button aria-label={`Remove ${item.name}`} className="remove-item" onClick={() => removeItem(item)}><Trash2 size={16} /></button></article>)}
          <div className="cart-safety"><ShieldCheck size={17} /><span>Your preferences are checked again before an order is placed.</span></div>
        </section><aside className="order-summary card-surface"><h2>Order summary</h2><div className="summary-line"><span>Subtotal</span><span>₹{cart.subtotal.toFixed(2)}</span></div><div className="summary-line"><span>Delivery</span><span>{cart.delivery_charge ? `₹${cart.delivery_charge.toFixed(2)}` : "Free"}</span></div><div className="summary-total"><span>Total</span><b>₹{cart.total.toFixed(2)}</b></div><p className="summary-budget">Your default budget <strong>₹{cart.budget}</strong></p>{cart.warnings?.map((warning) => <div className="budget-warning" key={warning}>⚠️ {warning}</div>)}<button className="button button-primary checkout-button" onClick={() => checkout(false)}>Review & confirm order <ArrowRight size={17} /></button><p className="checkout-note">Nothing is placed until you confirm below.</p></aside></div>}
      {needsHighValueConfirmation && <div className="modal-backdrop" role="presentation"><section className="confirmation-modal" role="dialog" aria-modal="true" aria-labelledby="high-value-title"><span className="modal-icon">⚠️</span><h2 id="high-value-title">A little extra confirmation</h2><p>Your total is above ₹2,000. Please review the cart and choose to continue before we prepare the final order preview.</p><div className="modal-actions"><button className="button button-quiet" onClick={() => setNeedsHighValueConfirmation(false)}>Go back</button><button className="button button-primary" onClick={() => checkout(true)}>I’ve reviewed it <ArrowRight size={16} /></button></div></section></div>}
      {checkoutPreview && <div className="modal-backdrop" role="presentation"><section className="confirmation-modal checkout-modal" role="dialog" aria-modal="true" aria-labelledby="checkout-title"><span className="modal-icon">🧾</span><span className="eyebrow">FINAL CHECK</span><h2 id="checkout-title">Ready to make it official?</h2><p>We’ve rechecked your cart against your saved dietary preferences and allergens.</p><div className="checkout-preview-list">{checkoutPreview.cart.items.map((item) => <div key={item.dish_id}><span>{item.quantity} × {item.name}</span><b>₹{Number(item.line_total).toFixed(2)}</b></div>)}</div><div className="summary-total"><span>Total</span><b>₹{Number(checkoutPreview.cart.total).toFixed(2)}</b></div><p className="checkout-note">Delivery estimate: about {checkoutPreview.estimated_delivery_minutes} minutes. Confirmation expires shortly.</p><div className="modal-actions"><button className="button button-quiet" onClick={() => setCheckoutPreview(null)}>Keep browsing</button><button className="button button-primary" disabled={placing} onClick={placeOrder}>{placing ? "Placing..." : "Confirm & place order"} <ArrowRight size={16} /></button></div></section></div>}
    </div>
  );
}

