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
  it("renders ruby in furigana mode and fires tap with the token", () => {
    const onTap = vi.fn();
    render(<Paragraph tokens={tokens} mode="furigana" density="all" onTapToken={onTap} />);
    const toks = screen.getAllByTestId("tok");
    expect(toks[0].tagName.toLowerCase()).toBe("ruby");
    fireEvent.click(toks[0]);
    expect(onTap).toHaveBeenCalledWith(expect.objectContaining({ surface: "星" }));
    fireEvent.click(toks[1]);              // punctuation: no tap
    expect(onTap).toHaveBeenCalledTimes(1);
  });

  it("renders kana mode without ruby", () => {
    render(<Paragraph tokens={tokens} mode="kana" density="all" onTapToken={() => {}} />);
    const toks = screen.getAllByTestId("tok");
    expect(toks[0].tagName.toLowerCase()).toBe("span");
    expect(toks[0].textContent).toBe("ほし");
  });
});
