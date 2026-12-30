import React from "react";
import {
  BrowserRouter,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";

import AppLayout from "../shared/components/layout/AppLayout.jsx";
import HomePage from "../features/home/pages/HomePage.jsx";
import AIWorkspace from "../features/ai-assistant/pages/AIWorkspace.jsx";
import ChatPage from "../features/ai-assistant/pages/ChatPage.jsx";
import StudentDashboardPage from "../features/dashboards/pages/StudentDashboardPage.jsx";
import LecturerDashboardPage from "../features/dashboards/pages/LecturerDashboardPage.jsx";
import StudentGradeAnalyticsPage from "../features/dashboards/pages/StudentGradeAnalyticsPage.jsx";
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
import { getAccessToken } from "../features/auth/services/authService.js";
import { getProtectedRouteRedirect } from "../features/auth/services/authRoutePolicy.js";

export default function App() {
  return (
    <BrowserRouter>
      <AppLayout>
        <AppRoutes />
      </AppLayout>
    </BrowserRouter>
  );
}

function AppRoutes() {
  const location = useLocation();
  const accessToken = getAccessToken();

  return (
    <Routes location={location}>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/verify-otp" element={<OtpVerifyPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route element={<RequireAuth accessToken={accessToken} />}>
        <Route path="/" element={<HomePage accessToken={accessToken} />} />
        <Route path="/student-dashboard" element={<StudentDashboardPage />} />
        <Route
          path="/lecturer-dashboard"
          element={<LecturerDashboardPage />}
        />
        <Route
          path="/student-grades"
          element={<StudentGradeAnalyticsPage />}
        />

        <Route
          path="/courses/student-picker"
          element={<StudentPicker accessToken={accessToken} />}
        />
        <Route
          path="/courses/mine"
          element={<MyCoursesPage accessToken={accessToken} />}
        />
        <Route path="/courses/edit-demo" element={<EditCoursePage />} />
        <Route
          path="/courses/:courseId/edit"
          element={<EditCoursePage accessToken={accessToken} />}
        />

        <Route path="/ai" element={<AIWorkspace />}>
          <Route index element={<Navigate to="chat" replace />} />
          <Route path="chat" element={<ChatPage />} />
          <Route path="evaluate" element={<EvaluationPage />} />
          <Route path="explain" element={<ExplanationPage />} />
          <Route
            path="pre-evaluate"
            element={<PreEvaluationPage accessToken={accessToken} />}
          />
        </Route>

        <Route path="/chat" element={<Navigate to="/ai/chat" replace />} />
        <Route
          path="/evaluate"
          element={<Navigate to="/ai/evaluate" replace />}
        />
        <Route path="/courses/create" element={<CreateCoursePage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function RequireAuth({ accessToken }) {
  const location = useLocation();
  const redirect = getProtectedRouteRedirect(accessToken);

  return redirect ? (
    <Navigate to={redirect} replace state={{ from: location }} />
  ) : (
    <Outlet />
  );
}
