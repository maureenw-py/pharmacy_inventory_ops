export const FOCUS_RING =
  "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#0f766e]";
export const FOCUS_RING_LIGHT =
  "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-white";
export const FOCUS_RING_INSET =
  "focus-visible:outline-3 focus-visible:-outline-offset-5 focus-visible:outline-[#0f766e]";

export const BTN_RESET =
  "tracking-normal transition-none hover:shadow-none active:transform-none";

export const BTN_BASE = `inline-flex cursor-pointer items-center justify-center rounded-lg border-2 px-5 py-2 mb-2 font-semibold ${BTN_RESET} ${FOCUS_RING}`;

export const BTN_VARIANTS = {
  solid:
    "border-[#0f766e] bg-[#0f766e] text-white hover:border-[#0b5f58] hover:bg-[#0b5f58]",
  outline:
    "border-[#0f766e] bg-white text-[#0f766e] hover:border-[#0b5f58] hover:bg-[#e6f4f2] hover:text-[#0b5f58]",
};

export const STAT_CARD =
  "m-0 shadow-md rounded-xl flex items-center border-2 border-[#c5d6d8] bg-white p-3 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl hover:border-[#0b5f58] active:translate-y-0";
