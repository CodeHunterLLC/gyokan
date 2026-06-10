import React from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import FocusSheet from "../src/reader/FocusSheet.jsx";

const bundle = {
  alignmentForParagraph: () => [
    { id: 1, jp_paragraph_id: 5, en_paragraph_id: null, confidence: 0.0,
      relation: "jp_only", group_id: 9 },
  ],
  paragraphById: (id) => (id === 5 ? { id: 5, text: "遠くで虫の声がした。" } : null),
  analysisForGroup: () => ({
    translation_notes: [{ type: "drop", note: "Ambience line dropped in EN." }],
    grammar_highlights: [],
    nuance_flags: ["quiet scene-setting"],
    analysis_source: "gemini:test",
  }),
};

describe("FocusSheet", () => {
  it("shows liberties badge, dropped-EN placeholder and commentary", () => {
    render(<FocusSheet bundleId="b" bundle={bundle} paragraphId={5}
                       onClose={() => {}} />);
    expect(screen.getByTestId("liberty-badge")).toHaveTextContent("jp_only");
    expect(screen.getByText("遠くで虫の声がした。")).toBeInTheDocument();
    expect(screen.getByText(/dropped in translation/)).toBeInTheDocument();
    expect(screen.getByText(/Ambience line dropped/)).toBeInTheDocument();
    expect(screen.getByText(/gemini:test/)).toBeInTheDocument();
  });
});
