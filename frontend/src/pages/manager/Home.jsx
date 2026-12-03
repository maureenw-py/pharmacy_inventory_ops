import {
  useRef,
  useState,
  useCallback,
  createContext,
  useContext,
  useEffect,
} from "react";

import AxiosInstance from "../../api/api";
import { API_URLS, ROUTES } from "../../config/urls";
import { Link } from "react-router-dom";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ResponsiveContainer,
} from "recharts";

import {
  Banknote,
  AlertTriangle,
  Clock,
  ChevronDown,
  TrendingUp,
  ClipboardList,
  ClockAlert,
} from "lucide-react";

import Button from "../../components/Button";
import Header from "../../components/Header";
import Sidebar from "../../components/Sidebar";
import Title from "../../components/Title";

import {
  FOCUS_RING,
  FOCUS_RING_LIGHT,
  FOCUS_RING_INSET,
  BTN_RESET,
  BTN_BASE,
  BTN_VARIANTS,
  STAT_CARD,
} from "../../config/styles";

const RANGES = ["Daily", "Weekly", "Monthly"];

const CARD_TARGETS = {
  lowStock: "restock",
  exp_soon: "exp_soon",
  expired: "expired",
};

const naira = new Intl.NumberFormat("en-NG", {
  style: "currency",
  currency: "NGN",
  minimumFractionDigits: 0,
});

const compactNumber = new Intl.NumberFormat("en-NG", {
  notation: "compact",
  maximumFractionDigits: 1,
});

const formatNaira = (value) => naira.format(Number(value));

const pluralDays = (n) => `${n} ${n === 1 ? "day" : "days"}`;

const expiredLabel = (daysLeft) =>
  daysLeft === 0
    ? "Expired today"
    : `Expired ${pluralDays(Math.abs(daysLeft))} ago`;

const expSoonLabel = (daysLeft) => `${pluralDays(daysLeft)} left`;

const formatDateTick = (iso, range) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(
    "en-GB",
    range === "Monthly"
      ? { month: "short", year: "2-digit" }
      : { day: "numeric", month: "short" }
  );

const CARD_ICON_STYLES = {
  revenue: "bg-[#ccfbf1] text-[#0b5f58]",
  lowStock: "bg-[#ffedd5] text-[#9a3412]",
  exp_soon: "bg-[#fef9c3] text-[#854d0e]",
  expired: "bg-[#fee2e2] text-[#991b1b]",
};

const SHIMMER =
  "relative overflow-hidden bg-[#E5E7EB] before:absolute before:inset-0 before:-translate-x-full before:animate-[shimmer_1.5s_infinite] before:bg-gradient-to-r before:from-transparent before:via-white/60 before:to-transparent motion-reduce:before:animate-none";

const ClearedContext = createContext(null);

function useCleared() {
  return useContext(ClearedContext);
}

function LinkButton({
  to,
  variant = "solid",
  className = "",
  children,
  ...props
}) {
  return (
    <Link
      to={to}
      className={`${BTN_BASE} ${BTN_VARIANTS[variant]} ${className}`}
      {...props}
    >
      {children}
    </Link>
  );
}

function SummaryBar({ onSelect }) {
  return (
    <ul
      className="m-0 mt-2 mb-3 grid list-none grid-cols-[repeat(auto-fit,minmax(12rem,1fr))] gap-3 p-0"
      aria-label="Summary"
    >
      <RevenueSummaryCard onSelect={onSelect} />
      <LowStockSummaryCard onSelect={onSelect} />
      <ExpiryCards onSelect={onSelect} />
    </ul>
  );
}

