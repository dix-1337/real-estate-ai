import { cn } from "cn";
import type { ComponentProps } from "react";

// Adapted from the shadcn/ui Base Nova Card.
export function Card({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="card"
      className={cn(
        "flex flex-col gap-2 rounded-xl bg-card text-card-foreground ring-1 ring-foreground/10",
        className,
      )}
      {...props}
    />
  );
}
