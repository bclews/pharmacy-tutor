import { useEffect, useState, useRef, useCallback, type FormEvent } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch, ApiError } from "../api";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface Message {
  role: "patient" | "student";
  content: string;
  timestamp?: string;
}

interface SessionState {
  session_id: string;
  scenario_id: string;
  status: "active" | "completed" | "evaluated";
  transcript: Message[];
  exchange_count: number;
}

interface SSEDonePayload {
  patient_message: string;
  exchange_count: number;
  max_exchanges: number;
  session_ended: boolean;
}

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const MAX_MESSAGE_LENGTH = 500;
const MAX_EXCHANGES = 20;

// ---------------------------------------------------------------------------
// SSE parser for POST-based event streams
// ---------------------------------------------------------------------------

interface SSEEvent {
  type: string;
  data: string;
}

function parseSSEChunk(buffer: string): { events: SSEEvent[]; remaining: string } {
  const events: SSEEvent[] = [];
  // Split on double newlines to isolate individual events
  const parts = buffer.split("\n\n");
  // The last part may be incomplete — keep it as remainder
  const remaining = parts.pop()!;

  for (const part of parts) {
    if (!part.trim()) continue;
    let type = "";
    let data = "";
    for (const line of part.split("\n")) {
      if (line.startsWith("event: ")) {
        type = line.slice(7).trim();
      } else if (line.startsWith("data: ")) {
        data = line.slice(6);
      }
    }
    if (type && data) {
      events.push({ type, data });
    }
  }

  return { events, remaining };
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function ChatPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { token } = useAuth();
  const navigate = useNavigate();

  // State
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [exchangeCount, setExchangeCount] = useState(0);
  const [sending, setSending] = useState(false);
  const [streamingText, setStreamingText] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [ending, setEnding] = useState(false);
  const [sessionActive, setSessionActive] = useState(true);

  // Refs
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  // -----------------------------------------------------------------------
  // Auto-scroll to bottom of message list
  // -----------------------------------------------------------------------

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, streamingText, scrollToBottom]);

  // -----------------------------------------------------------------------
  // Load session state on mount (recovery on navigation / refresh + re-auth)
  // -----------------------------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    async function fetchSession() {
      try {
        const data = await apiFetch<SessionState>(
          `/api/sessions/${sessionId}`,
          token,
        );
        if (cancelled) return;

        setMessages(data.transcript);
        setExchangeCount(data.exchange_count);

        if (data.status === "evaluated") {
          navigate(`/feedback/${sessionId}`, { replace: true });
          return;
        }
        if (data.status === "completed") {
          navigate(`/feedback/${sessionId}`, { replace: true });
          return;
        }
        setSessionActive(true);
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) return;
        setError("Failed to load session. Please try again.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchSession();
    return () => {
      cancelled = true;
    };
  }, [sessionId, token, navigate]);

  // Clean up any in-flight SSE stream on unmount
  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  // -----------------------------------------------------------------------
  // Send message & stream response via SSE
  // -----------------------------------------------------------------------

  async function handleSend() {
    const trimmed = inputValue.trim();
    if (!trimmed || sending || !sessionActive) return;

    setError(null);
    setSending(true);
    setInputValue("");
    setStreamingText("");

    // Optimistically show the student message
    const studentMsg: Message = { role: "student", content: trimmed };
    setMessages((prev) => [...prev, studentMsg]);

    try {
      const controller = new AbortController();
      abortRef.current = controller;

      const res = await fetch(`/api/sessions/${sessionId}/message`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
          Accept: "text/event-stream",
        },
        body: JSON.stringify({ message: trimmed }),
        signal: controller.signal,
      });

      if (res.status === 401) {
        throw new ApiError(401, "Unauthorized");
      }

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        const detail =
          (body as Record<string, unknown>).detail ??
          (body as Record<string, unknown>).message ??
          res.statusText;
        throw new ApiError(res.status, String(detail));
      }

      // Stream SSE tokens
      const reader = res.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let accumulated = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const { events, remaining } = parseSSEChunk(buffer);
        buffer = remaining;

        for (const evt of events) {
          try {
            const parsed = JSON.parse(evt.data);

            if (evt.type === "token") {
              accumulated += parsed.text;
              setStreamingText(accumulated);
            } else if (evt.type === "done") {
              const payload = parsed as SSEDonePayload;
              const patientMsg: Message = {
                role: "patient",
                content: payload.patient_message,
              };
              setMessages((prev) => [...prev, patientMsg]);
              setStreamingText("");
              setExchangeCount(payload.exchange_count);

              if (payload.session_ended) {
                setSessionActive(false);
                // Brief pause so the user can read the final message
                setTimeout(() => {
                  navigate(`/feedback/${sessionId}`);
                }, 1500);
              }
            } else if (evt.type === "error") {
              throw new Error(
                parsed.error || "Failed to generate response",
              );
            }
          } catch (parseErr) {
            if (evt.type === "error") {
              throw new Error("Failed to generate response");
            }
            // Ignore JSON parse errors on token events (shouldn't happen)
          }
        }
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }

      // Remove the optimistically-added student message on non-streaming errors
      // (the server rejects the message before streaming starts)
      if (err instanceof ApiError) {
        setMessages((prev) => prev.slice(0, -1));
      }

      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to send message. Please try again.",
      );
    } finally {
      setSending(false);
      setStreamingText("");
      abortRef.current = null;
      inputRef.current?.focus();
    }
  }

  // -----------------------------------------------------------------------
  // End consultation
  // -----------------------------------------------------------------------

  async function handleEndConsultation() {
    if (ending || !sessionActive) return;
    setEnding(true);
    setError(null);

    try {
      await apiFetch<{ status: string; session_id: string }>(
        `/api/sessions/${sessionId}/end`,
        token,
        { method: "POST" },
      );
      navigate(`/feedback/${sessionId}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return;
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to end consultation. Please try again.",
      );
      setEnding(false);
    }
  }

  // -----------------------------------------------------------------------
  // Keyboard shortcut: Enter sends, Shift+Enter adds newline
  // -----------------------------------------------------------------------

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  // -----------------------------------------------------------------------
  // Form submit handler (for accessibility)
  // -----------------------------------------------------------------------

  function handleFormSubmit(e: FormEvent) {
    e.preventDefault();
    handleSend();
  }

  // -----------------------------------------------------------------------
  // Render: loading state
  // -----------------------------------------------------------------------

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <p className="text-gray-500">Loading session...</p>
      </div>
    );
  }

  // -----------------------------------------------------------------------
  // Render: "Generating feedback..." overlay
  // -----------------------------------------------------------------------

  if (ending) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="mb-4 inline-block h-8 w-8 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />
          <p className="text-gray-600">Generating feedback...</p>
        </div>
      </div>
    );
  }

  // -----------------------------------------------------------------------
  // Render: main chat UI
  // -----------------------------------------------------------------------

  const inputDisabled = sending || !sessionActive;

  return (
    <div className="flex h-screen flex-col bg-gray-50">
      {/* ---- Header ---- */}
      <header className="flex shrink-0 items-center justify-between border-b border-gray-200 bg-white px-4 py-3">
        <div>
          <h1 className="text-lg font-semibold text-gray-900">
            Patient Consultation
          </h1>
          <p className="text-sm text-gray-500">
            {exchangeCount} of {MAX_EXCHANGES} exchanges
          </p>
        </div>
        {sessionActive && (
          <button
            onClick={handleEndConsultation}
            disabled={sending}
            className="rounded-md bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2 disabled:opacity-50"
          >
            End Consultation
          </button>
        )}
      </header>

      {/* ---- Error banner ---- */}
      {error && (
        <div className="shrink-0 border-b border-red-200 bg-red-50 px-4 py-2">
          <p className="text-sm text-red-700" role="alert">
            {error}
          </p>
        </div>
      )}

      {/* ---- Message list ---- */}
      <div className="flex-1 overflow-y-auto px-4 py-4">
        <div className="mx-auto max-w-2xl space-y-3">
          {messages.map((msg, i) => (
            <div
              key={i}
              className={`flex ${msg.role === "student" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-2.5 ${
                  msg.role === "student"
                    ? "bg-blue-600 text-white"
                    : "border border-gray-200 bg-white text-gray-900"
                }`}
              >
                <p className="whitespace-pre-wrap text-sm leading-relaxed">
                  {msg.content}
                </p>
              </div>
            </div>
          ))}

          {/* Streaming text / typing indicator */}
          {sending && (
            <div className="flex justify-start">
              <div className="max-w-[80%] rounded-2xl border border-gray-200 bg-white px-4 py-2.5">
                {streamingText ? (
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-gray-900">
                    {streamingText}
                  </p>
                ) : (
                  <div className="flex items-center space-x-1.5 py-1">
                    <span
                      className="inline-block h-2 w-2 animate-bounce rounded-full bg-gray-400"
                      style={{ animationDelay: "0ms" }}
                    />
                    <span
                      className="inline-block h-2 w-2 animate-bounce rounded-full bg-gray-400"
                      style={{ animationDelay: "150ms" }}
                    />
                    <span
                      className="inline-block h-2 w-2 animate-bounce rounded-full bg-gray-400"
                      style={{ animationDelay: "300ms" }}
                    />
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Auto-end notice */}
          {!sessionActive && !ending && (
            <div className="text-center">
              <p className="text-sm text-gray-500">
                Consultation ended. Redirecting to feedback...
              </p>
            </div>
          )}

          {/* Scroll anchor */}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* ---- Input area ---- */}
      {sessionActive && (
        <div className="shrink-0 border-t border-gray-200 bg-white px-4 py-3">
          <form
            onSubmit={handleFormSubmit}
            className="mx-auto flex max-w-2xl items-end gap-3"
          >
            <div className="relative flex-1">
              <textarea
                ref={inputRef}
                value={inputValue}
                onChange={(e) =>
                  setInputValue(e.target.value.slice(0, MAX_MESSAGE_LENGTH))
                }
                onKeyDown={handleKeyDown}
                placeholder="Type your response..."
                disabled={inputDisabled}
                rows={1}
                className="block w-full resize-none rounded-lg border border-gray-300 px-3 py-2 pr-16 text-sm text-gray-900 placeholder-gray-400 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 disabled:opacity-50"
              />
              <span className="absolute bottom-2 right-3 text-xs text-gray-400">
                {inputValue.length}/{MAX_MESSAGE_LENGTH}
              </span>
            </div>
            <button
              type="submit"
              disabled={inputDisabled || !inputValue.trim()}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50"
            >
              Send
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
