import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { NextStep } from "./NextStep";

describe("NextStep", () => {
  it("a retry is a button that runs the retry", async () => {
    const retry = vi.fn();
    render(<NextStep retry={retry}>Refresh prices</NextStep>);
    await userEvent.click(screen.getByRole("button", { name: "Refresh prices" }));
    expect(retry).toHaveBeenCalledOnce();
  });

  it("a link goes to the screen that fixes it", () => {
    render(<MemoryRouter><NextStep to="/sources">Review sources</NextStep></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Review sources" })).toHaveAttribute("href", "/sources");
  });
});
