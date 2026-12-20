import { createContext, use } from "react";

export const pluralDays = (n) => `${n} ${n === 1 ? "day" : "days"}`;

export const expiredLabel = (daysLeft) =>
  daysLeft === 0
    ? "Expired today"
    : `Expired ${pluralDays(Math.abs(daysLeft))} ago`;

export const expSoonLabel = (daysLeft) => `${pluralDays(daysLeft)} left`;

export const ClearedContext = createContext(null);

export function useCleared() {
  return use(ClearedContext);
}
