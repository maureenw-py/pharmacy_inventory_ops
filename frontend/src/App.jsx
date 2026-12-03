import { Routes, Route } from "react-router-dom";

import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import VerifyEmail from "./pages/auth/VerifyEmail";
import ChangeEmail from "./pages/auth/ChangeEmail";
import ForgotPassword from "./pages/auth/ForgotPassword";
import ResetPassword from "./pages/auth/ResetPassword";
import Home from "./pages/manager/Home";
import Reorder from "./pages/manager/Reorder";
import Inventory from "./pages/Inventory";

import { API_URLS, ROUTES } from "./config/urls";
import { useEffect } from "react";

export default function App() {
  useEffect(() => {
    fetch(API_URLS.CSRF, { credentials: "include" });
  }, []);

  return (
    <Routes>
      <Route path={ROUTES.LOGIN} element={<Login />} />
      <Route path={ROUTES.REGISTER} element={<Register />} />
      <Route path={ROUTES.VERIFY_EMAIL} element={<VerifyEmail />} />
      <Route path={ROUTES.CHANGE_EMAIL} element={<ChangeEmail />} />
      <Route path={ROUTES.FORGOT_PASSWORD} element={<ForgotPassword />} />
      <Route path={ROUTES.RESET_PASSWORD} element={<ResetPassword />} />
      <Route path={ROUTES.MANAGER_HOME} element={<Home />} />
      <Route path={ROUTES.REORDER} element={<Reorder />} />
      <Route path={ROUTES.INVENTORY_LIST} element={<Inventory />} />
    </Routes>
  );
}
