import { AlertCircle, Inbox, LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";

interface StateProps {
  title: string;
  description: string;
}

export function LoadingState({
  title = "Loading",
  description = "Please wait.",
}: Partial<StateProps>) {
  return (
    <StateFrame
      icon={<LoaderCircle className="size-5 animate-spin" aria-hidden />}
      title={title}
      description={description}
      role="status"
    />
  );
}

export function ErrorState({
  title = "Something went wrong",
  description = "Try the request again.",
  onRetry,
}: Partial<StateProps> & { onRetry?: () => void }) {
  return (
    <StateFrame
      icon={<AlertCircle className="size-5 text-destructive" aria-hidden />}
      title={title}
      description={description}
      role="alert"
      action={onRetry ? <Button onClick={onRetry}>Retry</Button> : undefined}
    />
  );
}

export function EmptyState({
  title = "Nothing here yet",
  description = "Content will appear here when it is available.",
}: Partial<StateProps>) {
  return (
    <StateFrame
      icon={<Inbox className="size-5" aria-hidden />}
      title={title}
      description={description}
    />
  );
}

function StateFrame({
  icon,
  title,
  description,
  action,
  role,
}: StateProps & {
  icon: ReactNode;
  action?: ReactNode;
  role?: "alert" | "status";
}) {
  return (
    <section
      className="grid min-h-56 place-items-center rounded-lg border border-dashed bg-card p-8"
      role={role}
    >
      <div className="flex max-w-sm flex-col items-center text-center">
        <div className="mb-4 grid size-10 place-items-center rounded-full bg-muted">
          {icon}
        </div>
        <h2 className="font-semibold">{title}</h2>
        <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        {action ? <div className="mt-4">{action}</div> : null}
      </div>
    </section>
  );
}
