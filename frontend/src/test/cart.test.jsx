import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CartPage from "../pages/CartPage";
import { ToastProvider } from "../context/ToastContext";

const mocks = vi.hoisted(() => ({
  get: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
  post: vi.fn(),
}));
vi.mock("../services/api", () => ({
  api: mocks,
  getErrorMessage: (error) => error?.response?.data?.detail || error?.message || "Unexpected error",
}));

const cart = {
  items: [{ dish_id: "D1", restaurant_id: "R1", name: "Idli Sambar", quantity: 1, unit_price: 180, line_total: 180 }],
  subtotal: 180,
  delivery_charge: 40,
  total: 220,
  warnings: [],
  budget: 500,
};

function renderCart() {
  return render(<MemoryRouter initialEntries={["/cart"]}><ToastProvider><Routes><Route path="/cart" element={<CartPage />} /><Route path="/orders/:id" element={<p>Order detail screen</p>} /></Routes></ToastProvider></MemoryRouter>);
}

describe("Cart and order confirmation", () => {
  beforeEach(() => {
    mocks.get.mockReset().mockResolvedValue({ data: cart });
    mocks.patch.mockReset().mockResolvedValue({ data: { ...cart, items: [{ ...cart.items[0], quantity: 2, line_total: 360 }], subtotal: 360, total: 400 } });
    mocks.delete.mockReset().mockResolvedValue({ data: { ...cart, items: [], subtotal: 0, total: 0 } });
    mocks.post.mockReset();
  });

  it("updates cart quantities using the real cart endpoint", async () => {
    renderCart();
    expect(await screen.findByText("Idli Sambar")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Increase Idli Sambar quantity" }));
    await waitFor(() => expect(mocks.patch).toHaveBeenCalledWith("/cart/items/D1", { quantity: 2 }));
  });

  it("previews first, then places only after explicit user confirmation", async () => {
    mocks.post
      .mockResolvedValueOnce({ data: { confirmation_id: "confirm-123", estimated_delivery_minutes: 30, cart } })
      .mockResolvedValueOnce({ data: { id: "order-123" } });
    renderCart();
    fireEvent.click(await screen.findByRole("button", { name: /review & confirm order/i }));
    await screen.findByRole("dialog");
    expect(mocks.post).toHaveBeenCalledWith("/orders/preview", null, { params: undefined });
    expect(mocks.post).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: /confirm & place order/i }));
    expect(await screen.findByText("Order detail screen")).toBeInTheDocument();
    expect(mocks.post).toHaveBeenLastCalledWith("/orders", { confirmation_id: "confirm-123" });
  });

  it("requires additional approval before previewing totals above ₹2,000", async () => {
    mocks.post
      .mockRejectedValueOnce({ response: { data: { detail: "Totals above ₹2000 require explicit additional confirmation" } } })
      .mockResolvedValueOnce({ data: { confirmation_id: "high-123", estimated_delivery_minutes: 40, cart: { ...cart, total: 2400 } } });
    renderCart();
    fireEvent.click(await screen.findByRole("button", { name: /review & confirm order/i }));
    fireEvent.click(await screen.findByRole("button", { name: /i’ve reviewed it/i }));
    await screen.findByRole("dialog", { name: /ready to make it official/i });
    expect(mocks.post).toHaveBeenLastCalledWith("/orders/preview", null, { params: { additional_confirmation: true } });
  });
});

