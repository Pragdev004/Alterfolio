import { WarningCircle } from "@phosphor-icons/react";
import type { ReactNode } from "react";

export function StatusCode({ children, hold = false }: { children: ReactNode; hold?: boolean }) {
  return <span className={hold ? "code hold" : "code"}>{hold && <WarningCircle size={12} weight="fill" aria-hidden />}{children}</span>;
}
