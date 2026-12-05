/** Hash routing, so the one static page served by the app needs no server routes. */
import { useCallback, useEffect, useState } from "react";

export type Route = "home" | "data" | "questions" | "report" | "market";

export const PATHS: Record<Route, string> = {
  home: "#/",
  data: "#/data",
  questions: "#/questions",
  report: "#/report",
  market: "#/market",
};

export const TITLES: Record<Route, string> = {
  home: "Home",
  data: "Your data",
  questions: "Questions",
  report: "Report",
  market: "Marketplace",
};

const read = (): Route =>
  (Object.keys(PATHS) as Route[]).find((route) => PATHS[route] === (location.hash || "#/")) ?? "home";

export const go = (route: Route) => {
  location.hash = PATHS[route];
};

export function useRoute() {
  const [route, setRoute] = useState<Route>(read);
  useEffect(() => {
    const changed = () => {
      setRoute(read());
      window.scrollTo({ top: 0 });
    };
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  useEffect(() => {
    document.title = route === "home" ? "Powerfull" : `${TITLES[route]} – Powerfull`;
  }, [route]);
  const replace = useCallback((next: Route) => {
    history.replaceState(null, "", PATHS[next]);
    setRoute(next);
  }, []);
  return { route, replace };
}
