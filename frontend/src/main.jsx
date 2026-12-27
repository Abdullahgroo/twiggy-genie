import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import AppLayout from "./components/AppLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import AuthPage from "./pages/AuthPage";
import CartPage from "./pages/CartPage";
import ChatPage from "./pages/ChatPage";
import LandingPage from "./pages/LandingPage";
import OrderDetailPage from "./pages/OrderDetailPage";
import OrdersPage from "./pages/OrdersPage";
import ProfilePage from "./pages/ProfilePage";
import RestaurantPage from "./pages/RestaurantPage";
import RestaurantsPage from "./pages/RestaurantsPage";
import "./styles.css";

function Private({ children }) {
  return <ProtectedRoute>{children}</ProtectedRoute>;
}

function NotFound() {
  return <div className="empty-state not-found"><span>🧞</span><h1>This page wandered off.</h1><p>Let’s find your way back to something delicious.</p><a className="button button-primary" href="/">Back home</a></div>;
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route element={<AppLayout />}>
              <Route index element={<LandingPage />} />
              <Route path="login" element={<AuthPage />} />
              <Route path="register" element={<AuthPage mode="register" />} />
              <Route path="restaurants" element={<Private><RestaurantsPage /></Private>} />
              <Route path="restaurants/:restaurantId" element={<Private><RestaurantPage /></Private>} />
              <Route path="genie" element={<Private><ChatPage /></Private>} />
              <Route path="profile" element={<Private><ProfilePage /></Private>} />
              <Route path="cart" element={<Private><CartPage /></Private>} />
              <Route path="orders" element={<Private><OrdersPage /></Private>} />
              <Route path="orders/:orderId" element={<Private><OrderDetailPage /></Private>} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
