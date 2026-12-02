import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "../shared/components/layout/AppLayout.jsx";
import HomePage from "../features/home/pages/HomePage.jsx";
import ChatPage from "../features/ai-assistant/pages/ChatPage.jsx";
import StudentPicker from "../features/courses/components/StudentPicker.jsx";
import MyCoursesPage from "../features/courses/pages/MyCoursesPage.jsx";
import EditCoursePage from "../features/courses/pages/EditCoursePage.jsx";

export default function App({ accessToken }) {
  return (
    <BrowserRouter>
      <AppLayout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/chat" element={<ChatPage />} />

          <Route
            path="/courses/student-picker"
            element={<StudentPicker />}
          />
          <Route
            path="/courses/mine"
            element={<MyCoursesPage accessToken={accessToken} />}
          />
          <Route
            path="/courses/edit-demo"
            element={<EditCoursePage />}
          />
          <Route
            path="/courses/:courseId/edit"
            element={<EditCoursePage accessToken={accessToken} />}
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  );
}