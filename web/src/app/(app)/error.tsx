"use client";

import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";

export default function ErrorBoundary({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="mx-auto max-w-lg py-16">
      <EmptyState
        icon={<AlertTriangle className="size-6" />}
        title="Something went wrong"
        description="We couldn't load this page. The backend may be unavailable."
        action={<Button onClick={reset}>Try again</Button>}
      />
    </div>
  );
}
