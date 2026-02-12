import { useParams } from "react-router-dom";

export default function ChatPage() {
  const { sessionId } = useParams();
  return (
    <div className="p-8">
      <h1 className="text-2xl font-semibold text-gray-800">
        Chat — Session {sessionId}
      </h1>
    </div>
  );
}
