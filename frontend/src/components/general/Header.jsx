import { useState } from "react";
import logo from "../../assets/logo.png";
import { LogOut } from "lucide-react";
import Button from "./Button";
import ConfirmModal from "./ConfirmModal";
import AxiosInstance from "../../api/api";
import { API_URLS } from "../../config/urls";
import { clearAuthAndRedirect } from "../../api/api";
import { notify } from "./Toast";

function Header() {
  const [confirm, setConfirm] = useState(null);
  const [busy, setBusy] = useState(false);

  const handleLogOut = async () => {
    setBusy(true);
    try {
      await AxiosInstance.post(API_URLS.LOGOUT, {
        refresh: localStorage.getItem("refresh"),
      });
      sessionStorage.setItem("logoutSuccess", "1");
      clearAuthAndRedirect();
    } catch (err) {
      console.log(err);
      notify.error("Logout failed. Please try again.");
    } finally {
      setConfirm(null);
      setBusy(false);
    }
  };

  return (
    <>
      <header className="col-span-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b-2 border-[#c5d6d8] bg-white px-6 py-1">
        <div className="flex items-center gap-2 text-[1rem] font-bold text-[#0f766e]">
          <img src={logo} alt="Logo" className="h-8 w-auto" />
          <span>Pharmacy & Supermarket Inventory System</span>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[1rem]">
          <Button
            variant="outline"
            type="button"
            onClick={() => setConfirm(true)}
          >
            <LogOut aria-hidden="true" focusable="false" size={16} />
            Log out
          </Button>
        </div>
      </header>

      {confirm && (
        <ConfirmModal
          title="Log Out"
          message="Are you sure you want to log out?"
          confirmLabel="Yes"
          onConfirm={handleLogOut}
          onCancel={() => setConfirm(null)}
          busy={busy}
          color="green"
        />
      )}
    </>
  );
}

export default Header;
