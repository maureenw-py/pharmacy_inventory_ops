import { Routes, Route } from "react-router";
import Dashboard from "./pages/Dashboard";
import Home from "./pages/manager/Home";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/manager/home" element={<Home />} />
    </Routes>
  );
}
