"use client";

import { FormEvent, ReactNode, useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { toast } from "sonner";

import {
  CopilotMode,
  CopilotMessage,
  getCopilotMessages,
  sendCopilotMessage,
} from "@/lib/api";

type ReportCopilotPanelProps = {
  reportId: string;
  suggestedQuestions: string[];
  variant?: "card" | "drawer";
  queuedQuestion?: { id: number; question: string } | null;
  onQueuedQuestionConsumed?: () => void;
};

function confidenceClass(confidence: CopilotMessage["confidence"]): string {
  if (confidence === "high") return "border-teal-200 bg-teal-50 text-teal-800";
  if (confidence === "medium") return "border-amber-200 bg-amber-50 text-amber-800";
  if (confidence === "low") return "border-red-200 bg-red-50 text-red-800";
  return "border-line bg-background text-muted";
}

function messageKey(message: CopilotMessage): string {
  return `${message.role}-${message.id}`;
}

function renderInlineMarkdown(text: string, keyPrefix: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={`${keyPrefix}-bold-${index}`} className="font-semibold text-foreground">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return part;
  });
}

function cleanInlineCitations(content: string): string {
  return content.replace(/\s*\[(?:[a-z][a-z0-9_./-]*)(?:\]\[(?:[a-z][a-z0-9_./-]*))*\]/gi, "");
}

function MarkdownText({ content }: { content: string }) {
  const lines = cleanInlineCitations(content)
    .split(/\n+/)
    .map((line) => line.trim())
    .filter((line) => line && line !== "•");

  if (lines.length === 0) return null;

  return (
    <div className="space-y-2">
      {lines.map((line, index) => {
        const bullet = line.match(/^(?:[-*•])\s+(.+)/);
        if (bullet) {
          return (
            <div key={`line-${index}`} className="flex gap-2">
              <span className="mt-0.5 text-muted">•</span>
              <p>{renderInlineMarkdown(bullet[1], `line-${index}`)}</p>
            </div>
          );
        }

        const numbered = line.match(/^(\d+)\.\s+(.+)/);
        if (numbered) {
          return (
            <div key={`line-${index}`} className="flex gap-2">
              <span className="min-w-5 text-muted">{numbered[1]}.</span>
              <p>{renderInlineMarkdown(numbered[2], `line-${index}`)}</p>
            </div>
          );
        }

        return <p key={`line-${index}`}>{renderInlineMarkdown(line, `line-${index}`)}</p>;
      })}
    </div>
  );
}

