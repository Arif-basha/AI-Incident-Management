import { FileQuestion } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-lg py-16">
      <EmptyState
        icon={<FileQuestion className="size-6" />}
        title="Not found"
        description="This page doesn't exist, or you don't have access to it."
        action={<ButtonLink href="/">Back to home</ButtonLink>}
      />
    </div>
  );
}
