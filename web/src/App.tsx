import { lazy, Suspense } from "react";
import { Home } from "./home/Home";
import { NotFound } from "./NotFound";
import { Privacy } from "./Privacy";
import { usePath } from "./router";

const Dashboard = lazy(() => import("./dashboard/Shell").then((page) => ({ default: page.Dashboard })));
const NewKey = lazy(() => import("./NewKey").then((page) => ({ default: page.NewKey })));

export function App() {
  const path = usePath().replace(/\/+$/, "") || "/";
  return (
    <Suspense>
      {path === "/new" ? (
        <NewKey />
      ) : path === "/app" || path.startsWith("/app/") ? (
        <Dashboard path={path} />
      ) : path === "/privacy" ? (
        <Privacy />
      ) : path === "/" ? (
        <Home />
      ) : (
        <NotFound />
      )}
    </Suspense>
  );
}