function RevenueSummaryCard({ onSelect }) {
  const [total, setTotal] = useState(null);
  const [status, setStatus] = useState("loading");

  const fetchRevTotal = useCallback(async () => {
    setStatus("loading");
    try {
      const response = await AxiosInstance.get(API_URLS.DASH_REV_TODAY);
      setTotal(response.data.total_revenue);
      setStatus("loaded");
    } catch (err) {
      console.error(err.message);
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    fetchRevTotal();
  }, [fetchRevTotal]);

  return (
    <SummaryCard
      cardKey="revenue"
      label="Today's revenue"
      value={total}
      icon={Banknote}
      status={status}
      onRetry={fetchRevTotal}
      onSelect={onSelect}
    />
  );
}

function LowStockSummaryCard({ onSelect }) {
  const [total, setTotal] = useState(null);
  const [status, setStatus] = useState("loading");

  const fetchLowStockCount = useCallback(async () => {
    setStatus("loading");
    try {
      const response = await AxiosInstance.get(API_URLS.DASH_LOW_STOCK_COUNT);
      setTotal(response.data.count);
      setStatus("loaded");
    } catch (err) {
      console.error(err.message);
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    fetchLowStockCount();
  }, [fetchLowStockCount]);

  return (
    <SummaryCard
      cardKey="lowStock"
      label="Low-stock products"
      value={total}
      icon={AlertTriangle}
      status={status}
      onRetry={fetchLowStockCount}
      onSelect={onSelect}
    />
  );
}

function ExpiryCards({ onSelect }) {
  const { cleared } = useCleared();
  const [expSoonTotal, setExpSoonTotal] = useState(null);
  const [expiredTotal, setExpiredTotal] = useState(null);
  const [status, setStatus] = useState("loading");

  const fetchExpiryCounts = useCallback(async () => {
    setStatus("loading");
    try {
      const response = await AxiosInstance.get(API_URLS.DASH_EXPIRY_COUNT);
      setExpSoonTotal(response.data.exp_soon_count);
      setExpiredTotal(response.data.expired_count);
      setStatus("loaded");
    } catch (err) {
      console.error(err.message);
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    fetchExpiryCounts();
  }, [fetchExpiryCounts]);

  const showZero = (isCleared, total) =>
    isCleared && status === "loaded" ? 0 : total;

  return (
    <>
      <ExpSoonSummaryCard
        total={showZero(cleared.exp_soon, expSoonTotal)}
        status={status}
        onRetry={fetchExpiryCounts}
        onSelect={onSelect}
      />
      <ExpiredSummaryCard
        total={showZero(cleared.expired, expiredTotal)}
        status={status}
        onRetry={fetchExpiryCounts}
        onSelect={onSelect}
      />
    </>
  );
}

function ExpSoonSummaryCard({ total, status, onRetry, onSelect }) {
  return (
    <SummaryCard
      cardKey="exp_soon"
      label="Products expiring soon"
      value={total}
      icon={Clock}
      status={status}
      onRetry={onRetry}
      onSelect={onSelect}
    />
  );
}

function ExpiredSummaryCard({ total, status, onRetry, onSelect }) {
  return (
    <SummaryCard
      cardKey="expired"
      label="Already expired"
      value={total}
      icon={ClockAlert}
      status={status}
      onRetry={onRetry}
      onSelect={onSelect}
    />
  );
}

function SummaryCard({
  cardKey,
  label,
  value,
  icon,
  status,
  onRetry,
  onSelect,
}) {
  let content;

  if (status === "error") {
    content = (
      <ErrorCardContent
        cardKey={cardKey}
        label={label}
        icon={icon}
        onRetry={onRetry}
      />
    );
  } else if (value === null) {
    content = <LoadingCardContent />;
  } else {
    content = (
      <SummaryCardContent
        cardKey={cardKey}
        label={label}
        value={value}
        icon={icon}
      />
    );
    if (onSelect) {
      content = (
        <button
          type="button"
          onClick={() => onSelect(cardKey)}
          className={`w-full cursor-pointer text-left ${BTN_RESET} ${FOCUS_RING}`}
        >
          {content}
        </button>
      );
    }
  }

  return <li className={STAT_CARD}>{content}</li>;
}

function SummaryCardContent({ cardKey, label, value, icon: Icon }) {
  if (cardKey === "revenue") {
    value = formatNaira(value);
  }

  return (
    <div className="flex items-center gap-4">
      <span
        className={`grid size-12 shrink-0 place-items-center rounded-full ${CARD_ICON_STYLES[cardKey]}`}
      >
        <Icon aria-hidden="true" focusable="false" size={24} />
      </span>
      <div>
        <p className="m-0 text-[0.9375rem] text-[#41585c]">{label}</p>
        <p className="m-0 text-[1.5rem] font-bold">{value}</p>
      </div>
    </div>
  );
}

function ErrorCardContent({ cardKey, label, icon: Icon, onRetry }) {
  return (
    <div className="flex items-center gap-4">
      <span
        className={`grid size-12 shrink-0 place-items-center rounded-full ${CARD_ICON_STYLES[cardKey]}`}
      >
        <Icon aria-hidden="true" focusable="false" size={24} />
      </span>
      <div>
        <p className="m-0 text-[0.9375rem] text-[#41585c]">{label}</p>
        <p className="m-0 text-[1.125rem] font-semibold text-[#6b7280]">
          Unavailable
        </p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-1 cursor-pointer border-0 bg-transparent p-0 text-[0.875rem] font-semibold text-[#0b5f58] underline"
        >
          Retry
        </button>
      </div>
    </div>
  );
}

function LoadingCardContent() {
  return (
    <div className="flex items-center gap-4">
      <span
        className={`grid size-12 shrink-0 place-items-center rounded-full ${SHIMMER}`}
      ></span>
      <div>
        <div className={`h-4 w-28 rounded ${SHIMMER}`} />
        <div className={`mt-2 h-7 w-20 rounded ${SHIMMER}`} />
      </div>
    </div>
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
  const [points, setPoints] = useState([]);
  const [status, setStatus] = useState("loading");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function get_revenue_chart() {
      setStatus("loading");
      try {
        const response = await AxiosInstance.get(API_URLS.DASH_REV_CHARTS, {
          params: { period: range.toLowerCase() },
          signal: controller.signal,
        });
        setPoints(
          response.data.data.map((p) => ({
            date: p.date,
            revenue: Number(p.revenue),
          }))
        );
        setStatus("loaded");
      } catch (err) {
        if (controller.signal.aborted) return;
        console.error(err.message);
        setStatus("error");
      }
    }

    get_revenue_chart();
    return () => controller.abort();
  }, [range, attempt]);

  let body;
  if (status === "loading") {
    body = <ChartSkeleton />;
  } else if (status === "error") {
    body = (
      <PanelError
        message="Couldn't load revenue"
        onRetry={() => setAttempt((a) => a + 1)}
      />
    );
  } else {
    body = (
      <div
        className="h-56 w-full"
        role="img"
        aria-label={`${range} revenue chart`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={points}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis
              dataKey="date"
              tickFormatter={(d) => formatDateTick(d, range)}
              minTickGap={16}
            />
            <YAxis
              width={64}
              tickFormatter={(v) => `₦${compactNumber.format(v)}`}
            />
            <Tooltip
              formatter={(v) => formatNaira(v)}
              labelFormatter={(d) => formatDateTick(d, range)}
            />
            <Bar dataKey="revenue" fill="#0f766e" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    );
  }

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
      {body}
    </>
  );
}

function RestockContent() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("loading");

  const fetchLowStock = useCallback(async () => {
    setStatus("loading");
    try {
      const response = await AxiosInstance.get(API_URLS.DASH_LOW_STOCK);
      setItems(response.data.items);
      setStatus("loaded");
    } catch (err) {
      console.error(err.message);
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    fetchLowStock();
  }, [fetchLowStock]);

  if (status === "loading") return <ListSkeleton />;

  if (status === "error") {
    return (
      <PanelError
        message="Couldn't load low-stock products"
        onRetry={fetchLowStock}
      />
    );
  }

  if (items.length === 0) {
    return (
      <p className="m-0 py-6 text-center text-[#41585c]">
        No low-stock products
      </p>
    );
  }

  return (
    <>
      <ul className="m-0 grid max-h-39 list-none gap-2 overflow-y-auto p-0">
        {items.map((item) => (
          <li
            key={item.name}
            className="flex items-center justify-between gap-4 rounded-lg border border-[#c5d6d8] p-3"
          >
            <div>
              <p className="m-0 font-semibold">{item.name}</p>
              <p className="m-0 text-[0.875rem] text-[#41585c]">
                {item.current_quantity} in stock · reorder at{" "}
                {item.reorder_threshold}
              </p>
            </div>
            <span className="shrink-0 rounded-full bg-[#ffedd5] px-3 py-1 text-[0.875rem] font-semibold text-[#9a3412]">
              {item.gap} short
            </span>
          </li>
        ))}
      </ul>
      <LinkButton to={ROUTES.REORDER}>REORDER</LinkButton>
    </>
  );
}

function Tabs({ id, tabs, active, onChange }) {
  const tabRefs = useRef({});

  const handleKeyDown = (e) => {
    const index = tabs.findIndex((t) => t.key === active);
    let next = null;
    if (e.key === "ArrowRight") next = (index + 1) % tabs.length;
    else if (e.key === "ArrowLeft")
      next = (index - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    if (next === null) return;
    e.preventDefault();
    const key = tabs[next].key;
    onChange(key);
    tabRefs.current[key]?.focus();
  };

  return (
    <>
      <div
        role="tablist"
        aria-label="Stock and expiry lists"
        className="flex flex-wrap gap-2"
        onKeyDown={handleKeyDown}
      >
        {tabs.map(({ key, label }) => {
          const selected = key === active;
          return (
            <button
              key={key}
              ref={(el) => {
                tabRefs.current[key] = el;
              }}
              type="button"
              role="tab"
              id={`${id}-tab-${key}`}
              aria-selected={selected}
              aria-controls={`${id}-panel-${key}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(key)}
              className={`min-h-11 w-auto cursor-pointer rounded-lg border-2 px-4 py-2 font-semibold ${BTN_RESET} ${FOCUS_RING} ${
                selected
                  ? "border-[#0f766e] bg-[#0f766e] text-white hover:bg-[#0b5f58]"
                  : "border-[#5b7a7e] bg-white text-[#0b5f58] hover:bg-[#e6f4f2]"
              }`}
            >
              {label}
            </button>
          );
        })}
      </div>
      {tabs.map(({ key, content }) => (
        <div
          key={key}
          role="tabpanel"
          id={`${id}-panel-${key}`}
          aria-labelledby={`${id}-tab-${key}`}
          className="grid gap-4"
          hidden={key !== active}
        >
          {content}
        </div>
      ))}
    </>
  );
}

function ListsPanel({ isOpen, onToggle, activeTab, onTabChange }) {
  const { cleared, clear } = useCleared();
  const [expired, setExpired] = useState([]);
  const [expSoon, setExpSoon] = useState([]);
  const [status, setStatus] = useState("loading");

  const fetchExpiry = useCallback(async () => {
    setStatus("loading");
    try {
      const response = await AxiosInstance.get(API_URLS.DASH_EXPIRY);
      setExpired(response.data.expired);
      setExpSoon(response.data.exp_soon);
      setStatus("loaded");
    } catch (err) {
      console.error(err.message);
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    fetchExpiry();
  }, [fetchExpiry]);

  const tabs = [
    { key: "restock", label: "Restock", content: <RestockContent /> },
    {
      key: "exp_soon",
      label: "Expiring soon",
      content: (
        <ExpSoonContent
          items={cleared.exp_soon ? [] : expSoon}
          status={status}
          onRetry={fetchExpiry}
          onClear={() => clear("exp_soon")}
        />
      ),
    },
    {
      key: "expired",
      label: "Expired",
      content: (
        <ExpiredContent
          items={cleared.expired ? [] : expired}
          status={status}
          onRetry={fetchExpiry}
          onClear={() => clear("expired")}
        />
      ),
    },
  ];

  return (
    <CollapsiblePanel
      id="lists"
      title="Stock and Expiry"
      icon={ClipboardList}
      isOpen={isOpen}
      onToggle={onToggle}
    >
      <Tabs id="lists" tabs={tabs} active={activeTab} onChange={onTabChange} />
    </CollapsiblePanel>
  );
}

function ExpSoonContent({ items, status, onRetry, onClear }) {
  return (
    <BatchList
      items={items}
      status={status}
      onRetry={onRetry}
      onClear={onClear}
      emptyMessage="No products expiring soon"
      errorMessage="Couldn't load expiring products"
      getLabel={expSoonLabel}
      badgeClass="bg-[#fef9c3] text-[#854d0e]"
    />
  );
}

function ExpiredContent({ items, status, onRetry, onClear }) {
  return (
    <BatchList
      items={items}
      status={status}
      onRetry={onRetry}
      onClear={onClear}
      emptyMessage="No expired products"
      errorMessage="Couldn't load expired products"
      getLabel={expiredLabel}
      badgeClass="bg-[#fee2e2] text-[#991b1b]"
    />
  );
}

function BatchList({
  items,
  status,
  onRetry,
  onClear,
  emptyMessage,
  errorMessage,
  getLabel,
  badgeClass,
}) {
  if (status === "loading") return <ListSkeleton />;

  if (status === "error") {
    return <PanelError message={errorMessage} onRetry={onRetry} />;
  }

  if (items.length === 0) {
    return (
      <p className="m-0 py-6 text-center text-[#41585c]">{emptyMessage}</p>
    );
  }

  return (
    <>
      <ul className="m-0 grid max-h-39 list-none gap-2 overflow-y-auto p-0">
        {items.map((batch) => (
          <li
            key={batch.name}
            className="flex items-center justify-between gap-4 rounded-lg border border-[#c5d6d8] p-3"
          >
            <div>
              <p className="m-0 font-semibold">{batch.name}</p>
              <p className="m-0 text-[0.875rem] text-[#41585c]">
                Qty: {batch.current_qty} · Batch code: {batch.code}
              </p>
            </div>
            <span
              className={`shrink-0 rounded-full px-3 py-1 text-[0.875rem] font-semibold ${badgeClass}`}
            >
              {getLabel(batch.days_left)}
            </span>
          </li>
        ))}
      </ul>
      <ClearButton onClear={onClear} />
    </>
  );
}

function ChartSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading chart"
      className={`h-72 w-full rounded-lg ${SHIMMER}`}
    />
  );
}

function ListSkeleton() {
  return (
    <div role="status" aria-label="Loading list" className="grid gap-2">
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className={`h-16 rounded-lg ${SHIMMER}`} />
      ))}
    </div>
  );
}

function PanelError({ message, onRetry }) {
  return (
    <div
      role="alert"
      className="grid min-h-40 place-content-center justify-items-center gap-2 rounded-lg border-2 border-dashed border-[#c5d6d8] p-4 text-center"
    >
      <p className="m-0 font-semibold text-[#6b7280]">{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className={`min-h-11 cursor-pointer rounded-lg border-2 border-[#5b7a7e] bg-white px-4 py-2 font-semibold text-[#0b5f58] hover:bg-[#e6f4f2] ${BTN_RESET} ${FOCUS_RING}`}
      >
        Retry
      </button>
    </div>
  );
}

function PanelContainer({ open, setOpen, activeTab, onTabChange }) {
  const allOpen = Object.values(open).every(Boolean);

  const togglePanel = (key) =>
    setOpen((prev) => ({ ...prev, [key]: !prev[key] }));

  const setAll = (value) => setOpen({ revenue: value, lists: value });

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

      <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <CollapsiblePanel
          id="revenue"
          title="Revenue"
          icon={TrendingUp}
          isOpen={open.revenue}
          onToggle={() => togglePanel("revenue")}
        >
          <RevenueContent />
        </CollapsiblePanel>

        <ListsPanel
          isOpen={open.lists}
          onToggle={() => togglePanel("lists")}
          activeTab={activeTab}
          onTabChange={onTabChange}
        />
      </div>
    </section>
  );
}

function ClearButton({ onClear }) {
  return (
    <Button type="button" onClick={onClear}>
      CLEAR
    </Button>
  );
}

export default function Home() {
  const [cleared, setCleared] = useState({ exp_soon: false, expired: false });
  const [open, setOpen] = useState({ revenue: true, lists: false });
  const [activeTab, setActiveTab] = useState("restock");
  const [message, setMessage] = useState("");

  const clear = (key) => setCleared((prev) => ({ ...prev, [key]: true }));

  const selectCard = (cardKey) => {
    if (cardKey === "revenue") {
      setOpen((prev) => ({ ...prev, revenue: true }));
      return;
    }
    setActiveTab(CARD_TARGETS[cardKey]);
    setOpen((prev) => ({ ...prev, lists: true }));
  };

  useEffect(() => {
    async function fetchName() {
      try {
        const response = await AxiosInstance.get(API_URLS.USER_NAME);
        setMessage("Welcome " + response.data.name);
      } catch (err) {
        console.error(err.message);
        setMessage("");
      }
    }

    fetchName();
  }, []);

  return (
    <ClearedContext.Provider value={{ cleared, clear }}>
      <div className="grid min-h-[calc(100vh)] w-full grid-cols-[12rem_1fr] grid-rows-[auto_1fr] overflow-hidden bg-[#f3f8f8] leading-normal wrap-anywhere text-[#0f2a2e]">
        <a
          href="#main-content"
          className={`absolute -top-16 left-2 z-10 rounded-lg bg-[#0b3c41] px-4 py-3 text-white focus:top-2 ${FOCUS_RING_LIGHT}`}
        >
          Skip to main content
        </a>
        <Header />
        <Sidebar current="Dashboard" />
        <main id="main-content" className="min-w-0 max-w-none p-3 pl-6 pr-6">
          <Title message={message} />
          <SummaryBar onSelect={selectCard} />
          <PanelContainer
            open={open}
            setOpen={setOpen}
            activeTab={activeTab}
            onTabChange={setActiveTab}
          />
        </main>
      </div>
    </ClearedContext.Provider>
  );
}
