import { useRef, useState } from "react";
import {
  Pill,
  Package,
  Tag,
  Users,
  BarChart3,
  LogOut,
  Wallet,
  AlertTriangle,
  Clock,
  ChevronDown,
  TrendingUp,
  ClipboardList,
  ClipboardClock,
} from "lucide-react";

const NAV_LINKS = [
  { label: "Inventory", icon: Package, to: "REACT ROUTE" },
  { label: "Pricing", icon: Tag, to: "REACT ROUTE" },
  { label: "Staff", icon: Users, to: "REACT ROUTE" },
  { label: "Reports", icon: BarChart3, to: "REACT ROUTE" },
];

const RANGES = ["Daily", "Weekly", "Monthly"];

const FOCUS_RING =
  "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#1d4ed8]";
const FOCUS_RING_LIGHT =
  "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-white";
const FOCUS_RING_INSET =
  "focus-visible:outline-3 focus-visible:-outline-offset-5 focus-visible:outline-[#1d4ed8]";

const BTN_RESET =
  "tracking-normal transition-none hover:shadow-none active:transform-none";

const BTN_BASE = `inline-flex w-auto min-h-11 cursor-pointer items-center justify-center gap-2 rounded-lg border-2 px-5 py-2 font-semibold ${BTN_RESET} ${FOCUS_RING}`;

const BTN_VARIANTS = {
  solid:
    "border-[#0f766e] bg-[#0f766e] text-white hover:border-[#0b5f58] hover:bg-[#0b5f58]",
  outline:
    "border-[#0f766e] bg-white text-[#0f766e] hover:border-[#0b5f58] hover:bg-[#e6f4f2] hover:text-[#0b5f58]",
};

const CARD_ICON_STYLES = {
  revenue: "bg-[#ccfbf1] text-[#0b5f58]",
  lowStock: "bg-[#ffedd5] text-[#9a3412]",
  expiring: "bg-[#fef9c3] text-[#854d0e]",
};

const PLACEHOLDER_CLASS =
  "grid min-h-40 place-items-center rounded-lg border-2 border-dashed border-[#5b7a7e] p-4 font-bold tracking-[0.1em] text-[#41585c]";

function Button({ variant = "solid", className = "", children, ...props }) {
  return (
    <button
      type="button"
      className={`${BTN_BASE} ${BTN_VARIANTS[variant]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

function Header({ user }) {
  return (
    <header className="col-span-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b-2 border-[#c5d6d8] bg-white px-6 py-3">
      <div className="flex items-center gap-2 text-[1.125rem] font-bold text-[#0f766e]">
        <Pill aria-hidden="true" focusable="false" size={28} />
        <span>Pharmacy Inventory</span>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <span className="font-semibold">{user.name}</span>
        <span className="rounded-full border border-[#0f766e] bg-[#d5f0ed] px-3 py-0.5 text-[0.875rem] font-bold text-[#0b3c41]">
          {user.role}
        </span>
        <Button variant="outline">
          <LogOut aria-hidden="true" focusable="false" size={18} />
          Log out
        </Button>
      </div>
    </header>
  );
}

function Sidebar() {
  return (
    <aside className="bg-[#0b3c41] px-3 py-4">
      <nav aria-label="Main navigation">
        <ul className="m-0 grid list-none gap-1 p-0">
          {NAV_LINKS.map(({ label, icon: Icon, to }) => (
            <li key={label}>
              <a
                href="#"
                onClick={(e) => e.preventDefault()}
                className={`flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 font-semibold text-white no-underline hover:bg-[#14575e] ${FOCUS_RING_LIGHT}`}
              >
                <Icon aria-hidden="true" focusable="false" size={20} />
                <span>{label}</span>
              </a>
            </li>
          ))}
        </ul>
      </nav>
    </aside>
  );
}

