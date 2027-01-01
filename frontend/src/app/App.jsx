import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import AppLayout from "../shared/components/layout/AppLayout.jsx";
import HomePage from "../features/home/pages/HomePage.jsx";
import AIWorkspace from "../features/ai-assistant/pages/AIWorkspace.jsx";
import ChatPage from "../features/ai-assistant/pages/ChatPage.jsx";
import StudentDashboardPage from "../features/dashboards/pages/StudentDashboardPage.jsx";
import EvaluationPage from "../features/ai-assistant/pages/EvaluationPage.jsx";
import LoginPage from "../features/auth/pages/LoginPage.jsx";
import OtpVerifyPage from "../features/auth/pages/OtpVerifyPage.jsx";
import RegisterPage from "../features/auth/pages/RegisterPage.jsx";
import StudentPicker from "../features/courses/components/StudentPicker.jsx";
import MyCoursesPage from "../features/courses/pages/MyCoursesPage.jsx";
import EditCoursePage from "../features/courses/pages/EditCoursePage.jsx";
import CreateCoursePage from "../features/courses/pages/CreateCoursePage.jsx";
import ExplanationPage from "../features/ai-assistant/pages/ExplanationPage.jsx";
import PreEvaluationPage from "../features/ai-assistant/pages/PreEvaluationPage.jsx";
import RoleProtectedRoute from "../features/auth/components/RoleProtectedRoute.jsx";
import AccessDeniedPage from "../features/auth/pages/AccessDeniedPage.jsx";
import { PERMISSIONS } from "../features/auth/permissions.js";
import LecturerDashboardPage from "../features/dashboards/pages/LecturerDashboardPage.jsx";
import CoursePage from "../features/courses/pages/CoursePage.jsx";

export default function App({ accessToken }) {
  return (
    <BrowserRouter>
      <AppLayout>
        <Routes>
          <Route path="/" element={<HomePage accessToken={accessToken} />} />
          <Route path="/lecturer-dashboard" element={<LecturerDashboardPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/verify-otp" element={<OtpVerifyPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/access-denied" element={<AccessDeniedPage />} />
          <Route
            path="/student-dashboard"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.VIEW_STUDENT_DASHBOARD}>
                <StudentDashboardPage />
              </RoleProtectedRoute>
            }
          />
          <Route
            path="/courses/student-picker"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.MANAGE_STUDENTS}>
                <StudentPicker accessToken={accessToken} />
              </RoleProtectedRoute>
            }
          />
          <Route
            path="/courses/mine"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.VIEW_COURSES}>
                <MyCoursesPage accessToken={accessToken} />
              </RoleProtectedRoute>
            }
          />
          <Route
            path="/courses/edit-demo"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.EDIT_COURSES}>
                <EditCoursePage />
              </RoleProtectedRoute>
            }
          />
          <Route
            path="/courses/:courseId/edit"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.EDIT_COURSES}>
                <EditCoursePage accessToken={accessToken} />
              </RoleProtectedRoute>
            }
          />

          <Route
            path="/ai"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.USE_AI}>
                <AIWorkspace />
              </RoleProtectedRoute>
            }
          >
            <Route index element={<Navigate to="chat" replace />} />
            <Route path="chat" element={<ChatPage />} />
            <Route path="evaluate" element={<EvaluationPage />} />
            <Route path="explain" element={<ExplanationPage />} />
            <Route path="pre-evaluate" element={<PreEvaluationPage accessToken={accessToken} />} />
          </Route>

          <Route path="/chat" element={<Navigate to="/ai/chat" replace />} />
          <Route path="/evaluate" element={<Navigate to="/ai/evaluate" replace />} />
          <Route
            path="/courses/create"
            element={
              <RoleProtectedRoute requiredPermission={PERMISSIONS.CREATE_COURSES}>
                <CreateCoursePage />
              </RoleProtectedRoute>
            }
          />
          <Route path="/courses/:courseId" element={<CoursePage accessToken={accessToken} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppLayout>
    </BrowserRouter>
  );
}