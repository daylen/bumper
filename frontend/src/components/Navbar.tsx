import { useNavigate } from "react-router-dom";
import { clearToken } from "../api";

export default function Navbar() {
  const navigate = useNavigate();
  return (
    <nav className="bg-white border-b border-gray-200 px-4 py-3 flex items-center justify-between">
      <button
        onClick={() => navigate("/")}
        className="text-lg font-bold text-blue-600"
      >
        Bumper
      </button>
      <button
        onClick={() => {
          clearToken();
          navigate("/login");
        }}
        className="text-sm text-gray-500 hover:text-gray-700"
      >
        Logout
      </button>
    </nav>
  );
}
