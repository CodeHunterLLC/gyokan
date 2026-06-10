import { describe, expect, it } from "vitest";
import { kanaToRomaji } from "../src/romaji.js";
import { conjugationSummary, paragraphRuns, tokenNeedsFurigana } from "../src/script.js";

const tok = (over = {}) => ({
  surface: "星", lemma: "星", reading_kana: "ほし", pos: "noun",
  conj_type: null, conj_form: null, jmdict_id: 1, ...over,
});

describe("kanaToRomaji", () => {
  it("matches the python converter's behaviour", () => {
    expect(kanaToRomaji("さくら")).toBe("sakura");
    expect(kanaToRomaji("きょうしつ")).toBe("kyoushitsu");
    expect(kanaToRomaji("ちぇっくした")).toBe("chekkushita");
    expect(kanaToRomaji("ほんや")).toBe("hon'ya");
    expect(kanaToRomaji("ドア")).toBe("doa");
    expect(kanaToRomaji("ぴーく")).toBe("piiku");
  });
});

describe("tokenNeedsFurigana", () => {
  it("density none → never", () => {
    expect(tokenNeedsFurigana(tok(), "none")).toBe(false);
  });
  it("kana-only tokens never need furigana", () => {
    expect(tokenNeedsFurigana(tok({ surface: "ここ" }), "all")).toBe(false);
  });
  it("density all → any kanji", () => {
    expect(tokenNeedsFurigana(tok(), "all")).toBe(true);
  });
  it("density rare → only uncommon kanji", () => {
    expect(tokenNeedsFurigana(tok({ surface: "望遠鏡" }), "rare")).toBe(true);
    expect(tokenNeedsFurigana(tok({ surface: "今日" }), "rare")).toBe(false);
  });
});

describe("paragraphRuns", () => {
  const tokens = [
    tok(),
    tok({ surface: "が", lemma: "が", reading_kana: "が", pos: "particle", jmdict_id: 2 }),
    tok({ surface: "。", lemma: "。", reading_kana: "", pos: "punctuation", jmdict_id: null }),
  ];
  it("furigana mode wraps kanji in ruby runs", () => {
    const runs = paragraphRuns(tokens, "furigana", "all");
    expect(runs[0].type).toBe("ruby");
    expect(runs[0].reading).toBe("ほし");
    expect(runs[1].type).toBe("text");
    expect(runs[2].token).toBeNull();      // punctuation not tappable
  });
  it("kana mode replaces surfaces with readings", () => {
    const runs = paragraphRuns(tokens, "kana", "all");
    expect(runs[0].text).toBe("ほし");
    expect(runs[2].text).toBe("。");
  });
  it("romaji mode romanizes readings", () => {
    const runs = paragraphRuns(tokens, "romaji", "all");
    expect(runs[0].text).toBe("hoshi ");
  });
});

describe("conjugationSummary", () => {
  it("null for dictionary forms", () => {
    expect(conjugationSummary(tok({ conj_form: "dictionary" }))).toBeNull();
  });
  it("lemma → surface (form)", () => {
    expect(conjugationSummary(tok({
      surface: "言わなかった", lemma: "言う", conj_form: "negative past",
    }))).toBe("言う → 言わなかった (negative past)");
  });
});