export function ReportCopilotPanel({
  reportId,
  suggestedQuestions,
  variant = "card",
  queuedQuestion,
  onQueuedQuestionConsumed,
}: ReportCopilotPanelProps) {
  const [messages, setMessages] = useState<CopilotMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [isSuggestionsOpen, setIsSuggestionsOpen] = useState(false);
  const [mode, setMode] = useState<CopilotMode>("instant");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const consumedQueuedQuestionIdRef = useRef<number | null>(null);

  const uniqueSuggestions = useMemo(
    () => Array.from(new Set(suggestedQuestions.filter(Boolean))).slice(0, 5),
    [suggestedQuestions],
  );
  const shouldHighlightSuggestions = variant === "drawer" && messages.length === 0;

  useEffect(() => {
    let active = true;

    async function loadMessages() {
      setIsLoading(true);
      setError(null);
      try {
        const response = await getCopilotMessages(reportId);
        if (!active) return;
        setMessages(response.messages);
      } catch (err) {
        if (!active) return;
        const message = err instanceof Error ? err.message : "Unable to load copilot messages.";
        setError(message);
      } finally {
        if (active) setIsLoading(false);
      }
    }

    void loadMessages();
    return () => {
      active = false;
    };
  }, [reportId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isSending]);

  useEffect(() => {
    if (!queuedQuestion) return;
    if (consumedQueuedQuestionIdRef.current === queuedQuestion.id) return;
    consumedQueuedQuestionIdRef.current = queuedQuestion.id;
    onQueuedQuestionConsumed?.();
    void submitMessage(queuedQuestion.question);
    // submitMessage intentionally stays local so this effect only reacts to queued prompt handoffs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [queuedQuestion?.id]);

  async function submitMessage(messageText: string) {
    const message = messageText.trim();
    if (!message || isSending) return;

    setDraft("");
    setIsSuggestionsOpen(false);
    setIsSending(true);
    setPendingQuestion(message);
    setError(null);
    try {
      const response = await sendCopilotMessage(reportId, message, mode);
      setMessages((current) => [
        ...current,
        response.user_message,
        response.assistant_message,
      ]);
    } catch (err) {
      const nextError = err instanceof Error ? err.message : "Unable to send copilot message.";
      setError(nextError);
      toast.error(nextError);
      setDraft(message);
    } finally {
      setIsSending(false);
      setPendingQuestion(null);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage(draft);
  }

  function onDraftKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    void submitMessage(draft);
  }

  return (
    <section
      className={
        variant === "drawer"
          ? "flex h-full min-h-0 flex-col"
          : "min-w-0 rounded-[1.25rem] border border-line bg-card/90 p-4 shadow-lg shadow-stone-900/5 sm:rounded-[1.5rem] sm:p-5"
      }
    >
      {variant === "card" ? (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <p className="font-mono text-xs font-semibold uppercase text-accent-dark">
              Report Copilot
            </p>
            <h2 className="mt-1 text-2xl font-semibold">Ask About This Report</h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
              Answers are grounded in this saved report snapshot, its ranked news, holding notes,
              and confidence audit.
            </p>
          </div>
          <span className="w-fit rounded-full border border-line bg-background/70 px-3 py-1 text-xs font-semibold text-muted">
            Report-grounded
          </span>
        </div>
      ) : null}

      {variant === "card" && uniqueSuggestions.length > 0 ? (
        <div className="mt-5">
          <p className="text-sm font-semibold">Suggested questions</p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {uniqueSuggestions.map((question) => (
              <button
                key={question}
                type="button"
                onClick={() => void submitMessage(question)}
                disabled={isSending}
                className="cursor-pointer rounded-xl border border-line bg-background/60 px-3 py-2 text-left text-sm leading-6 text-muted transition hover:border-accent hover:text-foreground disabled:cursor-not-allowed disabled:opacity-60"
              >
                {question}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      <div
        className={
          variant === "drawer"
            ? "flex min-h-0 flex-1 flex-col rounded-xl border border-line bg-background/50"
            : "mt-5 rounded-xl border border-line bg-background/50"
        }
      >
        <div
          className={
            variant === "drawer"
              ? "min-h-0 flex-1 overflow-y-auto p-3 sm:p-4"
              : "max-h-[28rem] overflow-y-auto p-3 sm:p-4"
          }
        >
          {isLoading ? (
            <p className="text-sm text-muted">Loading copilot history...</p>
          ) : messages.length === 0 && !pendingQuestion && !isSending ? (
            <p className="text-sm leading-6 text-muted">
              Ask a follow-up question to start a report-grounded conversation.
            </p>
          ) : (
            <div className="grid gap-3">
              {messages.map((message) => (
                <article
                  key={messageKey(message)}
                  className={`max-w-[92%] rounded-2xl border px-4 py-3 text-sm leading-6 ${
                    message.role === "user"
                      ? "ml-auto border-accent/30 bg-teal-50 text-teal-950"
                      : "mr-auto border-line bg-card text-foreground"
                  }`}
                >
                  <MarkdownText content={message.content} />
                  {message.role === "assistant" ? (
                    <div className="mt-3 space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        {message.confidence ? (
                          <span className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold capitalize ${confidenceClass(message.confidence)}`}>
                            {message.confidence} confidence
                          </span>
                        ) : null}
                        {message.needs_more_data ? (
                          <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800">
                            Needs more data
                          </span>
                        ) : null}
                      </div>
                      {message.citations_json?.length ? (
                        <div className="flex flex-wrap gap-1.5">
                          {message.citations_json.map((citation, index) =>
                            citation.url ? (
                              <a
                                key={`${message.id}-citation-${index}`}
                                href={citation.url}
                                target="_blank"
                                rel="noreferrer"
                                className="max-w-full break-words rounded-full border border-accent/30 bg-teal-50 px-2 py-0.5 text-[10px] font-semibold leading-4 text-accent-dark underline decoration-accent/40 underline-offset-4"
                              >
                                {citation.label}
                              </a>
                            ) : (
                              <span
                                key={`${message.id}-citation-${index}`}
                                className="max-w-full break-words rounded-full border border-line px-2 py-0.5 text-[10px] leading-4 text-muted"
                              >
                                {citation.label}
                              </span>
                            ),
                          )}
                        </div>
                      ) : null}
                      {message.error_message ? (
                        <p className="text-xs leading-5 text-red-700">{message.error_message}</p>
                      ) : null}
                    </div>
                  ) : null}
                </article>
              ))}
              {pendingQuestion ? (
                <article className="ml-auto max-w-[92%] rounded-2xl border border-accent/30 bg-teal-50 px-4 py-3 text-sm leading-6 text-teal-950">
                  <MarkdownText content={pendingQuestion} />
                </article>
              ) : null}
              {isSending ? (
                <article className="mr-auto max-w-[92%] rounded-2xl border border-line bg-card px-4 py-3 text-sm text-muted">
                  {mode === "instant" ? "Answering quickly..." : "Thinking about it..."}
                </article>
              ) : null}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>
      </div>

      {error ? (
        <p className="mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-6 text-red-900">
          {error}
        </p>
      ) : null}

      <form
        onSubmit={onSubmit}
        className={
          variant === "drawer"
            ? "relative mt-3 grid shrink-0 gap-2 border-t border-line pt-3"
            : "mt-4 grid gap-3"
        }
      >
        {variant === "drawer" && uniqueSuggestions.length > 0 ? (
          <div className="relative flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setIsSuggestionsOpen((current) => !current)}
              className={`suggestion-glow inline-flex cursor-pointer items-center gap-2 rounded-full border border-transparent px-3 py-1.5 text-xs font-semibold transition hover:text-foreground ${
                shouldHighlightSuggestions
                  ? "suggestion-glow-active text-foreground"
                  : "text-muted"
              }`}
              aria-expanded={isSuggestionsOpen}
            >
              Suggested questions
              <span className="text-sm leading-none text-accent-dark">
                {isSuggestionsOpen ? "▼" : "▲"}
              </span>
            </button>
            <span className="hidden text-xs text-muted sm:inline">
              Report-grounded
            </span>

            {isSuggestionsOpen ? (
              <div className="absolute bottom-full left-0 right-0 z-10 mb-3 rounded-2xl border border-line bg-card p-3 shadow-2xl shadow-stone-950/15">
                <div className="grid max-h-64 gap-2 overflow-y-auto pr-1">
                  {uniqueSuggestions.map((question) => (
                    <button
                      key={question}
                      type="button"
                      onClick={() => void submitMessage(question)}
                      disabled={isSending}
                      className="cursor-pointer rounded-xl border border-line bg-background/60 px-3 py-2 text-left text-sm leading-6 text-muted transition hover:border-accent hover:text-foreground disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      {question}
                    </button>
                  ))}
                </div>
                <span className="absolute -bottom-2 left-8 size-4 rotate-45 border-b border-r border-line bg-card" />
              </div>
            ) : null}
          </div>
        ) : null}
        <label className="sr-only" htmlFor="report-copilot-message">
          Ask a report question
        </label>
        <textarea
          id="report-copilot-message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onDraftKeyDown}
          rows={variant === "drawer" ? 2 : 3}
          maxLength={4000}
          disabled={isSending}
          placeholder="Ask about concentration, news impact, holding notes, or report confidence..."
          className={variant === "drawer" ? "field-input min-h-16 resize-y py-2 text-sm leading-5" : "field-input min-h-24 resize-y text-sm leading-5"}
        />
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <p className={variant === "drawer" ? "text-[11px] leading-4 text-muted" : "text-xs leading-5 text-muted"}>
            For newer market data, run a fresh risk report before asking follow-ups.
          </p>
          <div className="flex items-center justify-end gap-2">
            <div className="relative grid grid-cols-2 overflow-hidden rounded-full border border-line bg-background/70 p-0.5 text-[11px] font-semibold">
              <span
                className={`absolute bottom-0.5 top-0.5 w-[calc((100%-4px)/2)] rounded-full bg-accent transition-[left] duration-200 ease-out ${
                  mode === "thinking" ? "left-[calc(50%+1px)]" : "left-0.5"
                }`}
              />
              <button
                type="button"
                onClick={() => setMode("instant")}
                disabled={isSending}
                className={`relative z-10 cursor-pointer rounded-full px-2.5 py-1 transition disabled:cursor-not-allowed disabled:opacity-60 ${
                  mode === "instant"
                    ? "text-white"
                    : "text-muted hover:text-foreground"
                }`}
              >
                Instant
              </button>
              <button
                type="button"
                onClick={() => setMode("thinking")}
                disabled={isSending}
                className={`relative z-10 cursor-pointer rounded-full px-2.5 py-1 transition disabled:cursor-not-allowed disabled:opacity-60 ${
                  mode === "thinking"
                    ? "text-white"
                    : "text-muted hover:text-foreground"
                }`}
              >
                Think
              </button>
            </div>
            <button
              type="submit"
              disabled={isSending || !draft.trim()}
              aria-busy={isSending}
              className={variant === "drawer" ? "inline-flex items-center justify-center gap-2 rounded-full bg-accent px-4 py-2 text-sm font-semibold text-white transition hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60" : "inline-flex items-center justify-center gap-2 rounded-full bg-accent px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60"}
            >
              {isSending ? (
                <>
                  <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/40 border-t-white" />
                  Asking...
                </>
              ) : (
                "Ask Copilot"
              )}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
