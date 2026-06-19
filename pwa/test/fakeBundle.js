// A network-free, sql.js-free fake bundle for the Playwright harness. Implements
// every bundle.* method the reader calls. 1 chapter, 2 JP paragraphs (2
// sentences each) aligned 1:1 to 2 EN paragraphs (2 sentences each) — so
// Paragraph view shows 2 cards and Sentence view shows 4.

const P1 = [
  { idx: 0, surface: "星", lemma: "星", reading_kana: "ほし", pos: "noun", conj_type: null, conj_form: null, char_start: 0, char_end: 1, jmdict_id: 1 },
  { idx: 1, surface: "を", lemma: "を", reading_kana: "を", pos: "particle", conj_type: null, conj_form: null, char_start: 1, char_end: 2, jmdict_id: null },
  { idx: 2, surface: "見た", lemma: "見る", reading_kana: "みた", pos: "verb", conj_type: null, conj_form: "past", char_start: 2, char_end: 4, jmdict_id: 2 },
  { idx: 3, surface: "。", lemma: "。", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 4, char_end: 5, jmdict_id: null },
  { idx: 4, surface: "空", lemma: "空", reading_kana: "そら", pos: "noun", conj_type: null, conj_form: null, char_start: 5, char_end: 6, jmdict_id: 3 },
  { idx: 5, surface: "が", lemma: "が", reading_kana: "が", pos: "particle", conj_type: null, conj_form: null, char_start: 6, char_end: 7, jmdict_id: null },
  { idx: 6, surface: "暗い", lemma: "暗い", reading_kana: "くらい", pos: "i-adjective", conj_type: null, conj_form: null, char_start: 7, char_end: 9, jmdict_id: 4 },
  { idx: 7, surface: "。", lemma: "。", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 9, char_end: 10, jmdict_id: null },
];
const P2 = [
  { idx: 0, surface: "「", lemma: "「", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 0, char_end: 1, jmdict_id: null },
  { idx: 1, surface: "おはよう", lemma: "おはよう", reading_kana: "おはよう", pos: "interjection", conj_type: null, conj_form: null, char_start: 1, char_end: 5, jmdict_id: 8 },
  { idx: 2, surface: "！", lemma: "！", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 5, char_end: 6, jmdict_id: null },
  { idx: 3, surface: "」", lemma: "」", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 6, char_end: 7, jmdict_id: null },
  { idx: 4, surface: "と", lemma: "と", reading_kana: "と", pos: "particle", conj_type: null, conj_form: null, char_start: 7, char_end: 8, jmdict_id: null },
  { idx: 5, surface: "言った", lemma: "言う", reading_kana: "いった", pos: "verb", conj_type: null, conj_form: "past", char_start: 8, char_end: 11, jmdict_id: 5 },
  { idx: 6, surface: "。", lemma: "。", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 11, char_end: 12, jmdict_id: null },
  { idx: 7, surface: "友達", lemma: "友達", reading_kana: "ともだち", pos: "noun", conj_type: null, conj_form: null, char_start: 12, char_end: 14, jmdict_id: 6 },
  { idx: 8, surface: "が", lemma: "が", reading_kana: "が", pos: "particle", conj_type: null, conj_form: null, char_start: 14, char_end: 15, jmdict_id: null },
  { idx: 9, surface: "笑った", lemma: "笑う", reading_kana: "わらった", pos: "verb", conj_type: null, conj_form: "past", char_start: 15, char_end: 18, jmdict_id: 7 },
  { idx: 10, surface: "。", lemma: "。", reading_kana: "", pos: "punctuation", conj_type: null, conj_form: null, char_start: 18, char_end: 19, jmdict_id: null },
];

const PARAS = {
  1: { id: 1, chapter_id: 1, idx: 0, lang: "jp", text: "星を見た。空が暗い。" },
  2: { id: 2, chapter_id: 1, idx: 1, lang: "jp", text: "「おはよう！」と言った。友達が笑った。" },
  101: { id: 101, chapter_id: 1, idx: 0, lang: "en", text: "I looked at the stars. The sky was dark." },
  102: { id: 102, chapter_id: 1, idx: 1, lang: "en", text: "\"Morning!\" he said. A friend laughed." },
};
const TOKENS = { 1: P1, 2: P2 };
const GLOSS = {
  1: { jmdict_id: 1, kanji: "星", reading: "ほし", pos: "noun", glosses: ["star"] },
  2: { jmdict_id: 2, kanji: "見る", reading: "みる", pos: "verb", glosses: ["to see; to look"] },
  3: { jmdict_id: 3, kanji: "空", reading: "そら", pos: "noun", glosses: ["sky"] },
  4: { jmdict_id: 4, kanji: "暗い", reading: "くらい", pos: "i-adjective", glosses: ["dark; gloomy"] },
  5: { jmdict_id: 5, kanji: "言う", reading: "いう", pos: "verb", glosses: ["to say"] },
  6: { jmdict_id: 6, kanji: "友達", reading: "ともだち", pos: "noun", glosses: ["friend"] },
  7: { jmdict_id: 7, kanji: "笑う", reading: "わらう", pos: "verb", glosses: ["to laugh; to smile"] },
  8: { jmdict_id: 8, kanji: null, reading: "おはよう", pos: "interjection", glosses: ["good morning"] },
};
const ALIGN = [
  { id: 1, jp_paragraph_id: 1, en_paragraph_id: 101, confidence: 0.95, relation: "1to1", group_id: 1 },
  { id: 2, jp_paragraph_id: 2, en_paragraph_id: 102, confidence: 0.95, relation: "1to1", group_id: 2 },
];

export function makeFakeBundle() {
  return {
    meta: () => ({ title_jp: "星見デモ", title_en: "Hoshimi Demo", manifest: null }),
    chapters: () => [{ id: 1, idx: 0, title_jp: "第一章", title_en: "Chapter 1" }],
    paragraphs: (chapterId, lang) => (lang === "jp" ? [PARAS[1], PARAS[2]] : [PARAS[101], PARAS[102]]),
    tokens: (pid) => TOKENS[pid] || [],
    gloss: (id) => GLOSS[id] || null,
    audioSegments: () => [],
    alignmentForParagraph: (pid) => ALIGN.filter((a) => a.jp_paragraph_id === Number(pid) || a.en_paragraph_id === Number(pid)),
    alignmentsForChapter: () => ALIGN.slice(),
    analysisForGroup: () => null,
    paragraphById: (id) => PARAS[id] || null,
    close: () => {},
  };
}