function SummaryBar({ summary }) {
  const cards = [
    {
      key: "revenue",
      label: "Today's revenue",
      value: summary.revenue,
      icon: Wallet,
    },
    {
      key: "lowStock",
      label: "Low-stock items",
      value: summary.lowStock,
      icon: AlertTriangle,
    },
    {
      key: "expiring",
      label: "Items expiring soon",
      value: summary.expiring,
      icon: Clock,
    },
  ];

  return (
    <ul
      className="m-0 mb-6 grid list-none grid-cols-[repeat(auto-fit,minmax(12rem,1fr))] gap-4 p-0"
      aria-label="Summary"
    >
      {cards.map(({ key, label, value, icon: Icon }) => (
        <li
          key={key}
          className="shadow-md rounded-xl flex items-center gap-4 border-2 border-[#c5d6d8] bg-white p-4"
        >
          <span
            className={`grid size-12 shrink-0 place-items-center rounded-full ${CARD_ICON_STYLES[key]}`}
          >
            <Icon aria-hidden="true" focusable="false" size={24} />
          </span>
          <div>
            <p className="m-0 text-[0.9375rem] text-[#41585c]">{label}</p>
            <p className="m-0 text-[1.5rem] font-bold">{value}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}

function CollapsiblePanel({
  id,
  title,
  icon: Icon,
  isOpen,
  onToggle,
  children,
}) {
  const buttonRef = useRef(null);

  const handleKeyDown = (e) => {
    if (e.key === "Escape" && isOpen) {
      onToggle();
      buttonRef.current?.focus();
    }
  };

  const toggleState = isOpen
    ? "min-h-16 flex-row justify-start border-b-2 border-b-[#c5d6d8]"
    : "min-h-40 flex-col justify-center border-b-0";

  return (
    <div
      className="overflow-hidden shadow-md rounded-xl border-2 border-[#5b7a7e] bg-white"
      onKeyDown={handleKeyDown}
    >
      <h2 className="m-0 text-[1.125rem] font-bold">
        <button
          ref={buttonRef}
          type="button"
          id={`${id}-toggle`}
          className={`flex w-full cursor-pointer items-center gap-2 rounded-none border-x-0 border-t-0 bg-transparent p-4 font-bold text-[#0b5f58] hover:bg-[#e6f4f2] ${BTN_RESET} ${FOCUS_RING_INSET} ${toggleState}`}
          aria-expanded={isOpen}
          aria-controls={`${id}-body`}
          onClick={onToggle}
        >
          <Icon aria-hidden="true" focusable="false" size={32} />
          <span>{title}</span>
          <ChevronDown
            className={isOpen ? "ml-auto rotate-180" : ""}
            aria-hidden="true"
            focusable="false"
            size={22}
          />
        </button>
      </h2>
      <div
        id={`${id}-body`}
        role="region"
        aria-labelledby={`${id}-toggle`}
        className="grid gap-4 p-4"
        hidden={!isOpen}
      >
        {children}
      </div>
    </div>
  );
}

function RevenueContent() {
  const [range, setRange] = useState("Daily");

  return (
    <>
      <div
        className="flex flex-wrap gap-2"
        role="group"
        aria-label="Revenue date range"
      >
        {RANGES.map((r) => {
          const pressed = range === r;
          return (
            <button
              key={r}
              type="button"
              className={`min-h-11 w-auto cursor-pointer rounded-lg border-2 px-4 py-2 font-semibold ${BTN_RESET} ${FOCUS_RING} ${
                pressed
                  ? "border-[#0f766e] bg-[#0f766e] text-white hover:bg-[#0b5f58]"
                  : "border-[#5b7a7e] bg-white text-[#0b5f58] hover:bg-[#e6f4f2]"
              }`}
              aria-pressed={pressed}
              onClick={() => setRange(r)}
            >
              {r}
            </button>
          );
        })}
      </div>
      <div
        className={PLACEHOLDER_CLASS}
        role="img"
        aria-label={`${range} revenue chart`}
      >
        CHART
      </div>
    </>
  );
}

function RestockContent() {
  return <ListContent listType="Low-stock" actionName="REORDER" />;
}

function ExpiryContent() {
  return <ListContent listType="Expiring-soon" actionName="TELL STAFF" />;
}

function ListContent({ listType, actionName }) {
  return (
    <>
      <div
        className={PLACEHOLDER_CLASS}
        role="img"
        aria-label={`${listType} items list`}
      >
        LIST
      </div>
      <Button>{actionName} BUTTON</Button>
    </>
  );
}

function PanelContainer() {
  const [open, setOpen] = useState({
    revenue: false,
    restock: false,
    expiry: false,
  });

  const allOpen = Object.values(open).every(Boolean);

  const togglePanel = (key) =>
    setOpen((prev) => ({ ...prev, [key]: !prev[key] }));

  const setAll = (value) =>
    setOpen({ revenue: value, restock: value, expiry: value });

  return (
    <section aria-label="Dashboard panels">
      <div className="mb-2 flex justify-end">
        <label className="m-0 inline-flex min-h-11 cursor-pointer items-center gap-2 px-2 text-[0.9375rem] font-semibold text-[#0f2a2e]">
          <input
            type="checkbox"
            className={`size-5 cursor-pointer p-0 accent-[#0f766e] ${FOCUS_RING}`}
            checked={allOpen}
            onChange={(e) => setAll(e.target.checked)}
          />
          <span>Show all panels</span>
        </label>
      </div>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-start gap-4">
        <CollapsiblePanel
          id="revenue"
          title="Revenue"
          icon={TrendingUp}
          isOpen={open.revenue}
          onToggle={() => togglePanel("revenue")}
        >
          <RevenueContent />
        </CollapsiblePanel>

        <CollapsiblePanel
          id="restock"
          title="Restock"
          icon={ClipboardList}
          isOpen={open.restock}
          onToggle={() => togglePanel("restock")}
        >
          <RestockContent />
        </CollapsiblePanel>

        <CollapsiblePanel
          id="expiry"
          title="Expiry"
          icon={ClipboardClock}
          isOpen={open.expiry}
          onToggle={() => togglePanel("expiry")}
        >
          <ExpiryContent />
        </CollapsiblePanel>
      </div>
    </section>
  );
}

export default function Home() {
  const user = { name: "USER NAME", role: "Manager" };
  const summary = { revenue: "NUMBER", lowStock: "NUMBER", expiring: "NUMBER" };

  return (
    <div className="grid min-h-[calc(100vh-1.5em)] w-full grid-cols-[15rem_1fr] grid-rows-[auto_1fr] overflow-hidden rounded-[1em] bg-[#f3f8f8] leading-normal wrap-anywhere text-[#0f2a2e]">
      <a
        href="#main-content"
        className={`absolute -top-16 left-2 z-10 rounded-lg bg-[#0b3c41] px-4 py-3 text-white focus:top-2 ${FOCUS_RING_LIGHT}`}
      >
        Skip to main content
      </a>
      <Header user={user} />
      <Sidebar />
      <main id="main-content" className="min-w-0 max-w-none p-6">
        <h1 className="m-0 mb-4 text-[1.5rem] font-bold">Manager Dashboard</h1>
        <SummaryBar summary={summary} />
        <PanelContainer />
      </main>
    </div>
  );
}
