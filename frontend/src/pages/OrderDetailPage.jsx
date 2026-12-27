import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Check, Clock3, MapPin, PackageCheck, Truck } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api, getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";

const steps = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
export default function OrderDetailPage() {
  const { orderId } = useParams();
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const refresh = useCallback(() => api.get(`/orders/${orderId}`).then(({ data }) => { setOrder(data); setError(""); }).catch((e) => setError(getErrorMessage(e, "We couldn’t find this order."))), [orderId]);
  useEffect(() => { refresh(); const timer = window.setInterval(refresh, 10000); return () => window.clearInterval(timer); }, [refresh]);

  const cancel = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/orders/${orderId}/cancel`);
      setOrder(data);
      toast("Your order was cancelled.", "info");
    } catch (e) {
      toast(getErrorMessage(e, "This order can’t be cancelled."), "error");
    } finally {
      setBusy(false);
    }
  };
  if (error && !order) return <div className="page-wrap"><Link to="/orders" className="back-link"><ArrowLeft size={16} /> Order history</Link><div className="inline-error" role="alert">{error}</div></div>;
  if (!order) return <div className="page-loading"><span className="spinner" />Following your order...</div>;
  const activeIndex = steps.indexOf(order.status);
  return <div className="page-wrap order-detail-page"><Link to="/orders" className="back-link"><ArrowLeft size={16} /> Order history</Link><div className="page-heading"><span className="eyebrow">YOUR MEAL IS ON ITS WAY</span><h1>Order <em>tracking.</em></h1><p>Order #{order.id.slice(0, 12).toUpperCase()}</p></div>
    <section className="tracking-card card-surface"><div className="tracking-header"><div><span className="tracking-live-dot" /> LIVE STATUS</div><span className={`status-pill status-${order.status.toLowerCase().replaceAll("_", "-")}`}>{order.status.replaceAll("_", " ")}</span></div><h2>{order.status === "DELIVERED" ? "Hope you loved every bite!" : order.status === "OUT_FOR_DELIVERY" ? "Your food is on its way." : order.status === "PREPARING" ? "The kitchen is making your order." : "Your order is getting ready."}</h2><p><Clock3 size={15} /> Estimated delivery in about {order.estimated_delivery_minutes} minutes</p>
      <div className="tracking-steps">{steps.map((step, index) => <div key={step} className={`tracking-step ${index <= activeIndex ? "step-complete" : ""} ${index === activeIndex ? "step-current" : ""}`}><span className="step-marker">{index < activeIndex ? <Check size={13} /> : index === 3 ? <Truck size={13} /> : <span />}</span><span>{step.replaceAll("_", " ")}</span></div>)}</div>
    </section>
    <div className="order-detail-grid"><section className="card-surface detail-card"><h2><PackageCheck size={18} /> What’s in the bag</h2>{order.items.map((item) => <div className="order-detail-item" key={item.dish_id}><span>{item.quantity} × {item.name}</span><b>₹{Number(item.line_total).toFixed(2)}</b></div>)}<div className="summary-line"><span>Subtotal</span><span>₹{Number(order.subtotal).toFixed(2)}</span></div><div className="summary-line"><span>Delivery</span><span>₹{Number(order.delivery_charge).toFixed(2)}</span></div><div className="summary-total"><span>Total paid</span><b>₹{Number(order.total).toFixed(2)}</b></div></section><section className="card-surface detail-card"><h2><MapPin size={18} /> Delivery details</h2><div className="detail-meta"><span>Order placed</span><b>{new Date(order.created_at).toLocaleString()}</b></div><div className="detail-meta"><span>Order ID</span><b className="order-id">{order.id}</b></div>{["PLACED", "ACCEPTED", "PREPARING"].includes(order.status) && <button className="button button-outline cancel-order-button" disabled={busy} onClick={cancel}>{busy ? "Cancelling..." : "Cancel order"}</button>}</section></div>
  </div>;
}

