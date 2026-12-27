import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RestaurantPage from "../pages/RestaurantPage";
import { api } from "../services/api";

vi.mock("../services/api", () => ({
  api: { get: vi.fn(), post: vi.fn() },
  getErrorMessage: (_error, fallback) => fallback,
}));

describe("Restaurant menu allergen safety", () => {
  beforeEach(() => {
    api.get.mockResolvedValue({
      data: {
        restaurant: {
          id: "R001",
          name: "Test Restaurant",
          cuisine: "Indian",
          description: "Test menu",
          rating: 4.5,
          city: "Bengaluru",
          is_open: true,
          price_band: 2,
        },
        dishes: [],
        allergen_safety_notice:
          "I couldn't verify any dishes as safe for your listed allergens.",
      },
    });
  });

  it("explains when allergen restrictions leave no verifiably safe dishes", async () => {
    render(
      <MemoryRouter initialEntries={["/restaurants/R001"]}>
        <Routes>
          <Route path="/restaurants/:restaurantId" element={<RestaurantPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole("status")).toHaveTextContent(
      "couldn't verify any dishes as safe",
    );
  });
});
