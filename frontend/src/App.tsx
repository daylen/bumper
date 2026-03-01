import { Routes, Route, Navigate } from "react-router-dom";
import { isLoggedIn } from "./api";
import Login from "./pages/Login";
import MainLayout from "./components/MainLayout";
import Navbar from "./components/Navbar";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  if (!isLoggedIn()) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <>
                <Navbar />
                <MainLayout />
              </>
            </ProtectedRoute>
          }
        />
        <Route
          path="/conversation/:handleId"
          element={
            <ProtectedRoute>
              <>
                <Navbar />
                <MainLayout />
              </>
            </ProtectedRoute>
          }
        />
        <Route
          path="/group/:chatId"
          element={
            <ProtectedRoute>
              <>
                <Navbar />
                <MainLayout />
              </>
            </ProtectedRoute>
          }
        />
      </Routes>
    </div>
  );
}
