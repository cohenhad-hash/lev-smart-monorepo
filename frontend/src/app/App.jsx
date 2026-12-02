import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "../shared/components/layout/AppLayout.jsx";
import HomePage from "../features/home/pages/HomePage.jsx";
import AIWorkspace from "../features/ai-assistant/pages/AIWorkspace.jsx";
import ChatPage from "../features/ai-assistant/pages/ChatPage.jsx";
import EvaluationPage from "../features/ai-assistant/pages/EvaluationPage.jsx";
import LoginPage from "../features/auth/pages/LoginPage.jsx";
import OtpVerifyPage from "../features/auth/pages/OtpVerifyPage.jsx";
import RegisterPage from "../features/auth/pages/RegisterPage.jsx";

export default function App() {
  return (
    <BrowserRouter>
      <AppLayout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/verify-otp" element={<OtpVerifyPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/ai" element={<AIWorkspace />}>
            <Route index element={<Navigate to="chat" replace />} />
            <Route path="chat" element={<ChatPage />} />
            <Route path="evaluate" element={<EvaluationPage />} />
          </Route>
          {/* Keep old links working */}
          <Route path="/chat" element={<Navigate to="/ai/chat" replace />} />
          <Route path="/evaluate" element={<Navigate to="/ai/evaluate" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  );
}
