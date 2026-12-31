import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthProvider } from "@/contexts/AuthContext";
import { OrganizationContextProvider } from "@/contexts/OrganizationContext";
import { HomePage } from "@/routes/HomePage";

describe("HomePage", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));
  });

  it("renders the foundation shell", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <OrganizationContextProvider>
            <HomePage />
          </OrganizationContextProvider>
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(
      await screen.findByRole("heading", {
        name: /Keep financial evidence connected and reviewable/i,
      }),
    ).toBeInTheDocument();
  });
});
