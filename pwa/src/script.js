// Script-display logic (SPEC §6): pure functions from token rows to display
// runs. No inference, no network — token readings come from the bundle.
import { kanaToRomaji } from "./romaji.js";

export const SCRIPT_MODES = ["furigana", "kana", "romaji"];
export const FURIGANA_DENSITY = ["all", "rare", "none"];

const KANJI_RE = /[一-鿿㐀-䶿]/;
// ~常用 top set for the "rare" density heuristic: kanji NOT in this string get
// furigana. Compact on purpose; tune freely (docs/decisions.md).
const COMMON_KANJI =
  "日一国会人年大十二本中長出三同時政事自行社見月分議後前民生連五発間対上部東者党地合市業内相方四定今回新場金員九入選立開手米力学問高代明実円関決子動京全目表戦経通外最言氏現理調体化田当八六約主題下首意法不来作性的要用制治度務強気小七成期公持野協取都和統以機平総加山思家話世受区領多県続進正安設保改数記院女初北午指権心界支第産結百派点教報済書府活原先共得解名交資予川向際査勝面委告軍文反元重近千考判認画海参売利組知案道信策集在件団別物側任引使求所次水半品昨論計死官増係感特情投示変打男基私各始島直両朝革価式確村提運終挙果西勢減台広容必応演電歳住争談能無再位置企真流格有疑口過局少放税検藤町常校料沢裁状工建語球営空職証土与急止送援供可役構木割聞身費付施切由説転食比難防補車優夫研収断石崎楽視覚絶望認静思春夏秋冬雨星空夜朝友達先生学校";

export function tokenNeedsFurigana(token, density) {
  if (density === "none") return false;
  if (!KANJI_RE.test(token.surface)) return false;
  if (density === "all") return true;
  // "rare": any kanji outside the common set
  for (const c of token.surface) {
    if (KANJI_RE.test(c) && !COMMON_KANJI.includes(c)) return true;
  }
  return false;
}

/**
 * @param {Array} tokens token rows for one paragraph (bundle order)
 * @param {string} mode furigana|kana|romaji
 * @param {string} density all|rare|none (furigana mode only)
 * @returns {Array<{key,type:"text"|"ruby",text,reading?,token?}>} display runs
 */
export function paragraphRuns(tokens, mode, density) {
  const runs = [];
  tokens.forEach((t, i) => {
    const tappable = t.pos !== "punctuation" && t.pos !== "unknown";
    if (mode === "romaji") {
      const text = t.pos === "punctuation" ? t.surface
        : kanaToRomaji(t.reading_kana || t.surface) + " ";
      runs.push({ key: i, type: "text", text, token: tappable ? t : null });
    } else if (mode === "kana") {
      const text = t.pos === "punctuation" ? t.surface : (t.reading_kana || t.surface);
      runs.push({ key: i, type: "text", text, token: tappable ? t : null });
    } else {
      if (tokenNeedsFurigana(t, density) && t.reading_kana) {
        runs.push({ key: i, type: "ruby", text: t.surface, reading: t.reading_kana,
                    token: tappable ? t : null });
      } else {
        runs.push({ key: i, type: "text", text: t.surface, token: tappable ? t : null });
      }
    }
  });
  return runs;
}

/** Conjugation line for the lookup sheet, e.g. "言う → 言わなかった (negative past)" */
export function conjugationSummary(token) {
  if (!token.conj_form || token.conj_form === "dictionary") return null;
  const lemma = token.lemma && token.lemma !== token.surface ? token.lemma : "";
  return `${lemma ? lemma + " → " : ""}${token.surface} (${token.conj_form})`;
}
