import React from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import LookupSheet from "../src/reader/LookupSheet.jsx";

const bundle = {
  gloss: (id) => (id === 7 ? {
    jmdict_id: 7, kanji: "望遠鏡", reading: "ぼうえんきょう", pos: "noun",
    glosses: ["telescope"],
  } : null),
};

describe("LookupSheet", () => {
  it("shows gloss, reading and conjugation from the bundle", () => {
    const token = { surface: "言わなかった", lemma: "言う", reading_kana: "いわなかった",
                    pos: "verb", conj_type: "godan-u", conj_form: "negative past",
                    jmdict_id: 7 };
    render(<LookupSheet token={token} bundle={bundle} onClose={() => {}} />);
    expect(screen.getByText("telescope")).toBeInTheDocument();
    expect(screen.getByText("言う → 言わなかった (negative past)")).toBeInTheDocument();
  });

  it("degrades gracefully without a dictionary entry and closes on backdrop", () => {
    const onClose = vi.fn();
    const token = { surface: "ハルカ", lemma: "ハルカ", reading_kana: "はるか",
                    pos: "proper-noun", jmdict_id: null };
    render(<LookupSheet token={token} bundle={bundle} onClose={onClose} />);
    expect(screen.getByText(/No dictionary entry/)).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("backdrop"));
    expect(onClose).toHaveBeenCalled();
  });
});
