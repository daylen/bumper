import { Link, NavLink } from "react-router-dom";

export default function Navbar() {
  return (
    <nav className="bg-white border-b border-gray-200 px-5 h-[49px] flex items-center gap-6">
      <Link to="/" className="text-lg font-bold text-blue-600 tracking-tight">Bumper</Link>
      {["Ask", "Dashboard"].map(label => (
        <NavLink key={label} to={label === "Ask" ? "/" : "/dashboard"}
          className={({isActive}) => "text-sm font-medium " + (isActive ? "text-blue-600" : "text-gray-500 hover:text-gray-900")}>
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
