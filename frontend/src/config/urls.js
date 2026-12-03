const BASE = import.meta.env.VITE_BASE_URL;

export const API_URLS = {
  //AUTH
  CSRF: BASE + "/accounts/csrf-token/",
  REFRESH_TOKEN: BASE + "/accounts/token/refresh/",
  REGISTER: BASE + "/accounts/register/",
  VERIFY_EMAIL: BASE + "/accounts/verify-email/",
  RESEND_OTP: BASE + "/accounts/resend-otp/",
  CHANGE_EMAIL: BASE + "/accounts/change-email/",
  FORGOT_PASSWORD: BASE + "/accounts/forgot-password/",
  RESET_PASSWORD: BASE + "/accounts/reset-password/",
  VALIDATE_RESET_TOKEN: BASE + "/accounts/validate-reset-token/",
  LOGIN: BASE + "/accounts/login/",
  USER_NAME: BASE + "/accounts/user-name/",

  //DASHBOARD
  DASH_REV_TODAY: BASE + "/core/dashboard/revenue/today/",
  DASH_LOW_STOCK_COUNT: BASE + "/core/dashboard/low-stock/count/",
  DASH_EXPIRY_COUNT: BASE + "/core/dashboard/expiry/count/",
  DASH_REV_CHARTS: BASE + "/core/dashboard/revenue/chart/",
  DASH_LOW_STOCK: BASE + "/core/dashboard/low-stock/",
  DASH_EXPIRY: BASE + "/core/dashboard/expiry/",

  //GENERAL
  INVENTORY_LIST: BASE + "/inventory/list/",
};

export const ROUTES = {
  //AUTH
  REGISTER: "/register",
  VERIFY_EMAIL: "/verify-email",
  CHANGE_EMAIL: "/change-email",
  FORGOT_PASSWORD: "/forgot-password",
  RESET_PASSWORD: "/reset-password",
  LOGIN: "/login",

  //MANAGER
  MANAGER_HOME: "/manager/home",
  REORDER: "/manager/reorder",

  //GENERAL
  INVENTORY_LIST: "/inventory/list/",
};
