import { useParams } from "react-router-dom";

export default function FeedbackPage() {
  const { sessionId } = useParams();
  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold text-gray-800">
        Feedback — Session {sessionId}
      </h1>
    </div>
  );
}
