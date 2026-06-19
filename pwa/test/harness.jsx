import React from "react";
import { createRoot } from "react-dom/client";
import ReaderView from "../src/reader/ReaderView.jsx";
import { makeFakeBundle } from "./fakeBundle.js";
import "../src/styles.css";

// Deterministic start: reset persisted reader prefs, then apply explicit
// overrides from the query string (?layout=jp&granularity=sentence&flipped=true)
// so Playwright can drive a known starting state.
for (const k of Object.keys(localStorage)) {
  if (k.startsWith("pr-reader-") || k.startsWith("pr-page-") || k.startsWith("pr-pos-")) {
    localStorage.removeItem(k);
  }
}
const params = new URLSearchParams(location.search);
const apply = (q, key) => { if (params.get(q)) localStorage.setItem(key, params.get(q)); };
apply("layout", "pr-reader-layout");
apply("granularity", "pr-reader-granularity");
apply("flipped", "pr-reader-flipped");

const bundle = makeFakeBundle();
createRoot(document.getElementById("root")).render(
  <ReaderView bundle={bundle} bundleId="demo" onClose={() => {}} />,
);
