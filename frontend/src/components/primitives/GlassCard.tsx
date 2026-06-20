import { cn } from "@/lib/utils";

interface GlassCardProps extends React.HTMLAttributes<HTMLDivElement> {
  strong?: boolean;
  interactive?: boolean;
}

export function GlassCard({ className, strong, interactive, ...props }: GlassCardProps) {
  return (
    <div
      className={cn(
        "rounded-2xl",
        strong ? "glass-strong" : "glass",
        interactive && "glass-hover cursor-pointer",
        className,
      )}
      {...props}
    />
  );
}
