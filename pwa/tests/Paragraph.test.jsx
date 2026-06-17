import React from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import Paragraph from "../src/reader/Paragraph.jsx";

const tokens = [
  { surface: "星", lemma: "星", reading_kana: "ほし", pos: "noun",
    conj_type: null, conj_form: null, jmdict_id: 1 },
  { surface: "。", lemma: "。", reading_kana: "", pos: "punctuation",
    conj_type: null, conj_form: null, jmdict_id: null },
];

describe("Paragraph", () => {
  it("renders ruby in furigana mode and binds token clicks", () => {
    const bindToken = vi.fn(() => ({ onClick: vi.fn() }));
    render(
      <Paragraph tokens={tokens} mode="furigana" density="all"
                 bindToken={bindToken} />,
    );
    const toks = screen.getAllByTestId("tok");
    expect(toks[0].tagName.toLowerCase()).toBe("ruby");
    expect(bindToken).toHaveBeenCalledWith(
      expect.objectContaining({ surface: "星" }));
  });

  it("renders kana mode without ruby", () => {
    render(
      <Paragraph tokens={tokens} mode="kana" density="all"
                 bindToken={() => ({})} />,
    );
    const toks = screen.getAllByTestId("tok");
    expect(toks[0].tagName.toLowerCase()).toBe("span");
    expect(toks[0].textContent).toBe("ほし");
  });
});
