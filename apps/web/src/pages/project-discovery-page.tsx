import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/feedback-states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ApiError,
  importApi,
  type DiscoveryFinding,
  type ProjectVersionDetail,
} from "@/lib/api";

type InventoryFilter =
  | "all"
  | "structure"
  | "api_route"
  | "test_framework"
  | "tests";

const FILTER_LABELS: Record<InventoryFilter, string> = {
  all: "All findings",
  structure: "Structure",
  api_route: "API routes",
  test_framework: "Test frameworks",
  tests: "Tests & CI",
};

function matchesFilter(item: DiscoveryFinding, filter: InventoryFilter): boolean {
  if (filter === "all") return true;
  if (filter === "structure") {
    return item.category === "structure" || item.category === "language";
  }
  if (filter === "api_route") return item.category === "api_route";
  if (filter === "test_framework") return item.category === "test_framework";
  if (filter === "tests") {
    return (
      item.category === "test_framework" ||
      item.category === "ci_cd" ||
      item.finding_key.includes("test")
    );
  }
  return true;
}

export function ProjectDiscoveryPage() {
  const { workspaceId = "", projectId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const [versionSummaries, setVersionSummaries] = useState<ProjectVersionDetail[]>(
    [],
  );
  const [detail, setDetail] = useState<ProjectVersionDetail | null>(null);
  const [filter, setFilter] = useState<InventoryFilter>("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const selectedVersionId =
    searchParams.get("version") ?? versionSummaries[0]?.id ?? "";

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const items = await importApi.listVersions(workspaceId, projectId);
        if (cancelled) return;
        setVersionSummaries(items);
        if (items.length === 0) {
          setDetail(null);
          return;
        }
        const queryVersion = searchParams.get("version");
        const versionId =
          queryVersion && items.some((item) => item.id === queryVersion)
            ? queryVersion
            : items[0].id;
        const loaded = await importApi.getVersion(
          workspaceId,
          projectId,
          versionId,
        );
        if (!cancelled) setDetail(loaded);
      } catch (err: unknown) {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : "Unable to load discovery.",
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [workspaceId, projectId, searchParams]);

  const filteredFindings = useMemo(() => {
    if (!detail) return [];
    return detail.findings.filter((item) => matchesFilter(item, filter));
  }, [detail, filter]);

  const grouped = filteredFindings.reduce<Record<string, DiscoveryFinding[]>>(
    (acc, item) => {
      acc[item.category] = acc[item.category] ?? [];
      acc[item.category].push(item);
      return acc;
    },
    {},
  );

  if (loading) return <LoadingState title="Loading discovery" />;
  if (error)
    return <ErrorState title="Discovery unavailable" description={error} />;
  if (!detail) {
    return (
      <EmptyState
        title="No discovery yet"
        description="Import a repository to generate a technical inventory."
      />
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="text-sm text-muted-foreground">
          <Link to={`/w/${workspaceId}/projects/${projectId}`}>Project</Link>
          {" · "}
          <Link to={`/w/${workspaceId}/projects/${projectId}/history`}>
            History
          </Link>
        </p>
        <h1 className="text-2xl font-semibold">Technical inventory</h1>
        <p className="text-sm text-muted-foreground">
          Evidence-based findings from static analysis.
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <label className="sr-only" htmlFor="versionSelect">
          Project version
        </label>
        <select
          id="versionSelect"
          className="rounded-md border bg-background px-3 py-2 text-sm"
          value={selectedVersionId}
          onChange={(event) => {
            const next = event.target.value;
            setSearchParams(next ? { version: next } : {});
          }}
        >
          {versionSummaries.map((version) => (
            <option key={version.id} value={version.id}>
              {version.label}
            </option>
          ))}
        </select>
        {(Object.keys(FILTER_LABELS) as InventoryFilter[]).map((key) => (
          <Button
            key={key}
            type="button"
            size="sm"
            variant={filter === key ? "default" : "outline"}
            onClick={() => setFilter(key)}
          >
            {FILTER_LABELS[key]}
          </Button>
        ))}
      </div>
      {filteredFindings.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No findings match this filter for {detail.label}.
        </p>
      ) : null}
      {Object.entries(grouped).map(([category, items]) => (
        <Card key={category}>
          <CardHeader>
            <CardTitle className="text-base capitalize">
              {category.replace(/_/g, " ")}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {items.map((item) => (
              <div key={item.id} className="rounded-md border p-3 text-sm">
                <p className="font-medium">{item.title}</p>
                {item.value ? (
                  <p className="text-muted-foreground">{item.value}</p>
                ) : null}
                <p className="text-xs text-muted-foreground">
                  {item.confidence} via {item.detection_method}
                  {item.source_file ? ` — ${item.source_file}` : ""}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}