import { describe, expect, it, vi } from "vitest";
import { alignedBlocksForChapter, layoutClass,
         paragraphChunksForChapter } from "../src/alignedBlocks.js";

function mockBundle(alignRows, jpParas, enParas) {
  const jpMap = Object.fromEntries(jpParas.map((p) => [p.id, p]));
  const enMap = Object.fromEntries(enParas.map((p) => [p.id, p]));
  return {
    alignmentsForChapter: () => alignRows,
    paragraphById: (id) => jpMap[id] || enMap[id] || null,
    paragraphs: (chapterId, lang) => (lang === "jp" ? jpParas : enParas),
  };
}

describe("alignedBlocksForChapter", () => {
  it("groups alignment rows into JP+EN blocks", () => {
    const bundle = mockBundle(
      [
        { group_id: 1, relation: "1to1", confidence: 0.95,
          jp_paragraph_id: 10, en_paragraph_id: 20 },
        { group_id: 2, relation: "1to1", confidence: 0.88,
          jp_paragraph_id: 11, en_paragraph_id: 21 },
      ],
      [
        { id: 10, idx: 0, text: "星がきれいな夜だった。" },
        { id: 11, idx: 1, text: "彼女は何も言わなかった。" },
      ],
      [
        { id: 20, idx: 0, text: "It was a night of beautiful stars." },
        { id: 21, idx: 1, text: "She said nothing." },
      ],
    );
    const blocks = alignedBlocksForChapter(bundle, 1);
    expect(blocks).toHaveLength(2);
    expect(blocks[0].jpParagraphs[0].text).toContain("星");
    expect(blocks[0].enParagraphs[0].text).toContain("stars");
    expect(blocks[0].primaryJpId).toBe(10);
    expect(blocks[0].primaryEnId).toBe(20);
  });

  it("falls back to index zip when no alignments", () => {
    const bundle = mockBundle(
      [],
      [{ id: 1, idx: 0, text: "jp" }],
      [{ id: 2, idx: 0, text: "en" }],
    );
    const blocks = alignedBlocksForChapter(bundle, 1);
    expect(blocks).toHaveLength(1);
    expect(blocks[0].jpParagraphs[0].text).toBe("jp");
    expect(blocks[0].enParagraphs[0].text).toBe("en");
  });
});

describe("paragraphChunksForChapter", () => {
  it("emits one chunk per JP paragraph with aligned EN", () => {
    const bundle = {
      paragraphs: (cid, lang) => (lang === "jp"
        ? [{ id: 10, idx: 0, text: "jp1" }, { id: 11, idx: 1, text: "jp2" }]
        : [{ id: 20, idx: 0, text: "en1" }, { id: 21, idx: 1, text: "en2" }]),
      alignmentForParagraph: (id) => ([
        { group_id: id, relation: "1to1", confidence: 0.9,
          jp_paragraph_id: id, en_paragraph_id: id === 10 ? 20 : 21 },
      ]),
      paragraphById: (id) => ({
        10: { id: 10, idx: 0, text: "jp1" },
        11: { id: 11, idx: 1, text: "jp2" },
        20: { id: 20, idx: 0, text: "en1" },
        21: { id: 21, idx: 1, text: "en2" },
      }[id]),
    };
    const chunks = paragraphChunksForChapter(bundle, 1);
    expect(chunks).toHaveLength(2);
    expect(chunks[0].jp.text).toBe("jp1");
    expect(chunks[0].enParagraphs[0].text).toBe("en1");
  });
});

describe("layoutClass", () => {
  it("maps layout ids to css classes", () => {
    expect(layoutClass("parallel")).toBe("layout-parallel");
    expect(layoutClass("stacked")).toBe("layout-stacked");
    expect(layoutClass("jp")).toBe("layout-jp");
    expect(layoutClass("en")).toBe("layout-en");
  });
});
