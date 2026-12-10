"use client"

import Icon from "./icons"
import { formatNumber } from "../lib/format"
import s from "./ui.module.css"

export default function Composer({
  inputRef, fileInputRef, question, rows, loading, limits,
  onInput, onKeyDown, onSend, onFileSelect,
}) {
  return (
    <div className={s.composer}>
      <div className={s.composerInner}>
        <div className={s.field}>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            hidden
            onChange={onFileSelect}
          />
          <button
            type="button"
            className={s.iconButton}
            onClick={() => fileInputRef.current?.click()}
            disabled={loading}
            title="Analyze a CSV file"
            aria-label="Analyze a CSV file"
          >
            <Icon name="paperclip" size={18} />
          </button>

          <textarea
            ref={inputRef}
            className={s.textarea}
            value={question}
            onChange={onInput}
            onKeyDown={onKeyDown}
            placeholder="Ask a question about your data…"
            aria-label="Question"
            disabled={loading}
            rows={rows}
          />

          <button
            type="button"
            className={s.sendButton}
            onClick={onSend}
            disabled={loading || !question.trim()}
            title="Send"
            aria-label="Send question"
          >
            <Icon name="arrowUp" size={18} />
          </button>
        </div>

        <div className={s.hint}>
          <span><kbd>Enter</kbd> to send · <kbd>Shift</kbd> + <kbd>Enter</kbd> for a new line</span>
          <span>
            Read-only
            {limits && <> · results capped at {formatNumber(limits.max_rows)} rows</>}
          </span>
        </div>
      </div>
    </div>
  )
}
