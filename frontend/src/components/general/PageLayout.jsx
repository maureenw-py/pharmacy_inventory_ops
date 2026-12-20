import Header from "./Header";
import Sidebar from "./Sidebar";

function PageLayout({ current, children }) {
  return (
    <div className="grid h-screen w-full grid-cols-[12rem_minmax(0,1fr)] grid-rows-[auto_minmax(0,1fr)] overflow-hidden bg-[#f3f8f8] leading-normal wrap-anywhere text-[#0f2a2e]">
      <Header />
      <Sidebar current={current} />
      <main className="min-h-0 min-w-0 overflow-y-auto px-6 py-3">
        <div className="space-y-6">{children}</div>
      </main>
    </div>
  );
}

export default PageLayout;
