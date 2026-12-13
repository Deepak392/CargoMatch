"use client";

import {useEffect, useState} from "react";
import {getReference, type City} from "../lib/api/client";
import RouteSearch from "./RouteSearch";
import {ErrorView} from "./ui";

export default function HomeRouteSearch() {
  const [cities, setCities] = useState<City[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let ignore = false;
    setError(null);
    getReference<City>("cities").then(rows => { if (!ignore) setCities(rows); })
      .catch(error => { if (!ignore) setError(error); });
    return () => { ignore = true; };
  }, [attempt]);

  if (error) return <ErrorView error={error} retry={() => setAttempt(count => count + 1)} />;
  return <RouteSearch cities={cities ?? []} loading={cities === null} allowSwap />;
}
