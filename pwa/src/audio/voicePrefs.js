/** Reader TTS preferences (localStorage). */

export const DEFAULT_EDGE_EN = "en-AU-WilliamMultilingualNeural";
export const DEFAULT_EDGE_JP = "ja-JP-KeitaNeural";
export const DEFAULT_OFFLINE_EN = "william.M";

export const KEYS = {
  preferOffline: "pr-prefer-offline-clips",
  edgeEn: "pr-edge-voice-en",
  edgeJp: "pr-edge-voice-jp",
  offlineEn: "pr-offline-voice-en",
  offlineJp: "pr-offline-voice-jp",
};

export const FALLBACK_EDGE_EN = [
  { id: DEFAULT_EDGE_EN, label: "William (AU)" },
  { id: "en-US-AriaNeural", label: "Aria (US)" },
  { id: "en-US-GuyNeural", label: "Guy (US)" },
  { id: "en-US-JennyNeural", label: "Jenny (US)" },
];

export const FALLBACK_EDGE_JP = [
  { id: DEFAULT_EDGE_JP, label: "Keita" },
  { id: "ja-JP-NanamiNeural", label: "Nanami" },
  { id: "ja-JP-AoiNeural", label: "Aoi" },
  { id: "ja-JP-DaichiNeural", label: "Daichi" },
];

export const FALLBACK_OFFLINE_EN = [
  { id: "william.M", label: "william · M" },
  { id: "angie.F", label: "angie · F" },
  { id: "emma.F", label: "emma · F" },
  { id: "lj.F", label: "lj · F" },
];

export const FALLBACK_OFFLINE_JP = [
  { id: "Neutral", label: "Neutral" },
  { id: "Happy", label: "Happy" },
  { id: "Sad", label: "Sad" },
  { id: "Angry", label: "Angry" },
];

export function getVoicePrefs() {
  return {
    // Default: online Edge voices (offline clips opt-in)
    preferOffline: localStorage.getItem(KEYS.preferOffline) === "true",
    edgeEn: localStorage.getItem(KEYS.edgeEn) || DEFAULT_EDGE_EN,
    edgeJp: localStorage.getItem(KEYS.edgeJp) || DEFAULT_EDGE_JP,
    offlineEn: localStorage.getItem(KEYS.offlineEn) || DEFAULT_OFFLINE_EN,
    offlineJp: localStorage.getItem(KEYS.offlineJp) || "Neutral",
  };
}

export function setVoicePref(key, value) {
  localStorage.setItem(key, value);
}

export function setPreferOffline(on) {
  localStorage.setItem(KEYS.preferOffline, on ? "true" : "false");
}
