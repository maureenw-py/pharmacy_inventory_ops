import axios from "axios";
import { API_URLS, ROUTES } from "../config/urls";

let refreshPromise = null;
let newAccessToken;

export const clearAuthAndRedirect = () => {
  localStorage.removeItem("refresh");
  localStorage.removeItem("access");
  window.location.href = ROUTES.LOGIN;
};

const AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_BASE_URL,
});

AxiosInstance.interceptors.request.use(
  (config) => {
    const accessToken = localStorage.getItem("access");

    if (accessToken) {
      config.headers["Authorization"] = `Bearer ${accessToken}`;
    }

    return config;
  },

  (error) => {
    console.error("Request error ::", error);
    return Promise.reject(error);
  }
);

AxiosInstance.interceptors.response.use(
  (response) => {
    return response;
  },
  async (error) => {
    const originalRequest = error.config;

    if (
      error.response &&
      error.response.status === 401 &&
      !originalRequest._retry
    ) {
      console.error("Response error :: ", error.response);
      originalRequest._retry = true;

      try {
        if (refreshPromise === null) {
          refreshPromise = axios
            .post(API_URLS.REFRESH_TOKEN, {
              refresh: localStorage.getItem("refresh"),
            })
            .finally(() => {
              refreshPromise = null;
            });
        }
        const response = await refreshPromise;
        newAccessToken = response.data.access;
        localStorage.setItem("access", newAccessToken);
      } catch (refreshError) {
        clearAuthAndRedirect();
        return await Promise.reject(refreshError);
      }
      originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
      return await AxiosInstance(originalRequest);
    }

    if (error.response && error.response.status === 403) {
      clearAuthAndRedirect();
    }

    return Promise.reject(error);
  }
);

export default AxiosInstance;
