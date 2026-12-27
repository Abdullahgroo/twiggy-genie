import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, ChevronDown, CircleAlert, LoaderCircle, MessageCircle, Send, ShieldCheck, Sparkles, UserRound } from "lucide-react";
import { Link } from "react-router-dom";
import { API_BASE_URL, TOKEN_KEY, getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";

const suggestions = [
  "Something spicy under ₹300",
  "Jain-friendly lunch, please",
  "Veg dinner without peanuts",
];

function ToolTraceCard({ trace }) {
  const [open, setOpen] = useState(false);
  return <div className={`tool-trace ${trace.status === "error" ? "trace-error" : ""}`}>
    <button className="trace-toggle" onClick={() => setOpen(!open)} aria-expanded={open}>
      <span className="trace-status">{trace.status === "success" ? <Check size={13} /> : <CircleAlert size={13} />}</span>
      <span className="trace-title"><b>{trace.tool.replaceAll("_", " ")}</b><small>{trace.status === "success" ? "Completed" : "Needs attention"}</small></span>
      <ChevronDown size={15} className={open ? "chevron-open" : ""} />
    </button>
    {open && <div className="trace-details">
      <div><small>INPUT</small><pre>{JSON.stringify(trace.arguments, null, 2)}</pre></div>
      {trace.error ? <div className="trace-detail-error">{trace.error}</div> : <div><small>RESULT</small><pre>{JSON.stringify(trace.result, null, 2)}</pre></div>}
    </div>}
  </div>;
}

function MessagePreview({ preview, onConfirm, onConfirmHighValue }) {
  if (!preview) return null;
  return <div className="chat-cart-preview">
    <div className="preview-title"><span><ShieldCheck size={17} /> Cart preview</span><span className="preview-safe">Safety checked</span></div>
    <div className="preview-items">{preview.items?.map((item) => <div key={item.dish_id}><span>{item.quantity} × {item.name}</span><b>₹{Number(item.line_total).toFixed(2)}</b></div>)}</div>
    <div className="preview-costs"><div><span>Subtotal</span><span>₹{Number(preview.subtotal).toFixed(2)}</span></div><div><span>Delivery</span><span>{preview.delivery_charge ? `₹${Number(preview.delivery_charge).toFixed(2)}` : "Free"}</span></div><div className="preview-total"><b>Total</b><b>₹{Number(preview.total).toFixed(2)}</b></div></div>
    {preview.warnings?.map((warning) => <div className="preview-warning" key={warning}><CircleAlert size={14} />{warning}</div>)}
    {onConfirmHighValue && <button className="button button-outline confirm-high-value" onClick={onConfirmHighValue}>I confirm the amount above ₹2,000</button>}
    {onConfirm && <button className="button button-primary confirm-order-button" onClick={onConfirm}>Confirm & place order <ArrowRight size={16} /></button>}
  </div>;
}

function RecommendationCards({ recommendations }) {
  const dishResults = recommendations.filter(({ restaurant, dish }) =>
    restaurant?.id && dish?.restaurant_id === restaurant.id,
  );
  const restaurants = [...new Map(
    dishResults.map(({ restaurant }) => [restaurant.id, restaurant]),
  ).values()];
  if (!dishResults.length) return null;
  return <div className="recommendation-block">
    {restaurants.length > 0 && <div className="recommendation-chips">{restaurants.slice(0, 3).map((item) => <Link key={item.id} to={`/restaurants/${item.id}`} className="recommendation-chip"><span>🍽️</span><b>{item.name}</b><small>{item.eta_minutes} min · ★ {item.rating}</small></Link>)}</div>}
    {dishResults.length > 0 && <div className="recommendation-dishes">{dishResults.slice(0, 3).map(({ restaurant, dish }) => <Link to={`/restaurants/${restaurant.id}`} key={dish.id} className="recommendation-dish"><span>🥘</span><div><b>{dish.name}</b><small>{restaurant.name}</small></div><strong>₹{dish.price}</strong></Link>)}</div>}
  </div>;
}

export default function ChatPage() {
  const { user } = useAuth();
  const chatKey = `twiggy_conversation_${user?.id || "user"}`;
  const [conversationId, setConversationId] = useState(() => localStorage.getItem(chatKey));
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, busy]);
  useEffect(() => {
    if (conversationId) localStorage.setItem(chatKey, conversationId);
  }, [conversationId, chatKey]);

  const sendMessage = async (text = draft) => {
    const message = text.trim();
    if (!message || busy) return;
    setDraft("");
    setError("");
    setMessages((current) => [...current, { role: "user", content: message }]);
    setBusy(true);
    try {
      const token = localStorage.getItem(TOKEN_KEY);
      const response = await fetch(`${API_BASE_URL}/agent/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ message, conversation_id: conversationId || null }),
      });
      if (response.status === 401) {
        localStorage.removeItem(TOKEN_KEY);
        window.dispatchEvent(new CustomEvent("twiggy:session-expired"));
        throw new Error("Your session expired. Please sign in again.");
      }
      if (!response.ok) {
        let detail = "Genie couldn’t respond right now.";
        try { detail = (await response.json()).detail || detail; } catch { /* Response may be an SSE error. */ }
        throw new Error(detail);
      }
      let finalPayload = null;
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";
        for (const frame of frames) {
          const eventName = frame.match(/^event:\s*(.+)$/m)?.[1]?.trim();
          const data = frame.match(/^data:\s*(.+)$/m)?.[1];
          if (eventName === "final" && data) finalPayload = JSON.parse(data);
          if (eventName === "error" && data) throw new Error(JSON.parse(data).detail || "Genie had a hiccup.");
        }
      }
      if (!finalPayload) throw new Error("The chat stream ended before Genie responded. Please try again.");
      setConversationId(finalPayload.conversation_id);
      setMessages((current) => [...current, { role: "assistant", ...finalPayload, content: finalPayload.message }]);
    } catch (requestError) {
      const messageText = getErrorMessage(requestError, "We couldn’t reach Genie.");
      setError(messageText);
      setMessages((current) => [...current, { role: "assistant", content: `Sorry, I couldn’t complete that: ${messageText}`, tool_calls: [], failed: true }]);
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  };

  const confirmHighValue = () => sendMessage("confirm above 2000");
  const confirmOrder = () => sendMessage("confirm order");

  return <div className="chat-page">
    <aside className="chat-aside">
      <div className="chat-aside-head"><span className="genie-avatar"><Sparkles size={20} /></span><div><b>Genie</b><span><i className="online-dot" /> Here to help</span></div><button className="icon-button chat-new-button" aria-label="Start new conversation" onClick={() => { localStorage.removeItem(chatKey); setConversationId(null); setMessages([]); }}>＋</button></div>
      <div className="chat-aside-intro"><span className="eyebrow">YOUR FOOD COMPANION</span><h2>Tell me what sounds good.</h2><p>Diet, allergens, budget, cravings — I’m listening.</p></div>
      <div className="chat-suggestions"><span className="suggestion-label">TRY ASKING</span>{suggestions.map((prompt) => <button key={prompt} onClick={() => sendMessage(prompt)} disabled={busy}>{prompt}<ArrowRight size={14} /></button>)}</div>
      <div className="chat-assurance"><ShieldCheck size={17} /><span><b>You’re in control</b><small>I’ll always show your cart before placing an order.</small></span></div>
      <Link to="/profile" className="chat-profile-link"><span className="avatar">{(user?.name || "G").slice(0, 1).toUpperCase()}</span><span><b>{user?.name}</b><small>{user?.profile?.diet || "veg"} · ₹{user?.profile?.default_budget ?? 500} default budget</small></span><ArrowRight size={15} /></Link>
    </aside>
    <section className="chat-workspace">
      <header className="chat-topline"><div><span className="chat-topline-icon"><MessageCircle size={17} /></span><div><b>Genie chat</b><span>Usually replies in a few seconds</span></div></div><span className="chat-language-badge">English · Hinglish</span></header>
      <div className="chat-messages" role="log" aria-live="polite" aria-label="Conversation with Genie">
        {!messages.length && <div className="chat-welcome"><div className="welcome-spark"><Sparkles size={25} /></div><span className="eyebrow">NAMASTE, {user?.name?.split(" ")[0]?.toUpperCase() || "FRIEND"}</span><h1>What are you<br />craving today?</h1><p>Ask in English or Hinglish. I’ll find options that fit your preferences.</p><div className="welcome-prompt-row">{suggestions.map((prompt) => <button key={prompt} onClick={() => sendMessage(prompt)}>{prompt}<ArrowRight size={14} /></button>)}</div></div>}
        {messages.map((message, index) => <article key={`${index}-${message.content}`} className={`chat-message message-${message.role}`}>
          <span className={`message-avatar ${message.role === "assistant" ? "genie-avatar" : "user-message-avatar"}`}>{message.role === "assistant" ? <Sparkles size={16} /> : <UserRound size={16} />}</span>
          <div className="message-body"><div className="message-author">{message.role === "assistant" ? "Genie" : "You"} <time>{message.role === "assistant" ? "Just now" : ""}</time></div><div className={`message-bubble ${message.failed ? "message-failed" : ""}`}>{message.content}</div>
            {message.role === "assistant" && message.tool_calls?.length > 0 && <div className="message-traces"><div className="trace-heading"><span><Sparkles size={13} /> What Genie checked</span><small>{message.tool_calls.length} steps</small></div>{message.tool_calls.map((trace, traceIndex) => <ToolTraceCard key={`${trace.tool}-${traceIndex}`} trace={trace} />)}</div>}
            {message.role === "assistant" && <RecommendationCards recommendations={message.recommendations || []} />}
            {message.role === "assistant" && <MessagePreview preview={message.cart_preview} onConfirm={message.confirmation_required && !message.extra_confirmation_required && message.cart_preview ? confirmOrder : null} onConfirmHighValue={message.extra_confirmation_required ? confirmHighValue : null} />}
          </div>
        </article>)}
        {busy && <div className="assistant-typing"><span className="message-avatar genie-avatar"><Sparkles size={16} /></span><div><span className="typing-indicator"><i /><i /><i /></span><small>Genie is thinking</small></div></div>}
        {error && <div className="chat-error-banner" role="alert"><CircleAlert size={15} />{error}</div>}
        <div ref={endRef} />
      </div>
      <form className="chat-composer" onSubmit={(event) => { event.preventDefault(); sendMessage(); }}>
        <div className="composer-box"><textarea ref={inputRef} aria-label="Message Genie" value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); sendMessage(); } }} placeholder="Tell Genie what you’re craving..." rows={1} maxLength={4000} disabled={busy} /><button className="send-button" aria-label="Send message" type="submit" disabled={!draft.trim() || busy}>{busy ? <LoaderCircle size={19} className="spin" /> : <Send size={18} />}</button></div><div className="composer-foot"><span><ShieldCheck size={13} /> Dietary and allergen checks are applied by the backend.</span><span>Enter to send · Shift + Enter for a new line</span></div>
      </form>
    </section>
  </div>;
}

