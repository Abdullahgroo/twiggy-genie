import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Bot, CircleUserRound, Menu, ShoppingBag, Sparkles, UtensilsCrossed, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export function Brand({ light = false }) {
  return (
    <Link to="/" className={`brand ${light ? "brand-light" : ""}`} aria-label="Twiggy Genie home">
      <span className="brand-mark"><Sparkles size={20} strokeWidth={2.5} /></span>
      <span>Twiggy<span className="brand-accent">Genie</span></span>
    </Link>
  );
}

export default function AppLayout() {
  const { user, token, signOut } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const privatePage = Boolean(token);

  const logout = () => {
    signOut();
    toast("You’re safely signed out.", "info");
    navigate("/");
  };
  const closeMenu = () => setMobileOpen(false);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <Brand />
          <button className="mobile-menu-toggle icon-button" aria-label="Toggle navigation" aria-expanded={mobileOpen} onClick={() => setMobileOpen((value) => !value)}>
            {mobileOpen ? <X size={21} /> : <Menu size={21} />}
          </button>
          <nav className={`main-nav ${mobileOpen ? "nav-open" : ""}`} aria-label="Main navigation">
            <NavLink to="/restaurants" onClick={closeMenu}>Discover</NavLink>
            <NavLink to="/genie" onClick={closeMenu}>Genie chat</NavLink>
            {privatePage && <NavLink to="/orders" onClick={closeMenu}>Orders</NavLink>}
            {privatePage ? (
              <div className="nav-actions">
                <Link to="/cart" className={`cart-nav ${location.pathname === "/cart" ? "active" : ""}`} onClick={closeMenu}><ShoppingBag size={18} /><span>Cart</span></Link>
                <Link to="/profile" className="profile-nav" onClick={closeMenu}><span className="avatar">{(user?.name || "G").slice(0, 1).toUpperCase()}</span><span className="profile-name">{user?.name || "Your profile"}</span></Link>
                <button className="nav-signout" onClick={logout}>Sign out</button>
              </div>
            ) : (
              <div className="nav-actions"><Link className="nav-login" to="/login">Log in</Link><Link className="button button-small button-primary" to="/register">Get started</Link></div>
            )}
          </nav>
        </div>
      </header>
      <main className="main-content"><Outlet /></main>
      <footer className="site-footer">
        <div className="footer-inner">
          <Brand />
          <span>Thoughtful food ordering, with a little genie magic.</span>
          <span className="footer-copy">© 2026 Twiggy Genie</span>
        </div>
      </footer>
    </div>
  );
}

