import { Bot, User } from "lucide-react";
import { Markdown } from "@/components/ui/markdown";
import { cn } from "@/lib/cn";
import type { ChatMessage } from "@/lib/types";

export function Message({ message, animate = false }: { message: ChatMessage; animate?: boolean }) {
  const isUser = message.role === "user";
  return (
    <div className={cn("flex gap-3", isUser && "flex-row-reverse", animate && "animate-fade-up")}>
      <span
        className={cn(
          "mt-0.5 grid size-8 shrink-0 place-items-center rounded-xl",
          isUser ? "bg-white/10 text-fg-muted" : "bg-gradient-to-br from-brand-500 to-cyan-400 text-white shadow-[0_6px_18px_-6px_rgb(99_102_241/0.8)]",
        )}
        aria-hidden
      >
        {isUser ? <User className="size-4" /> : <Bot className="size-4" />}
      </span>
      <div
        className={cn(
          "min-w-0 max-w-[88%] rounded-2xl px-4 py-3",
          isUser
            ? "rounded-tr-md border border-brand-400/25 bg-brand-500/15"
            : "glass rounded-tl-md",
        )}
      >
        <span className="sr-only">{isUser ? "You said" : "Assistant said"}</span>
        {isUser ? (
          <p className="whitespace-pre-wrap break-words text-[15px] leading-relaxed text-fg">{message.content}</p>
        ) : (
          <Markdown>{message.content}</Markdown>
        )}
      </div>
    </div>
  );
}

export function Conversation({ messages, animateFrom = Infinity }: { messages: ChatMessage[]; animateFrom?: number }) {
  const visible = messages.filter((m) => m.role !== "system" && m.content?.trim());
  return (
    <div className="space-y-5" role="log" aria-label="Conversation">
      {visible.map((m, i) => (
        <Message key={`${i}-${m.role}`} message={m} animate={i >= animateFrom} />
      ))}
    </div>
  );
}
