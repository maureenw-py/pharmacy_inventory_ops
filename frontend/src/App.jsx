import { Routes, Route } from "react-router-dom";
import { lazy, useEffect } from "react";
const Login = lazy(() => import("./pages/auth/Login"));
const Register = lazy(() => import("./pages/auth/Register"));
const VerifyEmail = lazy(() => import("./pages/auth/VerifyEmail"));
const ChangeEmail = lazy(() => import("./pages/auth/ChangeEmail"));
const ForgotPassword = lazy(() => import("./pages/auth/ForgotPassword"));
const ResetPassword = lazy(() => import("./pages/auth/ResetPassword"));
const Dashboard = lazy(() => import("./pages/manager/Dashboard/Dashboard"));
const Reorder = lazy(() => import("./pages/manager/Reorder"));
const Inventory = lazy(() => import("./pages/inventory/Inventory"));
const Profile = lazy(() => import("./pages/profile/Profile"));
import AppToaster from "./components/general/Toast";

import { API_URLS, ROUTES } from "./config/urls";

export default function App() {
  useEffect(() => {
    const controller = new AbortController();
    fetch(API_URLS.CSRF, { credentials: "include", signal: controller.signal });
    return () => controller.abort();
  }, []);

  return (
    <>
      <AppToaster />
      <Routes>
        <Route path={ROUTES.LOGIN} element={<Login />} />
        <Route path={ROUTES.REGISTER} element={<Register />} />
        <Route path={ROUTES.VERIFY_EMAIL} element={<VerifyEmail />} />
        <Route path={ROUTES.CHANGE_EMAIL} element={<ChangeEmail />} />
        <Route path={ROUTES.FORGOT_PASSWORD} element={<ForgotPassword />} />
        <Route path={ROUTES.RESET_PASSWORD} element={<ResetPassword />} />
        <Route path={ROUTES.MANAGER_DASH} element={<Dashboard />} />
        <Route path={ROUTES.REORDER} element={<Reorder />} />
        <Route path={ROUTES.INVENTORY_LIST} element={<Inventory />} />
        <Route path={ROUTES.PROFILE} element={<Profile />} />
      </Routes>
    </>
  );
}
