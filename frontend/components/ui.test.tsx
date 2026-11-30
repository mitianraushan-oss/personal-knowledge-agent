import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { EmptyState, StatusBadge } from "./ui";

describe("shared states", () => {
  it("renders an actionable empty state", () => {
    render(<EmptyState description="No records" action={<button>Add one</button>} />);
    expect(screen.getByText("Nothing here yet")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add one" })).toBeInTheDocument();
  });

  it("renders the normalized status", () => {
    render(<StatusBadge value="indexed" />);
    expect(screen.getByText("indexed")).toHaveClass("bg-green-100");
  });
});
