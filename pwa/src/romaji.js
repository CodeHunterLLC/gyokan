// Kana → modified-Hepburn romaji. JS PORT of src/parallel_reader/romaji.py —
// keep both in sync; parity is enforced by tests/test_js_logic.py (python side
// drives this file through `node` on shared fixtures).
const BASE = {
  "あ":"a","い":"i","う":"u","え":"e","お":"o",
  "か":"ka","き":"ki","く":"ku","け":"ke","こ":"ko",
  "が":"ga","ぎ":"gi","ぐ":"gu","げ":"ge","ご":"go",
  "さ":"sa","し":"shi","す":"su","せ":"se","そ":"so",
  "ざ":"za","じ":"ji","ず":"zu","ぜ":"ze","ぞ":"zo",
  "た":"ta","ち":"chi","つ":"tsu","て":"te","と":"to",
  "だ":"da","ぢ":"ji","づ":"zu","で":"de","ど":"do",
  "な":"na","に":"ni","ぬ":"nu","ね":"ne","の":"no",
  "は":"ha","ひ":"hi","ふ":"fu","へ":"he","ほ":"ho",
  "ば":"ba","び":"bi","ぶ":"bu","べ":"be","ぼ":"bo",
  "ぱ":"pa","ぴ":"pi","ぷ":"pu","ぺ":"pe","ぽ":"po",
  "ま":"ma","み":"mi","む":"mu","め":"me","も":"mo",
  "や":"ya","ゆ":"yu","よ":"yo",
  "ら":"ra","り":"ri","る":"ru","れ":"re","ろ":"ro",
  "わ":"wa","ゐ":"i","ゑ":"e","を":"o","ん":"n",
  "ぁ":"a","ぃ":"i","ぅ":"u","ぇ":"e","ぉ":"o","ゔ":"vu"
};
const DIGRAPH = {
  "きゃ":"kya","きゅ":"kyu","きょ":"kyo","ぎゃ":"gya","ぎゅ":"gyu","ぎょ":"gyo",
  "しゃ":"sha","しゅ":"shu","しょ":"sho","じゃ":"ja","じゅ":"ju","じょ":"jo",
  "ちゃ":"cha","ちゅ":"chu","ちょ":"cho","にゃ":"nya","にゅ":"nyu","にょ":"nyo",
  "ひゃ":"hya","ひゅ":"hyu","ひょ":"hyo","びゃ":"bya","びゅ":"byu","びょ":"byo",
  "ぴゃ":"pya","ぴゅ":"pyu","ぴょ":"pyo","みゃ":"mya","みゅ":"myu","みょ":"myo",
  "りゃ":"rya","りゅ":"ryu","りょ":"ryo",
  "うぃ":"wi","うぇ":"we","ふぁ":"fa","ふぃ":"fi","ふぇ":"fe","ふぉ":"fo",
  "てぃ":"ti","でぃ":"di","ちぇ":"che","しぇ":"she","じぇ":"je","つぁ":"tsa",
  "ゔぁ":"va","ゔぃ":"vi","ゔぇ":"ve","ゔぉ":"vo"
};

function toHiragana(text) {
  let out = "";
  for (const c of text) {
    const code = c.codePointAt(0);
    out += (code >= 0x30a1 && code <= 0x30f6) ? String.fromCodePoint(code - 0x60) : c;
  }
  return out;
}

export function kanaToRomaji(kana) {
  const s = toHiragana(kana);
  const out = [];
  let i = 0;
  const n = s.length;
  while (i < n) {
    const ch = s[i];
    if (ch === "っ") {
      let nxt = null;
      if (i + 2 <= n && DIGRAPH[s.slice(i + 1, i + 3)]) nxt = DIGRAPH[s.slice(i + 1, i + 3)];
      else if (i + 1 < n && BASE[s[i + 1]]) nxt = BASE[s[i + 1]];
      if (nxt) out.push(nxt.startsWith("ch") ? "t" : nxt[0]);
      i += 1;
      continue;
    }
    if (ch === "ー") {
      const last = out.length ? out[out.length - 1] : "";
      if (last && "aiueo".includes(last[last.length - 1])) out.push(last[last.length - 1]);
      i += 1;
      continue;
    }
    if (i + 2 <= n && DIGRAPH[s.slice(i, i + 2)]) {
      out.push(DIGRAPH[s.slice(i, i + 2)]);
      i += 2;
      continue;
    }
    if (ch === "ん") {
      let nxt = "";
      if (i + 2 <= n && DIGRAPH[s.slice(i + 1, i + 3)]) nxt = DIGRAPH[s.slice(i + 1, i + 3)];
      else if (i + 1 < n && BASE[s[i + 1]]) nxt = BASE[s[i + 1]];
      out.push(nxt && "aiueoy".includes(nxt[0]) ? "n'" : "n");
      i += 1;
      continue;
    }
    out.push(BASE[ch] ?? ch);
    i += 1;
  }
  return out.join("");
}
