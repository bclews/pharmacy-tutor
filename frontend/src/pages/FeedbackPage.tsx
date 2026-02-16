import { useEffect, useState, type FormEvent } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch, ApiError } from "../api";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface EssentialQuestion {
  topic: string;
  asked: boolean;
  critical: boolean;
}

interface CounsellingPoint {
  topic: string;
  covered: boolean;
}

interface CriticalFailure {
  description: string;
  triggered: boolean;
}

interface FeedbackData {
  essential_questions: EssentialQuestion[];
  counselling_points: CounsellingPoint[];
  critical_failures: CriticalFailure[];
  summary: string;
  correct_recommendation: string;
}

interface TranscriptMessage {
  role: "patient" | "student";
  content: string;
  timestamp?: string;
}

interface SessionData {
  session_id: string;
  scenario_id: string;
  status: string;
  transcript: TranscriptMessage[];
  exchange_count: number;
}

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const MAX_COMMENT_LENGTH = 500;

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function FeedbackPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { token } = useAuth();
  const navigate = useNavigate();

  // Feedback data
  const [feedback, setFeedback] = useState<FeedbackData | null>(null);
  const [transcript, setTranscript] = useState<TranscriptMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Flag form state
  const [flagIndex, setFlagIndex] = useState<number>(-1);
  const [flagComment, setFlagComment] = useState("");
  const [flagSubmitting, setFlagSubmitting] = useState(false);
  const [flagSuccess, setFlagSuccess] = useState<string | null>(null);
  const [flagError, setFlagError] = useState<string | null>(null);

  // -----------------------------------------------------------------------
  // Fetch feedback and transcript on mount
  // -----------------------------------------------------------------------

  useEffect(() => {
    let cancelled = false;

    async function fetchData() {
      try {
        // Fetch feedback and session data in parallel
        const [feedbackData, sessionData] = await Promise.all([
          apiFetch<FeedbackData>(
            `/api/sessions/${sessionId}/feedback`,
            token,
          ),
          apiFetch<SessionData>(
            `/api/sessions/${sessionId}`,
            token,
          ),
        ]);
        if (cancelled) return;

        setFeedback(feedbackData);
        setTranscript(sessionData.transcript);
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) return;
        if (err instanceof ApiError && err.status === 404) {
          setError("Feedback is not yet available for this session.");
        } else {
          setError("Failed to load feedback. Please try again.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchData();
    return () => {
      cancelled = true;
    };
  }, [sessionId, token]);

  // -----------------------------------------------------------------------
  // Flag submission
  // -----------------------------------------------------------------------

  async function handleFlagSubmit(e: FormEvent) {
    e.preventDefault();
    if (flagIndex < 0 || flagSubmitting) return;

    setFlagSubmitting(true);
    setFlagError(null);
    setFlagSuccess(null);

    try {
      await apiFetch<{ id: string }>(
        `/api/sessions/${sessionId}/flag`,
        token,
        {
          method: "POST",
          body: JSON.stringify({
            message_index: flagIndex,
            comment: flagComment.trim() || null,
          }),
        },
      );
      setFlagSuccess("Flag submitted. Thank you for your feedback.");
      setFlagIndex(-1);
      setFlagComment("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setFlagError("Flag limit reached for this session.");
      } else if (err instanceof ApiError) {
        setFlagError(err.message);
      } else {
        setFlagError("Failed to submit flag. Please try again.");
      }
    } finally {
      setFlagSubmitting(false);
    }
  }

  // -----------------------------------------------------------------------
  // Render: loading state
  // -----------------------------------------------------------------------

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="mb-4 inline-block h-8 w-8 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />
          <p className="text-gray-500">Loading feedback...</p>
        </div>
      </div>
    );
  }

  // -----------------------------------------------------------------------
  // Render: error state
  // -----------------------------------------------------------------------

  if (error || !feedback) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <div className="text-center">
          <p className="mb-4 text-gray-600">{error || "Feedback not available."}</p>
          <button
            onClick={() => navigate("/scenarios")}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          >
            Back to Scenarios
          </button>
        </div>
      </div>
    );
  }

  // -----------------------------------------------------------------------
  // Helpers
  // -----------------------------------------------------------------------

  const essentialAsked = feedback.essential_questions.filter((q) => q.asked).length;
  const essentialTotal = feedback.essential_questions.length;
  const counsellingCovered = feedback.counselling_points.filter((p) => p.covered).length;
  const counsellingTotal = feedback.counselling_points.length;
  const hasTriggeredFailures = feedback.critical_failures.some((f) => f.triggered);

  // -----------------------------------------------------------------------
  // Render: feedback content
  // -----------------------------------------------------------------------

  return (
    <div className="min-h-screen bg-gray-50">
      {/* ---- Header ---- */}
      <header className="border-b border-gray-200 bg-white px-4 py-4">
        <div className="mx-auto max-w-2xl">
          <h1 className="text-xl font-semibold text-gray-900">
            Consultation Feedback
          </h1>
          <p className="mt-1 text-sm text-gray-500">
            Review your performance below
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-2xl px-4 py-6 space-y-6">
        {/* ---- Summary ---- */}
        {feedback.summary && (
          <section className="rounded-lg border border-gray-200 bg-white p-5">
            <h2 className="mb-3 text-lg font-semibold text-gray-900">
              Summary
            </h2>
            <p className="text-sm leading-relaxed text-gray-700">
              {feedback.summary}
            </p>
          </section>
        )}

        {/* ---- Correct Recommendation ---- */}
        {feedback.correct_recommendation && (
          <section className="rounded-lg border border-blue-200 bg-blue-50 p-5">
            <h2 className="mb-2 text-lg font-semibold text-blue-900">
              Correct Recommendation
            </h2>
            <p className="text-sm leading-relaxed text-blue-800">
              {feedback.correct_recommendation}
            </p>
          </section>
        )}

        {/* ---- Critical Failures ---- */}
        {feedback.critical_failures.length > 0 && (
          <section className="rounded-lg border border-gray-200 bg-white p-5">
            <h2 className="mb-3 text-lg font-semibold text-gray-900">
              Critical Failures
            </h2>
            {hasTriggeredFailures && (
              <div className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2">
                <p className="text-sm font-medium text-red-800">
                  One or more critical failures were triggered during this consultation.
                </p>
              </div>
            )}
            <ul className="space-y-2">
              {feedback.critical_failures.map((failure, i) => (
                <li
                  key={i}
                  className={`flex items-start gap-3 rounded-md px-3 py-2 ${
                    failure.triggered
                      ? "border border-red-200 bg-red-50"
                      : "border border-green-200 bg-green-50"
                  }`}
                >
                  <span className="mt-0.5 shrink-0">
                    {failure.triggered ? (
                      <svg className="h-5 w-5 text-red-600" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" />
                      </svg>
                    ) : (
                      <svg className="h-5 w-5 text-green-600" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                        <path strokeLinecap="round" strokeLinejoin="round" d="M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
                      </svg>
                    )}
                  </span>
                  <span
                    className={`text-sm ${
                      failure.triggered
                        ? "font-medium text-red-800"
                        : "text-green-800"
                    }`}
                  >
                    {failure.description}
                    {failure.triggered ? " — Triggered" : " — Avoided"}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* ---- Essential Questions ---- */}
        <section className="rounded-lg border border-gray-200 bg-white p-5">
          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="text-lg font-semibold text-gray-900">
              Essential Questions
            </h2>
            <span className="text-sm text-gray-500">
              {essentialAsked} of {essentialTotal} asked
            </span>
          </div>
          <ul className="space-y-2">
            {feedback.essential_questions.map((question, i) => (
              <li
                key={i}
                className={`flex items-start gap-3 rounded-md px-3 py-2 ${
                  question.critical && !question.asked
                    ? "border border-red-200 bg-red-50"
                    : "bg-gray-50"
                }`}
              >
                <span className="mt-0.5 shrink-0">
                  {question.asked ? (
                    <svg className="h-5 w-5 text-green-600" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" d="m4.5 12.75 6 6 9-13.5" />
                    </svg>
                  ) : (
                    <svg className="h-5 w-5 text-red-500" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
                    </svg>
                  )}
                </span>
                <span className="flex-1">
                  <span
                    className={`text-sm ${
                      question.asked ? "text-gray-700" : "text-gray-900"
                    } ${question.critical && !question.asked ? "font-medium text-red-800" : ""}`}
                  >
                    {question.topic}
                  </span>
                  {question.critical && (
                    <span className="ml-2 inline-block rounded bg-amber-100 px-1.5 py-0.5 text-xs font-medium text-amber-800">
                      Critical
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </section>

        {/* ---- Counselling Points ---- */}
        <section className="rounded-lg border border-gray-200 bg-white p-5">
          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="text-lg font-semibold text-gray-900">
              Counselling Points
            </h2>
            <span className="text-sm text-gray-500">
              {counsellingCovered} of {counsellingTotal} covered
            </span>
          </div>
          <ul className="space-y-2">
            {feedback.counselling_points.map((point, i) => (
              <li
                key={i}
                className="flex items-start gap-3 rounded-md bg-gray-50 px-3 py-2"
              >
                <span className="mt-0.5 shrink-0">
                  {point.covered ? (
                    <svg className="h-5 w-5 text-green-600" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" d="m4.5 12.75 6 6 9-13.5" />
                    </svg>
                  ) : (
                    <svg className="h-5 w-5 text-red-500" fill="none" viewBox="0 0 24 24" strokeWidth={2} stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" d="M6 18 18 6M6 6l12 12" />
                    </svg>
                  )}
                </span>
                <span className="text-sm text-gray-700">
                  {point.topic}
                </span>
              </li>
            ))}
          </ul>
        </section>

        {/* ---- Flag a Response ---- */}
        <section className="rounded-lg border border-gray-200 bg-white p-5">
          <h2 className="mb-3 text-lg font-semibold text-gray-900">
            Flag a Response
          </h2>
          <p className="mb-3 text-sm text-gray-500">
            If you noticed an inaccurate or problematic AI response, you can flag it for review.
          </p>

          {flagSuccess && (
            <div className="mb-3 rounded-md border border-green-200 bg-green-50 px-3 py-2">
              <p className="text-sm text-green-700">{flagSuccess}</p>
            </div>
          )}

          {flagError && (
            <div className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2">
              <p className="text-sm text-red-700" role="alert">{flagError}</p>
            </div>
          )}

          <form onSubmit={handleFlagSubmit} className="space-y-3">
            <div>
              <label
                htmlFor="flag-message"
                className="mb-1 block text-sm font-medium text-gray-700"
              >
                Select a message
              </label>
              <select
                id="flag-message"
                value={flagIndex}
                onChange={(e) => setFlagIndex(Number(e.target.value))}
                className="block w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              >
                <option value={-1}>-- Select a message --</option>
                {transcript.map((msg, i) => (
                  <option key={i} value={i}>
                    {msg.role === "patient" ? "Patient" : "You"}: {msg.content.length > 60 ? msg.content.slice(0, 60) + "..." : msg.content}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="flag-comment"
                className="mb-1 block text-sm font-medium text-gray-700"
              >
                Comment (optional)
              </label>
              <textarea
                id="flag-comment"
                value={flagComment}
                onChange={(e) =>
                  setFlagComment(e.target.value.slice(0, MAX_COMMENT_LENGTH))
                }
                placeholder="Describe the issue..."
                rows={3}
                className="block w-full resize-none rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900 placeholder-gray-400 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
              <p className="mt-1 text-xs text-gray-400">
                {flagComment.length}/{MAX_COMMENT_LENGTH}
              </p>
            </div>

            <button
              type="submit"
              disabled={flagIndex < 0 || flagSubmitting}
              className="rounded-md bg-gray-800 px-4 py-2 text-sm font-medium text-white hover:bg-gray-900 focus:outline-none focus:ring-2 focus:ring-gray-500 focus:ring-offset-2 disabled:opacity-50"
            >
              {flagSubmitting ? "Submitting..." : "Submit Flag"}
            </button>
          </form>
        </section>

        {/* ---- Try Another Scenario ---- */}
        <div className="pb-8 text-center">
          <button
            onClick={() => navigate("/scenarios")}
            className="rounded-md bg-blue-600 px-6 py-3 text-sm font-medium text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          >
            Try Another Scenario
          </button>
        </div>
      </main>
    </div>
  );
}
