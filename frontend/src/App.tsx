import { BrowserRouter, Routes, Route } from "react-router-dom";
import EntryPage from "./pages/EntryPage";
import ScenariosPage from "./pages/ScenariosPage";
import ChatPage from "./pages/ChatPage";
import FeedbackPage from "./pages/FeedbackPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<EntryPage />} />
        <Route path="/scenarios" element={<ScenariosPage />} />
        <Route path="/chat/:sessionId" element={<ChatPage />} />
        <Route path="/feedback/:sessionId" element={<FeedbackPage />} />
      </Routes>
    </BrowserRouter>
  );
}
