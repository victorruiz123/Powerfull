import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "../../lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[10px] font-bold cursor-pointer transition-colors disabled:opacity-45 disabled:cursor-not-allowed [&_svg]:pointer-events-none [&_svg]:size-[18px] [&_svg]:shrink-0 no-underline",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-[var(--primary-hover)] disabled:hover:bg-primary",
        outline: "border-[1.5px] border-[var(--axis)] bg-card text-foreground hover:border-primary hover:text-primary",
        ghost: "bg-transparent text-foreground hover:bg-secondary",
        link: "text-primary underline underline-offset-4 decoration-[1.5px] bg-transparent",
      },
      size: {
        default: "min-h-11 px-5 py-2 text-[15px]",
        sm: "min-h-9 px-3 py-1 text-[14px]",
        lg: "min-h-12 px-6 py-2.5 text-[16px]",
        icon: "size-10",
        inline: "p-0 text-[inherit]",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, type, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        type={asChild ? undefined : (type ?? "button")}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
