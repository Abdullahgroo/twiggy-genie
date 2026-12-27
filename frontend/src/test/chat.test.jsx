import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ChatPage from "../pages/ChatPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    user: {
      id: "u-chat",
      name: "Mira",
      profile: { diet: "veg", default_budget: 500, allergens: ["peanut"] },
    },
  }),
}));

function sseResponse(data) {
  const body = `event: final\ndata: ${JSON.stringify(data)}\n\n`;
  return new Response(new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode(body));
      controller.close();
    },
  }), { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

describe("Genie conversation", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("twiggy_token", "jwt");
    vi.restoreAllMocks();
  });

  it("streams a response and displays structured tool traces", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(sseResponse({
      conversation_id: "c1",
      message: "I found a vegetarian option.",
      tool_calls: [{
        tool: "search_restaurants",
        arguments: { city: "Bengaluru", diet: "veg" },
        status: "success",
        result: [{ id: "R001", name: "Chaat Hub 1", city: "Bengaluru", cuisine: "South Indian", rating: 4.7, eta_minutes: 20 }],
      }],
      recommendations: [{
        restaurant: { id: "R001", name: "Chaat Hub 1", eta_minutes: 20, rating: 4.7 },
        dish: { id: "D1", restaurant_id: "R001", name: "Idli Sambar", veg_type: "veg", price: 180 },
      }],
      cart_preview: null,
      confirmation_required: false,
      extra_confirmation_required: false,
    })));
    render(<MemoryRouter><ChatPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Message Genie"), { target: { value: "Find a vegetarian option" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("I found a vegetarian option.")).toBeInTheDocument();
    expect(screen.getByText("search restaurants")).toBeInTheDocument();
    expect(document.querySelector(".recommendation-chip")).toHaveTextContent("Chaat Hub 1");
    expect(fetch).toHaveBeenCalledWith(expect.stringContaining("/agent/chat/stream"), expect.objectContaining({
      headers: expect.objectContaining({ Authorization: "Bearer jwt" }),
    }));
  });

  it("renders structured recommendations instead of raw menu trace dishes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(sseResponse({
      conversation_id: "c-recommendations",
      message: "Here is a vegetarian option.",
      tool_calls: [
        {
          tool: "search_restaurants",
          arguments: { city: "Bengaluru", diet: "veg" },
          status: "success",
          result: [{ id: "R1", name: "Mixed Menu", city: "Bengaluru", cuisine: "Indian", rating: 4.5, eta_minutes: 20 }],
        },
        {
          tool: "get_menu",
          arguments: { restaurant_id: "R1" },
          status: "success",
          result: {
            restaurant: { id: "R1", name: "Mixed Menu" },
            dishes: [
              { id: "D1", restaurant_id: "R1", name: "Chettinad Chicken", veg_type: "nonveg", price: 250 },
            ],
          },
        },
      ],
      recommendations: [{
        restaurant: { id: "R2", name: "Veg Kitchen", eta_minutes: 20, rating: 4.8 },
        dish: { id: "D2", restaurant_id: "R2", name: "Vegetable Bowl", veg_type: "veg", price: 220 },
      }],
      cart_preview: null,
      confirmation_required: false,
      extra_confirmation_required: false,
    })));

    render(<MemoryRouter><ChatPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Message Genie"), { target: { value: "Find a vegetarian option" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Vegetable Bowl")).toBeInTheDocument();
    expect(screen.queryByText("Chettinad Chicken")).not.toBeInTheDocument();
    expect(screen.getByText("get menu")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /get menu/i }));
    expect(await screen.findByText(/Chettinad Chicken/)).toBeInTheDocument();
  });

  it("shows a cart preview and waits for explicit placement confirmation", async () => {
    const preview = {
      items: [{ dish_id: "D1", quantity: 1, name: "Idli Sambar", line_total: 180 }],
      subtotal: 180,
      delivery_charge: 40,
      total: 220,
      warnings: [],
    };
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(sseResponse({
        conversation_id: "c-order",
        message: "Cart previewed. Say confirm order.",
        tool_calls: [{ tool: "preview_order", arguments: {}, status: "success", result: { confirmation_id: "confirm-1" } }],
        cart_preview: preview,
        confirmation_required: true,
        extra_confirmation_required: false,
      }))
      .mockResolvedValueOnce(sseResponse({
        conversation_id: "c-order",
        message: "Order confirmed. Backend order ID: order-123.",
        tool_calls: [{ tool: "place_order", arguments: { confirmation_id: "confirm-1" }, status: "success", result: { id: "order-123" } }],
        cart_preview: null,
        confirmation_required: false,
        extra_confirmation_required: false,
      })));

    render(<MemoryRouter><ChatPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Message Genie"), { target: { value: "Order idli" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByRole("button", { name: /confirm & place order/i })).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: /confirm & place order/i }));
    expect(await screen.findByText(/order confirmed/i)).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("requires a second explicit approval above ₹2,000", async () => {
    const preview = { items: [], subtotal: 2300, delivery_charge: 0, total: 2300, warnings: [] };
    vi.stubGlobal("fetch", vi.fn()
      .mockResolvedValueOnce(sseResponse({
        conversation_id: "c-high",
        message: "The total exceeds ₹2,000. Please confirm the amount.",
        tool_calls: [],
        cart_preview: preview,
        confirmation_required: true,
        extra_confirmation_required: true,
      }))
      .mockResolvedValueOnce(sseResponse({
        conversation_id: "c-high",
        message: "Additional confirmation accepted. Review and confirm order.",
        tool_calls: [],
        cart_preview: preview,
        confirmation_required: true,
        extra_confirmation_required: false,
      })));
    render(<MemoryRouter><ChatPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Message Genie"), { target: { value: "order 10 items" } });
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    fireEvent.click(await screen.findByRole("button", { name: /confirm the amount above ₹2,000/i }));
    expect(await screen.findByRole("button", { name: /confirm & place order/i })).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(2);
  });
});

