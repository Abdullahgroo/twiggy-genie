import { useEffect, useState } from "react";
import { ArrowRight, Clock3, PackageCheck, ShoppingBag } from "lucide-react";
import { Link } from "react-router-dom";
import { api, getErrorMessage } from "../services/api";

const statusClass = (status) => status?.toLowerCase().replaceAll("_", "-");
export default function OrdersPage() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = () => api.get("/orders").then(({ data }) => setOrders(data)).catch((requestError) => setError(getErrorMessage(requestError, "We couldn’t load your orders."))).finally(() => setLoading(false));
  useEffect(() => { load(); const timer = window.setInterval(load, 15000); return () => window.clearInterval(timer); }, []);
  if (loading) return <div className="page-loading"><span className="spinner" />Finding your orders...</div>;
  return <div className="page-wrap orders-page"><div className="page-heading"><span className="eyebrow">THE GOOD TIMES, REPLAYED</span><h1>Your <em>orders.</em></h1><p>Keep an eye on what’s on its way.</p></div>
    {error && <div className="inline-error" role="alert">{error}<button onClick={load}>Retry</button></div>}
    {!orders.length ? <div className="empty-state"><span><ShoppingBag size={36} /></span><h2>No orders just yet</h2><p>Your next favorite meal could be one chat away.</p><Link className="button button-primary" to="/genie">Ask the Genie <ArrowRight size={17} /></Link></div> :
      <div className="orders-list">{orders.map((order) => <Link className="order-card card-surface" key={order.id} to={`/orders/${order.id}`}><div className="order-icon"><PackageCheck size={21} /></div><div className="order-card-main"><div className="order-card-top"><b>Order #{order.id.slice(0, 8).toUpperCase()}</b><span className={`status-pill status-${statusClass(order.status)}`}>{order.status.replaceAll("_", " ")}</span></div><p>{order.items?.map((item) => `${item.quantity}× ${item.name}`).join(", ")}</p><span className="order-date"><Clock3 size={13} />{new Date(order.created_at).toLocaleString()}</span></div><div className="order-card-total"><b>₹{Number(order.total).toFixed(2)}</b><span>View details <ArrowRight size={14} /></span></div></Link>)}</div>}
  </div>;
}

