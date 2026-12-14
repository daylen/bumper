import Ask from "./pages/Ask";
import { Routes, Route } from "react-router-dom";
import MainLayout from "./components/MainLayout";
import Navbar from "./components/Navbar";

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <Routes>
        <Route path="/" element={<Ask />} />
        <Route path="/dashboard" element={<MainLayout />} />
        <Route path="/conversation/:handleId" element={<MainLayout />} />
        <Route path="/group/:chatId" element={<MainLayout />} />
      </Routes>
    </div>
  );
}
