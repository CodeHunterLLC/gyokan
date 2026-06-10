import React from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

vi.mock("../src/srs/store.js", () => ({
  allCards: vi.fn(async () => [{
    id: "c1", book_id: "synthetic", token_ref: 1, paragraph_ref: 7,
    front_config: { type: "cloze" },
    fields: { surface: "星", lemma: "星", reading: "ほし", glosses: ["star"],
              sentence: "星だけが、昔の友達だった。",
              sentence_translation: "The stars were my only friends.",
              source: "synthetic" },
    fsrs_state: null, due: "2020-01-01T00:00:00Z", deleted: false,
    dirty: false, updated_at: "2020-01-01T00:00:00Z",
  }]),
  saveCards: vi.fn(async () => {}),
  appendLog: vi.fn(async () => {}),
  pendingSyncPayload: vi.fn(async () => ({ cards: [], review_logs: [] })),
  markSynced: vi.fn(async () => {}),
}));
vi.mock("../src/srs/sync.js", () => ({ syncNow: vi.fn(async () => false) }));

import ReviewView from "../src/review/ReviewView.jsx";

describe("ReviewView", () => {
  it("shows the due card, flips, and rates", async () => {
    render(<ReviewView onClose={() => {}} />);
    await waitFor(() =>
      expect(screen.getByTestId("review-card")).toBeInTheDocument());
    expect(screen.getByText(/＿＿だけが/)).toBeInTheDocument();  // cloze front
    fireEvent.click(screen.getByText("show answer"));
    expect(screen.getByText("star")).toBeInTheDocument();
    fireEvent.click(screen.getByText("good"));
    await waitFor(() =>
      expect(screen.getByText(/Done — 1 review/)).toBeInTheDocument());
  });
});
