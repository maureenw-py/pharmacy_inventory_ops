import {
  Package,
  Tag,
  Users,
  BarChart3,
  ReceiptText,
  Truck,
  User,
  LayoutDashboard,
} from "lucide-react";

import { FOCUS_RING_LIGHT } from "../config/styles";
import { ROUTES } from "../config/urls";
import { Link } from "react-router-dom";

const NAV_LINKS = [
  { label: "Profile", icon: User, to: "REACT ROUTE" },
  { label: "Dashboard", icon: LayoutDashboard, to: ROUTES.MANAGER_HOME },
  { label: "Inventory", icon: Package, to: ROUTES.INVENTORY_LIST },
  { label: "Pricing", icon: Tag, to: "REACT ROUTE" },
  { label: "Staff", icon: Users, to: "REACT ROUTE" },
  { label: "Orders", icon: ReceiptText, to: "REACT ROUTE" },
  { label: "Suppliers", icon: Truck, to: "REACT ROUTE" },
  { label: "Reports", icon: BarChart3, to: "REACT ROUTE" },
];

function Sidebar({ current }) {
  return (
    <aside className="bg-[#0b3c41] pl-3 py-4">
      <nav aria-label="Main navigation">
        <ul className="m-0 grid list-none gap-1 p-0">
          {NAV_LINKS.map(({ label, icon: Icon, to }) => {
            const isActive = label === current;
            return (
              <li key={label}>
                <Link
                  to={to}
                  aria-current={isActive ? "page" : undefined}
                  className={`flex min-h-11 items-center gap-3  px-3 py-2 rounded-l-lg font-semibold no-underline ${
                    isActive
                      ? "bg-[#f3f8f8] text-[#0b3c41]"
                      : `text-white hover:bg-[#14575e] ${FOCUS_RING_LIGHT}`
                  }`}
                >
                  <Icon aria-hidden="true" focusable="false" size={20} />
                  <span>{label}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </aside>
  );
}

export default Sidebar;
