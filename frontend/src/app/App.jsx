import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "../shared/components/layout/AppLayout.jsx";
import HomePage from "../features/home/pages/HomePage.jsx";
import AIWorkspace from "../features/ai-assistant/pages/AIWorkspace.jsx";
import ChatPage from "../features/ai-assistant/pages/ChatPage.jsx";

import StudentDashboardPage from "../features/dashboards/pages/StudentDashboardPage.jsx";

import EvaluationPage from "../features/ai-assistant/pages/EvaluationPage.jsx";


export default function App() {
  return (
    <BrowserRouter>
      <AppLayout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/student-dashboard" element={<StudentDashboardPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  );
}