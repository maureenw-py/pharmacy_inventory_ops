import logo from "../assets/logo.png";
import { LogOut } from "lucide-react";
import Button from "./Button";

function Header() {
  return (
    <header className="col-span-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b-2 border-[#c5d6d8] bg-white px-6 py-1">
      <div className="flex items-center gap-2 text-[1rem] font-bold text-[#0f766e]">
        <img src={logo} alt="Logo" className="h-8 w-auto" />
        <span>Pharmacy & Supermarket Inventory System</span>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-[1rem]">
        <Button variant="outline" type="button">
          <LogOut aria-hidden="true" focusable="false" size={16} />
          Log out
        </Button>
      </div>
    </header>
  );
}

export default Header;
