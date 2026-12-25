export const cx = (...classes) => classes.filter(Boolean).join(" ")

export const formatNumber = (n) => (typeof n === "number" ? n.toLocaleString("en-US") : "—")

export const formatTime = (ms) =>
  new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })

export const formatSeconds = (ms) => `${(ms / 1000).toFixed(1)} s`

// Upload questions are stored as "📄 Uploaded name.csv"; the UI shows an icon instead of the emoji.
export const UPLOAD_PREFIX = "📄"

export function splitUpload(text) {
  const value = String(text ?? "")
  return value.startsWith(UPLOAD_PREFIX)
    ? { isUpload: true, text: value.slice(UPLOAD_PREFIX.length).trim() }
    : { isUpload: false, text: value }
}

// Which pipeline answered a question (Step 14); the API sends "chess" or "classic".
export const PIPELINE_LABEL = { chess: "CHESS", classic: "Classic" }
