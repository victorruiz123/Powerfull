/** A panel that slides in from the side (help, and the menu on small screens). */
import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";

export function Sheet({
  open,
  onClose,
  side = "right",
  title,
  hideTitle,
  children,
}: {
  open: boolean;
  onClose: () => void;
  side?: "left" | "right";
  title: string;
  hideTitle?: boolean;
  children: ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={(next) => !next && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="sheet-overlay" />
        <Dialog.Content className={`sheet-content ${side}`} aria-describedby={undefined}>
          <Dialog.Title asChild>
            <h2 className={hideTitle ? "sr-only" : "pr-10"}>{title}</h2>
          </Dialog.Title>
          {children}
          <Dialog.Close className="sheet-close" aria-label="Close">
            <X size={20} />
          </Dialog.Close>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
