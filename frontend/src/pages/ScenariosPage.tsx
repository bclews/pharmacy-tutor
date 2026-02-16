import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch, ApiError } from "../api";

interface Scenario {
  id: string;
  title: string;
  description: string;
  difficulty: "beginner" | "intermediate" | "advanced";
}

interface CreateSessionResponse {
  session_id: string;
  patient_greeting: string;
  scenario: {
    title: string;
    difficulty: string;
  };
}

const DIFFICULTY_STYLES: Record<string, string> = {
  beginner: "bg-green-100 text-green-800",
  intermediate: "bg-amber-100 text-amber-800",
  advanced: "bg-red-100 text-red-800",
};

function DifficultyBadge({ difficulty }: { difficulty: string }) {
  const style = DIFFICULTY_STYLES[difficulty] ?? "bg-gray-100 text-gray-800";
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${style}`}>
      {difficulty}
    </span>
  );
}

export default function ScenariosPage() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [startingId, setStartingId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function fetchScenarios() {
      try {
        const data = await apiFetch<Scenario[]>("/api/scenarios", token);
        if (!cancelled) {
          setScenarios(data);
        }
      } catch (err) {
        if (!cancelled) {
          if (err instanceof ApiError && err.status === 401) {
            return; // apiFetch already clears token; ProtectedRoute will redirect
          }
          setError("Failed to load scenarios. Please try again.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    fetchScenarios();
    return () => { cancelled = true; };
  }, [token]);

  async function handleStartSession(scenarioId: string) {
    setStartingId(scenarioId);
    setError(null);

    try {
      const data = await apiFetch<CreateSessionResponse>(
        "/api/sessions",
        token,
        {
          method: "POST",
          body: JSON.stringify({ scenario_id: scenarioId }),
        },
      );
      navigate(`/chat/${data.session_id}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        return;
      }
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to start session. Please try again.",
      );
      setStartingId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <p className="text-gray-500">Loading scenarios...</p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-gray-900">Choose a Scenario</h1>
          <p className="mt-1 text-gray-600">
            Select a patient scenario to begin your OTC counselling practice.
          </p>
        </div>

        {error && (
          <div className="mb-6 rounded-md bg-red-50 p-4">
            <p className="text-sm text-red-700" role="alert">{error}</p>
          </div>
        )}

        <div className="space-y-4">
          {scenarios.map((scenario) => {
            const isStarting = startingId === scenario.id;
            return (
              <button
                key={scenario.id}
                onClick={() => handleStartSession(scenario.id)}
                disabled={startingId !== null}
                className="w-full rounded-lg border border-gray-200 bg-white p-5 text-left shadow-sm transition hover:border-blue-300 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h2 className="text-lg font-semibold text-gray-900">
                      {scenario.title}
                    </h2>
                    <p className="mt-1 text-sm text-gray-600">
                      {scenario.description}
                    </p>
                  </div>
                  <DifficultyBadge difficulty={scenario.difficulty} />
                </div>
                {isStarting && (
                  <p className="mt-3 text-sm text-blue-600">
                    Starting session...
                  </p>
                )}
              </button>
            );
          })}
        </div>

        {scenarios.length === 0 && !error && (
          <p className="text-center text-gray-500">No scenarios available.</p>
        )}
      </div>
    </div>
  );
}
