import { useNavigate } from "react-router-dom";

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
    </nav>
  );
}
